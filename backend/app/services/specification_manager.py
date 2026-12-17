from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.schemas.specification import (
    AmbiguityItem,
    AssumptionItem,
    ContradictionItem,
    PanelSpecification,
    ProvenanceType,
    SpecificationAuditSummary,
    TrackedField,
)

MANDATORY_FIELDS = [
    "motor_power_kw",
    "supply_voltage_v",
    "phase",
    "starting_method",
    "standards_track",
]

RECOMMENDED_FIELDS = [
    "frequency_hz",
    "motor_type",
    "motor_nameplate_current_a",
    "power_factor",
    "efficiency",
    "installation_environment",
    "ambient_temperature_c",
    "control_voltage",
    "enclosure",
    "supply_fault_level_ka",
]

SUPPORTED_STARTING_METHODS = {"DOL", "Direct-On-Line"}
SUPPORTED_PHASES = {"Three Phase"}
SUPPORTED_MOTOR_TYPES = {"Induction Motor", "Three-Phase Induction Motor", "AC Induction"}
SUPPORTED_TRACKS = {"IEC", "UL"}


def _is_missing(tf: TrackedField[Any]) -> bool:
    return tf.value is None or tf.provenance == ProvenanceType.UNKNOWN or (
        isinstance(tf.value, str) and not tf.value.strip()
    )


def apply_field_updates(
    spec: PanelSpecification,
    updates: Dict[str, Any],
    provenance: ProvenanceType = ProvenanceType.ENGINEER_CONFIRMED,
    confirmed_by: Optional[str] = None,
) -> PanelSpecification:
    """Apply engineer or API edits onto a PanelSpecification while preserving provenance."""
    data = spec.model_dump()
    for field_name, payload in updates.items():
        if field_name not in PanelSpecification.model_fields:
            continue
        if field_name in {"engineer_confirmed", "confirmed_by"}:
            data[field_name] = payload
            continue
        current = data.get(field_name)
        if isinstance(current, dict) and "provenance" in current:
            if isinstance(payload, dict) and "value" in payload:
                val = payload.get("value")
                prov = payload.get("provenance", provenance.value)
                unit = payload.get("unit", current.get("unit"))
                notes = payload.get("notes", current.get("notes"))
            else:
                val = payload
                prov = (
                    ProvenanceType.UNKNOWN.value
                    if val is None or val == ""
                    else provenance.value
                )
                unit = current.get("unit")
                notes = current.get("notes")
            data[field_name] = {
                "value": val,
                "unit": unit,
                "provenance": prov,
                "confidence": 1.0 if val is not None else None,
                "notes": notes,
            }
    if confirmed_by:
        data["confirmed_by"] = confirmed_by
    updated = PanelSpecification.model_validate(data)
    return validate_specification(updated)


