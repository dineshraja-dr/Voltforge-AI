# Verification Plan (`backend/app/engines/verification.py`)

VoltForge executes 10 explicit verification gates without fabricating an overall compliance percentage:
1. `VER-01`: Requirement Completeness
2. `VER-02`: Specification Input Validation
3. `VER-03`: Calculation Traceability & Validity
4. `VER-04`: Catalog Evidence & Component Selection
5. `VER-05`: Electrical & Mechanical Compatibility
6. `VER-06`: Standards Rule Evaluation
7. `VER-07`: Preliminary Panel Layout Constraints
8. `VER-08`: Workshop Routine & Physical Verification (`PENDING_PHYSICAL_VERIFICATION`)
9. `VER-09`: Report & Revision Traceability
10. `VER-10`: Qualified Engineer Approval (Human-only sign-off)

Whenever specification inputs are edited, downstream calculation, selection, compatibility, rule, layout, verification, and report snapshots are invalidated so stale verification results are never reused.
