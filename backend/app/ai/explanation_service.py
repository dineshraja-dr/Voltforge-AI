from __future__ import annotations

import json
from typing import Any, Dict

from app.ai.gemini_client import GeminiClient, GeminiUnavailableError
from app.ai.prompt_templates import EXPLANATION_SYSTEM_PROMPT
from app.ai.schemas import ExplanationResponse


def generate_engineering_explanation(
    *,
    spec_data: Dict[str, Any],
    calc_data: Dict[str, Any],
    selection_data: Dict[str, Any],
    rules_data: Dict[str, Any],
    use_ai: bool = True,
) -> ExplanationResponse:
    """
    Explain supplied calculation, catalog selection, and rule outputs.
    Uses Gemini if configured; always falls back to grounded deterministic summary.
    """
    flc = calc_data.get("summary", {}).get("reference_current_a", "N/A")
    track = spec_data.get("standards_track", {}).get("value", "IEC")
    counts = rules_data.get("status_counts", {})

    deterministic_resp = ExplanationResponse(
        summary=(
            f"Preliminary {track} DOL motor-starter engineering summary using reference current {flc} A. "
            f"Rule evaluation counts: {counts}."
        ),
        calculation_explanation=(
            f"Deterministic calculations executed by Calculation Engine v{calc_data.get('version', '1.0.0')}. "
            + "; ".join(
                f"{c.get('name')}: {c.get('output_value')} {c.get('output_unit')}"
                for c in calc_data.get("calculations", [])
                if c.get("output_value") is not None
            )
        ),
        component_explanation=(
            "Catalog-constrained selection evaluated verified/illustrative components: "
            + ", ".join(
                f"{s.get('category')}: {s.get('selected_model') or 'UNSELECTED'}"
                for s in selection_data.get("selections", [])
            )
        ),
        standards_explanation=(
            f"Evaluated {len(rules_data.get('results', []))} deterministic rules under the {track} track. "
            "Any missing field (e.g., prospective fault level or nameplate current) remains UNKNOWN or NOT_VERIFIED."
        ),
        limitations_notice=(
            "Software checks do not substitute for physical dielectric/temperature-rise/short-circuit testing "
            "or licensed engineer review and approval."
        ),
        source="deterministic",
        warnings=[],
    )

    if not use_ai:
        return deterministic_resp

    client = GeminiClient()
    if not client.is_configured:
        deterministic_resp.warnings.append(
            "Gemini API not configured; showing deterministic evidence explanation."
        )
        return deterministic_resp

    payload = {
        "specification": spec_data,
        "calculations": calc_data,
        "selection": selection_data,
        "rules": rules_data,
    }
    try:
        ai_resp = client.generate_structured(
            system_instruction=EXPLANATION_SYSTEM_PROMPT,
            user_prompt=(
                "Explain these actual VoltForge engineering outputs without inventing "
                f"any numbers, components, or clauses:\n{json.dumps(payload, default=str)[:14000]}"
            ),
            response_schema=ExplanationResponse,
        )
        ai_resp.source = "gemini_ai"
        return ai_resp
    except GeminiUnavailableError as exc:
        deterministic_resp.warnings.append(
            f"Gemini explanation unavailable ({exc}); showing deterministic summary."
        )
        return deterministic_resp
