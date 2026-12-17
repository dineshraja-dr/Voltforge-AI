from __future__ import annotations

import re
from typing import List, Optional, Tuple

from app.ai.gemini_client import GeminiClient, GeminiUnavailableError
from app.ai.prompt_templates import BRIEF_EXTRACTION_SYSTEM_PROMPT
from app.ai.schemas import GeminiExtractedBrief
from app.schemas.specification import (
    AmbiguityItem,
    PanelSpecification,
    ProvenanceType,
    TrackedField,
)
from app.services.specification_manager import validate_specification


def _deterministic_extract_brief(
    brief_text: str, default_track: Optional[str] = None
) -> GeminiExtractedBrief:
    """
    Conservative regex/keyword fallback used ONLY when Gemini is unavailable.
    Never guesses unstated parameters.
    """
    text = brief_text or ""
    lower = text.lower()
    notes: List[str] = ["Parsed using deterministic non-AI fallback parser."]
    ambiguities: List[str] = []
    contradictions: List[str] = []

    power_kw: Optional[float] = None
    m_kw = re.search(r"(\d+(?:\.\d+)?)\s*kW\b", text, re.IGNORECASE)
    if m_kw:
        power_kw = float(m_kw.group(1))
    else:
        m_hp = re.search(r"(\d+(?:\.\d+)?)\s*HP\b", text, re.IGNORECASE)
        if m_hp:
            hp_val = float(m_hp.group(1))
            power_kw = round(hp_val * 0.7457, 3)
            notes.append(f"Converted {hp_val} HP to {power_kw} kW (1 HP = 0.7457 kW).")

    voltage_v: Optional[float] = None
    m_v = re.search(r"(\d{2,4}(?:\.\d+)?)\s*V(?:AC|DC)?\b", text, re.IGNORECASE)
    if m_v:
        # Avoid matching control voltage like 24 V DC as supply voltage if 3-phase 400V/415V/480V exists
        all_voltages = [float(x) for x in re.findall(r"(\d{2,4}(?:\.\d+)?)\s*V(?:\s*(?:AC|DC))?\b", text, re.IGNORECASE)]
        supply_candidates = [v for v in all_voltages if v >= 100 and v not in (110.0,) or len(all_voltages) == 1]
        if supply_candidates:
            voltage_v = max(supply_candidates)
        elif all_voltages:
            voltage_v = all_voltages[0]

    phase: Optional[str] = None
    has_3ph = bool(re.search(r"three[\s-]?phase|3[\s-]?phase|3\s*ph|\b3Φ\b", lower))
    has_1ph = bool(re.search(r"single[\s-]?phase|1[\s-]?phase|1\s*ph", lower))
    if has_3ph and has_1ph:
        contradictions.append("Brief mentions both three-phase and single-phase.")
    elif has_3ph:
        phase = "Three Phase"
    elif has_1ph:
        phase = "Single Phase"

    freq_hz: Optional[float] = None
    m_hz = re.search(r"(\d{2})\s*Hz\b", text, re.IGNORECASE)
    if m_hz:
        freq_hz = float(m_hz.group(1))

    motor_type: Optional[str] = None
    if "induction" in lower:
        motor_type = "Induction Motor"
    elif "servo" in lower:
        motor_type = "Servo Motor"
    elif "dc motor" in lower:
        motor_type = "DC Motor"

    starting_method: Optional[str] = None
    if re.search(r"\bDOL\b|direct[\s-]?on[\s-]?line", text, re.IGNORECASE):
        starting_method = "DOL"
    elif re.search(r"star[\s-]?delta|wye[\s-]?delta", text, re.IGNORECASE):
        starting_method = "Star-Delta"
    elif re.search(r"\bVFD\b|variable frequency drive", text, re.IGNORECASE):
        starting_method = "VFD"
    elif re.search(r"soft[\s-]?start", text, re.IGNORECASE):
        starting_method = "Soft Starter"

    nameplate_a: Optional[float] = None
    m_flc = re.search(r"(?:flc|nameplate|rated current)[^\d]{0,12}(\d+(?:\.\d+)?)\s*A\b", text, re.IGNORECASE)
    if m_flc:
        nameplate_a = float(m_flc.group(1))

    pf: Optional[float] = None
    m_pf = re.search(r"(?:pf|power factor)[^\d]{0,10}(0\.\d+|1(?:\.0+)?)", text, re.IGNORECASE)
    if m_pf:
        pf = float(m_pf.group(1))

    eff: Optional[float] = None
    m_eff = re.search(r"(?:eff|efficiency)[^\d]{0,10}(\d{2,3}(?:\.\d+)?)\s*%", text, re.IGNORECASE)
    if m_eff:
        eff = round(float(m_eff.group(1)) / 100.0, 4)

    env: Optional[str] = None
    if "outdoor" in lower:
        env = "Industrial outdoor"
    elif "indoor" in lower:
        env = "Industrial indoor"

    ambient_c: Optional[float] = None
    m_amb = re.search(r"(\d{1,2}(?:\.\d+)?)\s*(?:°C|deg\s*C|C\b)", text)
    if m_amb and ("ambient" in lower or "temp" in lower or "°c" in lower):
        ambient_c = float(m_amb.group(1))

    control_v: Optional[str] = None
    if re.search(r"24\s*V\s*DC", text, re.IGNORECASE):
        control_v = "24 V DC"
    elif re.search(r"110\s*V\s*AC", text, re.IGNORECASE):
        control_v = "110 V AC"
    elif re.search(r"230\s*V\s*AC", text, re.IGNORECASE) and "control" in lower:
        control_v = "230 V AC"

    enclosure: Optional[str] = None
    m_ip = re.search(r"\bIP\s*(\d{2})\b", text, re.IGNORECASE)
    m_nema = re.search(r"\b(?:NEMA|UL)\s*Type\s*(\d+[A-Z]?)\b", text, re.IGNORECASE)
    if m_ip:
        enclosure = f"IP{m_ip.group(1)}"
    elif m_nema:
        enclosure = f"Type {m_nema.group(1).upper()}"

    track: Optional[str] = None
    if re.search(r"\bUL\s*508A\b|\bUL\b|\bNEC\b", text, re.IGNORECASE):
        track = "UL"
    elif re.search(r"\bIEC\b", text, re.IGNORECASE):
        track = "IEC"
    elif default_track in ("IEC", "UL"):
        track = default_track

    fault_ka: Optional[float] = None
    m_ka = re.search(r"(\d+(?:\.\d+)?)\s*kA\b", text, re.IGNORECASE)
    if m_ka:
        fault_ka = float(m_ka.group(1))

    if "around" in lower or "approx" in lower or "maybe" in lower or "or " in lower:
        ambiguities.append("Brief contains approximate or conditional wording requiring engineer confirmation.")

    return GeminiExtractedBrief(
        motor_power_kw=power_kw,
        supply_voltage_v=voltage_v,
        phase=phase,
        frequency_hz=freq_hz,
        motor_type=motor_type,
        starting_method=starting_method,
        motor_nameplate_current_a=nameplate_a,
        power_factor=pf,
        efficiency=eff,
        installation_environment=env,
        ambient_temperature_c=ambient_c,
        control_voltage=control_v,
        enclosure=enclosure,
        standards_track=track,
        supply_fault_level_ka=fault_ka,
        ambiguities_detected=ambiguities,
        contradictions_detected=contradictions,
        extraction_notes=notes,
    )


