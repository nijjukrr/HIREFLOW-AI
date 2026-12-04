from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

Provider = Literal["synthetic", "bge", "minilm"]


class ExperimentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    objective: str = Field(default="", max_length=2000)
    dataset_id: Literal["evaluation-gold"] = "evaluation-gold"
    dataset_version: Literal["evaluation-gold-v1"] = "evaluation-gold-v1"
    providers: list[Provider] = Field(min_length=1, max_length=2)
    configuration: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def unique_providers(self):
        if len(set(self.providers)) != len(self.providers):
            raise ValueError("Providers must be unique")
        if len(self.configuration) > 20:
            raise ValueError("Configuration is too large")
        return self


class RunResponse(BaseModel):
    id: str
    status: str
    provider_metadata: dict
    metrics: dict | None
    result_artifact: dict | None
    reproducibility: dict
    error_code: str | None
    error_message: str | None
    latency_ms: int | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class EventResponse(BaseModel):
    event_type: str
    request_id: str | None
    details: dict
    created_at: datetime


class ExperimentResponse(BaseModel):
    id: str
    name: str
    description: str
    objective: str
    dataset_id: str
    dataset_version: str
    providers: list[str]
    configuration: dict
    created_at: datetime
    runs: list[RunResponse] = []
    events: list[EventResponse] = []
