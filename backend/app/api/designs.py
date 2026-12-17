from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.brief_parser import parse_engineering_brief
from app.ai.clarification_service import generate_clarifications
from app.ai.explanation_service import generate_engineering_explanation
from app.database import get_db
from app.engines.calculations import CalculationSuiteResult, run_engineering_calculations
from app.engines.compatibility import CompatibilityReport, evaluate_compatibility
from app.engines.electrical_model import validate_connectivity
from app.engines.evidence_passport import build_evidence_passport
from app.engines.layout import PanelLayoutResult, generate_panel_layout
from app.engines.catalog import CATALOG_COMPONENTS
from app.engines.electrical_model import (
    ComponentPlacement as SchematicPlacement,
    ElectricalComponent,
    ElectricalTerminal,
)
from app.engines.reporting import build_report_payload, render_html_report, render_pdf_report
from app.engines.rule_engine import RuleEvaluationSuite, evaluate_rules
from app.engines.schematic_renderer import move_component_placement, render_schematic_pages
from app.engines.selection import ComponentSelectionSuite, select_panel_components
from app.engines.verification import run_verification
from app.models.db_models import DesignRecord
from app.schemas.specification import DesignStatus, PanelSpecification, ProvenanceType
from app.services.revision_manager import (
    compare_revisions,
    invalidate_downstream_outputs,
    record_revision_snapshot,
)
from app.services.specification_manager import (
    apply_field_updates,
    summarize_audit,
    validate_specification,
)

router = APIRouter(prefix="/api/v1/designs", tags=["Designs"])


class CreateDesignRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    brief_text: str = Field(default="", max_length=10000)
    standards_track: str = Field(default="IEC", pattern="^(IEC|UL)$")


class ParseBriefRequest(BaseModel):
    brief_text: Optional[str] = None
    standards_track: Optional[str] = Field(default=None, pattern="^(IEC|UL)$")
    prefer_ai: bool = True


class ValidateSpecRequest(BaseModel):
    updates: Dict[str, Any] = Field(default_factory=dict)
    engineer_confirmed: Optional[bool] = None
    confirmed_by: Optional[str] = None
    change_summary: str = "Updated structured specification"


class ApprovalRequest(BaseModel):
    decision: str = Field(..., pattern="^(Approved|Rejected|Archived)$")
    reviewer_name: str = Field(..., min_length=2, max_length=120)
    comments: str = Field(default="", max_length=2000)


class ComponentPlacementUpdate(BaseModel):
    x: float
    y: float
    rotation_degrees: int = Field(default=0, ge=0, lt=360)


class AddSchematicComponentRequest(BaseModel):
    catalog_component_id: str = Field(..., min_length=1)
    page_id: str = Field(default="power", pattern="^(power|control)$")


_SCHEMATIC_LIBRARY_BY_CATEGORY = {
    "MPCB": ("breaker-3pole", "QF", (("L1", "1"), ("L2", "3"), ("L3", "5"), ("T1", "2"), ("T2", "4"), ("T3", "6"))),
    "Circuit Breaker": ("breaker-3pole", "QF", (("L1", "1"), ("L2", "3"), ("L3", "5"), ("T1", "2"), ("T2", "4"), ("T3", "6"))),
    "Contactor": ("contactor-3pole", "KM", (("L1", "1/L1"), ("L2", "3/L2"), ("L3", "5/L3"), ("T1", "2/T1"), ("T2", "4/T2"), ("T3", "6/T3"))),
    "Overload Relay": ("overload-3pole", "FR", (("L1", "1/L1"), ("L2", "3/L2"), ("L3", "5/L3"), ("T1", "2/T1"), ("T2", "4/T2"), ("T3", "6/T3"))),
    "Disconnect Switch": ("isolator-3pole", "QS", (("L1", "1"), ("L2", "3"), ("L3", "5"), ("T1", "2"), ("T2", "4"), ("T3", "6"))),
    "Terminal Block": ("terminal-block-3", "X", (("L1", "L1"), ("L2", "L2"), ("L3", "L3"), ("U1", "U1"), ("V1", "V1"), ("W1", "W1"))),
    "Control Device": ("contact-no", "S", (("in", "13"), ("out", "14"))),
    "Auxiliary Contact": ("contact-no", "KA", (("in", "13"), ("out", "14"))),
    "Power Supply": ("control-source", "PS", (("A", "+"), ("B", "-"))),
}


