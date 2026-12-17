# Local Testing Guide

## Automated Backend Suite (Pytest)
```powershell
cd d:\AI\Project\Voltforge\backend
.\.venv\Scripts\pytest.exe tests -v
```
Covers:
- `tests/test_calculations.py`: 3-phase FLC, shaft vs input kW, nameplate distinction, ambient derating, missing mandatory blocking.
- `tests/test_catalog_and_selection.py`: Catalog filtering, 7.5 kW 415 V selection + rejected candidates, 400 kW non-fabrication.
- `tests/test_rules_and_compatibility.py`: `UNKNOWN` fault level preservation, IEC vs UL rule separation, physical verification gates.
- `tests/test_electrical_model.py`: model connectivity, branch junctions, route-terminal alignment, orthogonal routes, and both track-label SVG demos.
- `tests/test_api_and_revisions.py`: Secret non-exposure, full workflow API -> PDF/HTML export -> human approval gate -> revision invalidation -> mocked Gemini extraction -> benchmark run.

## Frontend Build Verification
```powershell
cd d:\AI\Project\Voltforge\frontend
npm run build
```

## Local End-to-End Checklist
1. Verify `GET http://127.0.0.1:8000/api/v1/health` returns `status: "ok"`.
2. Verify `http://127.0.0.1:8000/docs` loads Swagger UI.
3. Open `http://localhost:5173`, inspect **Settings**, and click **Test Gemini Connection** only when you want to send one quota-consuming request. Verify the app shows the returned connection status; loading the app itself does not call Gemini.
4. Create a design in **New Design**, parse brief, review/confirm specification in **Design Workspace**, run the pipeline, and open **Panel Layout**. Select and drag a symbol, rotate it, then use undo/redo; confirm the save message and unchanged connectivity counts. Switch power/control pages and download SVGs. This editor slice supports placement edits only; it is not construction documentation.
5. Inspect **Verification**, **Reports** (HTML & PDF), **Evaluation**, and **Revision History**.
