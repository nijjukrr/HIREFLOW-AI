from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import select

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.api.routes.invitations import CandidateAccess, CandidateMutation
from backend.app.db.models import InterviewAvailabilitySlot, InterviewBooking, Role
from backend.app.interviews.service import tenant_session_or_404
from backend.app.scheduling.service import (
    ACTIVE_BOOKING_STATES,
    available_slots,
    cancel_booking,
    complete_booking,
    create_availability,
    create_booking,
    queue_reminder,
    reschedule_booking,
)
from backend.app.schemas.scheduling import (
    AvailabilityCreate,
    AvailabilityResponse,
    BookingCancel,
    BookingCreate,
    BookingEventResponse,
    BookingReschedule,
    BookingResponse,
)

recruiter_router = APIRouter(prefix="/scheduling", tags=["scheduling"])
candidate_router = APIRouter(prefix="/candidate-access", tags=["candidate scheduling"])
SchedulingEditor = Annotated[
    Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter))
]
IdempotencyKey = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=200)]


def _booking_response(booking: InterviewBooking) -> BookingResponse:
    return BookingResponse(
        id=booking.id,
        session_id=booking.session_id,
        invitation_id=booking.invitation_id,
        candidate_id=booking.candidate_id,
        slot_id=booking.slot_id,
        replaces_booking_id=booking.replaces_booking_id,
        status=booking.status.value,
        scheduled_start=booking.scheduled_start,
        scheduled_end=booking.scheduled_end,
        timezone=booking.timezone,
        created_by_source=booking.created_by_source,
        confirmed_at=booking.confirmed_at,
        cancelled_at=booking.cancelled_at,
        cancellation_reason=booking.cancellation_reason,
        completed_at=booking.completed_at,
        created_at=booking.created_at,
        events=[
            BookingEventResponse(
                id=item.id,
                event_type=item.event_type,
                actor_source=item.actor_source,
                created_at=item.created_at,
                details=item.details,
            )
            for item in sorted(booking.events, key=lambda event: event.created_at)
        ],
    )


def _slot_response(
    slot: InterviewAvailabilitySlot, active_slot_ids: set[str]
) -> AvailabilityResponse:
    return AvailabilityResponse(
        id=slot.id,
        session_id=slot.session_id,
        start_at=slot.start_at,
        end_at=slot.end_at,
        timezone=slot.timezone,
        available=slot.cancelled_at is None and slot.id not in active_slot_ids,
        cancelled_at=slot.cancelled_at,
    )


def _tenant_booking(
    db: DbSession, booking_id: str, organization_id: str, *, for_update: bool = False
) -> InterviewBooking:
    statement = select(InterviewBooking).where(
        InterviewBooking.id == booking_id,
        InterviewBooking.organization_id == organization_id,
    )
    if for_update:
        statement = statement.with_for_update()
    booking = db.scalar(statement)
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    return booking


@recruiter_router.post(
    "/availability", response_model=AvailabilityResponse, status_code=status.HTTP_201_CREATED
)
def recruiter_create_availability(
    payload: AvailabilityCreate, principal: SchedulingEditor, db: DbSession
) -> AvailabilityResponse:
    session = tenant_session_or_404(db, payload.session_id, principal.organization_id)
    slot = create_availability(
        db,
        session=session,
        start_at=payload.start_at,
        end_at=payload.end_at,
        timezone=payload.timezone,
        actor_id=principal.user.id,
    )
    return _slot_response(slot, set())


@recruiter_router.get("/availability", response_model=list[AvailabilityResponse])
def recruiter_list_availability(
    principal: CurrentPrincipal,
    db: DbSession,
    session_id: Annotated[str, Query(min_length=36, max_length=36)],
) -> list[AvailabilityResponse]:
    tenant_session_or_404(db, session_id, principal.organization_id)
    slots = list(
        db.scalars(
            select(InterviewAvailabilitySlot)
            .where(
                InterviewAvailabilitySlot.organization_id == principal.organization_id,
                InterviewAvailabilitySlot.session_id == session_id,
            )
            .order_by(InterviewAvailabilitySlot.start_at)
        )
    )
    active_ids = set(
        db.scalars(
            select(InterviewBooking.slot_id).where(
                InterviewBooking.organization_id == principal.organization_id,
                InterviewBooking.session_id == session_id,
                InterviewBooking.status.in_(ACTIVE_BOOKING_STATES),
            )
        )
    )
    return [_slot_response(slot, active_ids) for slot in slots]


@recruiter_router.get("/bookings", response_model=list[BookingResponse])
def recruiter_list_bookings(
    principal: CurrentPrincipal,
    db: DbSession,
    session_id: Annotated[str | None, Query()] = None,
) -> list[BookingResponse]:
    statement = select(InterviewBooking).where(
        InterviewBooking.organization_id == principal.organization_id
    )
    if session_id:
        statement = statement.where(InterviewBooking.session_id == session_id)
    bookings = list(db.scalars(statement.order_by(InterviewBooking.created_at.desc())))
    return [_booking_response(item) for item in bookings]


