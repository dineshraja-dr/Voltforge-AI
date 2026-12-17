from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class GeminiExtractedBrief(BaseModel):
    """Structured extraction schema returned by Gemini for natural-language briefs."""

    motor_power_kw: Optional[float] = Field(
        default=None, description="Explicit motor shaft power in kW; null if not stated."
    )
    supply_voltage_v: Optional[float] = Field(
        default=None, description="Explicit supply line voltage in V; null if not stated."
    )
    phase: Optional[str] = Field(
        default=None, description="'Three Phase' or 'Single Phase' if stated; else null."
    )
    frequency_hz: Optional[float] = Field(
        default=None, description="Supply frequency in Hz (50 or 60) if stated; else null."
    )
    motor_type: Optional[str] = Field(
        default=None, description="Motor type such as 'Induction Motor' if stated; else null."
    )
    starting_method: Optional[str] = Field(
        default=None, description="Starting method such as 'DOL', 'Star-Delta', 'VFD'; null if not stated."
    )
    motor_nameplate_current_a: Optional[float] = Field(
        default=None, description="Explicit motor nameplate current in A; null if not stated."
    )
    power_factor: Optional[float] = Field(
        default=None, description="Power factor between 0.2 and 1.0 if stated; else null."
    )
    efficiency: Optional[float] = Field(
        default=None, description="Motor efficiency as decimal 0.3 to 1.0 if stated; else null."
    )
    installation_environment: Optional[str] = Field(
        default=None, description="Environment e.g. 'Industrial indoor', 'Outdoor'; null if not stated."
    )
    ambient_temperature_c: Optional[float] = Field(
        default=None, description="Ambient temperature in Celsius if stated; else null."
    )
    control_voltage: Optional[str] = Field(
        default=None, description="Control voltage e.g. '24 V DC', '110 V AC', '230 V AC'; null if not stated."
    )
    enclosure: Optional[str] = Field(
        default=None, description="Enclosure rating e.g. 'IP54', 'IP65', 'Type 12'; null if not stated."
    )
    standards_track: Optional[str] = Field(
        default=None, description="'IEC' or 'UL' if stated or clearly implied by standard name; else null."
    )
    supply_fault_level_ka: Optional[float] = Field(
        default=None, description="Prospective short-circuit current in kA if stated; else null."
    )
    duty_cycle: Optional[str] = Field(
        default=None, description="Duty cycle e.g. 'S1 Continuous' if stated; else null."
    )
    isolation_required: Optional[bool] = Field(
        default=None, description="True/False if main isolator requirement explicitly mentioned; else null."
    )
    ambiguities_detected: List[str] = Field(
        default_factory=list,
        description="List of ambiguous phrases or unclear requirements found in the brief.",
    )
    contradictions_detected: List[str] = Field(
        default_factory=list,
        description="List of contradictory statements in the brief.",
    )
    extraction_notes: List[str] = Field(
        default_factory=list,
        description="Factual notes about what was explicitly present vs absent.",
    )


class ClarificationQuestion(BaseModel):
    field: str
    priority: str  # "mandatory" | "safety" | "recommended"
    question: str
    options: List[str] = Field(default_factory=list)
    rationale: str


class ClarificationResponse(BaseModel):
    questions: List[ClarificationQuestion] = Field(default_factory=list)
    source: str = "deterministic"


class ExplanationResponse(BaseModel):
    summary: str
    calculation_explanation: str
    component_explanation: str
    standards_explanation: str
    limitations_notice: str
    source: str = "deterministic"
    warnings: List[str] = Field(default_factory=list)
