from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SchematicPage(BaseModel):
    id: str = Field(min_length=1)
    number: int = Field(ge=1)
    title: str = Field(min_length=1)


class ElectricalTerminal(BaseModel):
    id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    connection_required: bool = True


class ElectricalComponent(BaseModel):
    id: str = Field(min_length=1)
    device_tag: str = Field(min_length=1)
    symbol_id: str = Field(min_length=1)
    terminals: list[ElectricalTerminal] = Field(default_factory=list)
    manufacturer: str | None = None
    part_number: str | None = None
    data_status: Literal["verified", "partial", "unknown"] = "unknown"


class TerminalRef(BaseModel):
    component_id: str = Field(min_length=1)
    terminal_id: str = Field(min_length=1)


class ElectricalNet(BaseModel):
    id: str = Field(min_length=1)
    wire_number: str | None = None
    label: str | None = None
    connections: list[TerminalRef] = Field(default_factory=list)


class DrawingPoint(BaseModel):
    x: float
    y: float


class ComponentPlacement(BaseModel):
    component_id: str = Field(min_length=1)
    page_id: str = Field(min_length=1)
    x: float
    y: float
    rotation_degrees: int = Field(default=0, ge=0, lt=360)


class WireRoute(BaseModel):
    id: str = Field(min_length=1)
    net_id: str = Field(min_length=1)
    page_id: str = Field(min_length=1)
    points: list[DrawingPoint] = Field(default_factory=list)


class Junction(BaseModel):
    id: str = Field(min_length=1)
    net_id: str = Field(min_length=1)
    page_id: str = Field(min_length=1)
    point: DrawingPoint


class ElectricalSchematic(BaseModel):
    schema_version: str = "1.0"
    design_id: str = Field(min_length=1)
    revision: int = Field(ge=1)
    standards_track: Literal["IEC", "UL"]
    pages: list[SchematicPage] = Field(default_factory=list)
    components: list[ElectricalComponent] = Field(default_factory=list)
    nets: list[ElectricalNet] = Field(default_factory=list)
    placements: list[ComponentPlacement] = Field(default_factory=list)
    wire_routes: list[WireRoute] = Field(default_factory=list)
    junctions: list[Junction] = Field(default_factory=list)


class ConnectivityIssue(BaseModel):
    code: str
    severity: Literal["ERROR", "WARNING"]
    message: str
    object_ids: list[str] = Field(default_factory=list)


class ConnectivityReport(BaseModel):
    valid: bool
    net_count: int
    connected_terminal_count: int
    branch_net_count: int
    issues: list[ConnectivityIssue] = Field(default_factory=list)


