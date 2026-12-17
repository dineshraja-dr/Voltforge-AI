from __future__ import annotations

import html
from typing import Any, Dict, List

from pydantic import BaseModel

from app.engines.calculations import CalculationSuiteResult
from app.engines.electrical_model import (
    ConnectivityReport,
    ElectricalSchematic,
    build_hypothetical_dol_schematic,
    validate_connectivity,
)
from app.engines.schematic_renderer import RenderedSchematicPage, render_schematic_pages
from app.engines.selection import ComponentSelectionSuite
from app.schemas.specification import PanelSpecification


class PlacedComponent(BaseModel):
    zone: str
    category: str
    model: str
    manufacturer: str
    mounting_type: str  # "DIN_RAIL" | "DOOR" | "BACKPLATE"
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    depth_mm: float
    annotation: str = ""
    verified: bool = True


class LayoutConstraintCheck(BaseModel):
    name: str
    status: str  # "PASS" | "FAIL" | "UNKNOWN"
    detail: str


class PanelLayoutResult(BaseModel):
    layout_revision: int = 1
    enclosure_model: str
    enclosure_internal_mm: Dict[str, float]
    zones: List[str]
    placements: List[PlacedComponent]
    constraint_checks: List[LayoutConstraintCheck]
    flow_nodes: List[Dict[str, Any]]
    flow_edges: List[Dict[str, Any]]
    electrical_schematic: ElectricalSchematic
    connectivity_report: ConnectivityReport
    schematic_pages: List[RenderedSchematicPage]
    schematic_svg: str
    panel_layout_svg: str
    disclaimer: str


