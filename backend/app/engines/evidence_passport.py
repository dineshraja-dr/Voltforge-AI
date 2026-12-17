from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field


class EvidenceNode(BaseModel):
    id: str
    kind: str
    label: str
    status: str | None = None
    source: str | None = None
    data: Dict[str, Any] = Field(default_factory=dict)


class EvidenceEdge(BaseModel):
    source: str
    target: str
    relationship: str


class EvidencePassport(BaseModel):
    design_id: str
    design_revision: int
    catalog_version: str | None
    ruleset_version: str | None
    nodes: List[EvidenceNode]
    edges: List[EvidenceEdge]


_CALCULATION_REQUIREMENTS = {
    "CALC-001": ["motor_power_kw", "power_factor", "efficiency"],
    "CALC-002": ["motor_power_kw", "supply_voltage_v", "power_factor", "efficiency"],
    "CALC-003": ["motor_nameplate_current_a"],
    "CALC-004": ["motor_nameplate_current_a"],
    "CALC-005": ["motor_nameplate_current_a", "supply_fault_level_ka"],
    "CALC-006": ["motor_nameplate_current_a", "ambient_temperature_c"],
    "CALC-007": ["control_voltage"],
}

_COMPONENT_SUPPORT = {
    "MPCB": (["supply_voltage_v", "supply_fault_level_ka"], ["CALC-002", "CALC-005"]),
    "Contactor": (["supply_voltage_v", "control_voltage"], ["CALC-002"]),
    "Overload Relay": (["motor_nameplate_current_a"], ["CALC-002", "CALC-004"]),
    "Disconnect Switch": (["supply_voltage_v"], []),
    "Power Supply": (["control_voltage"], ["CALC-007"]),
    "Circuit Breaker": (["supply_fault_level_ka"], ["CALC-005"]),
    "Enclosure": (["enclosure"], []),
}

_RULE_SUPPORT = {
    "IEC-R01": (["supply_voltage_v"], ["Disconnect Switch"], []),
    "IEC-R02": ([], ["Contactor"], ["CALC-002"]),
    "IEC-R03": (["motor_nameplate_current_a"], ["Overload Relay"], []),
    "IEC-R04": (["supply_fault_level_ka"], ["MPCB"], []),
    "IEC-R05": ([], ["MPCB", "Contactor", "Overload Relay"], []),
    "GEN-R06": (["control_voltage"], ["Contactor", "Power Supply"], []),
    "GEN-R07": (["ambient_temperature_c"], [], []),
    "IEC-R08": ([], [], []),
    "UL-R01": (["supply_fault_level_ka"], ["MPCB", "Contactor", "Overload Relay"], []),
    "UL-R02": ([], ["MPCB", "Contactor", "Overload Relay"], []),
    "UL-R03": ([], ["Enclosure"], []),
    "UL-R04": ([], [], []),
}


