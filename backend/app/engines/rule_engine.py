from __future__ import annotations

from enum import Enum
from typing import Any, Callable, Dict, List

from pydantic import BaseModel, Field

from app.config import get_settings
from app.engines.calculations import CalculationSuiteResult
from app.engines.compatibility import CompatibilityReport
from app.engines.selection import ComponentSelectionSuite
from app.schemas.specification import PanelSpecification


class RuleStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    NOT_VERIFIED = "NOT_VERIFIED"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    PENDING_PHYSICAL_VERIFICATION = "PENDING_PHYSICAL_VERIFICATION"


class RuleLifecycleStage(str, Enum):
    RESEARCH = "Research"
    INTERPRETATION = "Interpretation"
    SPECIFICATION = "Specification"
    IMPLEMENTATION = "Implementation"
    TESTING = "Testing"
    REVIEW = "Review"
    APPROVAL = "Approval"
    RELEASE = "Release"


class RuleDefinition(BaseModel):
    rule_id: str
    rule_name: str
    standard: str
    edition: str
    clause: str
    track: str  # "IEC" | "UL" | "BOTH"
    applicability: str
    inputs: List[str]
    logic: str
    exceptions: str
    evidence: str
    test_cases: List[str]
    reviewer: str
    approval_status: str
    lifecycle_stage: RuleLifecycleStage
    version: str
    source: str


class RuleEvaluationResult(BaseModel):
    rule_id: str
    rule_name: str
    standard: str
    clause: str
    status: RuleStatus
    evidence_summary: str
    remediation: str = ""
    version: str


class RuleEvaluationSuite(BaseModel):
    ruleset_version: str
    standards_track: str
    results: List[RuleEvaluationResult]
    status_counts: Dict[str, int]


def _ctx(
    spec: PanelSpecification,
    calc: CalculationSuiteResult,
    sel: ComponentSelectionSuite,
    compat: CompatibilityReport,
) -> Dict[str, Any]:
    return {"spec": spec, "calc": calc, "sel": sel, "compat": compat}


