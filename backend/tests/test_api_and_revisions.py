from __future__ import annotations

from xml.etree import ElementTree

from app.ai.schemas import GeminiExtractedBrief


def test_health_and_settings_never_expose_secret(client):
    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    assert "GEMINI_API_KEY" not in r_health.text

    r_settings = client.get("/api/v1/settings/status")
    assert r_settings.status_code == 200
    body = r_settings.json()
    assert "gemini_configured" in body
    assert "gemini_model" in body
    assert body["gemini_connection_status"] in {"not_tested", "connected", "failed"}
    assert "api_key" not in str(body).lower()


def test_gemini_connection_check_is_explicit_and_updates_backend_status(client, monkeypatch):
    from app.ai.gemini_client import GeminiClient

    calls = []

    def fake_generate_text(self, *, system_instruction, user_prompt, max_output_tokens=None):
        calls.append((system_instruction, user_prompt, max_output_tokens))
        return "OK"

    monkeypatch.setattr(GeminiClient, "is_configured", property(lambda self: True))
    monkeypatch.setattr(GeminiClient, "generate_text", fake_generate_text)

    response = client.post("/api/v1/settings/test-gemini")

    assert response.status_code == 200
    assert response.json()["status"] == "connected"
    assert len(calls) == 1
    assert calls[0][2] == 64
    status = client.get("/api/v1/settings/status").json()
    assert status["gemini_connection_status"] == "connected"
    assert status["gemini_last_checked_at"] == response.json()["checked_at"]
    assert "api_key" not in str(status).lower()


def test_gemini_connection_failure_is_reported_without_provider_details(client, monkeypatch):
    from app.ai.gemini_client import GeminiClient, GeminiUnavailableError

    def fail_generate_text(self, *, system_instruction, user_prompt, max_output_tokens=None):
        raise GeminiUnavailableError("Gemini authorization failed (HTTP 403).")

    monkeypatch.setattr(GeminiClient, "is_configured", property(lambda self: True))
    monkeypatch.setattr(GeminiClient, "generate_text", fail_generate_text)

    response = client.post("/api/v1/settings/test-gemini")

    assert response.status_code == 502
    assert "HTTP 403" in response.json()["detail"]
    status = client.get("/api/v1/settings/status").json()
    assert status["gemini_connection_status"] == "failed"