def build_evidence_passport(design: Any) -> EvidencePassport:
    spec = design.spec_json or {}
    calculations = design.calculation_json or {}
    selection = design.selection_json or {}
    rules = design.rules_json or {}
    layout = design.layout_json or {}
    nodes: List[EvidenceNode] = []
    edges: List[EvidenceEdge] = []
    requirement_ids: Dict[str, str] = {}
    component_ids: Dict[str, str] = {}
    calculation_ids: Dict[str, str] = {}

    nodes.extend(
        [
            EvidenceNode(
                id="design",
                kind="design",
                label=design.title,
                status=design.status,
                data={
                    "design_id": design.id,
                    "revision": design.current_revision,
                    "standards_track": design.standards_track,
                },
            ),
            EvidenceNode(
                id="brief",
                kind="brief",
                label="Original engineering brief",
                source="Engineer-provided brief text",
                data={"text": design.brief_text},
            ),
        ]
    )
    edges.append(EvidenceEdge(source="design", target="brief", relationship="specified_by"))

    mandatory_missing = set(spec.get("missing_mandatory_fields", []))
    for field_name, tracked in spec.items():
        if not isinstance(tracked, dict) or not {"value", "provenance"}.issubset(tracked):
            continue
        value = tracked.get("value")
        if value is None and field_name not in mandatory_missing:
            continue
        node_id = f"requirement:{field_name}"
        requirement_ids[field_name] = node_id
        provenance = tracked.get("provenance", "unknown")
        nodes.append(
            EvidenceNode(
                id=node_id,
                kind="requirement",
                label=field_name,
                status="UNKNOWN" if value is None else "RECORDED",
                source=provenance,
                data={
                    "value": value,
                    "unit": tracked.get("unit"),
                    "provenance": provenance,
                    "confidence": tracked.get("confidence"),
                    "notes": tracked.get("notes"),
                },
            )
        )
        if provenance in ("user_supplied", "ai_extracted") and design.brief_text:
            edges.append(
                EvidenceEdge(source=node_id, target="brief", relationship="extracted_from")
            )

    assumptions = spec.get("assumptions", [])
    for index, assumption in enumerate(assumptions):
        assumption_id = f"assumption:{assumption.get('field', index)}"
        nodes.append(
            EvidenceNode(
                id=assumption_id,
                kind="assumption",
                label=assumption.get("field", f"Assumption {index + 1}"),
                status="REQUIRES_CONFIRMATION"
                if assumption.get("requires_confirmation", True)
                else "RECORDED",
                source=assumption.get("rationale"),
                data=assumption,
            )
        )
        requirement_id = requirement_ids.get(assumption.get("field"))
        if requirement_id:
            edges.append(
                EvidenceEdge(
                    source=requirement_id,
                    target=assumption_id,
                    relationship="documented_assumption",
                )
            )

    for calculation in calculations.get("calculations", []):
        calc_id = calculation.get("calc_id")
        if not calc_id:
            continue
        node_id = f"calculation:{calc_id}"
        calculation_ids[calc_id] = node_id
        nodes.append(
            EvidenceNode(
                id=node_id,
                kind="calculation",
                label=calculation.get("name", calc_id),
                status="RECORDED",
                source=f"Deterministic calculation engine v{calculations.get('version', 'unknown')}",
                data=calculation,
            )
        )
        for field_name in _CALCULATION_REQUIREMENTS.get(calc_id, []):
            requirement_id = requirement_ids.get(field_name)
            if requirement_id:
                edges.append(
                    EvidenceEdge(
                        source=node_id,
                        target=requirement_id,
                        relationship="uses_requirement",
                    )
                )

    selected_records = selection.get("selected_components_by_id", {})
    for category_selection in selection.get("selections", []):
        category = category_selection.get("category")
        if not category:
            continue
        node_id = f"component:{category}"
        component_ids[category] = node_id
        selected_record = selected_records.get(category)
        nodes.append(
            EvidenceNode(
                id=node_id,
                kind="component",
                label=category_selection.get("selected_model") or f"{category} not selected",
                status=category_selection.get("selection_status", "UNKNOWN"),
                source=f"Versioned component catalog {selection.get('catalog_version', 'unknown')}",
                data={
                    "selection": category_selection,
                    "catalog_record": selected_record,
                },
            )
        )
        requirement_fields, supporting_calculations = _COMPONENT_SUPPORT.get(
            category, ([], [])
        )
        for field_name in requirement_fields:
            requirement_id = requirement_ids.get(field_name)
            if requirement_id:
                edges.append(
                    EvidenceEdge(
                        source=node_id,
                        target=requirement_id,
                        relationship="selected_against_requirement",
                    )
                )
        for calc_id in supporting_calculations:
            calculation_id = calculation_ids.get(calc_id)
            if calculation_id:
                edges.append(
                    EvidenceEdge(
                        source=node_id,
                        target=calculation_id,
                        relationship="selected_using_calculation",
                    )
                )

    rule_catalog = rules.get("results", [])
    for result in rule_catalog:
        rule_id = result.get("rule_id")
        if not rule_id:
            continue
        node_id = f"rule:{rule_id}"
        nodes.append(
            EvidenceNode(
                id=node_id,
                kind="validation",
                label=result.get("rule_name", rule_id),
                status=result.get("status", "UNKNOWN"),
                source=f"Ruleset {rules.get('ruleset_version', 'unknown')}",
                data=result,
            )
        )
        fields, categories, calc_ids = _RULE_SUPPORT.get(rule_id, ([], [], []))
        support_ids = [requirement_ids.get(name) for name in fields]
        support_ids.extend(component_ids.get(name) for name in categories)
        support_ids.extend(calculation_ids.get(name) for name in calc_ids)
        for support_id in filter(None, support_ids):
            edges.append(
                EvidenceEdge(
                    source=node_id,
                    target=support_id,
                    relationship="supported_by",
                )
            )
        if not support_ids:
            edges.append(
                EvidenceEdge(source=node_id, target="design", relationship="evaluates")
            )

    if layout:
        nodes.append(
            EvidenceNode(
                id="layout",
                kind="layout",
                label="Preliminary panel layout",
                status="GENERATED",
                source="Deterministic layout generator",
                data={
                    "enclosure_model": layout.get("enclosure_model"),
                    "constraint_checks": layout.get("constraint_checks", []),
                    "disclaimer": layout.get("disclaimer"),
                },
            )
        )
        edges.append(EvidenceEdge(source="layout", target="design", relationship="generated_for"))
        if "IEC-R08" in {r.get("rule_id") for r in rule_catalog}:
            edges.append(EvidenceEdge(source="rule:IEC-R08", target="layout", relationship="supported_by"))

    approval = next(
        (
            revision
            for revision in design.revisions
            if revision.status in ("Approved", "Rejected")
        ),
        None,
    )
    approval_id = "approval"
    nodes.append(
        EvidenceNode(
            id=approval_id,
            kind="approval",
            label="Engineer decision",
            status=approval.status if approval else "REVIEW_REQUIRED",
            source=approval.actor if approval else None,
            data={
                "reviewer": approval.actor if approval else None,
                "comments": approval.reviewer_comments if approval else None,
                "revision": approval.revision_number if approval else None,
                "recorded_at": approval.created_at.isoformat() if approval and approval.created_at else None,
            },
        )
    )
    edges.append(EvidenceEdge(source="approval", target="design", relationship="decision_for"))

    return EvidencePassport(
        design_id=design.id,
        design_revision=design.current_revision,
        catalog_version=selection.get("catalog_version"),
        ruleset_version=rules.get("ruleset_version"),
        nodes=nodes,
        edges=edges,
    )
