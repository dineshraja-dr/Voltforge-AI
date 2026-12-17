from __future__ import annotations

from typing import List

from app.ai.gemini_client import GeminiClient, GeminiUnavailableError
from app.ai.prompt_templates import CLARIFICATION_SYSTEM_PROMPT
from app.ai.schemas import ClarificationQuestion, ClarificationResponse
from app.schemas.specification import PanelSpecification

FIELD_QUESTION_BANK = {
    "motor_power_kw": (
        "mandatory",
        "What is the rated mechanical shaft power of the motor (in kW)?",
        ["5.5 kW", "7.5 kW", "11 kW", "15 kW"],
        "Motor shaft power is mandatory to estimate full-load current and size power components.",
    ),
    "supply_voltage_v": (
        "mandatory",
        "What is the nominal three-phase AC supply line voltage (in V)?",
        ["400 V", "415 V", "480 V", "690 V"],
        "Supply voltage determines insulation rating, AC-3 power rating, and current calculation.",
    ),
    "phase": (
        "mandatory",
        "Confirm the supply phase configuration.",
        ["Three Phase"],
        "VoltForge Phase 1 supports three-phase AC induction motor starter panels.",
    ),
    "starting_method": (
        "mandatory",
        "Confirm the motor starting method.",
        ["DOL"],
        "VoltForge Phase 1 supports Direct-On-Line (DOL) motor starters.",
    ),
    "standards_track": (
        "mandatory",
        "Which standards track governs this panel design?",
        ["IEC", "UL"],
        "IEC (61439 / 60947) and UL (508A / NEC 430) tracks are strictly separated.",
    ),
    "supply_fault_level_ka": (
        "safety",
        "What is the prospective short-circuit fault current (kA) at the panel incoming terminals?",
        ["10 kA", "25 kA", "50 kA"],
        "Required to verify breaking capacity (Icu/Ics) and SCCR; without it, short-circuit rules remain UNKNOWN.",
    ),
    "motor_nameplate_current_a": (
        "safety",
        "Do you have the motor manufacturer's nameplate Full Load Current (FLC in A)?",
        [],
        "Overload relay setting must be verified against nameplate FLC rather than an assumed estimate.",
    ),
    "control_voltage": (
        "recommended",
        "What control circuit voltage is required for pushbuttons and contactor coil?",
        ["24 V DC", "110 V AC", "230 V AC"],
        "Determines control power supply selection and contactor coil voltage compatibility.",
    ),
    "enclosure": (
        "recommended",
        "What enclosure protection rating is required for the installation environment?",
        ["IP54", "IP65", "Type 1", "Type 12"],
        "Required to verify environmental protection compatibility with installation location.",
    ),
    "ambient_temperature_c": (
        "recommended",
        "What is the maximum expected ambient temperature (°C) around the panel?",
        ["35 °C", "40 °C", "50 °C"],
        "Ambient temperatures above 40°C require thermal derating of breakers, contactors, and conductors.",
    ),
}


def generate_clarifications(
    spec: PanelSpecification, use_ai: bool = True
) -> ClarificationResponse:
    questions: List[ClarificationQuestion] = []
    seen_fields = set()

    for field in spec.missing_mandatory_fields + spec.missing_recommended_fields:
        if field in FIELD_QUESTION_BANK and field not in seen_fields:
            seen_fields.add(field)
            priority, q_text, options, rationale = FIELD_QUESTION_BANK[field]
            questions.append(
                ClarificationQuestion(
                    field=field,
                    priority=priority,
                    question=q_text,
                    options=options,
                    rationale=rationale,
                )
            )

    for contradiction in spec.contradictions:
        questions.append(
            ClarificationQuestion(
                field=",".join(contradiction.fields),
                priority="safety" if contradiction.severity == "error" else "recommended",
                question=f"Resolve specification conflict ({contradiction.code}): {contradiction.message}",
                options=[],
                rationale="Contradictory parameters prevent deterministic verification.",
            )
        )

    if use_ai and questions:
        client = GeminiClient()
        if client.is_configured:
            try:
                ai_resp = client.generate_structured(
                    system_instruction=CLARIFICATION_SYSTEM_PROMPT,
                    user_prompt=f"Specification JSON:\n{spec.model_dump_json(indent=2)}",
                    response_schema=ClarificationResponse,
                )
                if ai_resp.questions:
                    ai_resp.source = "gemini_ai"
                    return ai_resp
            except GeminiUnavailableError:
                pass

    return ClarificationResponse(questions=questions, source="deterministic")