def _extracted_to_spec(
    extracted: GeminiExtractedBrief,
    provenance: ProvenanceType,
    default_track: Optional[str] = None,
) -> PanelSpecification:
    def tf(val, unit=None, conf=0.9 if provenance == ProvenanceType.AI_EXTRACTED else 0.75):
        if val is None or (isinstance(val, str) and not val.strip()):
            return TrackedField(value=None, unit=unit, provenance=ProvenanceType.UNKNOWN)
        return TrackedField(value=val, unit=unit, provenance=provenance, confidence=conf)

    track_val = extracted.standards_track or default_track
    track_prov = (
        provenance
        if extracted.standards_track
        else (ProvenanceType.USER_SUPPLIED if default_track else ProvenanceType.UNKNOWN)
    )

    spec = PanelSpecification(
        motor_power_kw=tf(extracted.motor_power_kw, "kW"),
        supply_voltage_v=tf(extracted.supply_voltage_v, "V"),
        phase=tf(extracted.phase),
        frequency_hz=tf(extracted.frequency_hz, "Hz"),
        motor_type=tf(extracted.motor_type),
        starting_method=tf(extracted.starting_method),
        motor_nameplate_current_a=tf(extracted.motor_nameplate_current_a, "A"),
        power_factor=tf(extracted.power_factor),
        efficiency=tf(extracted.efficiency),
        installation_environment=tf(extracted.installation_environment),
        ambient_temperature_c=tf(extracted.ambient_temperature_c, "°C"),
        control_voltage=tf(extracted.control_voltage),
        enclosure=tf(extracted.enclosure),
        standards_track=TrackedField(
            value=track_val,
            provenance=track_prov,
            confidence=1.0 if track_prov == ProvenanceType.USER_SUPPLIED else 0.9,
        )
        if track_val
        else TrackedField(provenance=ProvenanceType.UNKNOWN),
        supply_fault_level_ka=tf(extracted.supply_fault_level_ka, "kA"),
        duty_cycle=tf(extracted.duty_cycle),
        isolation_required=tf(extracted.isolation_required),
        ambiguities=[
            AmbiguityItem(field="brief", message=msg, suggested_options=[])
            for msg in extracted.ambiguities_detected
        ],
    )
    return validate_specification(spec)


