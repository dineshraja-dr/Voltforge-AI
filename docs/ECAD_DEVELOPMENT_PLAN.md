# VoltForge ECAD Development Plan

**Audit date:** 2026-11-30  
**Status:** Baseline audit and reference study complete; typed connectivity model and hypothetical two-page DOL preview implemented.  
**Scope:** Build an electrical ECAD workflow incrementally on the existing VoltForge application. This plan does not claim that current drawings are construction-ready or standards-compliant.

## 1. Baseline audit

### Existing application

- Frontend: React 18, TypeScript, Vite, Tailwind, and React Flow.
- Backend: FastAPI, Pydantic 2, SQLAlchemy, Alembic, and SQLite by default.
- Existing engineering modules cover brief parsing, specification review, calculations, selection, compatibility, rule evaluation, preliminary panel layout, reports, verification, and revisions.
- At audit time, the electrical drawing was a fixed SVG routine and UL returned an unavailable placeholder. The current hypothetical demo path now renders model-backed SVG pages; its generic symbol conventions are not standards-validated.
- The React Flow view is a separate node/edge visualization. It is not the source of the SVG's connectivity and does not provide electrical terminals or validated wires.
- Existing catalog data contains both partial manufacturer references and explicitly illustrative placeholders. It is not a verified engineering catalog.
- Existing revisions snapshot specification and selected engineering outputs; the revision diff is primarily specification-field comparison.
- The verification gate named `ready_for_human_approval` is a preliminary-review gate, not a construction-release authorization. Pending physical tests and unverified evidence must remain visible.
- The benchmark is a small synthetic suite. Its pass rate must not be presented as extraction accuracy, rule precision/recall, or validated engineering performance.

### Baseline validation

- Pre-change backend baseline: `python -m pytest tests` — 14 passed.
- Frontend: `npm run build` — passed.
- No source changes were present before this implementation. The workspace does not expose Git repository metadata, so use a separate backup/version-control checkpoint before large migrations.

## 2. Reference study

The products are workflow references only. VoltForge must not copy their source code, proprietary symbol artwork, interface assets, or protected project files.

