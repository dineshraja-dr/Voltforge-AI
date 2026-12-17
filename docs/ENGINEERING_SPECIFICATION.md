# Engineering Specification & Provenance Model

All specification fields use `TrackedField[T]` (`backend/app/schemas/specification.py`) storing:
- `value`
- `unit`
- `provenance`: `user_supplied` | `ai_extracted` | `engineer_confirmed` | `calculated` | `assumed` | `unknown`
- `confidence`
- `notes`

The Evidence Passport endpoint (`GET /api/v1/designs/{design_id}/evidence-passport`) exposes a deterministic graph of the saved brief, requirements and provenance, calculation inputs/outputs, catalog-backed component selections, rule results, layout checks, revision, and recorded engineer decision. Selecting a graph node in the workspace shows its direct supporting links and stored evidence.

## Mandatory Fields (Blocking if Missing)
- `motor_power_kw` (kW)
- `supply_voltage_v` (V, ≤ 1000 V AC)
- `phase` (`Three Phase`)
- `starting_method` (`DOL`)
- `standards_track` (`IEC` or `UL`)

## Contradiction & Ambiguity Detection
`backend/app/services/specification_manager.py` flags:
- Negative/invalid power, PF (`0.2..1.0`), efficiency (`0.3..1.0`), or fault level
- Voltage/frequency anomalies (e.g., 415 V at 60 Hz)
- IEC enclosure on UL track or UL enclosure on IEC track
- DOL starting above 55 kW warning
- Ambient > 40 °C derating alert
- Out-of-scope phases, starting methods (VFD, Star-Delta, Soft Starter), or non-induction motor types
