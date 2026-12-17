from __future__ import annotations

import html
import io
from datetime import datetime, timezone
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_report_payload(
    design: Any,
    revisions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Assemble all 22 required engineering report sections from actual stored design records."""
    spec = design.spec_json or {}
    calc = design.calculation_json or {}
    sel = design.selection_json or {}
    compat = design.compatibility_json or {}
    rules = design.rules_json or {}
    layout = design.layout_json or {}
    verif = design.verification_json or {}

    rule_results = rules.get("results", [])
    failed_checks = [r for r in rule_results if r.get("status") == "FAIL"]
    unknown_conditions = [r for r in rule_results if r.get("status") == "UNKNOWN"]
    unverified_conditions = [
        r
        for r in rule_results
        if r.get("status") in ("NOT_VERIFIED", "PENDING_PHYSICAL_VERIFICATION")
    ]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "design_information": {
            "design_id": design.id,
            "title": design.title,
            "standards_track": design.standards_track,
            "status": design.status,
            "brief_text": design.brief_text,
        },
        "revision": design.current_revision,
        "requirements": spec,
        "missing_requirements": {
            "mandatory": spec.get("missing_mandatory_fields", []),
            "recommended": spec.get("missing_recommended_fields", []),
        },
        "assumptions": calc.get("assumptions_used", []),
        "calculations": calc.get("calculations", []),
        "formulas": [
            {"calc_id": c.get("calc_id"), "name": c.get("name"), "formula": c.get("formula")}
            for c in calc.get("calculations", [])
        ],
        "components": sel.get("selections", []),
        "component_evidence": [
            {
                "category": s.get("category"),
                "model": s.get("selected_model"),
                "manufacturer": s.get("selected_manufacturer"),
                "data_status": s.get("data_status"),
                "verification_status": s.get("verification_status"),
                "missing_evidence": s.get("missing_evidence", []),
            }
            for s in sel.get("selections", [])
        ],
        "compatibility": compat,
        "standards_scope": {
            "track": design.standards_track,
            "ruleset_version": rules.get("ruleset_version"),
            "disclaimer": "Preliminary scope-mapped software rules only; copyrighted standard texts are not embedded.",
        },
        "rule_results": rule_results,
        "failed_checks": failed_checks,
        "unknown_conditions": unknown_conditions,
        "unverified_conditions": unverified_conditions,
        "layout": {
            "enclosure_model": layout.get("enclosure_model"),
            "zones": layout.get("zones", []),
            "constraint_checks": layout.get("constraint_checks", []),
            "disclaimer": layout.get("disclaimer"),
        },
        "limitations": [
            "Initial scope covers three-phase low-voltage DOL induction motor starters only.",
            "Type 1 / Type 2 short-circuit coordination and UL 508A Supplement SB SCCR require manufacturer-tested combination tables.",
            "Software checks never replace physical dielectric, continuity, thermal, or shop inspection tests.",
        ],
        "verification": verif,
        "engineer_review": {
            "confirmed_specification": spec.get("engineer_confirmed", False),
            "confirmed_by": spec.get("confirmed_by"),
        },
        "approval": {
            "status": design.status,
            "approved": design.status == "Approved",
        },
        "revision_history": revisions,
        "references": [
            "IEC 61439-1 / IEC 61439-2 (Assembly verification metadata)",
            "IEC 60947-2 / IEC 60947-3 / IEC 60947-4-1 / IEC 60947-5-1 (Device scope metadata)",
            "UL 508A / Supplement SA / Supplement SB & NFPA 70 NEC Article 430 (UL track metadata)",
            "VoltForge Deterministic Calculation Engine & Component Catalog",
        ],
    }


def render_html_report(report: Dict[str, Any]) -> str:
    info = report["design_information"]
    esc = html.escape

    calc_rows = "".join(
        f"<tr><td>{esc(str(c.get('calc_id')))}</td><td>{esc(str(c.get('name')))}</td>"
        f"<td><code>{esc(str(c.get('formula')))}</code></td>"
        f"<td><strong>{esc(str(c.get('output_value')))} {esc(str(c.get('output_unit')))}</strong></td></tr>"
        for c in report.get("calculations", [])
    )

    comp_rows = "".join(
        f"<tr><td>{esc(str(s.get('category')))}</td><td>{esc(str(s.get('selected_manufacturer') or '-'))}</td>"
        f"<td>{esc(str(s.get('selected_model') or 'UNSELECTED'))}</td>"
        f"<td>{esc(str(s.get('selection_status')))}</td>"
        f"<td>{esc(str(s.get('data_status') or '-'))}</td></tr>"
        for s in report.get("components", [])
    )

    rule_rows = "".join(
        f"<tr><td>{esc(str(r.get('rule_id')))}</td><td>{esc(str(r.get('rule_name')))}</td>"
        f"<td>{esc(str(r.get('standard')))}</td>"
        f"<td><strong>{esc(str(r.get('status')))}</strong></td>"
        f"<td>{esc(str(r.get('evidence_summary')))}</td></tr>"
        for r in report.get("rule_results", [])
    )

    gate_rows = "".join(
        f"<tr><td>{esc(str(g.get('gate_id')))}</td><td>{esc(str(g.get('name')))}</td>"
        f"<td><strong>{esc(str(g.get('status')))}</strong></td>"
        f"<td>{esc(str(g.get('details')))}</td></tr>"
        for g in report.get("verification", {}).get("gates", [])
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>VoltForge Engineering Report — {esc(str(info.get('title')))}</title>
<style>
  body {{ font-family: Segoe UI, Arial, sans-serif; color: #0f172a; margin: 32px; line-height: 1.5; }}
  h1, h2 {{ color: #1e3a8a; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 12px 0 24px 0; font-size: 13px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 8px; text-align: left; vertical-align: top; }}
  th {{ background: #f1f5f9; }}
  .banner {{ background: #fefce8; border: 1px solid #eab308; padding: 12px; border-radius: 6px; margin-bottom: 20px; }}
</style>
</head>
<body>
  <h1>VoltForge Engineering Design Report</h1>
  <p><strong>Design ID:</strong> {esc(str(info.get('design_id')))} |
     <strong>Title:</strong> {esc(str(info.get('title')))} |
     <strong>Track:</strong> {esc(str(info.get('standards_track')))} |
     <strong>Revision:</strong> {esc(str(report.get('revision')))} |
     <strong>Status:</strong> {esc(str(info.get('status')))}</p>
  <div class="banner">
    <strong>Engineering Safety Notice:</strong> Preliminary engineering report generated by VoltForge software engines.
    Unknown or unverified conditions are explicitly preserved. Requires physical testing and qualified engineer approval.
  </div>

  <h2>1. Design Brief &amp; Missing Requirements</h2>
  <p>{esc(str(info.get('brief_text')))}</p>
  <p><strong>Missing Mandatory:</strong> {esc(str(report['missing_requirements']['mandatory']))}<br/>
     <strong>Missing Recommended:</strong> {esc(str(report['missing_requirements']['recommended']))}</p>

  <h2>2. Deterministic Calculations</h2>
  <table><thead><tr><th>ID</th><th>Calculation</th><th>Formula</th><th>Output</th></tr></thead>
  <tbody>{calc_rows or '<tr><td colspan="4">No calculations recorded.</td></tr>'}</tbody></table>

  <h2>3. Component Selection &amp; Evidence</h2>
  <table><thead><tr><th>Category</th><th>Manufacturer</th><th>Model</th><th>Status</th><th>Data Status</th></tr></thead>
  <tbody>{comp_rows or '<tr><td colspan="5">No components selected.</td></tr>'}</tbody></table>

  <h2>4. Standards Rule Evaluation</h2>
  <table><thead><tr><th>Rule ID</th><th>Rule</th><th>Standard</th><th>Status</th><th>Evidence</th></tr></thead>
  <tbody>{rule_rows or '<tr><td colspan="5">No rules evaluated.</td></tr>'}</tbody></table>

  <h2>5. Verification Gates</h2>
  <table><thead><tr><th>Gate</th><th>Check</th><th>Status</th><th>Details</th></tr></thead>
  <tbody>{gate_rows or '<tr><td colspan="4">Verification not run.</td></tr>'}</tbody></table>

  <h2>6. Limitations &amp; References</h2>
  <ul>{"".join(f"<li>{esc(x)}</li>" for x in report.get("limitations", []))}</ul>
  <ul>{"".join(f"<li>{esc(x)}</li>" for x in report.get("references", []))}</ul>
</body>
</html>"""


def render_pdf_report(report: Dict[str, Any]) -> bytes:
    """Generate a clean downloadable PDF engineering report via ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title="VoltForge Engineering Report")
    styles = getSampleStyleSheet()
    story: List[Any] = []

    info = report["design_information"]
    story.append(Paragraph(f"VoltForge Engineering Report — {info.get('title')}", styles["Title"]))
    story.append(
        Paragraph(
            f"Design ID: {info.get('design_id')} | Track: {info.get('standards_track')} | "
            f"Revision: {report.get('revision')} | Status: {info.get('status')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "NOTICE: Preliminary engineering report. Does not replace physical workshop tests or licensed engineer approval.",
            styles["Italic"],
        )
    )
    story.append(Spacer(1, 14))

    story.append(Paragraph("1. Deterministic Calculations", styles["Heading2"]))
    calc_data = [["ID", "Calculation", "Result"]]
    for c in report.get("calculations", []):
        calc_data.append(
            [str(c.get("calc_id")), str(c.get("name")), f"{c.get('output_value')} {c.get('output_unit')}"]
        )
    if len(calc_data) > 1:
        t = Table(calc_data, colWidths=[70, 260, 150])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(t)
    else:
        story.append(Paragraph("No calculations recorded.", styles["Normal"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph("2. Selected Components", styles["Heading2"]))
    comp_data = [["Category", "Manufacturer", "Model", "Status"]]
    for s in report.get("components", []):
        comp_data.append(
            [
                str(s.get("category")),
                str(s.get("selected_manufacturer") or "-"),
                str(s.get("selected_model") or "UNSELECTED"),
                str(s.get("selection_status")),
            ]
        )
    if len(comp_data) > 1:
        t2 = Table(comp_data, colWidths=[110, 130, 130, 110])
        t2.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(t2)
    story.append(Spacer(1, 12))

    story.append(Paragraph("3. Standards Rule Results", styles["Heading2"]))
    rule_data = [["Rule", "Standard", "Status", "Summary"]]
    for r in report.get("rule_results", []):
        rule_data.append(
            [
                str(r.get("rule_id")),
                str(r.get("standard")),
                str(r.get("status")),
                str(r.get("evidence_summary"))[:90],
            ]
        )
    if len(rule_data) > 1:
        t3 = Table(rule_data, colWidths=[60, 110, 110, 200])
        t3.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(t3)

    doc.build(story)
    return buffer.getvalue()
