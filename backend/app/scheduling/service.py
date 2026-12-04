import hashlib
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.models import (
    BookingStatus,
    InterviewAvailabilitySlot,
    InterviewBooking,
    InterviewBookingEvent,
    InterviewInvitation,
    InterviewSession,
    InterviewStatus,
    InvitationStatus,
    NotificationOutbox,
    NotificationStatus,
)

ACTIVE_BOOKING_STATES = {BookingStatus.proposed, BookingStatus.confirmed}


def validate_timezone(value: str) -> str:
    name = value.strip() or "Asia/Kolkata"
    try:
        ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=422, detail="Unsupported IANA time zone") from exc
    return name


def utc_timestamp(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise HTTPException(status_code=422, detail="Timestamp must include a UTC offset")
    return value.astimezone(UTC)


def command_digest(invitation_id: str, operation: str, idempotency_key: str) -> str:
    return hashlib.sha256(f"{invitation_id}:{operation}:{idempotency_key}".encode()).hexdigest()


def _idempotent_booking(
    db: Session, invitation: InterviewInvitation, operation: str, key: str
) -> InterviewBooking | None:
    digest = command_digest(invitation.id, operation, key)
    event = db.scalar(
        select(InterviewBookingEvent).where(
            InterviewBookingEvent.invitation_id == invitation.id,
            InterviewBookingEvent.idempotency_digest == digest,
        )
    )
    return event.booking if event is not None else None


def _event(
    db: Session,
    booking: InterviewBooking,
    *,
    invitation: InterviewInvitation,
    event_type: str,
    actor_source: str,
    actor_id: str | None,
    request_id: str | None,
    idempotency_key: str,
    details: dict[str, object] | None = None,
) -> None:
    db.add(
        InterviewBookingEvent(
            organization_id=booking.organization_id,
            invitation_id=invitation.id,
            booking=booking,
            event_type=event_type,
            actor_source=actor_source,
            actor_id=actor_id,
            request_id=request_id,
            idempotency_digest=command_digest(invitation.id, event_type, idempotency_key),
            details=details or {},
        )
    )


def _queue_notification(
    db: Session, invitation: InterviewInvitation, booking: InterviewBooking, template: str
) -> None:
    db.add(
        NotificationOutbox(
            organization_id=invitation.organization_id,
            invitation_id=invitation.id,
            destination_email=invitation.destination_email_normalized,
            template_name=template,
            safe_payload={
                "booking_id": booking.id,
                "session_id": booking.session_id,
                "scheduled_start": booking.scheduled_start.isoformat(),
                "scheduled_end": booking.scheduled_end.isoformat(),
                "timezone": booking.timezone,
                "status": booking.status.value,
            },
            status=NotificationStatus.queued,
            attempt_count=0,
        )
    )


def create_availability(
    db: Session,
    *,
    session: InterviewSession,
    start_at: datetime,
    end_at: datetime,
    timezone: str,
    actor_id: str,
) -> InterviewAvailabilitySlot:
    start = utc_timestamp(start_at)
    end = utc_timestamp(end_at)
    if end <= start:
        raise HTTPException(status_code=422, detail="Availability end must be after start")
    if start <= datetime.now(UTC):
        raise HTTPException(status_code=422, detail="Availability must start in the future")
    if session.status in {InterviewStatus.completed, InterviewStatus.cancelled}:
        raise HTTPException(status_code=409, detail="This interview cannot be scheduled")
    slot = InterviewAvailabilitySlot(
        organization_id=session.organization_id,
        session_id=session.id,
        start_at=start,
        end_at=end,
        timezone=validate_timezone(timezone),
        created_by=actor_id,
    )
    db.add(slot)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="This availability slot already exists"
        ) from exc
    db.refresh(slot)
    return slot


def available_slots(
    db: Session, invitation: InterviewInvitation
) -> list[InterviewAvailabilitySlot]:
    active_slot_ids = select(InterviewBooking.slot_id).where(
        InterviewBooking.status.in_(ACTIVE_BOOKING_STATES)
    )
    return list(
        db.scalars(
            select(InterviewAvailabilitySlot)
            .where(
                InterviewAvailabilitySlot.organization_id == invitation.organization_id,
                InterviewAvailabilitySlot.session_id == invitation.session_id,
                InterviewAvailabilitySlot.cancelled_at.is_(None),
                InterviewAvailabilitySlot.end_at > datetime.now(UTC),
                InterviewAvailabilitySlot.id.not_in(active_slot_ids),
            )
            .order_by(InterviewAvailabilitySlot.start_at)
        )
    )