def validate_connectivity(schematic: ElectricalSchematic) -> ConnectivityReport:
    """Validate electrical references independently of drawing coordinates."""
    issues: list[ConnectivityIssue] = []

    def add_issue(
        code: str,
        message: str,
        *object_ids: str,
        severity: Literal["ERROR", "WARNING"] = "ERROR",
    ) -> None:
        issues.append(
            ConnectivityIssue(
                code=code,
                severity=severity,
                message=message,
                object_ids=list(object_ids),
            )
        )

    page_ids: set[str] = set()
    page_numbers: set[int] = set()
    for page in schematic.pages:
        if page.id in page_ids:
            add_issue("DUPLICATE_PAGE_ID", f"Page ID '{page.id}' is duplicated.", page.id)
        if page.number in page_numbers:
            add_issue(
                "DUPLICATE_PAGE_NUMBER",
                f"Page number '{page.number}' is duplicated.",
                page.id,
            )
        page_ids.add(page.id)
        page_numbers.add(page.number)

    components_by_id: dict[str, ElectricalComponent] = {}
    terminal_keys: set[tuple[str, str]] = set()
    for component in schematic.components:
        if component.id in components_by_id:
            add_issue(
                "DUPLICATE_COMPONENT_ID",
                f"Component instance ID '{component.id}' is duplicated.",
                component.id,
            )
            continue
        components_by_id[component.id] = component

        terminal_ids: set[str] = set()
        for terminal in component.terminals:
            if terminal.id in terminal_ids:
                add_issue(
                    "DUPLICATE_TERMINAL_ID",
                    f"Terminal ID '{terminal.id}' is duplicated on component '{component.id}'.",
                    component.id,
                    terminal.id,
                )
                continue
            terminal_ids.add(terminal.id)
            terminal_keys.add((component.id, terminal.id))

    net_ids: set[str] = set()
    wire_numbers: set[str] = set()
    terminal_net: dict[tuple[str, str], str] = {}
    for net in schematic.nets:
        if net.id in net_ids:
            add_issue("DUPLICATE_NET_ID", f"Net ID '{net.id}' is duplicated.", net.id)
        net_ids.add(net.id)

        if net.wire_number:
            if net.wire_number in wire_numbers:
                add_issue(
                    "DUPLICATE_WIRE_NUMBER",
                    f"Wire number '{net.wire_number}' is assigned to multiple nets.",
                    net.id,
                )
            wire_numbers.add(net.wire_number)

        if len(net.connections) < 2:
            add_issue(
                "NET_WITHOUT_CONNECTION",
                f"Net '{net.id}' must connect at least two terminals.",
                net.id,
            )
        connected: set[tuple[str, str]] = set()
        for ref in net.connections:
            terminal_key = (ref.component_id, ref.terminal_id)
            if terminal_key in connected:
                add_issue(
                    "DUPLICATE_NET_ENDPOINT",
                    f"Terminal '{ref.component_id}.{ref.terminal_id}' occurs more than once on net '{net.id}'.",
                    net.id,
                    ref.component_id,
                    ref.terminal_id,
                )
                continue
            connected.add(terminal_key)

            component = components_by_id.get(ref.component_id)
            if component is None:
                add_issue(
                    "UNKNOWN_COMPONENT",
                    f"Net '{net.id}' references unknown component '{ref.component_id}'.",
                    net.id,
                    ref.component_id,
                )
                continue
            if (ref.component_id, ref.terminal_id) not in terminal_keys:
                add_issue(
                    "UNKNOWN_TERMINAL",
                    f"Net '{net.id}' references unknown terminal '{ref.component_id}.{ref.terminal_id}'.",
                    net.id,
                    ref.component_id,
                    ref.terminal_id,
                )
                continue

            previous_net = terminal_net.get(terminal_key)
            if previous_net is not None and previous_net != net.id:
                add_issue(
                    "TERMINAL_ON_MULTIPLE_NETS",
                    f"Terminal '{ref.component_id}.{ref.terminal_id}' is assigned to nets '{previous_net}' and '{net.id}'.",
                    ref.component_id,
                    ref.terminal_id,
                    previous_net,
                    net.id,
                )
            else:
                terminal_net[terminal_key] = net.id

    placement_components: set[str] = set()
    for placement in schematic.placements:
        if placement.page_id not in page_ids:
            add_issue(
                "UNKNOWN_PLACEMENT_PAGE",
                f"Placement references unknown page '{placement.page_id}'.",
                placement.component_id,
                placement.page_id,
            )
        if placement.component_id not in components_by_id:
            add_issue(
                "UNKNOWN_PLACEMENT_COMPONENT",
                f"Placement references unknown component '{placement.component_id}'.",
                placement.component_id,
            )
        if placement.component_id in placement_components:
            add_issue(
                "DUPLICATE_COMPONENT_PLACEMENT",
                f"Component '{placement.component_id}' has more than one placement.",
                placement.component_id,
            )
        placement_components.add(placement.component_id)

    for component in schematic.components:
        if component.id not in placement_components:
            add_issue(
                "UNPLACED_COMPONENT",
                f"Component '{component.id}' has no drawing placement.",
                component.id,
                severity="WARNING",
            )
        for terminal in component.terminals:
            if terminal.connection_required and (component.id, terminal.id) not in terminal_net:
                add_issue(
                    "UNCONNECTED_TERMINAL",
                    f"Required terminal '{component.id}.{terminal.id}' is not connected to a net.",
                    component.id,
                    terminal.id,
                    severity="WARNING",
                )

    route_ids: set[str] = set()
    for route in schematic.wire_routes:
        if route.id in route_ids:
            add_issue("DUPLICATE_WIRE_ROUTE_ID", f"Wire route ID '{route.id}' is duplicated.", route.id)
        route_ids.add(route.id)
        if route.net_id not in net_ids:
            add_issue(
                "UNKNOWN_ROUTE_NET",
                f"Wire route '{route.id}' references unknown net '{route.net_id}'.",
                route.id,
                route.net_id,
            )
        if route.page_id not in page_ids:
            add_issue(
                "UNKNOWN_ROUTE_PAGE",
                f"Wire route '{route.id}' references unknown page '{route.page_id}'.",
                route.id,
                route.page_id,
            )
        if len(route.points) < 2:
            add_issue(
                "INVALID_WIRE_ROUTE",
                f"Wire route '{route.id}' must contain at least two drawing points.",
                route.id,
            )
        for start, end in zip(route.points, route.points[1:]):
            if start.x != end.x and start.y != end.y:
                add_issue(
                    "NON_ORTHOGONAL_ROUTE",
                    f"Wire route '{route.id}' contains a diagonal segment.",
                    route.id,
                )

    junction_ids: set[str] = set()
    for junction in schematic.junctions:
        if junction.id in junction_ids:
            add_issue("DUPLICATE_JUNCTION_ID", f"Junction ID '{junction.id}' is duplicated.", junction.id)
        junction_ids.add(junction.id)
        if junction.net_id not in net_ids:
            add_issue(
                "UNKNOWN_JUNCTION_NET",
                f"Junction '{junction.id}' references unknown net '{junction.net_id}'.",
                junction.id,
                junction.net_id,
            )
        if junction.page_id not in page_ids:
            add_issue(
                "UNKNOWN_JUNCTION_PAGE",
                f"Junction '{junction.id}' references unknown page '{junction.page_id}'.",
                junction.id,
                junction.page_id,
            )

    connected_terminal_count = len(terminal_net)
    junction_net_ids = {
        junction.net_id for junction in schematic.junctions if junction.net_id in net_ids
    }
    return ConnectivityReport(
        valid=not any(issue.severity == "ERROR" for issue in issues),
        net_count=len(schematic.nets),
        connected_terminal_count=connected_terminal_count,
        branch_net_count=len(junction_net_ids),
        issues=issues,
    )


