# Rule Lifecycle (`backend/app/engines/rule_engine.py`)

Each rule carries: `rule_id`, `rule_name`, `standard`, `edition`, `clause`, `track`, `applicability`, `inputs`, `logic`, `exceptions`, `evidence`, `test_cases`, `reviewer`, `approval_status`, `lifecycle_stage`, `version`, `source`.

## Lifecycle Stages
`Research → Interpretation → Specification → Implementation → Testing → Review → Approval → Release`

## Allowed Evaluation Statuses
- `PASS`
- `FAIL`
- `UNKNOWN` (missing mandatory/safety input such as fault level or nameplate FLC)
- `NOT_VERIFIED` (missing manufacturer coordination table, UL SCCR file, or illustrative part)
- `NOT_IMPLEMENTED` (deferred features outside DOL Phase 1 scope)
- `OUT_OF_SCOPE`
- `REVIEW_REQUIRED`
- `PENDING_PHYSICAL_VERIFICATION` (workshop dielectric, continuity, inspection gates)

Unknown conditions are **never** converted to `PASS`.

## Rule2Diff demonstration
`GET /api/v1/rule2diff/demo` re-evaluates the pinned `GOLD-IEC-003` design against its original catalog version and an isolated, synthetic catalog overlay. The overlay changes the GV2ME20 Icu value solely to demonstrate component-selection and rule-result diffs; it does not modify the canonical catalog, saved design, or rules, and must not be used as manufacturer evidence. The response includes version labels and before/after calculation, selection, and rule results.
