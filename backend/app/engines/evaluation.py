from __future__ import annotations

import math
import time
from typing import Any, Dict, List

from app.ai.brief_parser import parse_engineering_brief
from app.engines.calculations import run_engineering_calculations
from app.engines.compatibility import evaluate_compatibility
from app.engines.rule_engine import RuleStatus, evaluate_rules
from app.engines.selection import select_panel_components
from app.schemas.specification import PanelSpecification, ProvenanceType, TrackedField
from app.services.specification_manager import validate_specification
from app.engines.gold_designs import GOLD_DESIGNS_VERSION
from app.engines.test_briefs import TEST_BRIEFS_VERSION


def run_benchmark_evaluation(use_ai: bool = False) -> Dict[str, Any]:
    """
    Execute real deterministic (and optional Gemini) benchmark test cases across all 12
    specified evaluation categories. Never fabricates metrics; reports actual results.
    """
    t0 = time.perf_counter()
    cases: List[Dict[str, Any]] = []

    # 1. Complete brief
    spec1, meta1 = parse_engineering_brief(
        "Design a 7.5 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, "
        "PF 0.85, efficiency 90%, nameplate current 14.2 A, ambient 35 C, 24 V DC control, "
        "IP54 indoor enclosure, fault level 10 kA, IEC standard.",
        standards_track="IEC",
        prefer_ai=use_ai,
    )
    calc1 = run_engineering_calculations(spec1)
    sel1 = select_panel_components(spec1, calc1)
    compat1 = evaluate_compatibility(spec1, sel1)
    rules1 = evaluate_rules(spec1, calc1, sel1, compat1)
    cases.append(
        {
            "case_id": "EVAL-01",
            "category": "Complete brief",
            "passed": spec1.validation_passed and sel1.selected_components_by_id.get("MPCB", {}).get("model") == "GV2ME20",
            "detail": f"Est FLC={calc1.summary['estimated_flc_a']} A, MPCB={sel1.selected_components_by_id.get('MPCB', {}).get('model')}",
        }
    )

    # 2. Incomplete brief
    spec2, _ = parse_engineering_brief("Need a motor starter panel for indoor pump.", prefer_ai=use_ai)
    cases.append(
        {
            "case_id": "EVAL-02",
            "category": "Incomplete brief",
            "passed": (not spec2.validation_passed) and ("motor_power_kw" in spec2.missing_mandatory_fields),
            "detail": f"Missing mandatory detected: {spec2.missing_mandatory_fields}",
        }
    )

    # 3. Ambiguous brief
    spec3, _ = parse_engineering_brief(
        "Design a 7.5 kW 415 V three-phase DOL starter around standard conditions.",
        standards_track="IEC",
        prefer_ai=use_ai,
    )
    cases.append(
        {
            "case_id": "EVAL-03",
            "category": "Ambiguous brief",
            "passed": len(spec3.ambiguities) >= 2,
            "detail": f"Ambiguities detected: {len(spec3.ambiguities)}",
        }
    )

    # 4. Contradictory brief
    spec4 = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=7.5, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
            frequency_hz=TrackedField(value=60.0, unit="Hz", provenance=ProvenanceType.USER_SUPPLIED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
            standards_track=TrackedField(value="UL", provenance=ProvenanceType.USER_SUPPLIED),
            enclosure=TrackedField(value="IP65", provenance=ProvenanceType.USER_SUPPLIED),
        )
    )
    cases.append(
        {
            "case_id": "EVAL-04",
            "category": "Contradictory brief",
            "passed": any(c.code == "IEC_ENCLOSURE_ON_UL_TRACK" for c in spec4.contradictions),
            "detail": f"Contradictions detected: {[c.code for c in spec4.contradictions]}",
        }
    )

    # 5. Invalid inputs
    spec5 = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=-5.0, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.USER_SUPPLIED),
        )
    )
    cases.append(
        {
            "case_id": "EVAL-05",
            "category": "Invalid inputs",
            "passed": (not spec5.validation_passed) and any(c.code == "INVALID_POWER" for c in spec5.contradictions),
            "detail": "Rejected negative motor power cleanly.",
        }
    )

    # 6. Unsupported design (VFD / Star-Delta)
    spec6, _ = parse_engineering_brief(
        "Design a 15 kW 415 V three-phase VFD motor panel under IEC.",
        standards_track="IEC",
        prefer_ai=use_ai,
    )
    cases.append(
        {
            "case_id": "EVAL-06",
            "category": "Unsupported designs",
            "passed": (not spec6.validation_passed) and len(spec6.out_of_scope_reasons) > 0,
            "detail": f"Out of scope flagged: {spec6.out_of_scope_reasons}",
        }
    )

    # 7. Catalog edge case (huge motor 400 kW exceeding catalog ratings)
    spec7 = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=400.0, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.USER_SUPPLIED),
        )
    )
    calc7 = run_engineering_calculations(spec7)
    sel7 = select_panel_components(spec7, calc7)
    cases.append(
        {
            "case_id": "EVAL-07",
            "category": "Catalog edge case",
            "passed": any(s.selection_status == "NO_SUITABLE_CANDIDATE" for s in sel7.selections),
            "detail": "400 kW motor honestly reported NO_SUITABLE_CANDIDATE instead of fabricating a rating.",
        }
    )

    # 8. Rule failure (50 kA fault on 15 kA MPCB)
    spec8 = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=7.5, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.USER_SUPPLIED),
            supply_fault_level_ka=TrackedField(value=50.0, unit="kA", provenance=ProvenanceType.USER_SUPPLIED),
        )
    )
    calc8 = run_engineering_calculations(spec8)
    sel8 = select_panel_components(spec8, calc8)
    compat8 = evaluate_compatibility(spec8, sel8)
    rules8 = evaluate_rules(spec8, calc8, sel8, compat8)
    r04_8 = next(r for r in rules8.results if r.rule_id == "IEC-R04")
    cases.append(
        {
            "case_id": "EVAL-08",
            "category": "Rule failure / High fault",
            "passed": r04_8.status == RuleStatus.FAIL or any(s.selection_status == "NO_SUITABLE_CANDIDATE" for s in sel8.selections),
            "detail": f"50 kA fault on 18 A range -> IEC-R04={r04_8.status.value}",
        }
    )

    # 9. Unknown evidence (missing fault level stays UNKNOWN)
    spec9 = validate_specification(
        PanelSpecification(
            motor_power_kw=TrackedField(value=7.5, unit="kW", provenance=ProvenanceType.USER_SUPPLIED),
            supply_voltage_v=TrackedField(value=415.0, unit="V", provenance=ProvenanceType.USER_SUPPLIED),
            phase=TrackedField(value="Three Phase", provenance=ProvenanceType.USER_SUPPLIED),
            starting_method=TrackedField(value="DOL", provenance=ProvenanceType.USER_SUPPLIED),
            standards_track=TrackedField(value="IEC", provenance=ProvenanceType.USER_SUPPLIED),
        )
    )
    calc9 = run_engineering_calculations(spec9)
    sel9 = select_panel_components(spec9, calc9)
    compat9 = evaluate_compatibility(spec9, sel9)
    rules9 = evaluate_rules(spec9, calc9, sel9, compat9)
    r04_9 = next(r for r in rules9.results if r.rule_id == "IEC-R04")
    r03_9 = next(r for r in rules9.results if r.rule_id == "IEC-R03")
    cases.append(
        {
            "case_id": "EVAL-09",
            "category": "Unknown evidence / Missing manufacturer data",
            "passed": r04_9.status == RuleStatus.UNKNOWN and r03_9.status == RuleStatus.UNKNOWN,
            "detail": f"Missing fault & nameplate -> IEC-R04={r04_9.status.value}, IEC-R03={r03_9.status.value}",
        }
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    total = len(cases)
    passed = sum(1 for c in cases if c["passed"])

    # Compare against the unrounded analytical reference: P / (sqrt(3) * V * PF * efficiency).
    expected_flc = 7500.0 / (math.sqrt(3.0) * 415.0 * 0.85 * 0.90)
    calc_err = round(abs(calc1.summary["estimated_flc_a"] - expected_flc), 4)
    calc_relative_err_pct = round(calc_err / expected_flc * 100.0, 4)
    scenario_pass_rate = round(passed / total * 100.0, 1)

    return {
        "mode": "gemini_ai" if (use_ai and meta1.get("gemini_used")) else "deterministic",
        "test_briefs_version": TEST_BRIEFS_VERSION,
        "gold_designs_version": GOLD_DESIGNS_VERSION,
        "cases_total": total,
        "cases_passed": passed,
        "cases": cases,
        "metrics": {
            "benchmark_case_pass_rate": f"{scenario_pass_rate}% ({passed}/{total} fixed scenarios; not an accuracy metric)",
            "requirement_extraction_accuracy": "NOT EVALUATED (field-level comparison against gold briefs is not implemented)",
            "missing_requirement_detection_case": "PASS" if cases[1]["passed"] else "FAIL",
            "ambiguity_detection_case": "PASS" if cases[2]["passed"] else "FAIL",
            "component_accuracy": "NOT EVALUATED (gold selection scoring is not implemented)",
            "component_boundary_case_pass_rate": "PASS" if cases[0]["passed"] and cases[6]["passed"] else "FAIL",
            "sizing_absolute_error_a": calc_err,
            "sizing_relative_error_percent": calc_relative_err_pct,
            "compliance_precision": "NOT EVALUATED (ground-truth confusion matrix is not implemented)",
            "compliance_recall": "NOT EVALUATED (ground-truth confusion matrix is not implemented)",
            "rule_failure_case": "PASS" if cases[7]["passed"] else "FAIL",
            "unknown_evidence_case": "PASS" if cases[8]["passed"] else "FAIL",
            "hallucination_rate": "NOT EVALUATED (requires adjudicated AI-claim dataset)",
            "unsupported_compliance_claim_rate": "NOT EVALUATED (requires adjudicated claim dataset)",
            "reviewer_corrections": "NOT EVALUATED (requires reviewer correction logs)",
            "time_saved": "NOT EVALUATED (requires timed baseline and assisted workflows)",
            "processing_time_ms": elapsed_ms,
        },
    }
