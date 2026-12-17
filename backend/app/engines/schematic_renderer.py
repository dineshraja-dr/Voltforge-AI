from __future__ import annotations

import html
import math
from typing import NamedTuple

from pydantic import BaseModel

from app.engines.electrical_model import (
    ComponentPlacement,
    DrawingPoint,
    ElectricalComponent,
    ElectricalSchematic,
    SchematicPage,
    validate_connectivity,
)


class RenderedSchematicPage(BaseModel):
    page_id: str
    page_number: int
    title: str
    svg: str


class SymbolDefinition(NamedTuple):
    width: int
    height: int
    pins: dict[str, tuple[float, float]]
    shape: str


SYMBOL_LIBRARY: dict[str, SymbolDefinition] = {
    "breaker-3pole": SymbolDefinition(
        150,
        130,
        {
            "L1": (25, 0), "L2": (75, 0), "L3": (125, 0),
            "T1": (25, 130), "T2": (75, 130), "T3": (125, 130),
        },
        "breaker-3pole",
    ),
    "contactor-3pole": SymbolDefinition(
        150,
        130,
        {
            "L1": (25, 0), "L2": (75, 0), "L3": (125, 0),
            "T1": (25, 130), "T2": (75, 130), "T3": (125, 130),
        },
        "contactor-3pole",
    ),
    "overload-3pole": SymbolDefinition(
        150,
        130,
        {
            "L1": (25, 0), "L2": (75, 0), "L3": (125, 0),
            "T1": (25, 130), "T2": (75, 130), "T3": (125, 130),
        },
        "overload-3pole",
    ),
    "isolator-3pole": SymbolDefinition(
        150,
        130,
        {
            "L1": (25, 0), "L2": (75, 0), "L3": (125, 0),
            "T1": (25, 130), "T2": (75, 130), "T3": (125, 130),
        },
        "isolator-3pole",
    ),
    "terminal-block-3": SymbolDefinition(
        48,
        130,
        {"L1": (24, 15), "L2": (24, 65), "L3": (24, 115), "U1": (24, 15), "V1": (24, 65), "W1": (24, 115)},
        "terminal-block-3",
    ),
    "isolator-pole": SymbolDefinition(64, 48, {"in": (0, 24), "out": (64, 24)}, "contact-no"),
    "breaker-pole": SymbolDefinition(64, 48, {"in": (0, 24), "out": (64, 24)}, "contact-no"),
    "contactor-pole": SymbolDefinition(64, 48, {"in": (0, 24), "out": (64, 24)}, "contact-no"),
    "overload-heater": SymbolDefinition(64, 48, {"in": (0, 24), "out": (64, 24)}, "overload-heater"),
    "fuse": SymbolDefinition(64, 48, {"in": (0, 24), "out": (64, 24)}, "fuse"),
    "contact-nc": SymbolDefinition(64, 48, {"in": (0, 24), "out": (64, 24)}, "contact-nc"),
    "contact-no": SymbolDefinition(64, 48, {"in": (0, 24), "out": (64, 24)}, "contact-no"),
    "coil": SymbolDefinition(64, 48, {"A1": (0, 24), "A2": (64, 24)}, "coil"),
    "motor-3ph": SymbolDefinition(
        140,
        170,
        {"U1": (0, 35), "V1": (0, 85), "W1": (0, 135)},
        "motor-3ph",
    ),
    "control-source": SymbolDefinition(
        160,
        200,
        {"A": (64, 30), "B": (64, 170)},
        "control-source",
    ),
}


def _escape(value: object) -> str:
    return html.escape(str(value), quote=True)


def _terminal_position(
    component: ElectricalComponent,
    placement: ComponentPlacement,
    terminal_id: str,
) -> tuple[float, float]:
    symbol = SYMBOL_LIBRARY[component.symbol_id]
    pin_x, pin_y = symbol.pins[terminal_id]
    center_x, center_y = symbol.width / 2, symbol.height / 2
    angle = math.radians(placement.rotation_degrees)
    relative_x, relative_y = pin_x - center_x, pin_y - center_y
    rotated_x = relative_x * math.cos(angle) - relative_y * math.sin(angle)
    rotated_y = relative_x * math.sin(angle) + relative_y * math.cos(angle)
    return (
        placement.x + center_x + rotated_x,
        placement.y + center_y + rotated_y,
    )


