# Deterministic Calculation Methods (`v1.0.0`)

All engineering math runs in `backend/app/engines/calculations.py`. Gemini is never used for math.

1. **CALC-001 — Electrical Input & Apparent Power**:
   - `P_elec = P_mech / eta` ; `S_kva = P_elec / PF`
   - Distinguishes mechanical shaft kW from electrical input kW.
2. **CALC-002 — Three-Phase Full-Load Current Estimate**:
   - `I_est = (P_mech * 1000) / (sqrt(3) * V_line * PF * eta)`
   - Explicitly kept distinct from manufacturer nameplate FLC; flags > 20% divergence.
3. **CALC-003 — DOL Starting Inrush Framework**:
   - `I_start_est = 6.5 * I_ref` (assumed LRC multiplier; warns to verify motor datasheet).
4. **CALC-004 — Overload Protection Setting Framework**:
   - Nominal setting basis `1.00 * I_ref`; requires nameplate FLC before final dial setting.
5. **CALC-005 — Short-Circuit Device Sizing Framework**:
   - Screening thermal basis `>= 1.15 * I_ref` and `Icu >= I_sc` when `supply_fault_level_ka` is known.
6. **CALC-006 — Preliminary Conductor Sizing Framework**:
   - `Iz_required >= (1.25 * I_ref) / k_temp` against 70°C PVC copper table with ambient derating `k_temp`. Voltage drop and adiabatic `I²t` require separate project cable-run checks.
7. **CALC-007 — Control Circuit Burden**:
   - `S_ctrl_min = 1.25 * P_inrush_est` (65 VA assumed baseline).