def validate_specification(spec: PanelSpecification) -> PanelSpecification:
    """
    Validate mandatory fields, contradictions, ambiguities, and supported scope.
    Does NOT silently assume missing mandatory values.
    """
    missing_mandatory: List[str] = []
    missing_recommended: List[str] = []
    contradictions: List[ContradictionItem] = []
    ambiguities: List[AmbiguityItem] = []
    out_of_scope: List[str] = []

    for f in MANDATORY_FIELDS:
        tf: TrackedField[Any] = getattr(spec, f)
        if _is_missing(tf):
            missing_mandatory.append(f)

    for f in RECOMMENDED_FIELDS:
        tf = getattr(spec, f)
        if _is_missing(tf):
            missing_recommended.append(f)

    # Numeric sanity checks
    if spec.motor_power_kw.value is not None and spec.motor_power_kw.value <= 0:
        contradictions.append(
            ContradictionItem(
                code="INVALID_POWER",
                severity="error",
                fields=["motor_power_kw"],
                message="Motor power must be greater than 0 kW.",
            )
        )
    if spec.supply_voltage_v.value is not None and (
        spec.supply_voltage_v.value <= 0 or spec.supply_voltage_v.value > 1000
    ):
        contradictions.append(
            ContradictionItem(
                code="VOLTAGE_RANGE",
                severity="error",
                fields=["supply_voltage_v"],
                message="Supply voltage must be within low-voltage scope (> 0 V and <= 1000 V AC).",
            )
        )
        if spec.supply_voltage_v.value and spec.supply_voltage_v.value > 1000:
            out_of_scope.append(
                f"Supply voltage {spec.supply_voltage_v.value} V exceeds low-voltage scope (<= 1000 V AC)."
            )

    if spec.power_factor.value is not None and not (0.2 <= spec.power_factor.value <= 1.0):
        contradictions.append(
            ContradictionItem(
                code="INVALID_PF",
                severity="error",
                fields=["power_factor"],
                message="Power factor must be between 0.20 and 1.00.",
            )
        )

    if spec.efficiency.value is not None and not (0.3 <= spec.efficiency.value <= 1.0):
        contradictions.append(
            ContradictionItem(
                code="INVALID_EFFICIENCY",
                severity="error",
                fields=["efficiency"],
                message="Efficiency must be expressed as decimal between 0.30 and 1.00.",
            )
        )

    if spec.supply_fault_level_ka.value is not None and spec.supply_fault_level_ka.value <= 0:
        contradictions.append(
            ContradictionItem(
                code="INVALID_FAULT_LEVEL",
                severity="error",
                fields=["supply_fault_level_ka"],
                message="Supply fault level must be positive (kA).",
            )
        )

    # Scope & contradiction checks
    phase_val = spec.phase.value
    if phase_val and phase_val not in SUPPORTED_PHASES:
        out_of_scope.append(
            f"Phase '{phase_val}' is outside initial supported scope (Three Phase low-voltage DOL panels only)."
        )

    start_val = spec.starting_method.value
    if start_val and start_val not in SUPPORTED_STARTING_METHODS:
        out_of_scope.append(
            f"Starting method '{start_val}' is outside initial supported scope (DOL only; Star-Delta / VFD / Soft Starter not yet implemented)."
        )

    motor_type_val = spec.motor_type.value
    if motor_type_val and motor_type_val not in SUPPORTED_MOTOR_TYPES:
        out_of_scope.append(
            f"Motor type '{motor_type_val}' is outside supported scope (three-phase AC induction motors only)."
        )

    track_val = spec.standards_track.value
    if track_val and track_val not in SUPPORTED_TRACKS:
        contradictions.append(
            ContradictionItem(
                code="INVALID_TRACK",
                severity="error",
                fields=["standards_track"],
                message="Standards track must be 'IEC' or 'UL'.",
            )
        )

    # Cross-field contradictions & warnings
    if spec.supply_voltage_v.value == 415 and spec.frequency_hz.value == 60:
        contradictions.append(
            ContradictionItem(
                code="VOLTAGE_FREQ_MISMATCH",
                severity="warning",
                fields=["supply_voltage_v", "frequency_hz"],
                message="415 V supply with 60 Hz frequency is uncommon; verify regional supply characteristics.",
            )
        )

    if track_val == "UL" and spec.enclosure.value and spec.enclosure.value.upper().startswith("IP"):
        contradictions.append(
            ContradictionItem(
                code="IEC_ENCLOSURE_ON_UL_TRACK",
                severity="warning",
                fields=["standards_track", "enclosure"],
                message="UL 508A track specifies UL/NEMA enclosure Types (e.g., Type 1, Type 12, Type 4), not IP ratings alone.",
            )
        )

    if track_val == "IEC" and spec.enclosure.value and "TYPE" in spec.enclosure.value.upper():
        contradictions.append(
            ContradictionItem(
                code="UL_ENCLOSURE_ON_IEC_TRACK",
                severity="warning",
                fields=["standards_track", "enclosure"],
                message="IEC track typically specifies IP ratings per IEC 60529 (e.g., IP54, IP65).",
            )
        )

    if (
        spec.motor_power_kw.value is not None
        and spec.motor_power_kw.value > 55.0
        and start_val in SUPPORTED_STARTING_METHODS
    ):
        contradictions.append(
            ContradictionItem(
                code="LARGE_DOL_MOTOR",
                severity="warning",
                fields=["motor_power_kw", "starting_method"],
                message="DOL starting above 55 kW may cause excessive utility/plant voltage dip; confirm utility approval or reduced-voltage starter.",
            )
        )

    if spec.ambient_temperature_c.value is not None and spec.ambient_temperature_c.value > 40.0:
        contradictions.append(
            ContradictionItem(
                code="HIGH_AMBIENT_DERATING",
                severity="warning",
                fields=["ambient_temperature_c"],
                message="Ambient temperature exceeds standard 40°C reference; component and conductor derating required.",
            )
        )

    # Ambiguity prompts for missing critical operational context
    if _is_missing(spec.control_voltage):
        ambiguities.append(
            AmbiguityItem(
                field="control_voltage",
                message="Control circuit voltage is unspecified.",
                suggested_options=["24 V DC", "110 V AC", "230 V AC"],
            )
        )
    if _is_missing(spec.supply_fault_level_ka):
        ambiguities.append(
            AmbiguityItem(
                field="supply_fault_level_ka",
                message="Prospective short-circuit fault level (kA) at panel incoming terminals is unknown; short-circuit adequacy cannot be verified.",
                suggested_options=["10 kA", "25 kA", "50 kA"],
            )
        )
    if _is_missing(spec.enclosure):
        suggested = ["IP54", "IP65", "IP42"] if track_val != "UL" else ["Type 1", "Type 12", "Type 4"]
        ambiguities.append(
            AmbiguityItem(
                field="enclosure",
                message="Enclosure ingress/environmental rating is unspecified.",
                suggested_options=suggested,
            )
        )
    if _is_missing(spec.motor_nameplate_current_a):
        ambiguities.append(
            AmbiguityItem(
                field="motor_nameplate_current_a",
                message="Manufacturer motor nameplate full-load current (FLC) is not supplied; calculations will only provide an estimate.",
                suggested_options=[],
            )
        )

    # Merge any existing ambiguities from AI parser without duplicating by field
    existing_amb_fields = {a.field for a in ambiguities}
    for old_amb in spec.ambiguities:
        if old_amb.field not in existing_amb_fields and _is_missing(getattr(spec, old_amb.field, TrackedField())):
            ambiguities.append(old_amb)

    has_blocking_errors = any(c.severity == "error" for c in contradictions)
    validation_passed = (
        len(missing_mandatory) == 0
        and not has_blocking_errors
        and len(out_of_scope) == 0
    )

    spec.missing_mandatory_fields = missing_mandatory
    spec.missing_recommended_fields = missing_recommended
    spec.contradictions = contradictions
    spec.ambiguities = ambiguities
    spec.out_of_scope_reasons = out_of_scope
    spec.validation_passed = validation_passed
    return spec


