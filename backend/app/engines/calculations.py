from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.config import get_settings
from app.schemas.specification import PanelSpecification, ProvenanceType
from app.services.specification_manager import ensure_documented_assumptions


class CalculationInput(BaseModel):
    name: str
    value: Any
    unit: str
    provenance: str


class CalculationRecord(BaseModel):
    calc_id: str
    name: str
    inputs: List[CalculationInput]
    formula: str
    applicability: str
    output_value: Optional[float | str] = None
    output_unit: str
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    verification_method: str
    version: str
    warnings: List[str] = Field(default_factory=list)


class CalculationSuiteResult(BaseModel):
    version: str
    calculations: List[CalculationRecord]
    summary: Dict[str, Any]
    assumptions_used: List[Dict[str, Any]]
    warnings: List[str] = Field(default_factory=list)


# Preliminary copper conductor ampacity table (70°C PVC insulated, 3 loaded conductors in conduit/trunking at 40°C ambient).
# Strictly for preliminary framework sizing only; final sizing requires IEC 60364-5-52 / NEC Table 310.16 verification.
_PRELIM_CABLE_TABLE_MM2 = [
    (1.5, 13.5),
    (2.5, 18.0),
    (4.0, 24.0),
    (6.0, 31.0),
    (10.0, 42.0),
    (16.0, 56.0),
    (25.0, 73.0),
    (35.0, 89.0),
    (50.0, 108.0),
    (70.0, 136.0),
    (95.0, 164.0),
]


def _ambient_derating_factor(ambient_c: float) -> float:
    if ambient_c <= 30.0:
        return 1.00
    if ambient_c <= 35.0:
        return 0.94
    if ambient_c <= 40.0:
        return 0.87
    if ambient_c <= 45.0:
        return 0.79
    if ambient_c <= 50.0:
        return 0.71
    if ambient_c <= 55.0:
        return 0.61
    return 0.50