def test_end_to_end_design_workflow_and_revision_invalidation(client):
    # 1. Create design
    r = client.post(
        "/api/v1/designs",
        json={
            "title": "Pump P-101 DOL Starter",
            "brief_text": "Design a 7.5 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, 10 kA fault level, 24 V DC control, IP54 indoor, IEC.",
            "standards_track": "IEC",
        },
    )
    assert r.status_code == 201
    design_id = r.json()["id"]

    # 2. Parse brief (non-AI fallback works cleanly without API key)
    r_parse = client.post(f"/api/v1/designs/{design_id}/parse-brief", json={"prefer_ai": False})
    assert r_parse.status_code == 200
    assert r_parse.json()["audit"]["valid_for_engineering"] is True

    # 3. Calculate
    r_calc = client.post(f"/api/v1/designs/{design_id}/calculate")
    assert r_calc.status_code == 200
    assert r_calc.json()["calculations"]["summary"]["estimated_flc_a"] > 10.0

    # 4. Select components (13.64 A estimate -> GV2ME16 9-14 A)
    r_sel = client.post(f"/api/v1/designs/{design_id}/select-components")
    assert r_sel.status_code == 200
    assert r_sel.json()["selection"]["selected_components_by_id"]["MPCB"]["model"] == "GV2ME16"

    # 5. Evaluate rules
    r_rules = client.post(f"/api/v1/designs/{design_id}/evaluate-rules")
    assert r_rules.status_code == 200
    assert len(r_rules.json()["rules"]["results"]) >= 6

    # 6. Generate layout
    r_layout = client.post(f"/api/v1/designs/{design_id}/generate-layout")
    assert r_layout.status_code == 200
    layout = r_layout.json()["layout"]
    schematic = layout["schematic_svg"]
    assert "<svg" in schematic
    ElementTree.fromstring(schematic)
    assert "POWER CIRCUIT" in schematic
    assert "<polyline" in schematic
    assert layout["connectivity_report"]["valid"] is True
    assert layout["connectivity_report"]["branch_net_count"] == 2
    assert len(layout["electrical_schematic"]["pages"]) == 2
    schematic_pages = layout["schematic_pages"]
    control_svg = next(page["svg"] for page in schematic_pages if page["page_id"] == "control")
    assert "CONTROL CIRCUIT" in control_svg
    assert "F1  95-96" in control_svg
    assert "KM1  13-14" in control_svg
    assert "S1  13-14" in control_svg
    assert "<svg" in r_layout.json()["layout"]["panel_layout_svg"]

    r_move = client.put(
        f"/api/v1/designs/{design_id}/schematic/components/X0/placement",
        json={"x": 100, "y": 180, "rotation_degrees": 0},
    )
    assert r_move.status_code == 200
    moved_design = r_move.json()
    moved_layout = moved_design["layout"]
    assert moved_layout["layout_revision"] == layout["layout_revision"] + 1
    assert moved_layout["connectivity_report"]["valid"] is True
    assert moved_layout["connectivity_report"]["connected_terminal_count"] == 47
    x0_placement = next(
        item
        for item in moved_layout["electrical_schematic"]["placements"]
        if item["component_id"] == "X0"
    )
    assert x0_placement["x"] == 100
    assert moved_design["verification"] is None

    # 7. Verify
    r_ver = client.post(f"/api/v1/designs/{design_id}/verify")
    assert r_ver.status_code == 200
    assert r_ver.json()["verification"]["ready_for_human_approval"] is True

    # 8. Generate report (JSON + HTML + PDF)
    r_rep = client.post(f"/api/v1/designs/{design_id}/generate-report")
    assert r_rep.status_code == 200
    r_html = client.get(f"/api/v1/designs/{design_id}/report/html")
    assert r_html.status_code == 200 and "VoltForge Engineering Design Report" in r_html.text
    r_pdf = client.get(f"/api/v1/designs/{design_id}/report/pdf")
    assert r_pdf.status_code == 200 and r_pdf.content.startswith(b"%PDF")

    # 9. Human approval succeeds after verification
    r_app = client.post(
        f"/api/v1/designs/{design_id}/approve",
        json={"decision": "Approved", "reviewer_name": "E. Engineer", "comments": "Verified preliminary concept."},
    )
    assert r_app.status_code == 200
    assert r_app.json()["status"] == "Approved"

    # 10. Spec edit invalidates stale verification & increments revision
    r_edit = client.post(
        f"/api/v1/designs/{design_id}/validate-specification",
        json={"updates": {"motor_power_kw": 11.0}, "change_summary": "Changed motor to 11 kW"},
    )
    assert r_edit.status_code == 200
    updated_design = r_edit.json()["design"]
    assert updated_design["calculations"] is None
    assert updated_design["verification"] is None
    assert updated_design["current_revision"] > 1

    # Cannot approve with stale/missing verification
    r_app_fail = client.post(
        f"/api/v1/designs/{design_id}/approve",
        json={"decision": "Approved", "reviewer_name": "E. Engineer"},
    )
    assert r_app_fail.status_code == 400

    # History endpoint
    r_hist = client.get(f"/api/v1/designs/{design_id}/history")
    assert r_hist.status_code == 200
    assert len(r_hist.json()["revisions"]) >= 3