def _eval_iec_voltage_isolation(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    spec: PanelSpecification = ctx["spec"]
    sel: ComponentSelectionSuite = ctx["sel"]
    disc = sel.selected_components_by_id.get("Disconnect Switch")
    if not disc:
        return RuleStatus.FAIL, "No main disconnect switch selected.", "Select a rated IEC 60947-3 disconnect switch."
    v_supply = float(spec.supply_voltage_v.value or 0)
    v_disc = float(disc["ratings"].get("rated_voltage_v", 0))
    lockable = bool(disc["electrical_attributes"].get("lockable_off", False))
    if v_disc >= v_supply and lockable:
        return (
            RuleStatus.PASS,
            f"Disconnect {disc['model']} rated {v_disc} V >= {v_supply} V with padlockable OFF handle.",
            "",
        )
    return RuleStatus.FAIL, "Disconnect rating or lockable OFF requirement not met.", "Select compliant disconnect."


def _eval_contactor_ac3(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    calc: CalculationSuiteResult = ctx["calc"]
    sel: ComponentSelectionSuite = ctx["sel"]
    cont = sel.selected_components_by_id.get("Contactor")
    if not cont:
        return RuleStatus.FAIL, "No AC-3 contactor selected.", "Select contactor with AC-3 rating >= reference current."
    ref_a = float(calc.summary["reference_current_a"])
    ac3_a = float(cont["ratings"].get("rated_current_ac3_a", 0))
    if ac3_a >= ref_a:
        return (
            RuleStatus.PASS,
            f"Contactor {cont['model']} AC-3 rating ({ac3_a} A) >= motor current ({ref_a} A).",
            "",
        )
    return RuleStatus.FAIL, f"Contactor AC-3 ({ac3_a} A) < motor current ({ref_a} A).", "Upsize contactor."


def _eval_overload_nameplate_basis(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    spec: PanelSpecification = ctx["spec"]
    sel: ComponentSelectionSuite = ctx["sel"]
    olr = sel.selected_components_by_id.get("Overload Relay")
    if not olr:
        return RuleStatus.FAIL, "No overload relay selected.", "Select overload relay enclosing motor FLC."
    if spec.motor_nameplate_current_a.value is None:
        return (
            RuleStatus.UNKNOWN,
            f"Overload relay {olr['model']} selected using estimated FLC only; motor nameplate FLC is UNKNOWN.",
            "Obtain motor manufacturer nameplate current (A) before finalizing overload setting.",
        )
    flc = float(spec.motor_nameplate_current_a.value)
    cmin = float(olr["ratings"].get("current_min_a", 0))
    cmax = float(olr["ratings"].get("current_max_a", 0))
    if cmin <= flc <= cmax:
        return (
            RuleStatus.PASS,
            f"Overload relay {olr['model']} range ({cmin}-{cmax} A) encloses nameplate FLC ({flc} A).",
            "",
        )
    return RuleStatus.FAIL, f"Nameplate FLC {flc} A outside relay range {cmin}-{cmax} A.", "Re-select overload relay."


def _eval_short_circuit_breaking(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    spec: PanelSpecification = ctx["spec"]
    sel: ComponentSelectionSuite = ctx["sel"]
    mpcb = sel.selected_components_by_id.get("MPCB")
    fault_ka = spec.supply_fault_level_ka.value
    if fault_ka is None:
        return (
            RuleStatus.UNKNOWN,
            "Prospective short-circuit fault level (kA) is UNKNOWN; breaking capacity adequacy cannot be evaluated.",
            "Supply site prospective fault current (kA) at panel incoming terminals.",
        )
    if not mpcb:
        return RuleStatus.FAIL, "No MPCB selected for short-circuit protection.", "Select MPCB with Icu >= site fault level."
    icu = mpcb["ratings"].get("breaking_capacity_icu_ka_400v")
    if icu is None:
        return RuleStatus.NOT_VERIFIED, "Catalog record lacks breaking capacity rating.", "Verify datasheet Icu."
    if float(icu) >= float(fault_ka):
        return (
            RuleStatus.PASS,
            f"MPCB {mpcb['model']} catalog Icu ({icu} kA) >= site fault level ({fault_ka} kA).",
            "",
        )
    return (
        RuleStatus.FAIL,
        f"MPCB {mpcb['model']} Icu ({icu} kA) < site fault level ({fault_ka} kA).",
        "Select higher breaking capacity breaker or current-limiting backup protection.",
    )


def _eval_coordination_type(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    return (
        RuleStatus.NOT_VERIFIED,
        "IEC 60947-4-1 Type 1 / Type 2 short-circuit coordination requires manufacturer-tested combination tables not embedded in local catalog.",
        "Attach manufacturer coordination table for the exact MPCB + Contactor pair.",
    )


def _eval_control_voltage_match(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    spec: PanelSpecification = ctx["spec"]
    compat: CompatibilityReport = ctx["compat"]
    if spec.control_voltage.value is None:
        return (
            RuleStatus.REVIEW_REQUIRED,
            "Control voltage was assumed as 24 V DC because it was not specified in brief.",
            "Confirm required control circuit voltage (24 V DC / 110 V AC / 230 V AC).",
        )
    c3 = next((c for c in compat.checks if c.check_id == "COMPAT-003"), None)
    if c3 and c3.status == "PASS":
        return RuleStatus.PASS, c3.explanation, ""
    return RuleStatus.FAIL, c3.explanation if c3 else "Control compatibility check failed.", "Align supply and coil voltage."


def _eval_ambient_derating(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    spec: PanelSpecification = ctx["spec"]
    amb = spec.ambient_temperature_c.value
    if amb is None:
        return (
            RuleStatus.UNKNOWN,
            "Site ambient temperature is UNKNOWN (40°C assumed for preliminary calculation only).",
            "Confirm panel ambient temperature.",
        )
    if amb <= 40.0:
        return RuleStatus.PASS, f"Ambient temperature {amb}°C <= 40°C standard reference.", ""
    return (
        RuleStatus.REVIEW_REQUIRED,
        f"Ambient temperature {amb}°C > 40°C; component thermal derating curves must be verified with manufacturer.",
        "Verify breaker, contactor, and enclosure internal temperature rise at elevated ambient.",
    )


def _eval_iec_assembly_physical(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    return (
        RuleStatus.PENDING_PHYSICAL_VERIFICATION,
        "IEC 61439-1 routine & design verification (dielectric test, protective earth continuity, clearance/creepage, temperature rise) cannot be completed by software.",
        "Perform physical assembly inspection and routine tests per IEC 61439-1.",
    )


def _eval_ul_sccr(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    spec: PanelSpecification = ctx["spec"]
    if spec.supply_fault_level_ka.value is None:
        return (
            RuleStatus.UNKNOWN,
            "Available fault current (kA) at installation is UNKNOWN; UL 508A Supplement SB SCCR adequacy cannot be established.",
            "Provide available fault current and verify UL 508A SB component/combination SCCR.",
        )
    return (
        RuleStatus.NOT_VERIFIED,
        "UL 508A Supplement SB panel SCCR cannot be verified because UL combination SCCR files are not attached to catalog records.",
        "Obtain UL Listed combination SCCR documentation for all power circuit components.",
    )


def _eval_ul_component_listing(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    sel: ComponentSelectionSuite = ctx["sel"]
    unverified = [
        f"{s.category} ({s.selected_model or 'none'})"
        for s in sel.selections
        if any("UL" in m or "ILLUSTRATIVE" in m for m in s.missing_evidence)
    ]
    if unverified:
        return (
            RuleStatus.NOT_VERIFIED,
            "One or more selected components lack verified UL listing/file evidence: " + ", ".join(unverified),
            "Replace illustrative items and verify UL file numbers per UL 508A Supplement SA.",
        )
    return RuleStatus.PASS, "All selected components have catalog UL reference metadata.", ""


def _eval_ul_enclosure_type(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    spec: PanelSpecification = ctx["spec"]
    sel: ComponentSelectionSuite = ctx["sel"]
    enc = sel.selected_components_by_id.get("Enclosure")
    if spec.enclosure.value is None:
        return (
            RuleStatus.UNKNOWN,
            "UL/NEMA enclosure Type is unspecified.",
            "Specify UL Type 1, Type 12, or Type 4 based on installation environment.",
        )
    if enc and "ILLUSTRATIVE" in str(enc.get("verification_status", "")):
        return (
            RuleStatus.NOT_VERIFIED,
            f"Selected enclosure {enc['model']} is an illustrative placeholder.",
            "Select a UL 508A / UL 50E listed enclosure.",
        )
    if enc and "TYPE" in str(enc.get("ratings", {}).get("ul_type", "")).upper():
        return (
            RuleStatus.REVIEW_REQUIRED,
            f"Enclosure {enc['model']} lists '{enc['ratings'].get('ul_type')}'; verify gasket/kit UL nameplate.",
            "Confirm UL Type marking on purchased enclosure.",
        )
    return RuleStatus.FAIL, "Selected enclosure does not satisfy UL Type requirement.", "Select UL Type rated enclosure."


def _eval_ul_panel_inspection(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    return (
        RuleStatus.PENDING_PHYSICAL_VERIFICATION,
        "UL 508A physical spacing, conductor bending space, torque, dielectric withstand, and nameplate marking require panel shop inspection.",
        "Complete UL 508A shop inspection checklist.",
    )


def _eval_out_of_scope_placeholder(ctx: Dict[str, Any]) -> tuple[RuleStatus, str, str]:
    return (
        RuleStatus.NOT_IMPLEMENTED,
        "Harmonic / VFD / Star-Delta transition timing rules are not implemented in Phase 1 (DOL only).",
        "Scope restricted to DOL three-phase induction motor starters.",
    )


RULE_CATALOG: List[tuple[RuleDefinition, Callable[[Dict[str, Any]], tuple[RuleStatus, str, str]]]] = [
    (
        RuleDefinition(
            rule_id="IEC-R01",
            rule_name="Main Disconnecting & Isolation Means",
            standard="IEC 60947-3 / IEC 60204-1",
            edition="IEC 60947-3 Ed 4.0",
            clause="Isolating function & lockable OFF means (reference scope)",
            track="IEC",
            applicability="All IEC LV motor-starter panels.",
            inputs=["supply_voltage_v", "selected_disconnect_switch"],
            logic="Disconnect rated voltage >= supply voltage AND padlockable OFF capability.",
            exceptions="Plug/socket supply <= 16 A (not applicable to industrial starter panel).",
            evidence="Selected disconnect catalog ratings.",
            test_cases=["415V with 690V lockable disconnect -> PASS", "No disconnect -> FAIL"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved for Preliminary Software Screening",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Deterministic Rule Spec v1",
        ),
        _eval_iec_voltage_isolation,
    ),
    (
        RuleDefinition(
            rule_id="IEC-R02",
            rule_name="Contactor AC-3 Utilization Rating",
            standard="IEC 60947-4-1",
            edition="Ed 4.1",
            clause="AC-3 motor switching duty (reference scope)",
            track="IEC",
            applicability="Three-phase AC induction motor DOL starters.",
            inputs=["reference_current_a", "selected_contactor"],
            logic="Contactor Ie (AC-3) >= reference motor current.",
            exceptions="Heavy inching/plugging (AC-4) is out of scope.",
            evidence="Contactor catalog AC-3 rating vs reference current.",
            test_cases=["14.2 A motor with 18 A AC-3 contactor -> PASS", "18 A motor with 9 A contactor -> FAIL"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved for Preliminary Software Screening",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Deterministic Rule Spec v1",
        ),
        _eval_contactor_ac3,
    ),
    (
        RuleDefinition(
            rule_id="IEC-R03",
            rule_name="Overload Relay Setting Range & Nameplate Basis",
            standard="IEC 60947-4-1",
            edition="Ed 4.1",
            clause="Overload relay setting against motor rated current",
            track="IEC",
            applicability="All DOL motor feeders.",
            inputs=["motor_nameplate_current_a", "selected_overload_relay"],
            logic="If nameplate FLC unknown -> UNKNOWN; else relay [min, max] encloses nameplate FLC.",
            exceptions="None.",
            evidence="Nameplate FLC provenance & overload relay setting range.",
            test_cases=["Missing nameplate -> UNKNOWN", "Nameplate 14.5 A in 12-18 A -> PASS"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved for Preliminary Software Screening",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Deterministic Rule Spec v1",
        ),
        _eval_overload_nameplate_basis,
    ),
    (
        RuleDefinition(
            rule_id="IEC-R04",
            rule_name="Short-Circuit Breaking Capacity (Icu >= Isc)",
            standard="IEC 60947-2",
            edition="Ed 5.1",
            clause="Rated ultimate short-circuit breaking capacity",
            track="IEC",
            applicability="All panels connected to LV distribution supply.",
            inputs=["supply_fault_level_ka", "selected_mpcb"],
            logic="If fault level unknown -> UNKNOWN; else MPCB Icu >= fault_ka.",
            exceptions="Backup fuse coordination (not modeled in Phase 1).",
            evidence="Site fault level input & catalog Icu.",
            test_cases=["Fault unknown -> UNKNOWN", "Fault 50 kA & Icu 15 kA -> FAIL"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved for Preliminary Software Screening",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Deterministic Rule Spec v1",
        ),
        _eval_short_circuit_breaking,
    ),
    (
        RuleDefinition(
            rule_id="IEC-R05",
            rule_name="Short-Circuit Type 1 / Type 2 Coordination",
            standard="IEC 60947-4-1",
            edition="Ed 4.1",
            clause="Coordination with short-circuit protective devices",
            track="IEC",
            applicability="MPCB + Contactor + Overload combinations.",
            inputs=["selected_mpcb", "selected_contactor"],
            logic="Requires verified manufacturer coordination chart; otherwise NOT_VERIFIED.",
            exceptions="None.",
            evidence="Manufacturer coordination table (not embedded).",
            test_cases=["Always NOT_VERIFIED until table attached"],
            reviewer="VoltForge Lead Architect",
            approval_status="Review Required",
            lifecycle_stage=RuleLifecycleStage.IMPLEMENTATION,
            version="1.0.0",
            source="VoltForge Safety Policy",
        ),
        _eval_coordination_type,
    ),
    (
        RuleDefinition(
            rule_id="GEN-R06",
            rule_name="Control Supply & Coil Voltage Compatibility",
            standard="IEC 60947-4-1 / UL 508A",
            edition="Current reference",
            clause="Control circuit voltage alignment",
            track="BOTH",
            applicability="All DOL starter control circuits.",
            inputs=["control_voltage", "compatibility_check_003"],
            logic="If control voltage assumed -> REVIEW_REQUIRED; else verify supply == coil.",
            exceptions="None.",
            evidence="Compatibility Engine COMPAT-003.",
            test_cases=["24 V DC supply + 24 V DC coil -> PASS"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved for Preliminary Software Screening",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Deterministic Rule Spec v1",
        ),
        _eval_control_voltage_match,
    ),
    (
        RuleDefinition(
            rule_id="GEN-R07",
            rule_name="Ambient Temperature & Derating Check",
            standard="IEC 61439-1 / UL 508A",
            edition="Current reference",
            clause="Normal service ambient condition (<= 40°C reference)",
            track="BOTH",
            applicability="All panels.",
            inputs=["ambient_temperature_c"],
            logic="Unknown -> UNKNOWN; <= 40°C -> PASS; > 40°C -> REVIEW_REQUIRED.",
            exceptions="None.",
            evidence="Specification ambient temperature.",
            test_cases=["45°C -> REVIEW_REQUIRED", "Missing -> UNKNOWN"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved for Preliminary Software Screening",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Deterministic Rule Spec v1",
        ),
        _eval_ambient_derating,
    ),
    (
        RuleDefinition(
            rule_id="IEC-R08",
            rule_name="Assembly Routine & Design Physical Verification",
            standard="IEC 61439-1 / IEC 61439-2",
            edition="Ed 3.0",
            clause="Design verification & routine tests",
            track="IEC",
            applicability="All finished IEC assemblies.",
            inputs=["physical_test_records"],
            logic="Always PENDING_PHYSICAL_VERIFICATION in software.",
            exceptions="None.",
            evidence="Workshop test certificates required.",
            test_cases=["Software run -> PENDING_PHYSICAL_VERIFICATION"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved Safety Gate",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Safety Policy",
        ),
        _eval_iec_assembly_physical,
    ),
    (
        RuleDefinition(
            rule_id="UL-R01",
            rule_name="UL 508A Supplement SB Panel SCCR Determination",
            standard="UL 508A Supplement SB",
            edition="3rd Edition",
            clause="Supplement SB SCCR determination",
            track="UL",
            applicability="All UL 508A industrial control panels.",
            inputs=["supply_fault_level_ka", "component_ul_sccr"],
            logic="Missing fault level -> UNKNOWN; missing UL combination SCCR files -> NOT_VERIFIED.",
            exceptions="None.",
            evidence="UL combination SCCR tables.",
            test_cases=["Missing fault -> UNKNOWN", "With fault -> NOT_VERIFIED without UL file"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved Safety Gate",
            lifecycle_stage=RuleLifecycleStage.IMPLEMENTATION,
            version="1.0.0",
            source="VoltForge Safety Policy",
        ),
        _eval_ul_sccr,
    ),
    (
        RuleDefinition(
            rule_id="UL-R02",
            rule_name="UL 508A Supplement SA Component Listing Evidence",
            standard="UL 508A Supplement SA",
            edition="3rd Edition",
            clause="Supplement SA component acceptability",
            track="UL",
            applicability="All UL 508A panels.",
            inputs=["selected_components"],
            logic="Flags NOT_VERIFIED if any component lacks UL file evidence or is illustrative.",
            exceptions="None.",
            evidence="Component catalog UL evidence records.",
            test_cases=["Illustrative control breaker -> NOT_VERIFIED"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved for Preliminary Software Screening",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Deterministic Rule Spec v1",
        ),
        _eval_ul_component_listing,
    ),
    (
        RuleDefinition(
            rule_id="UL-R03",
            rule_name="UL Enclosure Environmental Type Verification",
            standard="UL 508A / UL 50E",
            edition="Current reference",
            clause="Enclosure environmental rating",
            track="UL",
            applicability="All UL 508A panels.",
            inputs=["enclosure", "selected_enclosure"],
            logic="Checks UL Type specification & catalog evidence.",
            exceptions="None.",
            evidence="Enclosure specification & catalog UL Type.",
            test_cases=["Unspecified -> UNKNOWN", "Illustrative -> NOT_VERIFIED"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved for Preliminary Software Screening",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Deterministic Rule Spec v1",
        ),
        _eval_ul_enclosure_type,
    ),
    (
        RuleDefinition(
            rule_id="UL-R04",
            rule_name="UL 508A Physical Shop Inspection & Markings",
            standard="UL 508A",
            edition="3rd Edition",
            clause="Spacing, wiring, dielectric & nameplate marking",
            track="UL",
            applicability="All UL 508A panels.",
            inputs=["shop_inspection"],
            logic="Always PENDING_PHYSICAL_VERIFICATION in software.",
            exceptions="None.",
            evidence="Panel shop inspection sign-off.",
            test_cases=["Software run -> PENDING_PHYSICAL_VERIFICATION"],
            reviewer="VoltForge Lead Architect",
            approval_status="Approved Safety Gate",
            lifecycle_stage=RuleLifecycleStage.RELEASE,
            version="1.0.0",
            source="VoltForge Safety Policy",
        ),
        _eval_ul_panel_inspection,
    ),
    (
        RuleDefinition(
            rule_id="GEN-R09",
            rule_name="Reduced-Voltage / VFD Transition Rule (Deferred)",
            standard="IEC 60947-4-1 / UL 508A",
            edition="N/A",
            clause="Not implemented in Phase 1",
            track="BOTH",
            applicability="Star-Delta / Soft-Starter / VFD panels (out of initial scope).",
            inputs=["starting_method"],
            logic="Deferred to future release.",
            exceptions="None.",
            evidence="N/A",
            test_cases=[],
            reviewer="VoltForge Lead Architect",
            approval_status="Draft",
            lifecycle_stage=RuleLifecycleStage.SPECIFICATION,
            version="1.0.0",
            source="VoltForge Scope Roadmap",
        ),
        _eval_out_of_scope_placeholder,
    ),
]


def get_rules_catalog(track: str | None = None) -> Dict[str, Any]:
    settings = get_settings()
    defs = [r for r, _ in RULE_CATALOG]
    if track:
        defs = [r for r in defs if r.track in (track.upper(), "BOTH")]
    return {
        "ruleset_version": settings.RULESET_VERSION,
        "total": len(defs),
        "rules": [r.model_dump() for r in defs],
    }


def evaluate_rules(
    spec: PanelSpecification,
    calc: CalculationSuiteResult,
    sel: ComponentSelectionSuite,
    compat: CompatibilityReport,
    *,
    ruleset_version_override: str | None = None,
    rule_overrides: Dict[str, Callable[[Dict[str, Any]], tuple[RuleStatus, str, str]]] | None = None,
    rule_def_overrides: Dict[str, RuleDefinition] | None = None,
    extra_rules: List[tuple[RuleDefinition, Callable[[Dict[str, Any]], tuple[RuleStatus, str, str]]]] | None = None,
) -> RuleEvaluationSuite:
    settings = get_settings()
    ruleset_version = ruleset_version_override or settings.RULESET_VERSION
    track = spec.standards_track.value or "IEC"
    context = _ctx(spec, calc, sel, compat)

    results: List[RuleEvaluationResult] = []
    counts: Dict[str, int] = {s.value: 0 for s in RuleStatus}

    catalog_pairs = list(RULE_CATALOG)
    if extra_rules:
        catalog_pairs.extend(extra_rules)

    for rule_def, eval_fn in catalog_pairs:
        active_def = (rule_def_overrides or {}).get(rule_def.rule_id, rule_def)
        active_fn = (rule_overrides or {}).get(rule_def.rule_id, eval_fn)
        if active_def.track not in (track, "BOTH"):
            continue
        status, ev_summary, remediation = active_fn(context)
        counts[status.value] = counts.get(status.value, 0) + 1
        results.append(
            RuleEvaluationResult(
                rule_id=active_def.rule_id,
                rule_name=active_def.rule_name,
                standard=active_def.standard,
                clause=active_def.clause,
                status=status,
                evidence_summary=ev_summary,
                remediation=remediation,
                version=active_def.version,
            )
        )

    return RuleEvaluationSuite(
        ruleset_version=ruleset_version,
        standards_track=track,
        results=results,
        status_counts=counts,
    )