def parse_engineering_brief(
    brief_text: str,
    standards_track: Optional[str] = None,
    prefer_ai: bool = True,
) -> Tuple[PanelSpecification, dict]:
    """
    Parse a natural-language brief into a provenance-tracked PanelSpecification.
    Uses Gemini when configured & reachable; otherwise falls back cleanly to deterministic extraction.
    """
    client = GeminiClient()
    meta = {
        "parser_mode": "deterministic_fallback",
        "gemini_used": False,
        "gemini_model": client.model_name,
        "fallback_reason": None,
        "extraction_notes": [],
    }

    if prefer_ai and client.is_configured:
        try:
            prompt = (
                f"Standards track selected in UI (if any): {standards_track or 'Not specified'}\n\n"
                f"Engineering Brief:\n{brief_text}"
            )
            extracted = client.generate_structured(
                system_instruction=BRIEF_EXTRACTION_SYSTEM_PROMPT,
                user_prompt=prompt,
                response_schema=GeminiExtractedBrief,
            )
            spec = _extracted_to_spec(
                extracted, ProvenanceType.AI_EXTRACTED, default_track=standards_track
            )
            meta["parser_mode"] = "gemini_ai"
            meta["gemini_used"] = True
            meta["extraction_notes"] = extracted.extraction_notes
            return spec, meta
        except GeminiUnavailableError as exc:
            meta["fallback_reason"] = str(exc)
    elif prefer_ai and not client.is_configured:
        meta["fallback_reason"] = "GEMINI_API_KEY not configured in environment; running in non-AI fallback mode."

    extracted = _deterministic_extract_brief(brief_text, default_track=standards_track)
    spec = _extracted_to_spec(
        extracted, ProvenanceType.AI_EXTRACTED, default_track=standards_track
    )
    meta["extraction_notes"] = extracted.extraction_notes
    return spec, meta
