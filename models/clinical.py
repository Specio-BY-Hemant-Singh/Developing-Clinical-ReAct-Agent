from __future__ import annotations
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field

class FlagSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

class FlagType(str, Enum):
    MISSING = "MISSING"
    PENDING = "PENDING"
    CONFLICT = "CONFLICT"
    MED_CHANGE_NO_REASON = "MED_CHANGE_NO_REASON"
    DRUG_INTERACTION = "DRUG_INTERACTION"
    SYSTEM_LIMIT = "SYSTEM_LIMIT"

class Flag(BaseModel):
    type: FlagType
    severity: FlagSeverity
    section: str                             # which summary section this affects
    message: str
    source_docs: list[str] = Field(default_factory=list)
    requires_clinician_review: bool = True

class Medication(BaseModel):
    name: str
    dose: str = "[MISSING]"
    route: str = "[MISSING]"
    frequency: str = "[MISSING]"
    source_doc: str = ""
    reason_for_change: Optional[str] = None

class MedChange(BaseModel):
    """A medication that was added, stopped, or dose-changed."""
    medication: Medication
    change_type: str      # "ADDED" | "STOPPED" | "DOSE_CHANGED" | "ROUTE_CHANGED"
    reason_documented: bool = False
    flag: Optional[Flag] = None

class Conflict(BaseModel):
    field: str
    values: list[str]         # the two (or more) conflicting values
    source_docs: list[str]    # which documents disagree
    flag: Flag

class PatientDemographics(BaseModel):
    patient_name: str = "[MISSING]"
    date_of_birth: str = "[MISSING]"
    mrn: str = "[MISSING]"
    gender: str = "[MISSING]"
    source_doc: str = ""

class DischargeSummary(BaseModel):
    """The structured output of the agent."""

    # ── Identity ──────────────────────────────────────────────────────
    patient_name: str = "[MISSING — requires clinician input]"
    date_of_birth: str = "[MISSING — requires clinician input]"
    mrn: str = "[MISSING — requires clinician input]"
    gender: str = "[MISSING — requires clinician input]"
    admission_date: str = "[MISSING — requires clinician input]"
    discharge_date: str = "[MISSING — requires clinician input]"

    # ── Clinical content ───────────────────────────────────────────────
    principal_diagnosis: str = "[MISSING — requires clinician input]"
    secondary_diagnoses: list[str] = Field(default_factory=list)
    hospital_course: str = "[MISSING — requires clinician input]"
    procedures: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    lab_results: str = "[MISSING — requires clinician input]"
    follow_up_instructions: str = "[MISSING — requires clinician input]"
    discharge_condition: str = "[MISSING — requires clinician input]"

    # ── Medications ────────────────────────────────────────────────────
    admission_medications: list[Medication] = Field(default_factory=list)
    discharge_medications: list[Medication] = Field(default_factory=list)
    medication_changes: list[MedChange] = Field(default_factory=list)

    # ── Pending results ────────────────────────────────────────────────
    pending_results: list[str] = Field(default_factory=list)

    # ── Safety / QA metadata ──────────────────────────────────────────
    flags: list[Flag] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    is_draft: bool = True
    agent_step_count: int = 0
    source_documents_used: list[str] = Field(default_factory=list)