def move_component_placement(
    schematic: ElectricalSchematic,
    component_id: str,
    *,
    x: float,
    y: float,
    rotation_degrees: int,
) -> ElectricalSchematic:
    """Move a placed component and preserve its terminal-to-net route geometry."""
    updated = schematic.model_copy(deep=True)
    component = next(
        (item for item in updated.components if item.id == component_id),
        None,
    )
    placement = next(
        (item for item in updated.placements if item.component_id == component_id),
        None,
    )
    if component is None or placement is None:
        raise ValueError(f"Component '{component_id}' has no schematic placement.")

    next_placement = placement.model_copy(
        update={"x": x, "y": y, "rotation_degrees": rotation_degrees}
    )
    try:
        terminal_moves = {
            terminal.id: (
                _terminal_position(component, placement, terminal.id),
                _terminal_position(component, next_placement, terminal.id),
            )
            for terminal in component.terminals
        }
    except (KeyError, ValueError) as exc:
        raise ValueError(
            f"Cannot move component '{component_id}': symbol terminal geometry is unavailable."
        ) from exc

    net_terminal_moves: dict[str, dict[tuple[float, float], tuple[float, float]]] = {}
    for net in updated.nets:
        for endpoint in net.connections:
            if endpoint.component_id != component_id:
                continue
            old_point, new_point = terminal_moves[endpoint.terminal_id]
            if old_point != new_point:
                net_terminal_moves.setdefault(net.id, {})[old_point] = new_point

    for route in updated.wire_routes:
        terminal_moves_on_route = net_terminal_moves.get(route.net_id, {})
        if not terminal_moves_on_route:
            continue
        route_points = [(point.x, point.y) for point in route.points]
        for old_point, new_point in terminal_moves_on_route.items():
            if old_point not in route_points:
                continue
            if any(
                junction.net_id == route.net_id
                and (junction.point.x, junction.point.y) == old_point
                for junction in updated.junctions
            ):
                raise ValueError(
                    f"Cannot move '{component_id}': a connected terminal overlaps a junction."
                )
            route_points = [
                new_point if point == old_point else point for point in route_points
            ]

        orthogonal_points: list[tuple[float, float]] = []
        for point in route_points:
            if orthogonal_points:
                previous = orthogonal_points[-1]
                if point == previous:
                    continue
                if point[0] != previous[0] and point[1] != previous[1]:
                    orthogonal_points.append((point[0], previous[1]))
            orthogonal_points.append(point)
        route.points = [
            DrawingPoint(x=point_x, y=point_y)
            for point_x, point_y in orthogonal_points
        ]

    placement.x = x
    placement.y = y
    placement.rotation_degrees = rotation_degrees
    return updated