def _get_design_or_404(db: Session, design_id: str) -> DesignRecord:
    design = db.query(DesignRecord).filter(DesignRecord.id == design_id).first()
    if not design:
        raise HTTPException(status_code=404, detail=f"Design '{design_id}' not found.")
    return design


def _serialize_design(design: DesignRecord) -> Dict[str, Any]:
    return {
        "id": design.id,
        "title": design.title,
        "brief_text": design.brief_text,
        "standards_track": design.standards_track,
        "status": design.status,
        "current_revision": design.current_revision,
        "created_at": design.created_at.isoformat() if design.created_at else None,
        "updated_at": design.updated_at.isoformat() if design.updated_at else None,
        "spec": design.spec_json,
        "clarification": design.clarification_json,
        "calculations": design.calculation_json,
        "selection": design.selection_json,
        "compatibility": design.compatibility_json,
        "rules": design.rules_json,
        "layout": design.layout_json,
        "verification": design.verification_json,
        "report": design.report_json,
    }


@router.get("")
def list_designs(db: Session = Depends(get_db)) -> Dict[str, Any]:
    rows = db.query(DesignRecord).order_by(DesignRecord.updated_at.desc()).all()
    items = []
    for d in rows:
        items.append(
            {
                "id": d.id,
                "title": d.title,
                "standards_track": d.standards_track,
                "status": d.status,
                "current_revision": d.current_revision,
                "updated_at": d.updated_at.isoformat() if d.updated_at else None,
                "has_calculations": d.calculation_json is not None,
                "has_verification": d.verification_json is not None,
            }
        )
    return {"total": len(items), "designs": items}


