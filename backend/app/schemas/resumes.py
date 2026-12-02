from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EvidenceReference(StrictModel):
    page_number: int = Field(ge=1)
    source_kind: Literal["pdf_page", "pdf_ocr_page", "docx_logical_page"]
    snippet: str = Field(min_length=1, max_length=500)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=1)

    @field_validator("end_offset")
    @classmethod
    def end_after_start(cls, value: int, info):
        start = info.data.get("start_offset", 0)
        if value <= start:
            raise ValueError("end_offset must be greater than start_offset")
        return value


class ExtractedField(StrictModel):
    value: str = Field(min_length=1, max_length=500)
    uncertainty: float = Field(ge=0, le=1)
    evidence: EvidenceReference


class SkillItem(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    uncertainty: float = Field(ge=0, le=1)
    evidence: EvidenceReference


class ExperienceItem(StrictModel):
    title: str | None = Field(default=None, max_length=200)
    organization: str | None = Field(default=None, max_length=200)
    period: str | None = Field(default=None, max_length=120)
    summary: str = Field(min_length=1, max_length=1_000)
    uncertainty: float = Field(ge=0, le=1)
    evidence: EvidenceReference


class EducationItem(StrictModel):
    qualification: str = Field(min_length=1, max_length=500)
    uncertainty: float = Field(ge=0, le=1)
    evidence: EvidenceReference


class ProjectItem(StrictModel):
    name: str = Field(min_length=1, max_length=250)
    summary: str = Field(min_length=1, max_length=1_000)
    uncertainty: float = Field(ge=0, le=1)
    evidence: EvidenceReference


class CandidateProfileData(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    full_name: ExtractedField | None = None
    email: ExtractedField | None = None
    phone: ExtractedField | None = None
    skills: list[SkillItem] = Field(default_factory=list, max_length=200)
    experience: list[ExperienceItem] = Field(default_factory=list, max_length=100)
    education: list[EducationItem] = Field(default_factory=list, max_length=50)
    projects: list[ProjectItem] = Field(default_factory=list, max_length=100)
    safety_flags: list[str] = Field(default_factory=list, max_length=20)


class ProcessingEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    status: str
    attempt: int
    message: str
    created_at: datetime


class ResumeVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version_number: int
    original_filename: str
    media_type: str
    size_bytes: int
    status: str
    attempt_count: int
    max_attempts: int
    page_count: int | None
    error_code: str | None
    last_error: str | None
    created_at: datetime
    processed_at: datetime | None
    events: list[ProcessingEventResponse] = Field(default_factory=list)


class CandidateSummaryResponse(BaseModel):
    id: str
    display_name: str
    status: str
    resume_version: int
    updated_at: datetime


class CandidateDetailResponse(BaseModel):
    id: str
    display_name: str
    created_at: datetime
    updated_at: datetime
    profile: CandidateProfileData | None
    resume_history: list[ResumeVersionResponse]


class ResumeUploadResponse(BaseModel):
    candidate_id: str
    resume_version_id: str
    version_number: int
    status: str