def test_gemini_mocked_extraction(client, monkeypatch):
    from app.ai.gemini_client import GeminiClient

    monkeypatch.setattr(GeminiClient, "is_configured", property(lambda self: True))
    schema_calls = []

    def fake_structured(self, *, system_instruction, user_prompt, response_schema):
        schema_calls.append(response_schema)
        if response_schema is GeminiExtractedBrief:
            return GeminiExtractedBrief(
                motor_power_kw=11.0,
                supply_voltage_v=415.0,
                phase="Three Phase",
                starting_method="DOL",
                standards_track="IEC",
                extraction_notes=["Mocked Gemini extraction."],
            )
        return response_schema()

    monkeypatch.setattr(GeminiClient, "generate_structured", fake_structured)

    r = client.post(
        "/api/v1/designs",
        json={"title": "Mocked AI Design", "brief_text": "11 kW 415V 3-phase DOL IEC", "standards_track": "IEC"},
    )
    design_id = r.json()["id"]
    r_parse = client.post(f"/api/v1/designs/{design_id}/parse-brief", json={"prefer_ai": True})
    assert r_parse.status_code == 200
    assert r_parse.json()["parser_meta"]["gemini_used"] is True
    assert r_parse.json()["design"]["spec"]["motor_power_kw"]["provenance"] == "ai_extracted"
    assert schema_calls == [GeminiExtractedBrief]


def test_gemini_404_reports_model_access_without_exposing_provider_body():
    from google.genai.errors import ClientError

    from app.ai.gemini_client import GeminiClient

    client = GeminiClient()
    error = ClientError(
        code=404,
        response_json={
            "error": {
                "code": 404,
                "message": "model not found; sensitive-provider-detail",
                "status": "NOT_FOUND",
            }
        },
    )

    message = str(client._provider_error(error, "structured generation"))

    assert "HTTP 404" in message
    assert client.model_name in message
    assert "sensitive-provider-detail" not in message


def test_evaluation_benchmark_endpoint(client):
    r_latest = client.get("/api/v1/evaluation/latest")
    assert r_latest.status_code == 200
    assert r_latest.json()["status"] == "NOT YET EVALUATED"

    r_run = client.post("/api/v1/evaluation/run?use_ai=false")
    assert r_run.status_code == 200
    data = r_run.json()
    assert data["cases_passed"] == data["cases_total"]
    assert data["cases_total"] >= 9
    assert data["metrics"]["requirement_extraction_accuracy"].startswith("NOT EVALUATED")
    assert data["metrics"]["compliance_precision"].startswith("NOT EVALUATED")
    assert data["metrics"]["time_saved"].startswith("NOT EVALUATED")
    assert isinstance(data["metrics"]["sizing_relative_error_percent"], float)


def test_rule2diff_demo_compares_versions_without_mutating_canonical_catalog(client):
    from app.engines.catalog import CATALOG_COMPONENTS

    component = next(c for c in CATALOG_COMPONENTS if c.model == "GV2ME20")
    original_icu = component.ratings["breaking_capacity_icu_ka_400v"]

    response = client.get("/api/v1/rule2diff/demo")

    assert response.status_code == 200
    result = response.json()
    assert result["demo_only"] is True
    assert result["historical_design_preserved"] is True
    assert result["canonical_catalog_preserved"] is True
    assert result["versions"]["before"]["catalog"] == "2026.11-v1"
    assert result["versions"]["after"]["catalog"].endswith("-demo-icu-update")
    assert result["catalog_update"]["from"] == original_icu
    assert result["catalog_update"]["to"] == 10.0
    assert result["diff"]["component_changes"][0]["from_model"] == "GV2ME20"
    assert result["diff"]["component_changes"][0]["to_model"] is None
    assert result["diff"]["calculation_changes"] == []
    assert "IEC-R04" in result["diff"]["newly_failed_rules"]
    assert component.ratings["breaking_capacity_icu_ka_400v"] == original_icu