def run_engineering_calculations(spec: PanelSpecification) -> CalculationSuiteResult:
    """
    Deterministic engineering calculation suite for three-phase DOL induction motor starter panels.
    Never uses AI. Never confuses estimated FLC with manufacturer nameplate FLC.
    """
    settings = get_settings()
    version = settings.CALCULATION_ENGINE_VERSION

    if not spec.validation_passed:
        raise ValueError(
            "Specification failed validation or has missing mandatory fields; cannot run calculations."
        )

    power_kw = float(spec.motor_power_kw.value)  # mechanical shaft output power
    voltage_v = float(spec.supply_voltage_v.value)
    phase = spec.phase.value or "Three Phase"
    if phase != "Three Phase":
        raise ValueError(f"Unsupported phase '{phase}' for calculation engine v{version}.")

    assumptions_list = ensure_documented_assumptions(spec)
    assumed_map = {a.field: a.assumed_value for a in assumptions_list}

    pf_val = float(
        spec.power_factor.value
        if spec.power_factor.value is not None
        else assumed_map["power_factor"]
    )
    pf_prov = (
        spec.power_factor.provenance.value
        if spec.power_factor.value is not None
        else ProvenanceType.ASSUMED.value
    )

    eff_val = float(
        spec.efficiency.value
        if spec.efficiency.value is not None
        else assumed_map["efficiency"]
    )
    eff_prov = (
        spec.efficiency.provenance.value
        if spec.efficiency.value is not None
        else ProvenanceType.ASSUMED.value
    )

    freq_val = float(
        spec.frequency_hz.value
        if spec.frequency_hz.value is not None
        else assumed_map["frequency_hz"]
    )
    freq_prov = (
        spec.frequency_hz.provenance.value
        if spec.frequency_hz.value is not None
        else ProvenanceType.ASSUMED.value
    )

    ambient_val = float(
        spec.ambient_temperature_c.value
        if spec.ambient_temperature_c.value is not None
        else assumed_map["ambient_temperature_c"]
    )
    ambient_prov = (
        spec.ambient_temperature_c.provenance.value
        if spec.ambient_temperature_c.value is not None
        else ProvenanceType.ASSUMED.value
    )

    control_v = str(
        spec.control_voltage.value
        if spec.control_voltage.value is not None
        else assumed_map["control_voltage"]
    )

    records: List[CalculationRecord] = []
    suite_warnings: List[str] = []

    # 1. Electrical Input Power vs Mechanical Shaft Output Power
    elec_input_kw = round(power_kw / eff_val, 3)
    apparent_kva = round(elec_input_kw / pf_val, 3)
    records.append(
        CalculationRecord(
            calc_id="CALC-001",
            name="Electrical Input Power & Apparent Power",
            inputs=[
                CalculationInput(
                    name="P_mech (Mechanical Shaft Output Power)",
                    value=power_kw,
                    unit="kW",
                    provenance=spec.motor_power_kw.provenance.value,
                ),
                CalculationInput(
                    name="eta (Motor Efficiency)",
                    value=eff_val,
                    unit="p.u.",
                    provenance=eff_prov,
                ),
                CalculationInput(
                    name="cos(phi) (Power Factor)",
                    value=pf_val,
                    unit="p.u.",
                    provenance=pf_prov,
                ),
            ],
            formula="P_elec = P_mech / eta ; S_kva = P_elec / cos(phi)",
            applicability="Steady-state balanced three-phase induction motor at rated load.",
            output_value=elec_input_kw,
            output_unit="kW",
            assumptions=[
                "Mechanical shaft kW converted to electrical input kW using rated efficiency."
            ]
            + ([f"Efficiency assumed at {eff_val}."] if eff_prov == "assumed" else []),
            limitations=[
                "Does not account for part-load efficiency variation or voltage unbalance."
            ],
            verification_method="Dimensional check and manufacturer motor datasheet comparison.",
            version=version,
        )
    )

    # 2. Estimated Full-Load Current (Three-Phase)
    est_flc_a = round((power_kw * 1000.0) / (math.sqrt(3) * voltage_v * pf_val * eff_val), 2)
    nameplate_a = spec.motor_nameplate_current_a.value

    flc_warnings: List[str] = []
    if nameplate_a is None:
        flc_warnings.append(
            "Manufacturer nameplate current is NOT supplied; estimated FLC must NOT be treated as nameplate FLC."
        )
        suite_warnings.append(
            "Using estimated FLC for preliminary sizing only; obtain motor nameplate FLC before finalizing overload setting."
        )
        reference_current = est_flc_a
        reference_source = "calculated_estimate"
    else:
        reference_current = float(nameplate_a)
        reference_source = "nameplate_supplied"
        diff_pct = abs(nameplate_a - est_flc_a) / max(est_flc_a, 0.01) * 100.0
        if diff_pct > 20.0:
            msg = (
                f"Supplied nameplate current ({nameplate_a:.2f} A) differs from calculated estimate "
                f"({est_flc_a:.2f} A) by {diff_pct:.1f}%; verify motor kW, voltage, PF, or efficiency."
            )
            flc_warnings.append(msg)
            suite_warnings.append(msg)

    records.append(
        CalculationRecord(
            calc_id="CALC-002",
            name="Three-Phase Motor Full-Load Current Estimation",
            inputs=[
                CalculationInput(
                    name="P_mech",
                    value=power_kw,
                    unit="kW",
                    provenance=spec.motor_power_kw.provenance.value,
                ),
                CalculationInput(
                    name="V_line",
                    value=voltage_v,
                    unit="V",
                    provenance=spec.supply_voltage_v.provenance.value,
                ),
                CalculationInput(name="PF", value=pf_val, unit="p.u.", provenance=pf_prov),
                CalculationInput(name="eta", value=eff_val, unit="p.u.", provenance=eff_prov),
            ],
            formula="I_est = (P_mech * 1000) / (sqrt(3) * V_line * PF * eta)",
            applicability="Balanced three-phase AC induction motor, sinusoidal supply.",
            output_value=est_flc_a,
            output_unit="A",
            assumptions=[
                "Balanced 3-phase line-to-line RMS voltage.",
                f"Supply frequency context: {freq_val} Hz ({freq_prov}).",
            ],
            limitations=[
                "Calculated FLC is an analytical estimate; actual motor nameplate current depends on motor frame, pole count, and design."
            ],
            verification_method="Cross-check against IEC 60034 / NEMA MG-1 / motor nameplate datasheet.",
            version=version,
            warnings=flc_warnings,
        )
    )

    # 3. DOL Locked-Rotor / Starting Inrush Estimation Framework
    lrc_multiplier = 6.5
    dol_inrush_a = round(reference_current * lrc_multiplier, 1)
    records.append(
        CalculationRecord(
            calc_id="CALC-003",
            name="DOL Starting Current Estimation Framework",
            inputs=[
                CalculationInput(
                    name="I_ref (Reference Motor Current)",
                    value=reference_current,
                    unit="A",
                    provenance=reference_source,
                ),
                CalculationInput(
                    name="k_LRC (Assumed Locked-Rotor Multiplier)",
                    value=lrc_multiplier,
                    unit="x FLC",
                    provenance="assumed",
                ),
            ],
            formula="I_start_est = k_LRC * I_ref",
            applicability="Direct-On-Line (DOL) induction motor starting.",
            output_value=dol_inrush_a,
            output_unit="A",
            assumptions=[
                "Typical locked-rotor current multiplier k_LRC = 6.5x assumed (typical range 5x–8x).",
                "Does not include sub-transient asymmetric peak (typically 1.8x–2.2x RMS inrush in first half-cycle).",
            ],
            limitations=[
                "Requires motor datasheet LRC/FLC ratio and start duration (t_start) to verify magnetic trip avoidance and thermal class."
            ],
            verification_method="Compare against motor locked-rotor datasheet and MPCB magnetic trip threshold (typically 12x–14x In).",
            version=version,
            warnings=[
                "Locked-rotor multiplier is an engineering assumption; confirm actual motor LRC from datasheet."
            ],
        )
    )

    # 4. Overload Protection Sizing Framework
    ol_target_a = round(reference_current * 1.0, 2)
    ol_trip_threshold_a = round(reference_current * 1.05, 2)
    records.append(
        CalculationRecord(
            calc_id="CALC-004",
            name="Overload Protection Setting Framework",
            inputs=[
                CalculationInput(
                    name="I_ref",
                    value=reference_current,
                    unit="A",
                    provenance=reference_source,
                ),
            ],
            formula="I_setting = 1.00 * I_nameplate (IEC 60947-4-1 nominal setting basis; non-tripping 1.05 * Ie)",
            applicability="Class 10 / 10A thermal or electronic overload protection for continuous S1 duty.",
            output_value=ol_target_a,
            output_unit="A",
            assumptions=[
                "Assumes S1 continuous duty and 40°C ambient compensation unless higher ambient is specified.",
            ],
            limitations=[
                "Do NOT finalize overload relay dial setting without verified motor nameplate FLC and service factor (SF).",
                "High-inertia loads (starting > 10 s) may require Class 20 or Class 30 overload relay.",
            ],
            verification_method="Verify selected relay dial range encloses I_nameplate and check trip class against acceleration time.",
            version=version,
            warnings=[]
            if nameplate_a is not None
            else ["Overload setting target derived from estimated current; NOT verified against motor nameplate."],
        )
    )

    # 5. Short-Circuit Protection Selection Framework
    fault_ka = spec.supply_fault_level_ka.value
    min_thermal_a = round(reference_current * 1.15, 2)
    sc_warnings: List[str] = []
    if fault_ka is None:
        sc_warnings.append(
            "Prospective short-circuit current (kA) is UNKNOWN; breaking capacity (Icu / SCCR) cannot be deterministically verified."
        )
        suite_warnings.append(
            "Prospective supply fault level (kA) missing; short-circuit adequacy remains UNKNOWN."
        )

    records.append(
        CalculationRecord(
            calc_id="CALC-005",
            name="Short-Circuit Protective Device Sizing Framework",
            inputs=[
                CalculationInput(
                    name="I_ref",
                    value=reference_current,
                    unit="A",
                    provenance=reference_source,
                ),
                CalculationInput(
                    name="I_sc (Prospective Fault Level)",
                    value=fault_ka if fault_ka is not None else "UNKNOWN",
                    unit="kA",
                    provenance=spec.supply_fault_level_ka.provenance.value,
                ),
            ],
            formula="In_min >= 1.15 * I_ref ; I_mag_trip > 1.25 * I_start_est ; Icu >= I_sc",
            applicability="Preliminary MPCB / MCCB / Fuse sizing framework for DOL feeder.",
            output_value=min_thermal_a,
            output_unit="A (min continuous frame basis)",
            assumptions=[
                "Minimum 15% continuous thermal margin applied as preliminary screening criterion.",
                "Short-circuit coordination (Type 1 / Type 2) requires manufacturer-tested tables, not calculation alone.",
            ],
            limitations=[
                "Calculation alone does NOT validate Type 1 / Type 2 coordination or UL 508A SCCR.",
            ],
            verification_method="Check manufacturer breaking capacity curve and coordination tables at rated voltage and fault level.",
            version=version,
            warnings=sc_warnings,
        )
    )

    # 6. Basic Conductor-Sizing Framework
    derating = _ambient_derating_factor(ambient_val)
    required_cable_rating_a = round((reference_current * 1.25) / derating, 2)
    selected_mm2: Optional[float] = None
    selected_base_iz: Optional[float] = None
    for size_mm2, base_iz in _PRELIM_CABLE_TABLE_MM2:
        if base_iz * derating >= reference_current * 1.25:
            selected_mm2 = size_mm2
            selected_base_iz = base_iz
            break
    if selected_mm2 is None:
        selected_mm2 = _PRELIM_CABLE_TABLE_MM2[-1][0]
        selected_base_iz = _PRELIM_CABLE_TABLE_MM2[-1][1]

    records.append(
        CalculationRecord(
            calc_id="CALC-006",
            name="Preliminary Power Conductor Sizing Framework",
            inputs=[
                CalculationInput(
                    name="I_ref",
                    value=reference_current,
                    unit="A",
                    provenance=reference_source,
                ),
                CalculationInput(
                    name="T_amb (Ambient Temperature)",
                    value=ambient_val,
                    unit="°C",
                    provenance=ambient_prov,
                ),
                CalculationInput(
                    name="k_temp (Ambient Derating Factor)",
                    value=derating,
                    unit="p.u.",
                    provenance="calculated",
                ),
            ],
            formula="Iz_required >= (1.25 * I_ref) / k_temp",
            applicability="Preliminary 70°C PVC copper conductor screening (3 loaded conductors, single circuit).",
            output_value=selected_mm2,
            output_unit="mm² (preliminary)",
            assumptions=[
                "1.25x continuous branch-circuit conductor factor applied (aligned with NEC 430.22 / common IEC motor feeder practice).",
                f"Reference base table assumes single circuit at 40°C base adjusted by k_temp={derating}; grouping factor = 1.0 assumed.",
                f"Nearest preliminary copper size: {selected_mm2} mm² (base Iz={selected_base_iz} A).",
            ],
            limitations=[
                "Voltage drop (%ΔV), cable length, grouping factors, and adiabatic short-circuit withstand (I²t <= k²S²) are NOT verified here.",
            ],
            verification_method="Verify full conductor sizing per IEC 60364-5-52 or NEC Article 430 & 310 with actual cable length and installation method.",
            version=version,
        )
    )

    # 7. Control Circuit Load Calculation
    ctrl_v_num = 24.0 if "24" in control_v else (110.0 if "110" in control_v else 230.0)
    # Typical single DOL starter control load: contactor holding (~8 W/VA) + pilot lamps (~4 W) + margin (inrush ~60 VA / 30 W)
    holding_va = 15.0
    inrush_va = 65.0
    ctrl_holding_a = round(holding_va / ctrl_v_num, 2)
    ctrl_design_va = round(inrush_va * 1.25, 1)
    records.append(
        CalculationRecord(
            calc_id="CALC-007",
            name="Control Circuit Burden & Supply Sizing",
            inputs=[
                CalculationInput(
                    name="V_ctrl",
                    value=control_v,
                    unit="V",
                    provenance=spec.control_voltage.provenance.value
                    if spec.control_voltage.value
                    else ProvenanceType.ASSUMED.value,
                ),
                CalculationInput(
                    name="P_holding_est (Contactor + Pilots)",
                    value=holding_va,
                    unit="VA",
                    provenance="assumed",
                ),
                CalculationInput(
                    name="P_inrush_est (Coil Pull-In)",
                    value=inrush_va,
                    unit="VA",
                    provenance="assumed",
                ),
            ],
            formula="S_ctrl_min = 1.25 * P_inrush_est ; I_holding = P_holding_est / V_ctrl",
            applicability="Single-starter DOL control circuit (1 contactor coil + 2 pilot indicators + auxiliary contacts).",
            output_value=ctrl_design_va,
            output_unit="VA (min control supply capacity)",
            assumptions=[
                f"Estimated steady-state holding current = {ctrl_holding_a} A at {control_v}.",
                "Actual coil pull-in and holding VA must be checked against selected contactor datasheet.",
            ],
            limitations=[
                "Does not include PLC, HMI, heater, or external field solenoids unless added to design.",
            ],
            verification_method="Confirm selected power supply / control transformer VA >= sum of actual coil pull-in + steady loads.",
            version=version,
        )
    )

    return CalculationSuiteResult(
        version=version,
        calculations=records,
        summary={
            "motor_power_kw": power_kw,
            "electrical_input_kw": elec_input_kw,
            "apparent_power_kva": apparent_kva,
            "supply_voltage_v": voltage_v,
            "estimated_flc_a": est_flc_a,
            "nameplate_flc_a": nameplate_a,
            "reference_current_a": reference_current,
            "reference_current_source": reference_source,
            "estimated_dol_inrush_a": dol_inrush_a,
            "overload_setting_target_a": ol_target_a,
            "overload_non_tripping_a": ol_trip_threshold_a,
            "min_sc_device_thermal_a": min_thermal_a,
            "preliminary_cable_mm2": selected_mm2,
            "required_cable_derated_a": required_cable_rating_a,
            "ambient_derating_factor": derating,
            "control_voltage": control_v,
            "control_supply_min_va": ctrl_design_va,
            "supply_fault_level_ka": fault_ka,
        },
        assumptions_used=[a.model_dump() for a in assumptions_list],
        warnings=suite_warnings,
    )