@router.post("", status_code=201)
def create_design(payload: CreateDesignRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    spec = validate_specification(PanelSpecification())
    spec = apply_field_updates(
        spec,
        {"standards_track": payload.standards_track},
        provenance=ProvenanceType.USER_SUPPLIED,
    )
    design = DesignRecord(
        title=payload.title.strip(),
        brief_text=payload.brief_text.strip(),
        standards_track=payload.standards_track,
        status=DesignStatus.DRAFT.value,
        current_revision=1,
        spec_json=spec.model_dump(),
    )
    db.add(design)
    db.commit()
    db.refresh(design)
    record_revision_snapshot(
        db, design, change_summary="Initial draft created", actor="Engineer", increment=False
    )
    return _serialize_design(design)


@router.get("/{design_id}")
def get_design(design_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    return _serialize_design(design)


@router.post("/{design_id}/parse-brief")
def parse_brief(
    design_id: str, payload: ParseBriefRequest, db: Session = Depends(get_db)
) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    brief = (payload.brief_text if payload.brief_text is not None else design.brief_text).strip()
    if not brief:
        raise HTTPException(status_code=400, detail="Brief text cannot be empty.")

    track = payload.standards_track or design.standards_track
    spec, parser_meta = parse_engineering_brief(
        brief, standards_track=track, prefer_ai=payload.prefer_ai
    )
    clarifications = generate_clarifications(spec, use_ai=False)

    design.brief_text = brief
    if spec.standards_track.value in ("IEC", "UL"):
        design.standards_track = spec.standards_track.value
    design.spec_json = spec.model_dump()
    design.clarification_json = clarifications.model_dump()
    invalidate_downstream_outputs(design)
    design.status = (
        DesignStatus.SPECIFICATION_REVIEW.value
        if spec.missing_mandatory_fields or spec.contradictions or spec.out_of_scope_reasons
        else DesignStatus.PARSED.value
    )
    db.commit()
    record_revision_snapshot(
        db,
        design,
        change_summary=f"Parsed brief via {parser_meta['parser_mode']}",
        actor="AI / Brief Parser",
    )
    return {
        "design": _serialize_design(design),
        "parser_meta": parser_meta,
        "audit": summarize_audit(spec).model_dump(),
    }


@router.post("/{design_id}/validate-specification")
def validate_spec_endpoint(
    design_id: str, payload: ValidateSpecRequest, db: Session = Depends(get_db)
) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    current_spec = (
        PanelSpecification.model_validate(design.spec_json)
        if design.spec_json
        else PanelSpecification()
    )
    updates = dict(payload.updates)
    if payload.engineer_confirmed is not None:
        updates["engineer_confirmed"] = payload.engineer_confirmed
    updated_spec = apply_field_updates(
        current_spec,
        updates,
        provenance=ProvenanceType.ENGINEER_CONFIRMED,
        confirmed_by=payload.confirmed_by,
    )
    clarifications = generate_clarifications(updated_spec, use_ai=False)

    if updated_spec.standards_track.value in ("IEC", "UL"):
        design.standards_track = updated_spec.standards_track.value
    design.spec_json = updated_spec.model_dump()
    design.clarification_json = clarifications.model_dump()
    invalidate_downstream_outputs(design)
    design.status = (
        DesignStatus.SPECIFICATION_REVIEW.value
        if not updated_spec.validation_passed
        else DesignStatus.PARSED.value
    )
    db.commit()
    record_revision_snapshot(
        db,
        design,
        change_summary=payload.change_summary,
        actor=payload.confirmed_by or "Engineer",
    )
    return {
        "design": _serialize_design(design),
        "audit": summarize_audit(updated_spec).model_dump(),
    }


@router.post("/{design_id}/calculate")
def calculate_endpoint(design_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if not design.spec_json:
        raise HTTPException(status_code=400, detail="Specification not yet initialized.")
    spec = validate_specification(PanelSpecification.model_validate(design.spec_json))
    if not spec.validation_passed:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Cannot execute calculations while mandatory requirements are missing or specification has blocking errors.",
                "missing_mandatory_fields": spec.missing_mandatory_fields,
                "out_of_scope_reasons": spec.out_of_scope_reasons,
                "contradictions": [c.model_dump() for c in spec.contradictions],
            },
        )
    calc_res = run_engineering_calculations(spec)
    design.spec_json = spec.model_dump()
    design.calculation_json = calc_res.model_dump()
    design.selection_json = None
    design.compatibility_json = None
    design.rules_json = None
    design.layout_json = None
    design.verification_json = None
    design.report_json = None
    design.status = DesignStatus.ENGINEERING_PROCESSING.value
    db.commit()
    db.refresh(design)
    return {"design_id": design.id, "calculations": design.calculation_json}


@router.post("/{design_id}/select-components")
def select_components_endpoint(design_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if not design.spec_json or not design.calculation_json:
        raise HTTPException(
            status_code=400, detail="Run specification validation and calculations first."
        )
    spec = PanelSpecification.model_validate(design.spec_json)
    calc = CalculationSuiteResult.model_validate(design.calculation_json)
    sel = select_panel_components(spec, calc)
    compat = evaluate_compatibility(spec, sel)

    design.selection_json = sel.model_dump()
    design.compatibility_json = compat.model_dump()
    design.rules_json = None
    design.layout_json = None
    design.verification_json = None
    design.report_json = None
    design.status = DesignStatus.ENGINEERING_PROCESSING.value
    db.commit()
    db.refresh(design)
    return {
        "design_id": design.id,
        "selection": design.selection_json,
        "compatibility": design.compatibility_json,
    }


@router.post("/{design_id}/evaluate-rules")
def evaluate_rules_endpoint(design_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if not (design.spec_json and design.calculation_json and design.selection_json and design.compatibility_json):
        raise HTTPException(
            status_code=400, detail="Run calculations and component selection before rule evaluation."
        )
    spec = PanelSpecification.model_validate(design.spec_json)
    calc = CalculationSuiteResult.model_validate(design.calculation_json)
    sel = ComponentSelectionSuite.model_validate(design.selection_json)
    compat = CompatibilityReport.model_validate(design.compatibility_json)
    rules = evaluate_rules(spec, calc, sel, compat)
    design.rules_json = rules.model_dump()
    design.verification_json = None
    design.report_json = None
    db.commit()
    db.refresh(design)
    return {"design_id": design.id, "rules": design.rules_json}


@router.post("/{design_id}/generate-layout")
def generate_layout_endpoint(design_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if not (design.spec_json and design.calculation_json and design.selection_json):
        raise HTTPException(
            status_code=400, detail="Run calculations and component selection before layout generation."
        )
    spec = PanelSpecification.model_validate(design.spec_json)
    calc = CalculationSuiteResult.model_validate(design.calculation_json)
    sel = ComponentSelectionSuite.model_validate(design.selection_json)
    layout = generate_panel_layout(
        spec,
        calc,
        sel,
        revision=design.current_revision,
        design_id=design.id,
    )
    if design.layout_json:
        previous_layout = PanelLayoutResult.model_validate(design.layout_json)
        previous_schematic = previous_layout.electrical_schematic
        schematic = layout.electrical_schematic.model_copy(deep=True)
        existing_ids = {component.id for component in schematic.components}
        for component in previous_schematic.components:
            if component.id.startswith("LIB-") and component.id not in existing_ids:
                schematic.components.append(component)
                placement = next(
                    (
                        item
                        for item in previous_schematic.placements
                        if item.component_id == component.id
                    ),
                    None,
                )
                if placement:
                    schematic.placements.append(placement)
        if len(schematic.components) != len(layout.electrical_schematic.components):
            connectivity = validate_connectivity(schematic)
            pages = render_schematic_pages(schematic)
            power_page = next(page for page in pages if page.page_id == "power")
            layout = layout.model_copy(
                update={
                    "electrical_schematic": schematic,
                    "connectivity_report": connectivity,
                    "schematic_pages": pages,
                    "schematic_svg": power_page.svg,
                }
            )
    design.layout_json = layout.model_dump()
    design.verification_json = None
    design.report_json = None
    db.commit()
    db.refresh(design)
    return {"design_id": design.id, "layout": design.layout_json}


@router.post("/{design_id}/schematic/components", status_code=201)
def add_schematic_library_component(
    design_id: str,
    payload: AddSchematicComponentRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if not design.layout_json:
        raise HTTPException(status_code=400, detail="Generate a schematic before adding library components.")
    catalog_component = next(
        (item for item in CATALOG_COMPONENTS if item.id == payload.catalog_component_id),
        None,
    )
    if catalog_component is None:
        raise HTTPException(status_code=404, detail="Catalog component was not found.")
    library_entry = _SCHEMATIC_LIBRARY_BY_CATEGORY.get(catalog_component.category)
    if library_entry is None:
        raise HTTPException(
            status_code=422,
            detail=f"Category '{catalog_component.category}' has no electrical schematic symbol.",
        )

    layout = PanelLayoutResult.model_validate(design.layout_json)
    schematic = layout.electrical_schematic.model_copy(deep=True)
    if payload.page_id not in {page.id for page in schematic.pages}:
        raise HTTPException(status_code=422, detail="Requested drawing sheet is not present.")

    symbol_id, tag_prefix, terminal_definitions = library_entry
    library_placements = [
        placement
        for placement in schematic.placements
        if placement.component_id.startswith("LIB-") and placement.page_id == payload.page_id
    ]
    if len(library_placements) >= 15:
        raise HTTPException(
            status_code=409,
            detail="This drawing sheet has reached the draft library-placement limit.",
        )

    instance_number = 1
    component_ids = {component.id for component in schematic.components}
    component_id = f"LIB-{catalog_component.id}-{instance_number}"
    while component_id in component_ids:
        instance_number += 1
        component_id = f"LIB-{catalog_component.id}-{instance_number}"
    component = ElectricalComponent(
        id=component_id,
        device_tag=f"{tag_prefix}-LIB{instance_number}",
        symbol_id=symbol_id,
        terminals=[
            ElectricalTerminal(id=terminal_id, label=label, connection_required=False)
            for terminal_id, label in terminal_definitions
        ],
        manufacturer=catalog_component.manufacturer,
        part_number=catalog_component.model,
        data_status=(
            "verified"
            if catalog_component.verification_status == "VERIFIED_REF"
            else "partial"
            if catalog_component.verification_status == "PARTIAL_DATA"
            else "unknown"
        ),
    )
    slot = len(library_placements)
    schematic.components.append(component)
    schematic.placements.append(
        SchematicPlacement(
            component_id=component_id,
            page_id=payload.page_id,
            x=860 + (slot % 3) * 120,
            y=170 + (slot // 3) * 145,
            rotation_degrees=0,
        )
    )

    connectivity = validate_connectivity(schematic)
    pages = render_schematic_pages(schematic)
    next_revision = layout.layout_revision + 1
    schematic.revision = next_revision
    power_page = next(page for page in pages if page.page_id == "power")
    updated_layout = layout.model_copy(
        update={
            "layout_revision": next_revision,
            "electrical_schematic": schematic,
            "connectivity_report": connectivity,
            "schematic_pages": pages,
            "schematic_svg": power_page.svg,
        }
    )
    design.layout_json = updated_layout.model_dump()
    design.verification_json = None
    design.report_json = None
    if design.status in (DesignStatus.APPROVED.value, DesignStatus.REVIEW_REQUIRED.value):
        design.status = DesignStatus.VERIFICATION.value
    db.commit()
    db.refresh(design)
    return _serialize_design(design)


@router.delete("/{design_id}/schematic/components/{component_id}")
def remove_schematic_library_component(
    design_id: str,
    component_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if not design.layout_json:
        raise HTTPException(status_code=400, detail="Generate a schematic before editing it.")
    if not component_id.startswith("LIB-"):
        raise HTTPException(status_code=403, detail="Only library-inserted draft symbols can be removed here.")

    layout = PanelLayoutResult.model_validate(design.layout_json)
    schematic = layout.electrical_schematic.model_copy(deep=True)
    component = next((item for item in schematic.components if item.id == component_id), None)
    if component is None:
        raise HTTPException(status_code=404, detail=f"Library component '{component_id}' was not found.")
    if any(
        endpoint.component_id == component_id
        for net in schematic.nets
        for endpoint in net.connections
    ):
        raise HTTPException(status_code=409, detail="Disconnect this component's terminals before removing it.")

    schematic.components = [item for item in schematic.components if item.id != component_id]
    schematic.placements = [item for item in schematic.placements if item.component_id != component_id]
    connectivity = validate_connectivity(schematic)
    pages = render_schematic_pages(schematic)
    next_revision = layout.layout_revision + 1
    schematic.revision = next_revision
    power_page = next(page for page in pages if page.page_id == "power")
    design.layout_json = layout.model_copy(
        update={
            "layout_revision": next_revision,
            "electrical_schematic": schematic,
            "connectivity_report": connectivity,
            "schematic_pages": pages,
            "schematic_svg": power_page.svg,
        }
    ).model_dump()
    design.verification_json = None
    design.report_json = None
    db.commit()
    db.refresh(design)
    return _serialize_design(design)


@router.put("/{design_id}/schematic/components/{component_id}/placement")
def update_schematic_component_placement(
    design_id: str,
    component_id: str,
    payload: ComponentPlacementUpdate,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if not design.layout_json:
        raise HTTPException(status_code=400, detail="Generate a schematic layout before editing it.")

    layout = PanelLayoutResult.model_validate(design.layout_json)
    try:
        schematic = move_component_placement(
            layout.electrical_schematic,
            component_id,
            x=payload.x,
            y=payload.y,
            rotation_degrees=payload.rotation_degrees,
        )
        connectivity = validate_connectivity(schematic)
        if not connectivity.valid:
            errors = ", ".join(
                issue.code for issue in connectivity.issues if issue.severity == "ERROR"
            )
            raise ValueError(f"Edited schematic is electrically invalid: {errors}")

        next_layout_revision = layout.layout_revision + 1
        schematic.revision = next_layout_revision
        schematic_pages = render_schematic_pages(schematic)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    power_page = next(page for page in schematic_pages if page.page_id == "power")
    updated_layout = layout.model_copy(
        update={
            "layout_revision": next_layout_revision,
            "electrical_schematic": schematic,
            "connectivity_report": connectivity,
            "schematic_pages": schematic_pages,
            "schematic_svg": power_page.svg,
        }
    )
    design.layout_json = updated_layout.model_dump()
    design.verification_json = None
    design.report_json = None
    if design.status in (DesignStatus.APPROVED.value, DesignStatus.REVIEW_REQUIRED.value):
        design.status = DesignStatus.VERIFICATION.value
    db.commit()
    db.refresh(design)
    return _serialize_design(design)


@router.post("/{design_id}/verify")
def verify_endpoint(design_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if not design.spec_json:
        raise HTTPException(status_code=400, detail="Specification missing.")
    spec = PanelSpecification.model_validate(design.spec_json)
    calc = CalculationSuiteResult.model_validate(design.calculation_json) if design.calculation_json else None
    sel = ComponentSelectionSuite.model_validate(design.selection_json) if design.selection_json else None
    compat = CompatibilityReport.model_validate(design.compatibility_json) if design.compatibility_json else None
    rules = RuleEvaluationSuite.model_validate(design.rules_json) if design.rules_json else None
    layout = PanelLayoutResult.model_validate(design.layout_json) if design.layout_json else None

    verif = run_verification(
        spec=spec,
        calc=calc,
        sel=sel,
        compat=compat,
        rules=rules,
        layout=layout,
        design_revision=design.current_revision,
        design_status=design.status,
        report_generated=design.report_json is not None,
    )
    design.verification_json = verif.model_dump()
    if design.status not in (DesignStatus.APPROVED.value, DesignStatus.REJECTED.value, DesignStatus.ARCHIVED.value):
        design.status = (
            DesignStatus.REVIEW_REQUIRED.value
            if verif.ready_for_human_approval
            else DesignStatus.VERIFICATION.value
        )
    db.commit()
    record_revision_snapshot(
        db,
        design,
        change_summary="Executed verification gates",
        actor="Verification Engine",
        increment=False,
    )
    return {"design_id": design.id, "verification": design.verification_json, "status": design.status}


@router.post("/{design_id}/generate-report")
def generate_report_endpoint(design_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    revs = [
        {
            "revision_number": r.revision_number,
            "status": r.status,
            "change_summary": r.change_summary,
            "actor": r.actor,
            "reviewer_comments": r.reviewer_comments,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in design.revisions
    ]
    report = build_report_payload(design, revs)
    design.report_json = report
    db.commit()
    db.refresh(design)
    return {"design_id": design.id, "report": report}


@router.get("/{design_id}/report/html")
def download_html_report(design_id: str, db: Session = Depends(get_db)) -> HTMLResponse:
    design = _get_design_or_404(db, design_id)
    if not design.report_json:
        revs = [
            {
                "revision_number": r.revision_number,
                "status": r.status,
                "change_summary": r.change_summary,
                "actor": r.actor,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in design.revisions
        ]
        design.report_json = build_report_payload(design, revs)
        db.commit()
    html_str = render_html_report(design.report_json)
    return HTMLResponse(content=html_str)


@router.get("/{design_id}/report/pdf")
def download_pdf_report(design_id: str, db: Session = Depends(get_db)) -> Response:
    design = _get_design_or_404(db, design_id)
    if not design.report_json:
        revs = [
            {
                "revision_number": r.revision_number,
                "status": r.status,
                "change_summary": r.change_summary,
                "actor": r.actor,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in design.revisions
        ]
        design.report_json = build_report_payload(design, revs)
        db.commit()
    pdf_bytes = render_pdf_report(design.report_json)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="voltforge_{design.id}_rev{design.current_revision}.pdf"'},
    )


@router.post("/{design_id}/explain")
def explain_design(design_id: str, use_ai: bool = True, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if not (design.spec_json and design.calculation_json and design.selection_json and design.rules_json):
        raise HTTPException(
            status_code=400,
            detail="Run calculations, component selection, and rules before requesting explanation.",
        )
    resp = generate_engineering_explanation(
        spec_data=design.spec_json,
        calc_data=design.calculation_json,
        selection_data=design.selection_json,
        rules_data=design.rules_json,
        use_ai=use_ai,
    )
    return resp.model_dump()


@router.post("/{design_id}/approve")
def approve_design(
    design_id: str, payload: ApprovalRequest, db: Session = Depends(get_db)
) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    if payload.decision == DesignStatus.APPROVED.value:
        if not design.verification_json or not design.verification_json.get("ready_for_human_approval"):
            raise HTTPException(
                status_code=400,
                detail="Design cannot be approved until all software verification gates complete with zero blocking errors.",
            )
    design.status = payload.decision
    db.commit()
    record_revision_snapshot(
        db,
        design,
        change_summary=f"Human reviewer decision: {payload.decision}",
        actor=payload.reviewer_name,
        reviewer_comments=payload.comments,
    )
    # Re-run verification status update so Gate VER-10 reflects Approved
    if design.verification_json and design.spec_json:
        spec = PanelSpecification.model_validate(design.spec_json)
        calc = CalculationSuiteResult.model_validate(design.calculation_json) if design.calculation_json else None
        sel = ComponentSelectionSuite.model_validate(design.selection_json) if design.selection_json else None
        compat = CompatibilityReport.model_validate(design.compatibility_json) if design.compatibility_json else None
        rules = RuleEvaluationSuite.model_validate(design.rules_json) if design.rules_json else None
        layout = PanelLayoutResult.model_validate(design.layout_json) if design.layout_json else None
        verif = run_verification(
            spec=spec,
            calc=calc,
            sel=sel,
            compat=compat,
            rules=rules,
            layout=layout,
            design_revision=design.current_revision,
            design_status=design.status,
            report_generated=design.report_json is not None,
        )
        design.verification_json = verif.model_dump()
        db.commit()
    return _serialize_design(design)


@router.get("/{design_id}/history")
def get_design_history(design_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    revs = design.revisions
    comparisons = []
    for i in range(len(revs) - 1):
        comparisons.append(compare_revisions(revs[i + 1], revs[i]))
    return {
        "design_id": design.id,
        "current_revision": design.current_revision,
        "revisions": [
            {
                "id": r.id,
                "revision_number": r.revision_number,
                "status": r.status,
                "change_summary": r.change_summary,
                "actor": r.actor,
                "reviewer_comments": r.reviewer_comments,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in revs
        ],
        "comparisons": comparisons,
    }


@router.get("/{design_id}/evidence-passport")
def get_evidence_passport(design_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    design = _get_design_or_404(db, design_id)
    return build_evidence_passport(design).model_dump()