def summarize_audit(spec: PanelSpecification) -> SpecificationAuditSummary:
    if spec.out_of_scope_reasons:
        msg = "Design contains out-of-scope requirements: " + "; ".join(spec.out_of_scope_reasons)
    elif spec.missing_mandatory_fields:
        msg = (
            "Mandatory engineering requirements are missing: "
            + ", ".join(spec.missing_mandatory_fields)
            + ". Engineering selection cannot proceed until resolved."
        )
    elif any(c.severity == "error" for c in spec.contradictions):
        msg = "Blocking specification contradictions must be resolved before engineering processing."
    elif spec.missing_recommended_fields:
        msg = (
            "Mandatory requirements satisfied. Recommended inputs still missing ("
            + ", ".join(spec.missing_recommended_fields)
            + "); affected verification checks will remain UNKNOWN."
        )
    else:
        msg = "Specification validated with complete mandatory and recommended parameters."

    return SpecificationAuditSummary(
        valid_for_engineering=spec.validation_passed,
        mandatory_missing=spec.missing_mandatory_fields,
        recommended_missing=spec.missing_recommended_fields,
        contradictions=spec.contradictions,
        ambiguities=spec.ambiguities,
        out_of_scope_reasons=spec.out_of_scope_reasons,
        summary_message=msg,
    )


def ensure_documented_assumptions(spec: PanelSpecification) -> List[AssumptionItem]:
    """
    Document explicit engineering estimation assumptions for optional calculation inputs
    WITHOUT mutating user_supplied or unknown provenance on the spec itself.
    """
    assumptions: List[AssumptionItem] = []
    if _is_missing(spec.power_factor):
        assumptions.append(
            AssumptionItem(
                field="power_factor",
                assumed_value=0.85,
                unit="cos φ",
                rationale="Typical full-load power factor assumed for preliminary induction motor current estimation only.",
            )
        )
    if _is_missing(spec.efficiency):
        assumptions.append(
            AssumptionItem(
                field="efficiency",
                assumed_value=0.90,
                unit="p.u.",
                rationale="Typical IE2/IE3 induction motor efficiency assumed for preliminary current estimation only.",
            )
        )
    if _is_missing(spec.frequency_hz):
        default_freq = 60.0 if spec.standards_track.value == "UL" else 50.0
        assumptions.append(
            AssumptionItem(
                field="frequency_hz",
                assumed_value=default_freq,
                unit="Hz",
                rationale=f"Default regional frequency ({default_freq} Hz) assumed based on {spec.standards_track.value or 'IEC'} track.",
            )
        )
    if _is_missing(spec.ambient_temperature_c):
        assumptions.append(
            AssumptionItem(
                field="ambient_temperature_c",
                assumed_value=40.0,
                unit="°C",
                rationale="Standard IEC 61439 / UL 508A reference panel ambient temperature assumed pending site confirmation.",
            )
        )
    if _is_missing(spec.control_voltage):
        assumptions.append(
            AssumptionItem(
                field="control_voltage",
                assumed_value="24 V DC",
                unit="V",
                rationale="24 V DC control voltage assumed for preliminary control supply and coil matching pending confirmation.",
            )
        )
    return assumptions
