from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from backend.app.api.routes.invitations import _exchange_limiter
from backend.app.db.models import InterviewBooking, NotificationOutbox
from backend.tests.test_candidate_invitations import (
    _create_invitation,
    _exchange,
    _session,
)


def _accepted_candidate(client, db, synthetic_pdf):
    _exchange_limiter._local.clear()
    headers, _, session_id = _session(client, db, synthetic_pdf, "schedule@example.com")
    invitation = _create_invitation(client, headers, session_id)
    _, csrf = _exchange(client, invitation["invitation_url"])
    candidate_headers = {"X-CSRF-Token": csrf}
    accepted = client.post(
        "/api/v1/candidate-access/invitation-decision",
        headers=candidate_headers,
        json={"decision": "accepted"},
    )
    assert accepted.status_code == 200
    return headers, candidate_headers, session_id


def test_booking_is_idempotent_and_cannot_double_book(client, db, synthetic_pdf):
    headers, candidate_headers, session_id = _accepted_candidate(client, db, synthetic_pdf)
    start = datetime.now(UTC) + timedelta(days=3)
    slot = client.post(
        "/api/v1/scheduling/availability",
        headers=headers,
        json={
            "session_id": session_id,
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(minutes=45)).isoformat(),
            "timezone": "Asia/Kolkata",
        },
    )
    assert slot.status_code == 201, slot.text
    mutation_headers = {**candidate_headers, "Idempotency-Key": "booking-retry-001"}
    first = client.post(
        "/api/v1/candidate-access/bookings",
        headers=mutation_headers,
        json={"slot_id": slot.json()["id"]},
    )
    second = client.post(
        "/api/v1/candidate-access/bookings",
        headers=mutation_headers,
        json={"slot_id": slot.json()["id"]},
    )
    assert first.status_code == 201, first.text
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert db.scalar(select(func.count()).select_from(InterviewBooking)) == 1
    assert db.scalar(select(func.count()).select_from(NotificationOutbox)) == 2


def test_reschedule_preserves_history_and_cancel_is_safe(client, db, synthetic_pdf):
    headers, candidate_headers, session_id = _accepted_candidate(client, db, synthetic_pdf)
    start = datetime.now(UTC) + timedelta(days=4)
    slots = []
    for offset in (0, 2):
        response = client.post(
            "/api/v1/scheduling/availability",
            headers=headers,
            json={
                "session_id": session_id,
                "start_at": (start + timedelta(hours=offset)).isoformat(),
                "end_at": (start + timedelta(hours=offset, minutes=45)).isoformat(),
                "timezone": "Asia/Kolkata",
            },
        )
        slots.append(response.json()["id"])
    booked = client.post(
        "/api/v1/candidate-access/bookings",
        headers={**candidate_headers, "Idempotency-Key": "initial-booking"},
        json={"slot_id": slots[0]},
    ).json()
    moved = client.post(
        f"/api/v1/candidate-access/bookings/{booked['id']}/reschedule",
        headers={**candidate_headers, "Idempotency-Key": "move-booking-001"},
        json={"slot_id": slots[1]},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["replaces_booking_id"] == booked["id"]
    cancelled = client.post(
        f"/api/v1/candidate-access/bookings/{moved.json()['id']}/cancel",
        headers={**candidate_headers, "Idempotency-Key": "cancel-booking-001"},
        json={"reason": "Synthetic cancellation"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    history = client.get("/api/v1/candidate-access/bookings", headers=candidate_headers).json()
    assert {item["status"] for item in history} == {"rescheduled", "cancelled"}


def test_timezone_and_candidate_authorization(client, db, synthetic_pdf):
    headers, _, session_id = _session(client, db, synthetic_pdf, "timezone@example.com")
    start = datetime(2027, 3, 14, 6, 30, tzinfo=UTC)
    slot = client.post(
        "/api/v1/scheduling/availability",
        headers=headers,
        json={
            "session_id": session_id,
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(hours=1)).isoformat(),
            "timezone": "America/New_York",
        },
    )
    assert slot.status_code == 201
    unauthenticated = client.get("/api/v1/candidate-access/availability")
    assert unauthenticated.status_code == 401
    invalid = client.post(
        "/api/v1/scheduling/availability",
        headers=headers,
        json={
            "session_id": session_id,
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(hours=1)).isoformat(),
            "timezone": "Mars/Olympus",
        },
    )
    assert invalid.status_code == 422
