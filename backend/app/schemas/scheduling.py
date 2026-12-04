from datetime import datetime

from pydantic import BaseModel, Field, field_validator


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must include a UTC offset")
    return value


class AvailabilityCreate(BaseModel):
    session_id: str = Field(min_length=36, max_length=36)
    start_at: datetime
    end_at: datetime
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=80)

    _start_aware = field_validator("start_at")(_aware)
    _end_aware = field_validator("end_at")(_aware)


class AvailabilityResponse(BaseModel):
    id: str
    session_id: str
    start_at: datetime
    end_at: datetime
    timezone: str
    available: bool
    cancelled_at: datetime | None


class BookingCreate(BaseModel):
    slot_id: str = Field(min_length=36, max_length=36)


class BookingReschedule(BaseModel):
    slot_id: str = Field(min_length=36, max_length=36)


class BookingCancel(BaseModel):
    reason: str = Field(min_length=2, max_length=500)


class BookingEventResponse(BaseModel):
    id: str
    event_type: str
    actor_source: str
    created_at: datetime
    details: dict[str, object]


class BookingResponse(BaseModel):
    id: str
    session_id: str
    invitation_id: str
    candidate_id: str
    slot_id: str
    replaces_booking_id: str | None
    status: str
    scheduled_start: datetime
    scheduled_end: datetime
    timezone: str
    created_by_source: str
    confirmed_at: datetime | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    completed_at: datetime | None
    created_at: datetime
    events: list[BookingEventResponse]