def build_hypothetical_dol_schematic(
    *,
    design_id: str,
    revision: int,
    standards_track: Literal["IEC", "UL"],
) -> ElectricalSchematic:
    """Build a clearly unverified DOL demonstration graph without component ratings."""
    schematic = ElectricalSchematic(
        design_id=design_id,
        revision=revision,
        standards_track=standards_track,
        pages=[
            SchematicPage(id="power", number=1, title="Power Circuit"),
            SchematicPage(id="control", number=2, title="Control Circuit"),
        ],
    )
    wire_counter = 1

    def add_component(
        component_id: str,
        device_tag: str,
        symbol_id: str,
        terminals: list[tuple[str, str]],
        page_id: str,
        x: float,
        y: float,
    ) -> None:
        schematic.components.append(
            ElectricalComponent(
                id=component_id,
                device_tag=device_tag,
                symbol_id=symbol_id,
                terminals=[
                    ElectricalTerminal(id=terminal_id, label=label)
                    for terminal_id, label in terminals
                ],
            )
        )
        schematic.placements.append(
            ComponentPlacement(component_id=component_id, page_id=page_id, x=x, y=y)
        )

    def add_net(
        net_id: str,
        page_id: str,
        endpoints: list[tuple[str, str]],
        route_points: list[list[tuple[float, float]]],
        label: str,
    ) -> None:
        nonlocal wire_counter
        wire_number = f"W{wire_counter:03d}"
        wire_counter += 1
        schematic.nets.append(
            ElectricalNet(
                id=net_id,
                wire_number=wire_number,
                label=label,
                connections=[
                    TerminalRef(component_id=component_id, terminal_id=terminal_id)
                    for component_id, terminal_id in endpoints
                ],
            )
        )
        for route_index, points in enumerate(route_points, start=1):
            schematic.wire_routes.append(
                WireRoute(
                    id=f"{net_id}-route-{route_index}",
                    net_id=net_id,
                    page_id=page_id,
                    points=[DrawingPoint(x=x, y=y) for x, y in points],
                )
            )

    phase_rows = [
        ("L1", "U1", 195.0),
        ("L2", "V1", 245.0),
        ("L3", "W1", 295.0),
    ]
    add_component(
        "X0",
        "X0",
        "terminal-block-3",
        [(phase, phase) for phase, _, _ in phase_rows],
        "power",
        80,
        180,
    )
    add_component(
        "X1",
        "X1",
        "terminal-block-3",
        [(motor_terminal, motor_terminal) for _, motor_terminal, _ in phase_rows],
        "power",
        850,
        180,
    )
    add_component(
        "M1",
        "M1",
        "motor-3ph",
        [(motor_terminal, motor_terminal) for _, motor_terminal, _ in phase_rows],
        "power",
        1020,
        160,
    )

    power_stages = [
        ("Q0", "isolator-pole", 220),
        ("Q1", "breaker-pole", 380),
        ("KM1", "contactor-pole", 540),
        ("F1", "overload-heater", 700),
    ]
    for phase_index, (phase, motor_terminal, y) in enumerate(phase_rows, start=1):
        stage_ids: list[str] = []
        stage_x: list[int] = []
        for device_tag, symbol_id, x in power_stages:
            component_id = f"{device_tag}-P{phase_index}"
            input_label = f"{2 * phase_index - 1}L{phase_index}"
            output_label = f"{2 * phase_index}T{phase_index}"
            add_component(
                component_id,
                device_tag,
                symbol_id,
                [("in", input_label), ("out", output_label)],
                "power",
                x,
                y - 24,
            )
            stage_ids.append(component_id)
            stage_x.append(x)

        chain = [
            ("X0", phase),
            (stage_ids[0], "in"),
            (stage_ids[0], "out"),
            (stage_ids[1], "in"),
            (stage_ids[1], "out"),
            (stage_ids[2], "in"),
            (stage_ids[2], "out"),
            (stage_ids[3], "in"),
            (stage_ids[3], "out"),
        ]
        x0_pin = (104.0, y)
        stage_pins = [
            (stage_x[0], y),
            (stage_x[0] + 64, y),
            (stage_x[1], y),
            (stage_x[1] + 64, y),
            (stage_x[2], y),
            (stage_x[2] + 64, y),
            (stage_x[3], y),
            (stage_x[3] + 64, y),
        ]
        chain_positions = [x0_pin] + stage_pins
        for segment_index in range(4):
            start = segment_index * 2
            left_ref, right_ref = chain[start], chain[start + 1]
            add_net(
                f"power-{phase}-{segment_index + 1}",
                "power",
                [left_ref, right_ref],
                [[chain_positions[start], chain_positions[start + 1]]],
                phase,
            )
        add_net(
            f"power-{phase}-motor",
            "power",
            [
                chain[8],
                ("X1", motor_terminal),
                ("M1", motor_terminal),
            ],
            [[chain_positions[8], (874.0, y), (1020.0, y)]],
            phase,
        )

    control_components = [
        ("P1", "P1", "control-source", [("A", "CTL-A"), ("B", "CTL-B")], 80, 230),
        ("FC1", "FC1", "fuse", [("in", "1"), ("out", "2")], 240, 236),
        ("F1-AUX", "F1", "contact-nc", [("in", "95"), ("out", "96")], 400, 236),
        ("S0", "S0", "contact-nc", [("in", "11"), ("out", "12")], 560, 236),
        ("S1", "S1", "contact-no", [("in", "13"), ("out", "14")], 740, 236),
        ("KM1-AUX", "KM1", "contact-no", [("in", "13"), ("out", "14")], 740, 376),
        ("KM1-COIL", "KM1", "coil", [("A1", "A1"), ("A2", "A2")], 960, 236),
    ]
    for component_id, device_tag, symbol_id, terminals, x, y in control_components:
        add_component(component_id, device_tag, symbol_id, terminals, "control", x, y)

    control_nets = [
        (
            "control-source",
            [("P1", "A"), ("FC1", "in")],
            [[(144.0, 260.0), (240.0, 260.0)]],
            "CTL-A",
        ),
        (
            "control-protection",
            [("FC1", "out"), ("F1-AUX", "in")],
            [[(304.0, 260.0), (400.0, 260.0)]],
            "CTL-A",
        ),
        (
            "control-overload",
            [("F1-AUX", "out"), ("S0", "in")],
            [[(464.0, 260.0), (560.0, 260.0)]],
            "CTL-A",
        ),
        (
            "control-start-hold-input",
            [("S0", "out"), ("S1", "in"), ("KM1-AUX", "in")],
            [
                [(624.0, 260.0), (680.0, 260.0), (740.0, 260.0)],
                [(680.0, 260.0), (680.0, 400.0), (740.0, 400.0)],
            ],
            "CTL-A",
        ),
        (
            "control-start-hold-output",
            [("S1", "out"), ("KM1-AUX", "out"), ("KM1-COIL", "A1")],
            [
                [(804.0, 260.0), (880.0, 260.0), (960.0, 260.0)],
                [(804.0, 400.0), (880.0, 400.0), (880.0, 260.0)],
            ],
            "CTL-A",
        ),
        (
            "control-return",
            [("KM1-COIL", "A2"), ("P1", "B")],
            [[(1024.0, 260.0), (1110.0, 260.0), (1110.0, 500.0), (144.0, 500.0), (144.0, 400.0)]],
            "CTL-B",
        ),
    ]
    for net_id, endpoints, routes, label in control_nets:
        add_net(net_id, "control", endpoints, routes, label)

    schematic.junctions.extend(
        [
            Junction(
                id="start-hold-input-junction",
                net_id="control-start-hold-input",
                page_id="control",
                point=DrawingPoint(x=680, y=260),
            ),
            Junction(
                id="start-hold-output-junction",
                net_id="control-start-hold-output",
                page_id="control",
                point=DrawingPoint(x=880, y=260),
            ),
        ]
    )
    return schematic