def test_evidence_passport_links_failed_rule_to_requirement_and_component(client):
    created = client.post(
        "/api/v1/designs",
        json={
            "title": "Evidence trace test",
            "brief_text": (
                "Design a 7.5 kW 415 V three-phase DOL motor starter with 50 kA fault current under IEC."
            ),
            "standards_track": "IEC",
        },
    )
    design_id = created.json()["id"]
    assert client.post(
        f"/api/v1/designs/{design_id}/parse-brief",
        json={"prefer_ai": False},
    ).status_code == 200
    assert client.post(f"/api/v1/designs/{design_id}/calculate").status_code == 200
    assert client.post(f"/api/v1/designs/{design_id}/select-components").status_code == 200
    assert client.post(f"/api/v1/designs/{design_id}/evaluate-rules").status_code == 200

    response = client.get(f"/api/v1/designs/{design_id}/evidence-passport")

    assert response.status_code == 200
    passport = response.json()
    nodes = {node["id"]: node for node in passport["nodes"]}
    assert nodes["rule:IEC-R04"]["status"] == "FAIL"
    assert nodes["requirement:supply_fault_level_ka"]["data"]["value"] == 50.0
    assert nodes["component:MPCB"]["data"]["selection"]["selection_status"] == "NO_SUITABLE_CANDIDATE"
    rule_edges = [edge for edge in passport["edges"] if edge["source"] == "rule:IEC-R04"]
    assert {edge["target"] for edge in rule_edges} == {
        "requirement:supply_fault_level_ka",
        "component:MPCB",
    }


def test_schematic_catalog_library_adds_and_preserves_unconnected_draft_symbol(client):
    created = client.post(
        "/api/v1/designs",
        json={
            "title": "Schematic library test",
            "brief_text": (
                "Design a 7.5 kW, 415 V 50 Hz three-phase induction motor DOL starter panel, "
                "nameplate current 14.2 A, 24 V DC control, IP54 indoor enclosure, "
                "10 kA fault level, IEC standard."
            ),
            "standards_track": "IEC",
        },
    )
    design_id = created.json()["id"]
    assert client.post(
        f"/api/v1/designs/{design_id}/parse-brief",
        json={"prefer_ai": False},
    ).status_code == 200
    assert client.post(f"/api/v1/designs/{design_id}/calculate").status_code == 200
    assert client.post(f"/api/v1/designs/{design_id}/select-components").status_code == 200
    assert client.post(f"/api/v1/designs/{design_id}/generate-layout").status_code == 200

    added_response = client.post(
        f"/api/v1/designs/{design_id}/schematic/components",
        json={"catalog_component_id": "MPCB-SCH-GV2ME20", "page_id": "power"},
    )
    assert added_response.status_code == 201
    added_design = added_response.json()
    schematic = added_design["layout"]["electrical_schematic"]
    draft = next(component for component in schematic["components"] if component["id"].startswith("LIB-"))
    assert draft["part_number"] == "GV2ME20"
    assert draft["symbol_id"] == "breaker-3pole"
    assert all(not terminal["connection_required"] for terminal in draft["terminals"])
    assert added_design["layout"]["connectivity_report"]["valid"] is True

    regenerated = client.post(f"/api/v1/designs/{design_id}/generate-layout")
    assert regenerated.status_code == 200
    assert any(
        component["id"] == draft["id"]
        for component in regenerated.json()["layout"]["electrical_schematic"]["components"]
    )

    removed = client.delete(f"/api/v1/designs/{design_id}/schematic/components/{draft['id']}")
    assert removed.status_code == 200
    assert all(
        component["id"] != draft["id"]
        for component in removed.json()["layout"]["electrical_schematic"]["components"]
    )


def test_successful_gemini_request_updates_connection_status_without_live_call(monkeypatch):
    from google import genai

    from app.ai.gemini_client import GeminiClient

    class FakeModels:
        def generate_content(self, **_kwargs):
            return type("Response", (), {"text": "OK"})()

    class FakeClient:
        models = FakeModels()

        def __init__(self, **_kwargs):
            pass

    monkeypatch.setattr(GeminiClient, "is_configured", property(lambda _self: True))
    monkeypatch.setattr(genai, "Client", FakeClient)
    GeminiClient().generate_text(
        system_instruction="Connection test",
        user_prompt="Return OK",
        max_output_tokens=1,
    )

    assert GeminiClient().status_summary()["gemini_connection_status"] == "connected"
