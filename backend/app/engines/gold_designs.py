from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.engines.calculations import run_engineering_calculations
from app.engines.compatibility import evaluate_compatibility
from app.engines.layout import generate_panel_layout
from app.engines.rule_engine import evaluate_rules
from app.engines.selection import select_panel_components
from app.schemas.specification import PanelSpecification, ProvenanceType, TrackedField
from app.services.specification_manager import validate_specification

GOLD_DESIGNS_VERSION = "2026.12-v1"


class GoldDesignApproval(BaseModel):
    status: str = "Approved (Reference Gold Baseline)"
    approved_by: str
    approved_at: str
    rationale: str


class GoldDesignRecord(BaseModel):
    gold_id: str
    title: str
    version: str = GOLD_DESIGNS_VERSION
    catalog_version: str
    ruleset_version: str
    standards_track: str
    brief_text: str
    spec: PanelSpecification
    reference_calculations: Dict[str, float]
    reference_selections: Dict[str, str]
    expected_rule_statuses: Dict[str, str]
    expected_layout_enclosure: str
    evidence_notes: List[str] = Field(default_factory=list)
    approval: GoldDesignApproval


def _build_gold_7_5kw_iec() -> GoldDesignRecord:
    spec = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=7.5, unit="kW", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            frequency_hz=TrackedField(value=50.0, unit="Hz", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            motor_type=TrackedField(value="Induction Motor", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            motor_nameplate_current_a=TrackedField(value=14.2, unit="A", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            power_factor=TrackedField(value=0.85, provenance=ProvenanceType.ENGINEER_CONFIRMED),
            efficiency=TrackedField(value=0.9, provenance=ProvenanceType.ENGINEER_CONFIRMED),
            installation_environment=TrackedField(value="Industrial indoor", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            ambient_temperature_c=TrackedField(value=35.0, unit="°C", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            control_voltage=TrackedField(value="24 V DC", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            enclosure=TrackedField(value="IP54", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            supply_fault_level_ka=TrackedField(value=10.0, unit="kA", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            engineer_confirmed=True,
            confirmed_by="Senior Panel Engineer (Gold Baseline)",
        )
    )
    return GoldDesignRecord(
        gold_id="GOLD-IEC-001",
        title="7.5 kW 415 V IEC DOL Pump Starter (Gold Baseline)",
        catalog_version="2026.11-v1",
        ruleset_version="2026.11-v1",
        standards_track="IEC",
        brief_text=(
            "Design a 7.5 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, "
            "PF 0.85, efficiency 90%, nameplate current 14.2 A, ambient 35 C, 24 V DC control, "
            "IP54 indoor enclosure, fault level 10 kA, IEC standard."
        ),
        spec=spec,
        reference_calculations={
            # Analytical check: 7500 / (sqrt(3)*415*0.85*0.9) = 13.6355 A -> 13.64 A
            "estimated_flc_a": 13.64,
            "reference_current_a": 14.2,
            "estimated_dol_inrush_a": 92.3,
        },
        reference_selections={
            "MPCB": "GV2ME20",
            "Contactor": "LC1D18BD",
            "Overload Relay": "LRD21",
            "Disconnect Switch": "VBF0",
            "Power Supply": "ABLM1A24025",
            "Circuit Breaker": "A9F74106",
            "Enclosure": "NSYCRN54200",
        },
        expected_rule_statuses={
            "IEC-R01": "PASS",
            "IEC-R02": "PASS",
            "IEC-R03": "PASS",
            "IEC-R04": "PASS",
            "IEC-R05": "NOT_VERIFIED",
            "IEC-R06": "PASS",
            "IEC-R07": "PASS",
            "IEC-R08": "PENDING_PHYSICAL_VERIFICATION",
        },
        expected_layout_enclosure="Schneider Electric NSYCRN54200",
        evidence_notes=[
            "Reference FLC analytically verified: 7500 / (sqrt(3)*415*0.85*0.90) = 13.64 A; nameplate FLC = 14.2 A.",
            "IEC-R05 remains NOT_VERIFIED until Type 1/2 manufacturer coordination sheet is attached.",
            "IEC-R08 remains PENDING_PHYSICAL_VERIFICATION until workshop inspection.",
        ],
        approval=GoldDesignApproval(
            approved_by="VoltForge Lead Engineering Reviewer",
            approved_at="2026-12-01T00:00:00Z",
            rationale="Gold evaluation reference for deterministic math, selection, and rule precision/recall.",
        ),
    )


def _build_gold_4_0kw_iec() -> GoldDesignRecord:
    spec = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=4.0, unit="kW", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            supply_voltage_v=TrackedField(value=400.0, unit="V", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            frequency_hz=TrackedField(value=50.0, unit="Hz", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            motor_type=TrackedField(value="Induction Motor", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            motor_nameplate_current_a=TrackedField(value=8.2, unit="A", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            power_factor=TrackedField(value=0.84, provenance=ProvenanceType.ENGINEER_CONFIRMED),
            efficiency=TrackedField(value=0.88, provenance=ProvenanceType.ENGINEER_CONFIRMED),
            installation_environment=TrackedField(value="Industrial indoor", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            ambient_temperature_c=TrackedField(value=30.0, unit="°C", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            control_voltage=TrackedField(value="24 V DC", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            enclosure=TrackedField(value="IP54", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            supply_fault_level_ka=TrackedField(value=10.0, unit="kA", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            engineer_confirmed=True,
            confirmed_by="Senior Panel Engineer (Gold Baseline)",
        )
    )
    return GoldDesignRecord(
        gold_id="GOLD-IEC-002",
        title="4.0 kW 400 V IEC DOL Fan Starter (Gold Baseline)",
        catalog_version="2026.11-v1",
        ruleset_version="2026.11-v1",
        standards_track="IEC",
        brief_text=(
            "Design a 4 kW, 400 V 50 Hz three-phase induction motor DOL starter panel, "
            "nameplate current 8.2 A, PF 0.84, efficiency 88%, ambient 30 C, 24 V DC control, "
            "IP54 indoor enclosure, fault level 10 kA, IEC standard."
        ),
        spec=spec,
        reference_calculations={
            # Analytical check: 4000 / (sqrt(3)*400*0.84*0.88) = 7.8104 A -> 7.81 A
            "estimated_flc_a": 7.81,
            "reference_current_a": 8.2,
            "estimated_dol_inrush_a": 53.3,
        },
        reference_selections={
            "MPCB": "GV2ME14",
            "Contactor": "LC1D09BD",
            "Overload Relay": "LRD14",
            "Disconnect Switch": "VBF0",
            "Power Supply": "ABLM1A24025",
            "Circuit Breaker": "A9F74106",
            "Enclosure": "NSYCRN54200",
        },
        expected_rule_statuses={
            "IEC-R01": "PASS",
            "IEC-R02": "PASS",
            "IEC-R03": "PASS",
            "IEC-R04": "PASS",
            "IEC-R05": "NOT_VERIFIED",
            "IEC-R06": "PASS",
            "IEC-R07": "PASS",
            "IEC-R08": "PENDING_PHYSICAL_VERIFICATION",
        },
        expected_layout_enclosure="Schneider Electric NSYCRN54200",
        evidence_notes=[
            "Reference FLC analytically verified: 4000 / (sqrt(3)*400*0.84*0.88) = 7.81 A; nameplate FLC = 8.2 A.",
        ],
        approval=GoldDesignApproval(
            approved_by="VoltForge Lead Engineering Reviewer",
            approved_at="2026-12-01T00:00:00Z",
            rationale="Gold evaluation reference for smaller-frame 4 kW DOL feeder.",
        ),
    )


def _build_gold_11kw_high_fault() -> GoldDesignRecord:
    spec = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=7.5, unit="kW", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            frequency_hz=TrackedField(value=50.0, unit="Hz", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            motor_type=TrackedField(value="Induction Motor", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            motor_nameplate_current_a=TrackedField(value=14.2, unit="A", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            power_factor=TrackedField(value=0.85, provenance=ProvenanceType.ENGINEER_CONFIRMED),
            efficiency=TrackedField(value=0.9, provenance=ProvenanceType.ENGINEER_CONFIRMED),
            installation_environment=TrackedField(value="Industrial indoor", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            ambient_temperature_c=TrackedField(value=38.0, unit="°C", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            control_voltage=TrackedField(value="24 V DC", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            enclosure=TrackedField(value="IP54", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            supply_fault_level_ka=TrackedField(value=12.0, unit="kA", provenance=ProvenanceType.ENGINEER_CONFIRMED),
            engineer_confirmed=True,
            confirmed_by="Senior Panel Engineer (Gold Baseline)",
        )
    )
    return GoldDesignRecord(
        gold_id="GOLD-IEC-003",
        title="7.5 kW 415 V IEC DOL (12 kA Fault, 38°C — Rule2Diff Baseline)",
        catalog_version="2026.11-v1",
        ruleset_version="2026.11-v1",
        standards_track="IEC",
        brief_text=(
            "Design a 7.5 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, "
            "PF 0.85, efficiency 90%, nameplate current 14.2 A, ambient 38 C, 24 V DC control, "
            "IP54 indoor enclosure, fault level 12 kA, IEC standard."
        ),
        spec=spec,
        reference_calculations={
            "estimated_flc_a": 13.64,
            "reference_current_a": 14.2,
            "estimated_dol_inrush_a": 92.3,
        },
        reference_selections={
            "MPCB": "GV2ME20",
            "Contactor": "LC1D18BD",
            "Overload Relay": "LRD21",
            "Disconnect Switch": "VBF0",
            "Power Supply": "ABLM1A24025",
            "Circuit Breaker": "A9F74106",
            "Enclosure": "NSYCRN54200",
        },
        expected_rule_statuses={
            "IEC-R01": "PASS",
            "IEC-R02": "PASS",
            "IEC-R03": "PASS",
            "IEC-R04": "PASS",
            "IEC-R05": "NOT_VERIFIED",
            "IEC-R06": "PASS",
            "IEC-R07": "PASS",
            "IEC-R08": "PENDING_PHYSICAL_VERIFICATION",
        },
        expected_layout_enclosure="Schneider Electric NSYCRN54200",
        evidence_notes=[
            "At v1.0.0: 15 kA MPCB >= 12 kA fault -> PASS; 38°C <= 40°C -> PASS.",
            "Designed specifically as a boundary Gold Baseline for Rule2Diff version-impact demos.",
        ],
        approval=GoldDesignApproval(
            approved_by="VoltForge Lead Engineering Reviewer",
            approved_at="2026-12-01T00:00:00Z",
            rationale="Gold reference for Rule2Diff catalog/rule sensitivity demonstration.",
        ),
    )


GOLD_DESIGNS: List[GoldDesignRecord] = [
    _build_gold_7_5kw_iec(),
    _build_gold_4_0kw_iec(),
    _build_gold_11kw_high_fault(),
]


def get_gold_designs() -> Dict[str, Any]:
    out = []
    for g in GOLD_DESIGNS:
        calc = run_engineering_calculations(g.spec)
        sel = select_panel_components(g.spec, calc)
        compat = evaluate_compatibility(g.spec, sel)
        rules = evaluate_rules(g.spec, calc, sel, compat)
        layout = generate_panel_layout(g.spec, calc, sel, revision=1, design_id=g.gold_id)
        out.append(
            {
                **g.model_dump(),
                "calculations": calc.model_dump(),
                "selection": sel.model_dump(),
                "compatibility": compat.model_dump(),
                "rules": rules.model_dump(),
                "layout_summary": {
                    "enclosure_model": layout.enclosure_model,
                    "placements_count": len(layout.placements),
                    "constraint_checks": [c.model_dump() for c in layout.constraint_checks],
                },
            }
        )
    return {
        "version": GOLD_DESIGNS_VERSION,
        "total": len(out),
        "gold_designs": out,
    }


def get_gold_design_by_id(gold_id: str) -> Optional[GoldDesignRecord]:
    return next((g for g in GOLD_DESIGNS if g.gold_id == gold_id), None)
