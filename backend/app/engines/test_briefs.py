from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

TEST_BRIEFS_VERSION = "2026.12-v1"


class VersionedTestBrief(BaseModel):
    brief_id: str
    category: str  # valid_design | missing_requirements | ambiguous_requirements | invalid_combination | boundary_condition | failed_engineering_check | catalog_change | rule_change
    title: str
    standards_track: str
    brief_text: str
    version: str = TEST_BRIEFS_VERSION
    expected_spec_fields: Dict[str, Any] = Field(default_factory=dict)
    expected_validation_passed: bool
    expected_missing_mandatory: List[str] = Field(default_factory=list)
    expected_contradiction_codes: List[str] = Field(default_factory=list)
    expected_min_ambiguities: int = 0
    expected_rule_statuses: Dict[str, str] = Field(default_factory=dict)
    expected_selection_models: Dict[str, Optional[str]] = Field(default_factory=dict)
    notes: str = ""


TEST_BRIEFS: List[VersionedTestBrief] = [
    VersionedTestBrief(
        brief_id="TB-001",
        category="valid_design",
        title="7.5 kW 415 V IEC DOL Pump Starter (Complete Brief)",
        standards_track="IEC",
        brief_text=(
            "Design a 7.5 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, "
            "PF 0.85, efficiency 90%, nameplate current 14.2 A, ambient 35 C, 24 V DC control, "
            "IP54 indoor enclosure, fault level 10 kA, IEC standard."
        ),
        expected_spec_fields={
            "motor_power_kw": 7.5,
            "supply_voltage_v": 415.0,
            "phase": "Three Phase",
            "frequency_hz": 50.0,
            "motor_type": "Induction Motor",
            "starting_method": "DOL",
            "motor_nameplate_current_a": 14.2,
            "power_factor": 0.85,
            "efficiency": 0.9,
            "ambient_temperature_c": 35.0,
            "control_voltage": "24 V DC",
            "enclosure": "IP54",
            "standards_track": "IEC",
            "supply_fault_level_ka": 10.0,
        },
        expected_validation_passed=True,
        expected_rule_statuses={
            "IEC-R01": "PASS",
            "IEC-R02": "PASS",
            "IEC-R03": "PASS",
            "IEC-R04": "PASS",
            "IEC-R06": "PASS",
            "IEC-R07": "PASS",
        },
        expected_selection_models={
            "MPCB": "GV2ME20",
            "Contactor": "LC1D18BD",
            "Overload Relay": "LRD21",
        },
        notes="Primary complete IEC 7.5 kW reference brief.",
    ),
    VersionedTestBrief(
        brief_id="TB-002",
        category="valid_design",
        title="4.0 kW 400 V IEC DOL Fan Starter",
        standards_track="IEC",
        brief_text=(
            "Design a 4 kW, 400 V 50 Hz three-phase induction motor DOL starter panel, "
            "nameplate current 8.2 A, PF 0.84, efficiency 88%, ambient 30 C, 24 V DC control, "
            "IP54 indoor enclosure, fault level 10 kA, IEC standard."
        ),
        expected_spec_fields={
            "motor_power_kw": 4.0,
            "supply_voltage_v": 400.0,
            "phase": "Three Phase",
            "frequency_hz": 50.0,
            "starting_method": "DOL",
            "motor_nameplate_current_a": 8.2,
            "power_factor": 0.84,
            "efficiency": 0.88,
            "ambient_temperature_c": 30.0,
            "control_voltage": "24 V DC",
            "enclosure": "IP54",
            "standards_track": "IEC",
            "supply_fault_level_ka": 10.0,
        },
        expected_validation_passed=True,
        expected_rule_statuses={
            "IEC-R01": "PASS",
            "IEC-R02": "PASS",
            "IEC-R03": "PASS",
            "IEC-R04": "PASS",
            "IEC-R06": "PASS",
            "IEC-R07": "PASS",
        },
        expected_selection_models={
            "MPCB": "GV2ME14",
            "Contactor": "LC1D09BD",
            "Overload Relay": "LRD14",
        },
        notes="Lower-rating valid IEC brief verifying frame/range scaling.",
    ),
    VersionedTestBrief(
        brief_id="TB-003",
        category="missing_requirements",
        title="Underspecified Pump Starter Request",
        standards_track="IEC",
        brief_text="Need a motor starter panel for an indoor industrial pump.",
        expected_spec_fields={},
        expected_validation_passed=False,
        expected_missing_mandatory=["motor_power_kw", "supply_voltage_v", "phase", "starting_method"],
        notes="Must trigger clarification questions and block downstream calculation.",
    ),
    VersionedTestBrief(
        brief_id="TB-004",
        category="ambiguous_requirements",
        title="Approximate / Unconfirmed Conditions Brief",
        standards_track="IEC",
        brief_text="Design a 7.5 kW 415 V three-phase DOL starter around standard conditions.",
        expected_spec_fields={
            "motor_power_kw": 7.5,
            "supply_voltage_v": 415.0,
            "phase": "Three Phase",
            "starting_method": "DOL",
            "standards_track": "IEC",
        },
        expected_validation_passed=True,
        expected_min_ambiguities=2,
        expected_rule_statuses={
            "IEC-R03": "UNKNOWN",
            "IEC-R04": "UNKNOWN",
            "IEC-R07": "UNKNOWN",
        },
        notes="Mandatory fields present, but missing nameplate FLC, fault kA, and ambient must remain UNKNOWN.",
    ),
    VersionedTestBrief(
        brief_id="TB-005",
        category="invalid_combination",
        title="IEC IP65 Enclosure Specified on UL 508A Track",
        standards_track="UL",
        brief_text=(
            "Design a 7.5 kW 480 V 60 Hz three-phase DOL motor starter panel under UL 508A with IP65 enclosure."
        ),
        expected_spec_fields={
            "motor_power_kw": 7.5,
            "supply_voltage_v": 480.0,
            "phase": "Three Phase",
            "frequency_hz": 60.0,
            "starting_method": "DOL",
            "standards_track": "UL",
            "enclosure": "IP65",
        },
        expected_validation_passed=True,
        expected_contradiction_codes=["IEC_ENCLOSURE_ON_UL_TRACK"],
        notes="Detects track/enclosure contradiction and blocks unverified UL SCCR.",
    ),
    VersionedTestBrief(
        brief_id="TB-006",
        category="boundary_condition",
        title="400 kW Oversized Motor Catalog Boundary",
        standards_track="IEC",
        brief_text="Design a 400 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, IEC standard.",
        expected_spec_fields={
            "motor_power_kw": 400.0,
            "supply_voltage_v": 415.0,
            "phase": "Three Phase",
            "starting_method": "DOL",
            "standards_track": "IEC",
        },
        expected_validation_passed=True,
        expected_selection_models={"MPCB": None, "Contactor": None},
        notes="Tests upper catalog boundary: must report NO_SUITABLE_CANDIDATE rather than inventing ratings.",
    ),
    VersionedTestBrief(
        brief_id="TB-007",
        category="failed_engineering_check",
        title="50 kA Fault Current Exceeding MPCB Breaking Capacity",
        standards_track="IEC",
        brief_text=(
            "Design a 7.5 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, "
            "nameplate current 14.2 A, 24 V DC control, fault level 50 kA, IEC standard."
        ),
        expected_spec_fields={
            "motor_power_kw": 7.5,
            "supply_voltage_v": 415.0,
            "phase": "Three Phase",
            "starting_method": "DOL",
            "motor_nameplate_current_a": 14.2,
            "supply_fault_level_ka": 50.0,
            "standards_track": "IEC",
        },
        expected_validation_passed=True,
        expected_rule_statuses={"IEC-R04": "FAIL"},
        expected_selection_models={"MPCB": None},
        notes="GV2ME20 has 15 kA Icu < 50 kA fault level -> MPCB selection/rule must FAIL and block approval.",
    ),
    VersionedTestBrief(
        brief_id="TB-008",
        category="catalog_change",
        title="Catalog Revision Impact Brief (10 kA IEC 7.5 kW)",
        standards_track="IEC",
        brief_text=(
            "Design a 7.5 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, "
            "PF 0.85, efficiency 90%, nameplate current 14.2 A, ambient 35 C, 24 V DC control, "
            "IP54 indoor enclosure, fault level 10 kA, IEC standard."
        ),
        expected_spec_fields={
            "motor_power_kw": 7.5,
            "supply_voltage_v": 415.0,
            "supply_fault_level_ka": 10.0,
            "standards_track": "IEC",
        },
        expected_validation_passed=True,
        notes="Target brief for Rule2Diff catalog update demonstration.",
    ),
    VersionedTestBrief(
        brief_id="TB-009",
        category="rule_change",
        title="Rule Revision Impact Brief (High Ambient / Fault Margin)",
        standards_track="IEC",
        brief_text=(
            "Design a 7.5 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, "
            "PF 0.85, efficiency 90%, nameplate current 14.2 A, ambient 38 C, 24 V DC control, "
            "IP54 indoor enclosure, fault level 12 kA, IEC standard."
        ),
        expected_spec_fields={
            "motor_power_kw": 7.5,
            "supply_voltage_v": 415.0,
            "ambient_temperature_c": 38.0,
            "supply_fault_level_ka": 12.0,
            "standards_track": "IEC",
        },
        expected_validation_passed=True,
        notes="Target brief for Rule2Diff rule threshold tightening demonstration (12 kA vs 15 kA with 1.3x margin).",
    ),
]


def get_test_briefs(category: Optional[str] = None) -> Dict[str, Any]:
    items = TEST_BRIEFS
    if category:
        items = [b for b in items if b.category == category]
    return {
        "version": TEST_BRIEFS_VERSION,
        "total": len(items),
        "categories": sorted({b.category for b in TEST_BRIEFS}),
        "briefs": [b.model_dump() for b in items],
    }