| Reference | Public material reviewed | Workflow lessons for VoltForge |
|---|---|---|
| [QElectroTech screenshots](https://qelectrotech.org/screenshots.php) | Official screenshots and captions | Project/page navigation, searchable element library, drag/drop, visible undo history, conductor editing, and SVG/DXF/PDF output. This is the primary interaction reference. |
| [QElectroTech element collection](https://github.com/qelectrotech/qelectrotech-elements) | Official element repository landing page | A symbol library is a distinct, maintained collection; VoltForge will create or license its own symbol definitions rather than copy artwork. |
| [EPLAN Electric P8](https://www.eplan.com/us-en/products/eplan-electric-p8/) | Official product overview | Device-driven schematics, standard-symbol workflows, automatic connections/numbering/cross-references, project evaluations, and parts/wire reports. Vendor product statements are not independent performance evidence. |
| [AutoCAD Electrical workflow guide](https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Electrical/files/GUID-54861097-CA39-4D32-AB52-DCE2972D7C24.htm) | Official 2026 workflow guide | A project sequence spanning projects, drawings, schematic components, terminals, wires/numbers, cross-references, panel layouts, reports, and PDF output. Edits should preserve electrical intelligence. |
| [SOLIDWORKS Electrical](https://www.solidworks.com/domain/solidworks-electrical) | The supplied official URL timed out during retrieval | No product capabilities are asserted from this source in this audit. Revisit when the official page/help is accessible. |
| [WSCAD ELECTRIX AI](https://www.wscad.com/en/electrix/) | Official product page | AI assistance is presented as supporting engineering workflows, schematics, cabinets, BOMs, and documentation. These are vendor claims and are not used as engineering evidence. |

### Standards source boundary

The public IEC Webstore records were accessible for publication metadata and scope summaries:

- [IEC 60947-4-1](https://webstore.iec.ch/en/publication/74487)
- [IEC 60947-2](https://webstore.iec.ch/en/publication/66277)
- [IEC 60204-1](https://webstore.iec.ch/en/publication/26037)
- [IEC 61439-1](https://webstore.iec.ch/en/publication/67026)
- [IEC 60617](https://webstore.iec.ch/en/iec_catalog/product/preview/?id=L3B1Yi9wZGYvcHJldmlldy9pbmZvX2llYzYwNjE3e2VkMS4wfWIucGRm)

This study did not access the full standards or verify clauses. The IEC 60617 preview could not be retrieved. No clause references are inferred from product-page summaries. Each implemented rule must retain the rule/source/edition/applicability/input/calculation/result/evidence/limitations/review metadata requested in the project requirements; clause references remain empty until checked against lawfully available standards text.

## 3. Architecture decisions

1. **Connectivity is authoritative.** Components expose terminal IDs; electrical nets explicitly list connected terminals. Coordinates, routes, and symbol artwork are view data and cannot establish connectivity.
2. **AI is outside the electrical truth path.** AI may parse a brief or explain evidence. It may not create nets, terminals, ratings, calculations, rule results, or approval decisions without deterministic validation and provenance.
3. **Symbol profiles are explicit.** IEC and UL/NFPA-oriented renderers must be separate profiles with traceable symbol sources. A shared logical graph is allowed only where the electrical semantics are genuinely shared.
4. **Unknown means unknown.** Missing part data, terminal diagrams, rules, or site requirements must produce incomplete/review states, not guessed values or `PASS`.
5. **Editor operations are commands over a model.** Moving/rotating a component changes placement only; undo/redo and persistence operate on model commands, not screen pixels.
6. **Exports are derived outputs.** SVG and PDF must be generated from the same validated schematic model. Reports and lists must be generated from that model, not from separately maintained labels.
7. **Approval is not release.** Preliminary software review, qualified engineer approval, required physical verification, and any construction-release decision remain distinct states.

## 4. Incremental implementation roadmap

| Phase | Deliverable | Acceptance gate |
|---|---|---|
| 0. Audit and safety baseline | Inventory, reference study, current test results, scope and known limitations | Existing tests/build pass; unsupported claims and missing inputs recorded. **Complete.** |
| 1. Electrical domain model | Typed pages, component instances, terminals, nets, wire routes, junctions, placements, and connectivity report | Deterministic validation catches duplicate IDs, unknown terminals/pages, multi-net terminals, malformed nets, diagonal routes, and wire-number collisions; junction entities identify branch locations on nets. **Implemented for the demo model.** |
| 2. Symbol library and schematic renderer | Original vector primitives and deterministic orthogonal routes for separately navigable power/control pages | Hypothetical DOL SVG pages render from the connectivity model for both project-track labels. Render routes must reach every terminal. **Initial generic renderer implemented; IEC/UL symbol-profile accuracy and PDF export remain unverified/not implemented.** |
| 3. Interactive editor | Grid, pan/zoom, selection, placement, rotation, move/delete, wire creation/snapping, junctions, properties, undo/redo, and page navigation | **Initial placement-editing slice implemented:** select/move/rotate, grid snapping, pan/zoom, properties, undo/redo, persistence, and validated wire rerouting. Wire creation/editing, component add/delete, and full project-level edit history remain outstanding. |
| 4. Wire/terminal/cross-reference outputs | Deterministic wire numbers, terminal strips, contact/coil associations, page references, component/wire/terminal lists | Reports are generated from the model and reconcile to page connectivity; unresolved references are explicit. |
| 5. Evidence-backed component catalog | Versioned parts, manufacturer data, dimensions, terminal maps, ratings, source files/URLs, verification state, and revision history | No fabricated properties; selection requires applicable evidence; license and source provenance are recorded. |
| 6. Design templates | DOL first; reversing and star-delta only after reviewed reference circuits and requirements | Each topology has reviewed test fixtures, required-input checks, graph validation, and no inferred wiring from incomplete briefs. |
| 7. Engineering checks and rule governance | Calculation/rule records with applicability, required inputs, method, evidence, limitations, standards edition, and verified clause reference where available | Unknown inputs yield `UNKNOWN`/review; rule changes are versioned and impact-diffed; standards sources are auditable. |
| 8. Panel layout and documentation | Device-derived 2D placement, terminal/duct/cable documentation, BOM, reports, SVG/PDF exports | Layout uses verified component footprints and explicit clearance assumptions; output is tied to design revision and evidence. |
| 9. Verification, approval, evaluation | Separate software gates, evidence gates, physical tests, qualified approval, and construction-release controls; reviewed gold set | No approval or release bypass; benchmark metrics have defined denominators and engineer-reviewed expected results. |

## 5. Current implementation slice

Added `backend/app/engines/electrical_model.py`, `backend/app/engines/schematic_renderer.py`, and `backend/tests/test_electrical_model.py`. The design layout API persists the electrical model, connectivity report, and two model-rendered SVG pages. The frontend now supports component selection, grid-snapped move, 90-degree rotation, undo/redo, pan/zoom, and a properties inspector. Placement changes persist through the API; connected orthogonal routes are updated and the graph is revalidated before saving. Wire creation/editing, component add/delete, durable command history, standards-specific symbols, and construction exports remain unimplemented. This is still a hypothetical demonstration, not a standards-compliant or construction drawing. Component part numbers and ratings remain absent; terminal labels are generic and unverified.

### Next engineering decisions that require evidence

The selected demo control pattern is three-wire momentary START/STOP with a contactor seal-in auxiliary. The control-source voltage/type, motor ratings, actual manufacturer devices, and terminal maps remain unspecified. Before creating or releasing an actual DOL, reversing, or star-delta design, obtain:

- Motor nameplate and supply details: power, voltage, frequency, phase, full-load current, duty, and starting constraints.
- Control topology and control-source requirements, including stop/start behavior, interlocks, reset behavior, and control voltage/source.
- Installation/site inputs: available fault current, earthing, enclosure/environment, field terminals, and applicable jurisdiction/standard editions.
- Manufacturer terminal diagrams and part-specific ratings/coordination evidence for every selected device.
- Engineer-reviewed reference circuits and acceptance results for each topology and standards track.

Until these are supplied and checked, VoltForge may build editor/model functionality and clearly marked non-construction examples, but must not invent a project circuit or claim construction readiness.

## 6. Development and verification process

For each increment:

1. Inspect affected backend/frontend call sites and preserve the existing workflow.
2. Add focused tests for valid, incomplete, malformed, and boundary cases.
3. Run backend tests and the frontend production build when affected.
4. Validate that SVG/PDF and reports derive from the same model before enabling exports.
5. Record known limitations and avoid claiming untested features.
6. Keep AI disabled for deterministic test runs; make provider calls only for explicit AI functionality.
