from xml.etree import ElementTree

from app.engines.electrical_model import (
    DrawingPoint,
    build_hypothetical_dol_schematic,
    ComponentPlacement,
    ElectricalComponent,
    ElectricalNet,
    ElectricalSchematic,
    ElectricalTerminal,
    Junction,
    SchematicPage,
    TerminalRef,
    WireRoute,
    validate_connectivity,
)
from app.engines.schematic_renderer import move_component_placement, render_schematic_pages


def _schematic() -> ElectricalSchematic:
    return ElectricalSchematic(
        design_id="TEST-01",
        revision=1,
        standards_track="IEC",
        pages=[SchematicPage(id="page-1", number=1, title="Control")],
        components=[
            ElectricalComponent(
                id="source",
                device_tag="PS1",
                symbol_id="power-source",
                terminals=[ElectricalTerminal(id="positive", label="+")],
            ),
            ElectricalComponent(
                id="stop",
                device_tag="S0",
                symbol_id="contact-nc",
                terminals=[ElectricalTerminal(id="11", label="11")],
            ),
            ElectricalComponent(
                id="start",
                device_tag="S1",
                symbol_id="contact-no",
                terminals=[ElectricalTerminal(id="13", label="13")],
            ),
        ],
        nets=[
            ElectricalNet(
                id="branch",
                wire_number="101",
                connections=[
                    TerminalRef(component_id="source", terminal_id="positive"),
                    TerminalRef(component_id="stop", terminal_id="11"),
                    TerminalRef(component_id="start", terminal_id="13"),
                ],
            )
        ],
        junctions=[
            Junction(
                id="branch-junction",
                net_id="branch",
                page_id="page-1",
                point=DrawingPoint(x=25, y=10),
            )
        ],
        placements=[
            ComponentPlacement(component_id="source", page_id="page-1", x=10, y=10),
            ComponentPlacement(component_id="stop", page_id="page-1", x=20, y=10),
            ComponentPlacement(component_id="start", page_id="page-1", x=30, y=10),
        ],
    )


def test_branch_connectivity_is_explicit_and_independent_of_coordinates():
    schematic = _schematic()

    report = validate_connectivity(schematic)

    assert report.valid is True
    assert report.net_count == 1
    assert report.connected_terminal_count == 3
    assert report.branch_net_count == 1

    schematic.placements[1].x = 900
    moved_report = validate_connectivity(schematic)

    assert moved_report.valid is True
    assert moved_report.connected_terminal_count == report.connected_terminal_count


def test_unknown_terminal_reference_is_reported_as_error():
    schematic = _schematic()
    schematic.nets[0].connections[0].terminal_id = "missing"

    report = validate_connectivity(schematic)

    assert report.valid is False
    assert "UNKNOWN_TERMINAL" in {issue.code for issue in report.issues}


def test_terminal_cannot_be_assigned_to_multiple_nets():
    schematic = _schematic()
    schematic.nets.append(
        ElectricalNet(
            id="second-net",
            wire_number="102",
            connections=[
                TerminalRef(component_id="source", terminal_id="positive"),
                TerminalRef(component_id="stop", terminal_id="11"),
            ],
        )
    )

    report = validate_connectivity(schematic)

    assert report.valid is False
    assert "TERMINAL_ON_MULTIPLE_NETS" in {issue.code for issue in report.issues}


def test_drawing_geometry_cannot_replace_net_endpoints():
    schematic = _schematic()
    schematic.nets.clear()
    schematic.wire_routes.append(
        WireRoute(
            id="route-only",
            net_id="missing-net",
            page_id="page-1",
            points=[DrawingPoint(x=0, y=0), DrawingPoint(x=10, y=0)],
        )
    )

    report = validate_connectivity(schematic)

    assert report.valid is False
    assert report.connected_terminal_count == 0
    assert {issue.code for issue in report.issues} >= {"UNCONNECTED_TERMINAL", "UNKNOWN_ROUTE_NET"}