def _eligible(invitation: InterviewInvitation) -> None:
    if invitation.status != InvitationStatus.accepted:
        raise HTTPException(status_code=409, detail="Accept the invitation before scheduling")
    expires_at = invitation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= datetime.now(UTC) or invitation.revoked_at is not None:
        raise HTTPException(status_code=410, detail="Invitation is unavailable")
    if invitation.session.status in {InterviewStatus.completed, InterviewStatus.cancelled}:
        raise HTTPException(status_code=409, detail="This interview cannot be scheduled")


def create_booking(
    db: Session,
    *,
    invitation: InterviewInvitation,
    slot_id: str,
    actor_source: str,
    actor_id: str | None,
    request_id: str | None,
    idempotency_key: str,
) -> InterviewBooking:
    operation = "booking_confirmed"
    repeated = _idempotent_booking(db, invitation, operation, idempotency_key)
    if repeated is not None:
        return repeated
    _eligible(invitation)
    session = db.scalar(
        select(InterviewSession)
        .where(InterviewSession.id == invitation.session_id)
        .with_for_update()
    )
    slot = db.scalar(
        select(InterviewAvailabilitySlot)
        .where(
            InterviewAvailabilitySlot.id == slot_id,
            InterviewAvailabilitySlot.organization_id == invitation.organization_id,
            InterviewAvailabilitySlot.session_id == invitation.session_id,
            InterviewAvailabilitySlot.cancelled_at.is_(None),
        )
        .with_for_update()
    )
    slot_end = (
        slot.end_at.replace(tzinfo=UTC)
        if slot and slot.end_at.tzinfo is None
        else (slot.end_at if slot else None)
    )
    if slot is None or slot_end <= datetime.now(UTC):
        raise HTTPException(status_code=404, detail="Availability slot not found")
    active = db.scalar(
        select(InterviewBooking).where(
            InterviewBooking.session_id == session.id,
            InterviewBooking.status.in_(ACTIVE_BOOKING_STATES),
        )
    )
    if active is not None:
        raise HTTPException(status_code=409, detail="This interview already has an active booking")
    now = datetime.now(UTC)
    booking = InterviewBooking(
        organization_id=invitation.organization_id,
        session_id=session.id,
        invitation_id=invitation.id,
        candidate_id=invitation.candidate_id,
        slot_id=slot.id,
        status=BookingStatus.confirmed,
        scheduled_start=slot.start_at,
        scheduled_end=slot.end_at,
        timezone=slot.timezone,
        created_by_source=actor_source,
        created_by=actor_id,
        confirmed_at=now,
    )
    db.add(booking)
    db.flush()
    _event(
        db,
        booking,
        invitation=invitation,
        event_type=operation,
        actor_source=actor_source,
        actor_id=actor_id,
        request_id=request_id,
        idempotency_key=idempotency_key,
    )
    _queue_notification(db, invitation, booking, "interview_booking_confirmation")
    session.scheduled_at = slot.start_at
    session.timezone = slot.timezone
    session.duration_minutes = max(1, int((slot.end_at - slot.start_at).total_seconds() // 60))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        repeated = _idempotent_booking(db, invitation, operation, idempotency_key)
        if repeated is not None:
            return repeated
        raise HTTPException(
            status_code=409, detail="The selected slot is no longer available"
        ) from exc
    db.refresh(booking)
    return booking


def reschedule_booking(
    db: Session,
    *,
    invitation: InterviewInvitation,
    booking_id: str,
    slot_id: str,
    actor_source: str,
    actor_id: str | None,
    request_id: str | None,
    idempotency_key: str,
) -> InterviewBooking:
    operation = "booking_rescheduled"
    repeated = _idempotent_booking(db, invitation, operation, idempotency_key)
    if repeated is not None:
        return repeated
    _eligible(invitation)
    old = db.scalar(
        select(InterviewBooking)
        .where(
            InterviewBooking.id == booking_id,
            InterviewBooking.invitation_id == invitation.id,
            InterviewBooking.organization_id == invitation.organization_id,
        )
        .with_for_update()
    )
    if old is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    if old.status != BookingStatus.confirmed:
        raise HTTPException(status_code=409, detail="Only a confirmed booking can be rescheduled")
    slot = db.scalar(
        select(InterviewAvailabilitySlot)
        .where(
            InterviewAvailabilitySlot.id == slot_id,
            InterviewAvailabilitySlot.session_id == old.session_id,
            InterviewAvailabilitySlot.organization_id == old.organization_id,
            InterviewAvailabilitySlot.cancelled_at.is_(None),
        )
        .with_for_update()
    )
    slot_end = (
        slot.end_at.replace(tzinfo=UTC)
        if slot and slot.end_at.tzinfo is None
        else (slot.end_at if slot else None)
    )
    if slot is None or slot_end <= datetime.now(UTC):
        raise HTTPException(status_code=404, detail="Availability slot not found")
    now = datetime.now(UTC)
    old.status = BookingStatus.rescheduled
    replacement = InterviewBooking(
        organization_id=old.organization_id,
        session_id=old.session_id,
        invitation_id=old.invitation_id,
        candidate_id=old.candidate_id,
        slot_id=slot.id,
        replaces_booking_id=old.id,
        status=BookingStatus.confirmed,
        scheduled_start=slot.start_at,
        scheduled_end=slot.end_at,
        timezone=slot.timezone,
        created_by_source=actor_source,
        created_by=actor_id,
        confirmed_at=now,
    )
    db.add(replacement)
    db.flush()
    _event(
        db,
        replacement,
        invitation=invitation,
        event_type=operation,
        actor_source=actor_source,
        actor_id=actor_id,
        request_id=request_id,
        idempotency_key=idempotency_key,
        details={"previous_booking_id": old.id},
    )
    _queue_notification(db, invitation, replacement, "interview_booking_rescheduled")
    old.session.scheduled_at = slot.start_at
    old.session.timezone = slot.timezone
    old.session.duration_minutes = max(1, int((slot.end_at - slot.start_at).total_seconds() // 60))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        repeated = _idempotent_booking(db, invitation, operation, idempotency_key)
        if repeated is not None:
            return repeated
        raise HTTPException(
            status_code=409, detail="The selected slot is no longer available"
        ) from exc
    db.refresh(replacement)
    return replacement


def cancel_booking(
    db: Session,
    *,
    invitation: InterviewInvitation,
    booking_id: str,
    reason: str,
    actor_source: str,
    actor_id: str | None,
    request_id: str | None,
    idempotency_key: str,
) -> InterviewBooking:
    operation = "booking_cancelled"
    repeated = _idempotent_booking(db, invitation, operation, idempotency_key)
    if repeated is not None:
        return repeated
    booking = db.scalar(
        select(InterviewBooking)
        .where(
            InterviewBooking.id == booking_id,
            InterviewBooking.invitation_id == invitation.id,
            InterviewBooking.organization_id == invitation.organization_id,
        )
        .with_for_update()
    )
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.status != BookingStatus.confirmed:
        raise HTTPException(status_code=409, detail="Only a confirmed booking can be cancelled")
    booking.status = BookingStatus.cancelled
    booking.cancelled_at = datetime.now(UTC)
    booking.cancelled_by_source = actor_source
    booking.cancelled_by = actor_id
    booking.cancellation_reason = reason
    _event(
        db,
        booking,
        invitation=invitation,
        event_type=operation,
        actor_source=actor_source,
        actor_id=actor_id,
        request_id=request_id,
        idempotency_key=idempotency_key,
    )
    _queue_notification(db, invitation, booking, "interview_booking_cancelled")
    db.commit()
    db.refresh(booking)
    return booking


def queue_reminder(
    db: Session,
    *,
    booking: InterviewBooking,
    invitation: InterviewInvitation,
    actor_id: str,
    request_id: str | None,
    idempotency_key: str,
) -> InterviewBooking:
    operation = "booking_reminder_queued"
    repeated = _idempotent_booking(db, invitation, operation, idempotency_key)
    if repeated is not None:
        return repeated
    if booking.status != BookingStatus.confirmed:
        raise HTTPException(status_code=409, detail="Only confirmed bookings can receive reminders")
    _event(
        db,
        booking,
        invitation=invitation,
        event_type=operation,
        actor_source="recruiter",
        actor_id=actor_id,
        request_id=request_id,
        idempotency_key=idempotency_key,
    )
    _queue_notification(db, invitation, booking, "interview_booking_reminder")
    db.commit()
    db.refresh(booking)
    return booking


def complete_booking(
    db: Session,
    *,
    booking: InterviewBooking,
    invitation: InterviewInvitation,
    actor_id: str,
    request_id: str | None,
    idempotency_key: str,
) -> InterviewBooking:
    operation = "booking_completed"
    repeated = _idempotent_booking(db, invitation, operation, idempotency_key)
    if repeated is not None:
        return repeated
    if booking.status != BookingStatus.confirmed:
        raise HTTPException(status_code=409, detail="Only a confirmed booking can be completed")
    booking.status = BookingStatus.completed
    booking.completed_at = datetime.now(UTC)
    booking.session.status = InterviewStatus.completed
    _event(
        db,
        booking,
        invitation=invitation,
        event_type=operation,
        actor_source="recruiter",
        actor_id=actor_id,
        request_id=request_id,
        idempotency_key=idempotency_key,
    )
    db.commit()
    db.refresh(booking)
    return booking
