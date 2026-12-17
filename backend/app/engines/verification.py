from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from app.engines.calculations import CalculationSuiteResult
from app.engines.compatibility import CompatibilityReport
from app.engines.layout import PanelLayoutResult
from app.engines.rule_engine import RuleEvaluationSuite, RuleStatus
from app.engines.selection import ComponentSelectionSuite
from app.schemas.specification import DesignStatus, PanelSpecification


class VerificationGate(BaseModel):
    gate_id: str
    category: str  # "software_check" | "evidence_check" | "physical_test" | "human_approval"
    name: str
    status: str  # "PASS" | "FAIL" | "UNKNOWN" | "NOT_VERIFIED" | "REVIEW_REQUIRED" | "PENDING_PHYSICAL_VERIFICATION"
    details: str


class VerificationReport(BaseModel):
    design_revision: int
    design_status: str
    gates: List[VerificationGate]
    status_counts: dict
    ready_for_human_approval: bool
    physical_tests_required: List[str]
    blocking_issues: List[str] = Field(default_factory=list)
    summary: str


def run_verification(
    *,
    spec: PanelSpecification,
    calc: Optional[CalculationSuiteResult],
    sel: Optional[ComponentSelectionSuite],
    compat: Optional[CompatibilityReport],
    rules: Optional[RuleEvaluationSuite],
    layout: Optional[PanelLayoutResult],
    design_revision: int,
    design_status: str,
    report_generated: bool = False,
) -> VerificationReport:
    """
    Comprehensive 12-gate Verification Engine.
    NEVER fabricates an overall compliance percentage score.
    Explicitly separates software verification from required physical tests and human approval.
    """
    gates: List[VerificationGate] = []
    blocking: List[str] = []

    # 1. Requirement completeness
    if spec.missing_mandatory_fields:
        gates.append(
            VerificationGate(
                gate_id="VER-01",
                category="software_check",
                name="Requirement Completeness",
                status="FAIL",
                details="Missing mandatory fields: " + ", ".join(spec.missing_mandatory_fields),
            )
        )
        blocking.append("Mandatory requirements missing.")
    elif spec.missing_recommended_fields:
        gates.append(
            VerificationGate(
                gate_id="VER-01",
                category="software_check",
                name="Requirement Completeness",
                status="REVIEW_REQUIRED",
                details="Mandatory complete; missing recommended fields: " + ", ".join(spec.missing_recommended_fields),
            )
        )
    else:
        gates.append(
            VerificationGate(
                gate_id="VER-01",
                category="software_check",
                name="Requirement Completeness",
                status="PASS",
                details="All mandatory and recommended specification fields populated.",
            )
        )

    # 2. Input validation
    if spec.validation_passed:
        gates.append(
            VerificationGate(
                gate_id="VER-02",
                category="software_check",
                name="Specification Input Validation",
                status="PASS",
                details="No blocking contradictions or out-of-scope flags.",
            )
        )
    else:
        gates.append(
            VerificationGate(
                gate_id="VER-02",
                category="software_check",
                name="Specification Input Validation",
                status="FAIL",
                details="Specification validation failed or out-of-scope.",
            )
        )
        blocking.append("Specification validation failed.")

    # 3 & 4. Calculation traceability & validity
    if calc and calc.calculations:
        gates.append(
            VerificationGate(
                gate_id="VER-03",
                category="software_check",
                name="Calculation Traceability & Validity",
                status="PASS" if not calc.warnings else "REVIEW_REQUIRED",
                details=f"{len(calc.calculations)} deterministic calculations recorded (Engine v{calc.version})."
                + (" Warnings: " + "; ".join(calc.warnings) if calc.warnings else ""),
            )
        )
    else:
        gates.append(
            VerificationGate(
                gate_id="VER-03",
                category="software_check",
                name="Calculation Traceability & Validity",
                status="UNKNOWN",
                details="Calculations have not been executed for this revision.",
            )
        )
        blocking.append("Engineering calculations not executed.")

    # 5. Catalog evidence
    if sel and sel.selections:
        missing_sel = [s.category for s in sel.selections if s.selection_status == "NO_SUITABLE_CANDIDATE"]
        illustrative_sel = [s.category for s in sel.selections if s.data_status == "illustrative_placeholder"]
        if missing_sel:
            gates.append(
                VerificationGate(
                    gate_id="VER-04",
                    category="evidence_check",
                    name="Catalog Evidence & Component Selection",
                    status="FAIL",
                    details="No suitable component for: " + ", ".join(missing_sel),
                )
            )
            blocking.append("Missing catalog selection for required categories.")
        elif illustrative_sel or any(s.missing_evidence for s in sel.selections):
            gates.append(
                VerificationGate(
                    gate_id="VER-04",
                    category="evidence_check",
                    name="Catalog Evidence & Component Selection",
                    status="NOT_VERIFIED",
                    details="Selected components include partial catalog references or illustrative placeholders; attach manufacturer datasheets.",
                )
            )
        else:
            gates.append(
                VerificationGate(
                    gate_id="VER-04",
                    category="evidence_check",
                    name="Catalog Evidence & Component Selection",
                    status="PASS",
                    details="All components backed by complete verified datasheets.",
                )
            )
    else:
        gates.append(
            VerificationGate(
                gate_id="VER-04",
                category="evidence_check",
                name="Catalog Evidence & Component Selection",
                status="UNKNOWN",
                details="Component selection has not been run.",
            )
        )
        blocking.append("Component selection not run.")

    # 6. Compatibility evidence
    if compat:
        if compat.overall_status == "INCOMPATIBLE":
            gates.append(
                VerificationGate(
                    gate_id="VER-05",
                    category="evidence_check",
                    name="Electrical & Mechanical Compatibility",
                    status="FAIL",
                    details="Incompatible component combinations detected.",
                )
            )
            blocking.append("Component compatibility failure.")
        elif compat.overall_status == "EVIDENCE_INCOMPLETE":
            gates.append(
                VerificationGate(
                    gate_id="VER-05",
                    category="evidence_check",
                    name="Electrical & Mechanical Compatibility",
                    status="NOT_VERIFIED",
                    details="Combination coordination / SCCR evidence incomplete.",
                )
            )
        else:
            gates.append(
                VerificationGate(
                    gate_id="VER-05",
                    category="evidence_check",
                    name="Electrical & Mechanical Compatibility",
                    status="PASS",
                    details="All checked compatibility pairs passed.",
                )
            )
    else:
        gates.append(
            VerificationGate(
                gate_id="VER-05",
                category="evidence_check",
                name="Electrical & Mechanical Compatibility",
                status="UNKNOWN",
                details="Compatibility check not executed.",
            )
        )

    # 7. Rule results & coverage
    if rules and rules.results:
        failed_rules = [r.rule_id for r in rules.results if r.status == RuleStatus.FAIL]
        unknown_rules = [
            r.rule_id
            for r in rules.results
            if r.status in (RuleStatus.UNKNOWN, RuleStatus.NOT_VERIFIED)
        ]
        if failed_rules:
            gates.append(
                VerificationGate(
                    gate_id="VER-06",
                    category="software_check",
                    name="Standards Rule Evaluation",
                    status="FAIL",
                    details="Failed rules: " + ", ".join(failed_rules),
                )
            )
            blocking.append("One or more deterministic standards rules failed.")
        elif unknown_rules:
            gates.append(
                VerificationGate(
                    gate_id="VER-06",
                    category="software_check",
                    name="Standards Rule Evaluation",
                    status="REVIEW_REQUIRED",
                    details="Rules requiring missing data/evidence: " + ", ".join(unknown_rules),
                )
            )
        else:
            gates.append(
                VerificationGate(
                    gate_id="VER-06",
                    category="software_check",
                    name="Standards Rule Evaluation",
                    status="PASS",
                    details="All software-evaluable rules passed.",
                )
            )
    else:
        gates.append(
            VerificationGate(
                gate_id="VER-06",
                category="software_check",
                name="Standards Rule Evaluation",
                status="UNKNOWN",
                details="Rule evaluation has not been executed.",
            )
        )
        blocking.append("Standards rule engine not executed.")

    # 8. Layout constraints
    if layout:
        layout_fails = [c.name for c in layout.constraint_checks if c.status == "FAIL"]
        if layout_fails:
            gates.append(
                VerificationGate(
                    gate_id="VER-07",
                    category="software_check",
                    name="Preliminary Panel Layout Constraints",
                    status="FAIL",
                    details="Layout clearance check failed: " + ", ".join(layout_fails),
                )
            )
            blocking.append("Panel enclosure clearance check failed.")
        else:
            gates.append(
                VerificationGate(
                    gate_id="VER-07",
                    category="software_check",
                    name="Preliminary Panel Layout Constraints",
                    status="REVIEW_REQUIRED",
                    details="Physical mounting plate dimensions fit; thermal & wire-bending clearances require engineer review.",
                )
            )
    else:
        gates.append(
            VerificationGate(
                gate_id="VER-07",
                category="software_check",
                name="Preliminary Panel Layout Constraints",
                status="UNKNOWN",
                details="Preliminary layout not yet generated.",
            )
        )

    # 9. Physical Tests Required (never marked PASS by software)
    gates.append(
        VerificationGate(
            gate_id="VER-08",
            category="physical_test",
            name="Workshop Routine & Physical Verification",
            status="PENDING_PHYSICAL_VERIFICATION",
            details="Dielectric withstand, PE continuity, mechanical operation, torque, and enclosure IP/Type inspection must be performed physically.",
        )
    )

    # 10. Report & Revision Consistency
    gates.append(
        VerificationGate(
            gate_id="VER-09",
            category="evidence_check",
            name="Report & Revision Traceability",
            status="PASS" if report_generated else "REVIEW_REQUIRED",
            details=f"Revision {design_revision} snapshot tracked."
            + ("" if report_generated else " Formal engineering report not yet exported."),
        )
    )

    # 11. Human Engineering Approval
    gates.append(
        VerificationGate(
            gate_id="VER-10",
            category="human_approval",
            name="Qualified Engineer Approval",
            status="PASS" if design_status == DesignStatus.APPROVED.value else "REVIEW_REQUIRED",
            details=(
                "Design approved by human reviewer."
                if design_status == DesignStatus.APPROVED.value
                else "Awaiting qualified electrical engineer review and sign-off."
            ),
        )
    )

    counts: dict = {}
    for g in gates:
        counts[g.status] = counts.get(g.status, 0) + 1

    ready_for_approval = len(blocking) == 0 and calc is not None and sel is not None and rules is not None and layout is not None

    return VerificationReport(
        design_revision=design_revision,
        design_status=design_status,
        gates=gates,
        status_counts=counts,
        ready_for_human_approval=ready_for_approval,
        physical_tests_required=[
            "Protective earth (PE) bonding continuity test",
            "Dielectric withstand / insulation resistance test (1000 V / 2*Ue+1000 V per applicable standard)",
            "Control sequence functional & overload trip verification",
            "Terminal torque verification & phase sequence labeling",
            "Clearance, creepage, and conductor bending-radius physical inspection",
        ],
        blocking_issues=blocking,
        summary=(
            "Preliminary software checks complete with zero blocking errors; ready for human engineering review (physical verification still mandatory)."
            if ready_for_approval
            else "Blocking issues or incomplete engineering steps prevent approval: " + "; ".join(blocking)
        ),
    )