def test_hypothetical_dol_demo_has_modelled_power_and_control_pages():
    schematic = build_hypothetical_dol_schematic(
        design_id="DEMO-01",
        revision=1,
        standards_track="IEC",
    )

    report = validate_connectivity(schematic)

    assert report.valid is True
    assert report.net_count == 21
    assert report.connected_terminal_count == 47
    assert report.branch_net_count == 2
    assert all(component.data_status == "unknown" for component in schematic.components)
    assert all(component.part_number is None for component in schematic.components)


def test_both_tracks_render_separate_connected_svg_pages():
    for track in ("IEC", "UL"):
        schematic = build_hypothetical_dol_schematic(
            design_id=f"{track}-DEMO",
            revision=1,
            standards_track=track,
        )

        pages = render_schematic_pages(schematic)

        assert [page.title for page in pages] == ["Power Circuit", "Control Circuit"]
        assert all("<polyline" in page.svg for page in pages)
        assert all("NOT FOR CONSTRUCTION" in page.svg for page in pages)
        assert all(track in page.svg for page in pages)
        assert all(ElementTree.fromstring(page.svg).tag.endswith("svg") for page in pages)
        assert "F1  95-96" in pages[1].svg
        assert "S1  13-14" in pages[1].svg
        assert "KM1  13-14" in pages[1].svg


def test_renderer_rejects_wire_routes_that_miss_model_terminals():
    schematic = build_hypothetical_dol_schematic(
        design_id="BROKEN-DEMO",
        revision=1,
        standards_track="IEC",
    )
    schematic.wire_routes[0].points[0].x += 10

    try:
        render_schematic_pages(schematic)
    except ValueError as exc:
        assert "not reached by a wire route" in str(exc)
    else:
        raise AssertionError("A route detached from its model terminal must not render.")


def test_hypothetical_demo_rejects_diagonal_wire_routes():
    schematic = build_hypothetical_dol_schematic(
        design_id="DIAGONAL-DEMO",
        revision=1,
        standards_track="IEC",
    )
    schematic.wire_routes[0].points[1].y += 5

    report = validate_connectivity(schematic)

    assert report.valid is False
    assert "NON_ORTHOGONAL_ROUTE" in {issue.code for issue in report.issues}


def test_renderer_rejects_junctions_detached_from_their_wire_route():
    schematic = build_hypothetical_dol_schematic(
        design_id="DETACHED-JUNCTION-DEMO",
        revision=1,
        standards_track="IEC",
    )
    schematic.junctions[0].point.x += 5

    try:
        render_schematic_pages(schematic)
    except ValueError as exc:
        assert "not located on a wire route" in str(exc)
    else:
        raise AssertionError("A junction detached from its net route must not render.")


def test_moving_a_component_moves_its_connected_terminals_and_keeps_routes_orthogonal():
    schematic = build_hypothetical_dol_schematic(
        design_id="MOVE-DEMO",
        revision=1,
        standards_track="IEC",
    )

    moved = move_component_placement(
        schematic,
        "X0",
        x=100,
        y=180,
        rotation_degrees=0,
    )

    assert moved.placements[0].x == 100
    assert moved.nets[0].connections == schematic.nets[0].connections
    assert validate_connectivity(moved).valid is True
    assert moved.wire_routes[0].points[0].x == 124
    assert moved.wire_routes[0].points[0].y == 195
    assert all(
        start.x == end.x or start.y == end.y
        for route in moved.wire_routes
        for start, end in zip(route.points, route.points[1:])
    )
    assert len(render_schematic_pages(moved)) == 2


def test_moving_a_terminal_that_overlaps_a_junction_is_rejected():
    schematic = build_hypothetical_dol_schematic(
        design_id="MOVE-JUNCTION-DEMO",
        revision=1,
        standards_track="IEC",
    )
    schematic.junctions[0].net_id = "control-source"
    schematic.junctions[0].point = DrawingPoint(x=144, y=260)

    try:
        move_component_placement(
            schematic,
            "P1",
            x=90,
            y=230,
            rotation_degrees=0,
        )
    except ValueError as exc:
        assert "overlaps a junction" in str(exc)
    else:
        raise AssertionError("Moving a terminal across a junction must not guess the branch.")
