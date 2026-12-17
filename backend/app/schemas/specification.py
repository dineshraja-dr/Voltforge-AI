from __future__ import annotations

from enum import Enum
from typing import Any, Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ProvenanceType(str, Enum):
    USER_SUPPLIED = "user_supplied"
    AI_EXTRACTED = "ai_extracted"
    ENGINEER_CONFIRMED = "engineer_confirmed"
    CALCULATED = "calculated"
    ASSUMED = "assumed"
    UNKNOWN = "unknown"


class DesignStatus(str, Enum):
    DRAFT = "Draft"
    PARSED = "Parsed"
    SPECIFICATION_REVIEW = "Specification Review"
    ENGINEERING_PROCESSING = "Engineering Processing"
    VERIFICATION = "Verification"
    REVIEW_REQUIRED = "Review Required"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    ARCHIVED = "Archived"


class StandardsTrack(str, Enum):
    IEC = "IEC"
    UL = "UL"


class TrackedField(BaseModel, Generic[T]):
    value: Optional[T] = None
    unit: Optional[str] = None
    provenance: ProvenanceType = ProvenanceType.UNKNOWN
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    notes: Optional[str] = None


class ContradictionItem(BaseModel):
    code: str
    severity: str  # "error" | "warning"
    fields: List[str]
    message: str


class AmbiguityItem(BaseModel):
    field: str
    message: str
    suggested_options: List[str] = Field(default_factory=list)


class AssumptionItem(BaseModel):
    field: str
    assumed_value: Any
    unit: Optional[str] = None
    rationale: str
    requires_confirmation: bool = True


class PanelSpecification(BaseModel):
    """Structured, unit-aware, provenance-tracked motor-starter panel specification."""

    motor_power_kw: TrackedField[float] = Field(
        default_factory=lambda: TrackedField(unit="kW")
    )
    supply_voltage_v: TrackedField[float] = Field(
        default_factory=lambda: TrackedField(unit="V")
    )
    phase: TrackedField[str] = Field(default_factory=TrackedField)
    frequency_hz: TrackedField[float] = Field(
        default_factory=lambda: TrackedField(unit="Hz")
    )
    motor_type: TrackedField[str] = Field(default_factory=TrackedField)
    starting_method: TrackedField[str] = Field(default_factory=TrackedField)
    motor_nameplate_current_a: TrackedField[float] = Field(
        default_factory=lambda: TrackedField(unit="A")
    )
    power_factor: TrackedField[float] = Field(default_factory=TrackedField)
    efficiency: TrackedField[float] = Field(default_factory=TrackedField)
    installation_environment: TrackedField[str] = Field(default_factory=TrackedField)
    ambient_temperature_c: TrackedField[float] = Field(
        default_factory=lambda: TrackedField(unit="°C")
    )
    control_voltage: TrackedField[str] = Field(default_factory=TrackedField)
    enclosure: TrackedField[str] = Field(default_factory=TrackedField)
    standards_track: TrackedField[str] = Field(default_factory=TrackedField)
    supply_fault_level_ka: TrackedField[float] = Field(
        default_factory=lambda: TrackedField(unit="kA")
    )
    duty_cycle: TrackedField[str] = Field(default_factory=TrackedField)
    isolation_required: TrackedField[bool] = Field(default_factory=TrackedField)

    engineer_confirmed: bool = False
    confirmed_by: Optional[str] = None
    missing_mandatory_fields: List[str] = Field(default_factory=list)
    missing_recommended_fields: List[str] = Field(default_factory=list)
    ambiguities: List[AmbiguityItem] = Field(default_factory=list)
    contradictions: List[ContradictionItem] = Field(default_factory=list)
    assumptions: List[AssumptionItem] = Field(default_factory=list)
    out_of_scope_reasons: List[str] = Field(default_factory=list)
    validation_passed: bool = False


class SpecificationAuditSummary(BaseModel):
    valid_for_engineering: bool
    mandatory_missing: List[str]
    recommended_missing: List[str]
    contradictions: List[ContradictionItem]
    ambiguities: List[AmbiguityItem]
    out_of_scope_reasons: List[str]
    summary_message: str