def _render_panel_layout_svg(
    enclosure_model: str,
    internal_w: float,
    internal_h: float,
    placements: List[PlacedComponent],
) -> str:
    """Render scaled 2D DIN-rail & zone panel arrangement SVG (no emoji)."""
    scale = 1.0  # 1 mm = 1 px in viewBox, with margins
    pad_x, pad_y = 60, 90
    svg_w = max(620, int(internal_w + 2 * pad_x + 240))
    svg_h = max(620, int(internal_h + pad_y + 110))

    blocks = []
    for p in placements:
        if p.mounting_type == "DOOR":
            continue
        bx = pad_x + p.x_mm * scale
        by = pad_y + p.y_mm * scale
        bw = p.width_mm * scale
        bh = p.height_mm * scale
        fill = "#e0f2fe" if p.verified else "#fef3c7"
        stroke = "#0369a1" if p.verified else "#b45309"
        blocks.append(
            f"""<g>
      <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>
      <text x="{bx + bw/2:.1f}" y="{by + bh/2 - 4:.1f}" text-anchor="middle" font-family="Segoe UI, Arial" font-size="9" font-weight="700" fill="#0f172a">{html.escape(p.category[:10])}</text>
      <text x="{bx + bw/2:.1f}" y="{by + bh/2 + 9:.1f}" text-anchor="middle" font-family="Segoe UI, Arial" font-size="8" fill="#334155">{html.escape(p.model[:12])}</text>
    </g>"""
        )

    door_items = [p for p in placements if p.mounting_type == "DOOR"]
    door_rows = []
    for idx, dp in enumerate(door_items):
        dy = pad_y + 40 + idx * 42
        dx = pad_x + internal_w + 40
        door_rows.append(
            f"""<rect x="{dx}" y="{dy}" width="170" height="32" rx="4" fill="#f1f5f9" stroke="#475569" stroke-width="1.2"/>
      <text x="{dx + 8}" y="{dy + 14}" font-family="Segoe UI, Arial" font-size="9" font-weight="700" fill="#0f172a">{html.escape(dp.category)}</text>
      <text x="{dx + 8}" y="{dy + 26}" font-family="Segoe UI, Arial" font-size="8" fill="#475569">{html.escape(dp.model)}</text>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{svg_w}" height="{svg_h}" viewBox="0 0 {svg_w} {svg_h}">
  <rect width="100%" height="100%" fill="#ffffff" stroke="#cbd5e1" stroke-width="2"/>
  <rect x="0" y="0" width="{svg_w}" height="56" fill="#1e293b"/>
  <text x="24" y="26" font-family="Segoe UI, Arial" font-size="15" font-weight="700" fill="#f8fafc">
    PRELIMINARY PANEL ARRANGEMENT — {html.escape(enclosure_model)} (Usable Plate: {internal_w:.0f} x {internal_h:.0f} mm)
  </text>
  <text x="24" y="44" font-family="Segoe UI, Arial" font-size="10" fill="#94a3b8">
    Blue = Catalog Reference | Amber = Illustrative / Unverified | Clearances require thermal &amp; bend-radius check
  </text>

  <!-- Mounting Backplate -->
  <rect x="{pad_x}" y="{pad_y}" width="{internal_w}" height="{internal_h}" fill="#f8fafc" stroke="#334155" stroke-width="2.5"/>
  <!-- DIN Rail 1 (Power) -->
  <rect x="{pad_x + 15}" y="{pad_y + 80}" width="{internal_w - 30}" height="14" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/>
  <text x="{pad_x + 18}" y="{pad_y + 72}" font-family="Segoe UI, Arial" font-size="9" font-weight="700" fill="#475569">DIN RAIL 1 — INCOMING &amp; POWER FEEDER</text>

  <!-- DIN Rail 2 (Control & Terminals) -->
  <rect x="{pad_x + 15}" y="{pad_y + 260}" width="{internal_w - 30}" height="14" fill="#cbd5e1" stroke="#64748b" stroke-width="1"/>
  <text x="{pad_x + 18}" y="{pad_y + 252}" font-family="Segoe UI, Arial" font-size="9" font-weight="700" fill="#475569">DIN RAIL 2 — CONTROL SUPPLY &amp; FIELD TERMINALS</text>

  {"".join(blocks)}

  <!-- Door Devices Panel -->
  <text x="{pad_x + internal_w + 40}" y="{pad_y + 20}" font-family="Segoe UI, Arial" font-size="11" font-weight="700" fill="#0f172a">DOOR-MOUNTED DEVICES</text>
  {"".join(door_rows)}

  <text x="24" y="{svg_h - 22}" font-family="Segoe UI, Arial" font-size="10" font-weight="700" fill="#92400e">
    PRELIMINARY LAYOUT ONLY: Verify bending radius (IEC 61439 / UL 508A), thermal dissipation, and arc-flash clearances.
  </text>
</svg>"""


def generate_panel_layout(
    spec: PanelSpecification,
    calc: CalculationSuiteResult,
    sel: ComponentSelectionSuite,
    revision: int = 1,
    design_id: str = "DRAFT",
) -> PanelLayoutResult:
    """
    Deterministic Preliminary Panel Layout Engine.
    Places components onto DIN-rail zones inside selected enclosure and verifies preliminary footprint clearances.
    """
    comps = sel.selected_components_by_id
    enc = comps.get("Enclosure")
    if enc:
        enc_model = f"{enc['manufacturer']} {enc['model']}"
        int_w = float(enc["electrical_attributes"].get("internal_width_mm", 350))
        int_h = float(enc["electrical_attributes"].get("internal_height_mm", 450))
        usable_d = float(enc["electrical_attributes"].get("usable_depth_mm", 175))
    else:
        enc_model = "UNSELECTED (350x450 mm assumed)"
        int_w, int_h, usable_d = 350.0, 450.0, 175.0

    placements: List[PlacedComponent] = []
    spacing_mm = 15.0

    # Rail 1 (y=45mm from plate top): Disconnect, MPCB, Contactor+OLR stack
    rail1_cats = ["Disconnect Switch", "MPCB", "Contactor", "Overload Relay", "Auxiliary Contact"]
    cur_x = 25.0
    rail1_y = 45.0
    for cat in rail1_cats:
        c = comps.get(cat)
        if not c:
            continue
        dims = c["dimensions_mm"]
        w, h, d = float(dims["width"]), float(dims["height"]), float(dims["depth"])
        # Overload relay mounts below contactor
        if cat == "Overload Relay" and any(p.category == "Contactor" for p in placements):
            cont_p = next(p for p in placements if p.category == "Contactor")
            px, py = cont_p.x_mm, cont_p.y_mm + cont_p.height_mm + 4.0
        elif cat == "Auxiliary Contact":
            mpcb_p = next((p for p in placements if p.category == "MPCB"), None)
            px = mpcb_p.x_mm if mpcb_p else cur_x
            py = (mpcb_p.y_mm - h - 4.0) if mpcb_p else rail1_y
        else:
            px, py = cur_x, rail1_y
            cur_x += w + spacing_mm

        placements.append(
            PlacedComponent(
                zone="Power Switching & Protection Zone",
                category=cat,
                model=c["model"],
                manufacturer=c["manufacturer"],
                mounting_type="DIN_RAIL" if c.get("din_rail_mountable", True) else "BACKPLATE",
                x_mm=px,
                y_mm=py,
                width_mm=w,
                height_mm=h,
                depth_mm=d,
                verified=c.get("data_status") != "illustrative_placeholder",
            )
        )

    # Rail 2 (y=225mm): Power Supply, Control Breaker, Terminal Block
    rail2_cats = ["Power Supply", "Circuit Breaker", "Terminal Block"]
    cur_x2 = 25.0
    rail2_y = 225.0
    for cat in rail2_cats:
        c = comps.get(cat)
        if not c:
            continue
        dims = c["dimensions_mm"]
        w, h, d = float(dims["width"]), float(dims["height"]), float(dims["depth"])
        placements.append(
            PlacedComponent(
                zone="Control Power & Field Terminals Zone",
                category=cat,
                model=c["model"],
                manufacturer=c["manufacturer"],
                mounting_type="DIN_RAIL" if c.get("din_rail_mountable", True) else "BACKPLATE",
                x_mm=cur_x2,
                y_mm=rail2_y,
                width_mm=w,
                height_mm=h,
                depth_mm=d,
                verified=c.get("data_status") != "illustrative_placeholder",
            )
        )
        cur_x2 += w + spacing_mm

    # Door mounted controls
    ctrl = comps.get("Control Device")
    if ctrl:
        dims = ctrl["dimensions_mm"]
        placements.append(
            PlacedComponent(
                zone="Operator Door Interface Zone",
                category="Control Device",
                model=ctrl["model"],
                manufacturer=ctrl["manufacturer"],
                mounting_type="DOOR",
                x_mm=0,
                y_mm=0,
                width_mm=float(dims["width"]),
                height_mm=float(dims["height"]),
                depth_mm=float(dims["depth"]),
                verified=ctrl.get("data_status") != "illustrative_placeholder",
            )
        )

    # Constraint checks
    plate_items = [p for p in placements if p.mounting_type != "DOOR"]
    max_x = max((p.x_mm + p.width_mm for p in plate_items), default=0.0)
    max_y = max((p.y_mm + p.height_mm for p in plate_items), default=0.0)
    max_d = max((p.depth_mm for p in plate_items), default=0.0)

    checks = [
        LayoutConstraintCheck(
            name="DIN-Rail Horizontal Width Clearance",
            status="PASS" if max_x <= int_w - 20 else "FAIL",
            detail=f"Occupied width {max_x:.1f} mm vs usable plate width {int_w:.1f} mm (20 mm margin target).",
        ),
        LayoutConstraintCheck(
            name="Vertical Zone & Cable Duct Clearance",
            status="PASS" if max_y <= int_h - 30 else "FAIL",
            detail=f"Occupied height {max_y:.1f} mm vs usable plate height {int_h:.1f} mm.",
        ),
        LayoutConstraintCheck(
            name="Enclosure Depth Clearance",
            status="PASS" if max_d <= usable_d else "FAIL",
            detail=f"Deepest component {max_d:.1f} mm vs enclosure usable depth {usable_d:.1f} mm.",
        ),
        LayoutConstraintCheck(
            name="Thermal Dissipation & Arc Clearance",
            status="UNKNOWN",
            detail="Internal enclosure temperature rise (IEC 61439 / UL 508A) requires thermal budget calculation and physical verification.",
        ),
    ]

    # React Flow nodes & edges for interactive editor
    ref_a = calc.summary.get("reference_current_a", 0)
    volt = calc.summary.get("supply_voltage_v", 415)
    ctrl_v = calc.summary.get("control_voltage", "24 V DC")

    flow_nodes = [
        {"id": "n-supply", "position": {"x": 40, "y": 80}, "data": {"label": f"3~ Supply ({volt} V)", "category": "Supply"}},
        {"id": "n-disc", "position": {"x": 240, "y": 80}, "data": {"label": f"Q0 Isolator: {comps.get('Disconnect Switch', {}).get('model', 'N/A')}", "category": "Disconnect"}},
        {"id": "n-mpcb", "position": {"x": 460, "y": 80}, "data": {"label": f"Q1 MPCB: {comps.get('MPCB', {}).get('model', 'N/A')}", "category": "MPCB"}},
        {"id": "n-cont", "position": {"x": 680, "y": 80}, "data": {"label": f"KM1 Contactor: {comps.get('Contactor', {}).get('model', 'N/A')}", "category": "Contactor"}},
        {"id": "n-olr", "position": {"x": 900, "y": 80}, "data": {"label": f"F1 Overload: {comps.get('Overload Relay', {}).get('model', 'N/A')}", "category": "Overload"}},
        {"id": "n-motor", "position": {"x": 1120, "y": 80}, "data": {"label": f"M1 Motor ({ref_a} A Ref)", "category": "Motor"}},
        {"id": "n-ps", "position": {"x": 40, "y": 240}, "data": {"label": f"PS1 {ctrl_v}: {comps.get('Power Supply', {}).get('model', 'N/A')}", "category": "Power Supply"}},
        {"id": "n-cb", "position": {"x": 280, "y": 240}, "data": {"label": f"FC1 Breaker: {comps.get('Circuit Breaker', {}).get('model', 'N/A')}", "category": "Control Breaker"}},
        {"id": "n-pb", "position": {"x": 540, "y": 240}, "data": {"label": f"S0/S1 Stop-Start: {comps.get('Control Device', {}).get('model', 'N/A')}", "category": "Control Device"}},
        {"id": "n-coil", "position": {"x": 820, "y": 240}, "data": {"label": f"KM1 Coil ({ctrl_v})", "category": "Coil"}},
    ]
    flow_edges = [
        {"id": "e1", "source": "n-supply", "target": "n-disc"},
        {"id": "e2", "source": "n-disc", "target": "n-mpcb"},
        {"id": "e3", "source": "n-mpcb", "target": "n-cont"},
        {"id": "e4", "source": "n-cont", "target": "n-olr"},
        {"id": "e5", "source": "n-olr", "target": "n-motor"},
        {"id": "e6", "source": "n-ps", "target": "n-cb"},
        {"id": "e7", "source": "n-cb", "target": "n-pb"},
        {"id": "e8", "source": "n-pb", "target": "n-coil"},
    ]

    schematic = build_hypothetical_dol_schematic(
        design_id=design_id,
        revision=revision,
        standards_track=spec.standards_track.value or "IEC",
    )
    connectivity = validate_connectivity(schematic)
    if not connectivity.valid:
        errors = ", ".join(issue.code for issue in connectivity.issues if issue.severity == "ERROR")
        raise ValueError(f"Generated schematic has invalid connectivity: {errors}")
    schematic_pages = render_schematic_pages(schematic)
    power_page = next(page for page in schematic_pages if page.page_id == "power")

    return PanelLayoutResult(
        layout_revision=revision,
        enclosure_model=enc_model,
        enclosure_internal_mm={"width": int_w, "height": int_h, "usable_depth": usable_d},
        zones=[
            "Power Switching & Protection Zone",
            "Control Power & Field Terminals Zone",
            "Operator Door Interface Zone",
        ],
        placements=placements,
        constraint_checks=checks,
        flow_nodes=flow_nodes,
        flow_edges=flow_edges,
        electrical_schematic=schematic,
        connectivity_report=connectivity,
        schematic_pages=schematic_pages,
        schematic_svg=power_page.svg,
        panel_layout_svg=_render_panel_layout_svg(enc_model, int_w, int_h, placements),
        disclaimer=(
            "Preliminary physical layout only. The schematic is a hypothetical logic demonstration "
            "with unverified terminals and no component ratings; neither output is for construction."
        ),
    )