def _render_symbol(component: ElectricalComponent, placement: ComponentPlacement) -> str:
    symbol = SYMBOL_LIBRARY[component.symbol_id]
    x, y = placement.x, placement.y
    width, height = symbol.width, symbol.height
    parts = [
        f'<g data-component-id="{_escape(component.id)}" data-device-tag="{_escape(component.device_tag)}" '
        f'data-symbol-id="{_escape(component.symbol_id)}" data-x="{x:g}" data-y="{y:g}" '
        f'data-rotation="{placement.rotation_degrees}" transform="translate({x:g} {y:g})">'
        f'<g transform="rotate({placement.rotation_degrees} {width / 2} {height / 2})" '
        'fill="none" stroke="#111827" stroke-width="2" stroke-linecap="square" stroke-linejoin="miter">'
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="transparent" stroke="none" pointer-events="all"/>'
    ]

    if symbol.shape == "terminal-block-3":
        for terminal_id, (pin_x, pin_y) in symbol.pins.items():
            if terminal_id not in {terminal.id for terminal in component.terminals}:
                continue
            parts.append(
                f'<line x1="{pin_x}" y1="{pin_y}" x2="{pin_x + 12}" y2="{pin_y}"/>'
                f'<circle cx="{pin_x}" cy="{pin_y}" r="4" fill="#ffffff"/>'
            )
        parts.append(f'<line x1="36" y1="15" x2="36" y2="115"/>')
    elif symbol.shape in {"breaker-3pole", "contactor-3pole", "isolator-3pole"}:
        for pole_x in (25, 75, 125):
            parts.extend(
                [
                    f'<line x1="{pole_x}" y1="0" x2="{pole_x}" y2="42"/>',
                    f'<circle cx="{pole_x}" cy="46" r="3" fill="#ffffff"/>',
                    f'<line x1="{pole_x}" y1="48" x2="{pole_x + 18}" y2="72"/>',
                    f'<circle cx="{pole_x}" cy="84" r="3" fill="#ffffff"/>',
                    f'<line x1="{pole_x + 18}" y1="72" x2="{pole_x}" y2="84"/>',
                    f'<line x1="{pole_x}" y1="87" x2="{pole_x}" y2="130"/>',
                ]
            )
    elif symbol.shape == "overload-3pole":
        for pole_x in (25, 75, 125):
            parts.extend(
                [
                    f'<line x1="{pole_x}" y1="0" x2="{pole_x}" y2="34"/>',
                    f'<polyline points="{pole_x},34 {pole_x - 8},44 {pole_x + 8},54 {pole_x - 8},64 {pole_x + 8},74 {pole_x},84"/>',
                    f'<line x1="{pole_x}" y1="84" x2="{pole_x}" y2="130"/>',
                ]
            )
    elif symbol.shape == "contact-no":
        parts.extend(
            [
                '<line x1="20" y1="12" x2="20" y2="36"/>',
                '<line x1="44" y1="12" x2="44" y2="36"/>',
                '<line x1="20" y1="24" x2="42" y2="10"/>',
            ]
        )
    elif symbol.shape == "contact-nc":
        parts.extend(
            [
                '<line x1="20" y1="12" x2="20" y2="36"/>',
                '<line x1="44" y1="12" x2="44" y2="36"/>',
                '<line x1="20" y1="24" x2="44" y2="24"/>',
                '<line x1="16" y1="38" x2="48" y2="8"/>',
            ]
        )
    elif symbol.shape == "overload-heater":
        parts.append('<polyline points="16,24 22,14 28,34 34,14 40,34 46,24"/>')
    elif symbol.shape == "fuse":
        parts.extend(
            [
                '<line x1="16" y1="24" x2="24" y2="24"/>',
                '<rect x="24" y="16" width="16" height="16" fill="#ffffff"/>',
                '<line x1="40" y1="24" x2="48" y2="24"/>',
            ]
        )
    elif symbol.shape == "coil":
        parts.extend(
            [
                '<path d="M 20 9 C 10 9, 10 39, 20 39"/>',
                '<path d="M 44 9 C 54 9, 54 39, 44 39"/>',
                '<line x1="20" y1="9" x2="20" y2="39"/>',
                '<line x1="44" y1="9" x2="44" y2="39"/>',
            ]
        )
    elif symbol.shape == "motor-3ph":
        parts.extend(
            [
                '<circle cx="78" cy="85" r="38" fill="#ffffff"/>',
                '<text x="78" y="82" text-anchor="middle" fill="#111827" stroke="none" font-family="Arial, sans-serif" font-size="24" font-weight="700">M</text>',
                '<text x="78" y="101" text-anchor="middle" fill="#111827" stroke="none" font-family="Arial, sans-serif" font-size="12">3~</text>',
            ]
        )
    elif symbol.shape == "control-source":
        parts.extend(
            [
                '<circle cx="36" cy="30" r="4" fill="#ffffff"/>',
                '<circle cx="36" cy="170" r="4" fill="#ffffff"/>',
                '<text x="4" y="93" fill="#111827" stroke="none" font-family="Arial, sans-serif" font-size="11">EXTERNAL</text>',
                '<text x="4" y="108" fill="#111827" stroke="none" font-family="Arial, sans-serif" font-size="11">SOURCE TBD</text>',
            ]
        )

    parts.append("</g>")
    tag_x = width / 2
    tag_y = -10
    if symbol.shape in {"contact-no", "contact-nc"} and len(component.terminals) == 2:
        terminal_labels = "-".join(terminal.label for terminal in component.terminals)
        tag = f"{component.device_tag}  {terminal_labels}"
    else:
        tag = component.device_tag
    parts.append(
        f'<text x="{tag_x}" y="{tag_y}" text-anchor="middle" fill="#111827" '
        f'font-family="Arial, sans-serif" font-size="12" font-weight="700">{_escape(tag)}</text>'
    )

    for terminal in component.terminals:
        pin_x, pin_y = _terminal_position(component, placement, terminal.id)
        pin_x -= x
        pin_y -= y
        if symbol.shape == "terminal-block-3":
            label_x, label_y, anchor = pin_x + 9, pin_y - 6, "start"
        elif symbol.shape == "motor-3ph":
            label_x, label_y, anchor = pin_x - 6, pin_y - 5, "end"
        elif symbol.shape == "control-source":
            label_x, label_y, anchor = pin_x + 8, pin_y + 4, "start"
        elif terminal.id in {"in", "A1"}:
            label_x, label_y, anchor = pin_x - 2, pin_y - 8, "end"
        else:
            label_x, label_y, anchor = pin_x + 2, pin_y - 8, "start"
        parts.append(
            f'<text x="{label_x:.1f}" y="{label_y:.1f}" text-anchor="{anchor}" fill="#475569" '
            f'font-family="Arial, sans-serif" font-size="9">{_escape(terminal.label)}</text>'
        )
    parts.append("</g>")
    return "".join(parts)


