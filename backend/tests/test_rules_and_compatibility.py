from __future__ import annotations

from app.engines.calculations import run_engineering_calculations
from app.engines.compatibility import evaluate_compatibility
from app.engines.rule_engine import RuleStatus, evaluate_rules
from app.engines.selection import select_panel_components
from app.schemas.specification import PanelSpecification, ProvenanceType, TrackedField
from app.services.specification_manager import validate_specification


def test_unknown_fault_level_remains_unknown_never_pass():
    spec = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=7.5, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.USER_SUPPLIED),
        )
    )
    calc = run_engineering_calculations(spec)
    sel = select_panel_components(spec, calc)
    compat = evaluate_compatibility(spec, sel)
    rules = evaluate_rules(spec, calc, sel, compat)

    by_id = {r.rule_id: r for r in rules.results}
    assert by_id["IEC-R04"].status == RuleStatus.UNKNOWN
    assert by_id["IEC-R03"].status == RuleStatus.UNKNOWN
    assert by_id["IEC-R05"].status == RuleStatus.NOT_VERIFIED
    assert by_id["IEC-R08"].status == RuleStatus.PENDING_PHYSICAL_VERIFICATION


def test_ul_track_separates_ul_rules_and_flags_unverified_sccr():
    spec = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=7.5, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
            supply_voltage_v=TrackedField(value=480.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
            standards_track=TrackedField(value="UL", provenance=ProvenanceType.USER_SUPPLIED),
            supply_fault_level_ka=TrackedField(value=25.0, unit="kA", provenance=ProvenanceType.USER_SUPPLIED),
        )
    )
    calc = run_engineering_calculations(spec)
    sel = select_panel_components(spec, calc)
    compat = evaluate_compatibility(spec, sel)
    rules = evaluate_rules(spec, calc, sel, compat)
    by_id = {r.rule_id: r for r in rules.results}
    assert "UL-R01" in by_id
    assert "IEC-R01" not in by_id
    assert by_id["UL-R01"].status == RuleStatus.NOT_VERIFIED
    assert by_id["UL-R02"].status == RuleStatus.NOT_VERIFIED
    assert by_id["UL-R04"].status == RuleStatus.PENDING_PHYSICAL_VERIFICATION
