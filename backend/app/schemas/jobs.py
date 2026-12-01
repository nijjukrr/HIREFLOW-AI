from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    location: str | None = Field(default=None, max_length=160)
    description: str = Field(min_length=20, max_length=30_000)


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    location: str | None = Field(default=None, max_length=160)
    description: str | None = Field(default=None, min_length=20, max_length=30_000)
    status: str | None = Field(default=None, pattern="^(draft|open|paused|closed)$")


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    location: str | None
    description: str
    status: str
    created_at: datetime
    updated_at: datetime