def render_schematic_page(schematic: ElectricalSchematic, page: SchematicPage) -> str:
    """Render one page from the electrical model; routes never define connectivity."""
    report = validate_connectivity(schematic)
    if not report.valid:
        error_codes = ", ".join(issue.code for issue in report.issues if issue.severity == "ERROR")
        raise ValueError(f"Cannot render an electrically invalid schematic: {error_codes}")

    components = {component.id: component for component in schematic.components}
    placements_by_component = {placement.component_id: placement for placement in schematic.placements}
    placements = {
        placement.component_id: placement
        for placement in schematic.placements
        if placement.page_id == page.id
    }
    nets = {net.id: net for net in schematic.nets}
    routes_by_net: dict[str, set[tuple[float, float]]] = {}
    routes = {
        net_id: [
            route
            for route in schematic.wire_routes
            if route.net_id == net_id and route.page_id == page.id
        ]
        for net_id in nets
    }
    for route in schematic.wire_routes:
        routes_by_net.setdefault(route.net_id, set()).update(
            (point.x, point.y) for point in route.points
        )
    for net in schematic.nets:
        routed_points = routes_by_net.get(net.id, set())
        for endpoint in net.connections:
            component = components.get(endpoint.component_id)
            placement = placements_by_component.get(endpoint.component_id)
            if component is None or placement is None:
                continue
            symbol = SYMBOL_LIBRARY.get(component.symbol_id)
            if symbol is None or endpoint.terminal_id not in symbol.pins:
                raise ValueError(
                    f"Cannot render terminal '{endpoint.component_id}.{endpoint.terminal_id}': "
                    "symbol pin definition is missing."
                )
            pin = _terminal_position(component, placement, endpoint.terminal_id)
            if pin not in routed_points:
                raise ValueError(
                    f"Electrical terminal '{endpoint.component_id}.{endpoint.terminal_id}' "
                    f"is not reached by a wire route for net '{net.id}'."
                )

    for junction in schematic.junctions:
        if junction.page_id != page.id:
            continue
        route_points = {
            (point.x, point.y)
            for route in routes.get(junction.net_id, [])
            for point in route.points
        }
        point = (junction.point.x, junction.point.y)
        if point not in route_points or not routes.get(junction.net_id):
            raise ValueError(
                f"Junction '{junction.id}' is not located on a wire route for net '{junction.net_id}'."
            )

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="900" viewBox="0 0 1280 900" role="img">',
        '<rect x="18" y="18" width="1244" height="864" fill="#ffffff" stroke="#111827" stroke-width="2"/>',
        '<line x1="18" y1="78" x2="1262" y2="78" stroke="#111827" stroke-width="1.5"/>',
        '<defs><pattern id="drawing-grid" width="10" height="10" patternUnits="userSpaceOnUse">'
        '<path d="M 10 0 L 0 0 0 10" fill="none" stroke="#e2e8f0" stroke-width="0.5"/>'
        "</pattern></defs>",
        '<rect x="20" y="79" width="1240" height="710" fill="url(#drawing-grid)"/>',
        f'<text x="40" y="49" fill="#111827" font-family="Arial, sans-serif" font-size="20" font-weight="700">'
        f'VOLTFORGE | {schematic.standards_track} TRACK | {page.title.upper()}</text>',
        f'<text x="40" y="68" fill="#475569" font-family="Arial, sans-serif" font-size="11">'
        f'{_escape(schematic.design_id)} | REV {schematic.revision} | PAGE {page.number}</text>',
    ]

    shown_wire_numbers: set[str] = set()
    for route in schematic.wire_routes:
        if route.page_id != page.id:
            continue
        net = nets[route.net_id]
        point_text = " ".join(f"{point.x:g},{point.y:g}" for point in route.points)
        parts.append(
            f'<polyline data-route-id="{_escape(route.id)}" data-net-id="{_escape(route.net_id)}" '
            f'points="{point_text}" fill="none" stroke="#111827" stroke-width="2" '
            'stroke-linecap="square" stroke-linejoin="miter"/>'
        )
        if net.wire_number and net.id not in shown_wire_numbers:
            longest_segment = max(
                zip(route.points, route.points[1:]),
                key=lambda pair: abs(pair[1].x - pair[0].x) + abs(pair[1].y - pair[0].y),
            )
            midpoint_x = (longest_segment[0].x + longest_segment[1].x) / 2
            midpoint_y = (longest_segment[0].y + longest_segment[1].y) / 2
            parts.append(
                f'<text x="{midpoint_x:.1f}" y="{midpoint_y - 7:.1f}" text-anchor="middle" '
                f'fill="#1d4ed8" font-family="Arial, sans-serif" font-size="9">{_escape(net.wire_number)}</text>'
            )
            shown_wire_numbers.add(net.id)

    for junction in schematic.junctions:
        if junction.page_id == page.id:
            parts.append(
                f'<circle data-junction-id="{_escape(junction.id)}" cx="{junction.point.x:g}" '
                f'cy="{junction.point.y:g}" r="4" fill="#111827"/>'
            )

    for component in schematic.components:
        placement = placements.get(component.id)
        if placement:
            parts.append(_render_symbol(component, placement))

    parts.extend(
        [
            '<rect x="28" y="790" width="1224" height="72" fill="#fff7ed" stroke="#c2410c" stroke-width="1.5"/>',
            '<text x="42" y="815" fill="#9a3412" font-family="Arial, sans-serif" font-size="13" font-weight="700">'
            'HYPOTHETICAL LOGIC DEMONSTRATION - NOT FOR CONSTRUCTION OR PROCUREMENT</text>',
            '<text x="42" y="836" fill="#7c2d12" font-family="Arial, sans-serif" font-size="10">'
            'Generic terminal labels and symbol conventions are unverified. No ratings, manufacturer parts, or control-source values are asserted.</text>',
            '<text x="42" y="851" fill="#7c2d12" font-family="Arial, sans-serif" font-size="10">'
            'Confirm topology, part-specific terminal maps, protection coordination, and applicable standards with a qualified engineer.</text>',
            "</svg>",
        ]
    )
    return "".join(parts)


def render_schematic_pages(schematic: ElectricalSchematic) -> list[RenderedSchematicPage]:
    report = validate_connectivity(schematic)
    if not report.valid:
        error_codes = ", ".join(issue.code for issue in report.issues if issue.severity == "ERROR")
        raise ValueError(f"Cannot render an electrically invalid schematic: {error_codes}")

    return [
        RenderedSchematicPage(
            page_id=page.id,
            page_number=page.number,
            title=page.title,
            svg=render_schematic_page(schematic, page),
        )
        for page in sorted(schematic.pages, key=lambda item: item.number)
    ]