@candidate_router.get("/availability", response_model=list[AvailabilityResponse])
def candidate_list_availability(
    principal: CandidateAccess, db: DbSession
) -> list[AvailabilityResponse]:
    slots = available_slots(db, principal.invitation)
    return [_slot_response(slot, set()) for slot in slots]


@candidate_router.get("/bookings", response_model=list[BookingResponse])
def candidate_list_bookings(principal: CandidateAccess, db: DbSession) -> list[BookingResponse]:
    bookings = list(
        db.scalars(
            select(InterviewBooking)
            .where(
                InterviewBooking.invitation_id == principal.invitation.id,
                InterviewBooking.organization_id == principal.invitation.organization_id,
            )
            .order_by(InterviewBooking.created_at.desc())
        )
    )
    return [_booking_response(item) for item in bookings]


@candidate_router.post(
    "/bookings", response_model=BookingResponse, status_code=status.HTTP_201_CREATED
)
def candidate_create_booking(
    payload: BookingCreate,
    request: Request,
    idempotency_key: IdempotencyKey,
    principal: CandidateMutation,
    db: DbSession,
) -> BookingResponse:
    return _booking_response(
        create_booking(
            db,
            invitation=principal.invitation,
            slot_id=payload.slot_id,
            actor_source="candidate",
            actor_id=None,
            request_id=request.state.request_id,
            idempotency_key=idempotency_key,
        )
    )


@candidate_router.post("/bookings/{booking_id}/reschedule", response_model=BookingResponse)
def candidate_reschedule_booking(
    booking_id: str,
    payload: BookingReschedule,
    request: Request,
    idempotency_key: IdempotencyKey,
    principal: CandidateMutation,
    db: DbSession,
) -> BookingResponse:
    return _booking_response(
        reschedule_booking(
            db,
            invitation=principal.invitation,
            booking_id=booking_id,
            slot_id=payload.slot_id,
            actor_source="candidate",
            actor_id=None,
            request_id=request.state.request_id,
            idempotency_key=idempotency_key,
        )
    )


@candidate_router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse)
def candidate_cancel_booking(
    booking_id: str,
    payload: BookingCancel,
    request: Request,
    idempotency_key: IdempotencyKey,
    principal: CandidateMutation,
    db: DbSession,
) -> BookingResponse:
    return _booking_response(
        cancel_booking(
            db,
            invitation=principal.invitation,
            booking_id=booking_id,
            reason=payload.reason,
            actor_source="candidate",
            actor_id=None,
            request_id=request.state.request_id,
            idempotency_key=idempotency_key,
        )
    )


@recruiter_router.post("/bookings/{booking_id}/reschedule", response_model=BookingResponse)
def recruiter_reschedule_booking(
    booking_id: str,
    payload: BookingReschedule,
    request: Request,
    idempotency_key: IdempotencyKey,
    principal: SchedulingEditor,
    db: DbSession,
) -> BookingResponse:
    booking = _tenant_booking(db, booking_id, principal.organization_id)
    return _booking_response(
        reschedule_booking(
            db,
            invitation=booking.invitation,
            booking_id=booking.id,
            slot_id=payload.slot_id,
            actor_source="recruiter",
            actor_id=principal.user.id,
            request_id=request.state.request_id,
            idempotency_key=idempotency_key,
        )
    )


@recruiter_router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse)
def recruiter_cancel_booking(
    booking_id: str,
    payload: BookingCancel,
    request: Request,
    idempotency_key: IdempotencyKey,
    principal: SchedulingEditor,
    db: DbSession,
) -> BookingResponse:
    booking = _tenant_booking(db, booking_id, principal.organization_id)
    return _booking_response(
        cancel_booking(
            db,
            invitation=booking.invitation,
            booking_id=booking.id,
            reason=payload.reason,
            actor_source="recruiter",
            actor_id=principal.user.id,
            request_id=request.state.request_id,
            idempotency_key=idempotency_key,
        )
    )


@recruiter_router.post("/bookings/{booking_id}/complete", response_model=BookingResponse)
def recruiter_complete_booking(
    booking_id: str,
    request: Request,
    idempotency_key: IdempotencyKey,
    principal: SchedulingEditor,
    db: DbSession,
) -> BookingResponse:
    booking = _tenant_booking(db, booking_id, principal.organization_id)
    return _booking_response(
        complete_booking(
            db,
            booking=booking,
            invitation=booking.invitation,
            actor_id=principal.user.id,
            request_id=request.state.request_id,
            idempotency_key=idempotency_key,
        )
    )


@recruiter_router.post("/bookings/{booking_id}/reminder", response_model=BookingResponse)
def recruiter_queue_reminder(
    booking_id: str,
    request: Request,
    idempotency_key: IdempotencyKey,
    principal: SchedulingEditor,
    db: DbSession,
) -> BookingResponse:
    booking = _tenant_booking(db, booking_id, principal.organization_id)
    return _booking_response(
        queue_reminder(
            db,
            booking=booking,
            invitation=booking.invitation,
            actor_id=principal.user.id,
            request_id=request.state.request_id,
            idempotency_key=idempotency_key,
        )
    )
