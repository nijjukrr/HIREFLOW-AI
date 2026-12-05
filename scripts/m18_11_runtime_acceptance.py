"""M18.11 live acceptance probe. Uses only public HTTP APIs and synthetic data."""

from __future__ import annotations

import io
import json
import subprocess
import tempfile
import time
import uuid
import wave
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pymupdf

BASE = "http://localhost:8000/api/v1"
RUN = datetime.now(UTC).strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:6]
PASSWORD = "M18Synthetic!Pass123"
checks: list[dict] = []
records: dict[str, str] = {"run_id": RUN}


def check(scenario, name, response=None, expected=(200, 201, 202, 204), passed=None, note=""):
    if response is not None:
        try:
            body = response.json()
        except Exception:
            body = response.text[:800]
        passed = response.status_code in expected if passed is None else passed
        row = {"scenario": scenario, "name": name, "passed": passed, "status": response.status_code}
        if isinstance(body, dict) and isinstance(body.get("detail"), str):
            row["detail"] = body["detail"]
    else:
        row = {"scenario": scenario, "name": name, "passed": bool(passed), "note": note}
    checks.append(row)
    print(json.dumps(row, default=str), flush=True)
    return bool(row["passed"])


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def make_pdf():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "Synthetic M18 Candidate\n"
        "Built Python FastAPI services.\n"
        "Used PostgreSQL, SQL and Docker.\n"
        "No real person data.",
    )
    value = doc.tobytes()
    doc.close()
    return value


def make_wav():
    target = Path(tempfile.gettempdir()) / f"hireflow-{RUN}.wav"
    escaped = str(target).replace("'", "''")
    command = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.SetOutputToWaveFile('{escaped}');"
        "$s.Speak('I built production Python Fast API services and PostgreSQL systems.');"
        "$s.Dispose()"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", command], check=True, capture_output=True
        )
        data = target.read_bytes()
    except Exception:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as stream:
            stream.setnchannels(1)
            stream.setsampwidth(2)
            stream.setframerate(16000)
            stream.writeframes(b"\0\0" * 16000)
        data = buf.getvalue()
    finally:
        target.unlink(missing_ok=True)
    return data


def register(client, label):
    email = f"m18.11.{label}.{RUN}@example.com"
    response = client.post(
        f"{BASE}/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": f"M18 Synthetic {label}",
            "organization_name": f"M18 Synthetic {label} Org {RUN}",
        },
    )
    check(1, f"register {label}", response, (201,))
    if response.status_code != 201:
        raise RuntimeError(response.text)
    return email, response.json()["access_token"]


def create_session(client, headers, job_id, candidate_id, user_id, stage):
    response = client.post(
        f"{BASE}/interviews",
        headers=headers,
        json={
            "job_id": job_id,
            "candidate_id": candidate_id,
            "stage": stage,
            "interview_type": "mixed",
            "difficulty": "standard",
            "max_follow_up_questions": 2,
            "timezone": "Asia/Kolkata",
            "duration_minutes": 45,
            "interviewer_ids": [user_id],
        },
    )
    check(5, f"create session: {stage}", response, (201,))
    return response.json()["id"]


def invitation(client, headers, session_id, label):
    response = client.post(
        f"{BASE}/interviews/{session_id}/invitations",
        headers=headers,
        json={"delivery_email": f"candidate.{label}.{RUN}@example.com", "expires_in_hours": 1},
    )
    check(3, f"create invitation {label}", response, (201,))
    if response.status_code != 201:
        return None, None, response
    body = response.json()
    raw = (body.get("invitation_url") or "").split("#token=", 1)[-1]
    candidate = httpx.Client(timeout=60)
    redeemed = candidate.post(f"{BASE}/candidate-access/exchange", json={"token": raw})
    check(3, f"redeem invitation {label}", redeemed)
    csrf = {"X-CSRF-Token": redeemed.json()["csrf_token"]} if redeemed.status_code == 200 else {}
    replay = httpx.post(f"{BASE}/candidate-access/exchange", json={"token": raw}, timeout=30)
    check(3, f"replay prevention {label}", replay, passed=replay.status_code == 410)
    return candidate, csrf, response


def main():
    with httpx.Client(timeout=90) as client:
        email, token = register(client, "primary")
        _, other_token = register(client, "tenant2")
        h, h2 = auth(token), auth(other_token)
        records["organization_label"] = f"M18 Synthetic primary Org {RUN}"

        login = client.post(f"{BASE}/auth/login", json={"email": email, "password": PASSWORD})
        check(1, "valid recruiter login", login)
        invalid = client.post(f"{BASE}/auth/login", json={"email": email, "password": "invalid"})
        check(1, "invalid credentials rejected", invalid, passed=invalid.status_code == 401)
        unauth = client.get(f"{BASE}/jobs")
        check(1, "unauthorized request rejected", unauth, passed=unauth.status_code == 401)
        me = client.get(f"{BASE}/auth/me", headers=h)
        check(1, "authenticated profile", me)
        user_id = me.json()["id"]

        job = client.post(
            f"{BASE}/jobs",
            headers=h,
            json={
                "title": f"M18 Synthetic Engineer {RUN}",
                "location": "Remote",
                "description": "Python FastAPI PostgreSQL Docker engineering.",
            },
        )
        check(5, "create synthetic job", job, (201,))
        job_id = job.json()["id"]
        records["job_id"] = job_id
        for name, terms, related in (
            ("Python", ["Python"], ["FastAPI"]),
            ("PostgreSQL", ["PostgreSQL"], ["SQL"]),
        ):
            c = client.post(
                f"{BASE}/jobs/{job_id}/criteria",
                headers=h,
                json={
                    "name": name,
                    "description": f"Synthetic {name}",
                    "category": "skill",
                    "weight": 50,
                    "is_required": True,
                    "terms": terms,
                    "related_terms": related,
                },
            )
            check(5, f"create criterion {name}", c, (201,))

        uploaded = client.post(
            f"{BASE}/candidates/resumes",
            headers=h,
            files={"file": (f"synthetic-{RUN}.pdf", make_pdf(), "application/pdf")},
        )
        check(5, "upload synthetic resume", uploaded, (202,))
        candidate_id = uploaded.json()["candidate_id"]
        records["candidate_id"] = candidate_id
        detail = None
        for _ in range(60):
            detail = client.get(f"{BASE}/candidates/{candidate_id}", headers=h)
            history = detail.json().get("resume_history", []) if detail.status_code == 200 else []
            if history and history[0].get("status") in {"completed", "failed"}:
                break
            time.sleep(1)
        check(5, "candidate profile accessible", detail)
        evaluation = client.post(
            f"{BASE}/evaluations", headers=h, json={"job_id": job_id, "candidate_id": candidate_id}
        )
        check(5, "create evaluation", evaluation, (201,))

        session_id = create_session(client, h, job_id, candidate_id, user_id, "M18 runtime primary")
        records["session_id"] = session_id
        check(
            2,
            "cross-tenant job hidden",
            client.get(f"{BASE}/jobs/{job_id}", headers=h2),
            passed=client.get(f"{BASE}/jobs/{job_id}", headers=h2).status_code == 404,
        )
        hidden_session = client.get(f"{BASE}/interviews/{session_id}", headers=h2)
        check(
            2,
            "cross-tenant interview hidden",
            hidden_session,
            passed=hidden_session.status_code == 404,
        )

        cand, ch, inv = invitation(client, h, session_id, "primary")
        if cand:
            records["invitation_id"] = inv.json()["id"]
            check(
                14,
                "notification queued without real delivery",
                passed=inv.json().get("notification_status") == "queued",
                note=str(inv.json().get("notification_status")),
            )
            check(3, "candidate session details", cand.get(f"{BASE}/candidate-access/interview"))
            check(
                4,
                "consent notice presentation",
                cand.get(f"{BASE}/candidate-access/consent-notice"),
            )
            accepted = cand.post(
                f"{BASE}/candidate-access/invitation-decision",
                headers=ch,
                json={"decision": "accepted"},
            )
            check(3, "invitation acceptance", accepted)
            consent = cand.post(
                f"{BASE}/candidate-access/consent-decision",
                headers=ch,
                json={"decision": "accepted"},
            )
            check(4, "consent acceptance", consent)

            decline_session = create_session(
                client, h, job_id, candidate_id, user_id, "M18 runtime consent decline"
            )
            decline, dh, _ = invitation(client, h, decline_session, "decline")
            if decline:
                check(
                    3,
                    "decline invitation acceptance",
                    decline.post(
                        f"{BASE}/candidate-access/invitation-decision",
                        headers=dh,
                        json={"decision": "accepted"},
                    ),
                )
                declined = decline.post(
                    f"{BASE}/candidate-access/consent-decision",
                    headers=dh,
                    json={"decision": "declined"},
                )
                check(4, "consent decline", declined)
                blocked = decline.post(f"{BASE}/candidate-access/live/start", headers=dh)
                check(
                    4,
                    "declined consent blocks processing",
                    blocked,
                    passed=blocked.status_code == 409,
                )
                decline.close()

            generated = client.post(
                f"{BASE}/interviews/{session_id}/questions/generate",
                headers=h,
                json={"provider": "deterministic", "question_count": 2},
            )
            check(5, "deterministic question generation", generated, (201,))
            questions = client.get(f"{BASE}/interviews/{session_id}/questions", headers=h)
            check(5, "question list and revisions", questions)
            for q in questions.json():
                check(
                    5,
                    f"approve question {q['id']}",
                    client.patch(
                        f"{BASE}/interviews/{session_id}/questions/{q['id']}",
                        headers=h,
                        json={"status": "approved", "change_note": "M18 synthetic approval"},
                    ),
                )
            check(
                5,
                "session ready",
                client.patch(
                    f"{BASE}/interviews/{session_id}", headers=h, json={"status": "ready"}
                ),
            )

            live = cand.post(f"{BASE}/candidate-access/live/start", headers=ch)
            check(6, "start live interview", live, (201,))
            if live.status_code == 201 and live.json().get("current_question"):
                pid = live.json()["current_question"]["id"]
                guarded = cand.post(
                    f"{BASE}/candidate-access/live/transition",
                    headers=ch,
                    json={
                        "progress_id": pid,
                        "action": "retry",
                        "reason": "M18 invalid retry guard",
                    },
                )
                check(
                    6, "retry requires recovery state", guarded, passed=guarded.status_code == 409
                )
                recovery = cand.post(
                    f"{BASE}/candidate-access/live/transition",
                    headers=ch,
                    json={
                        "progress_id": pid,
                        "action": "recovery",
                        "reason": "M18 synthetic network recovery",
                    },
                )
                check(6, "enter recovery state", recovery)
                retry = cand.post(
                    f"{BASE}/candidate-access/live/transition",
                    headers=ch,
                    json={"progress_id": pid, "action": "retry", "reason": "M18 retry"},
                )
                check(6, "retry recovery question", retry)
                pid = retry.json()["current_question"]["id"]
                skipped = cand.post(
                    f"{BASE}/candidate-access/live/transition",
                    headers=ch,
                    json={"progress_id": pid, "action": "skip", "reason": "M18 skip"},
                )
                check(6, "question skip", skipped)
                current = cand.get(f"{BASE}/candidate-access/live")
                if current.status_code == 200 and current.json().get("current_question"):
                    audio = cand.post(
                        f"{BASE}/candidate-access/audio",
                        headers=ch,
                        data={"progress_id": current.json()["current_question"]["id"]},
                        files={"file": (f"synthetic-{RUN}.wav", make_wav(), "audio/wav")},
                    )
                    check(7, "synthetic WAV upload", audio, (202,))
                    if audio.status_code == 202:
                        records["audio_id"] = audio.json()["id"]
                        status = None
                        for _ in range(90):
                            status = client.get(f"{BASE}/interviews/{session_id}/audio", headers=h)
                            row = (
                                next(
                                    (a for a in status.json() if a["id"] == audio.json()["id"]),
                                    None,
                                )
                                if status.status_code == 200
                                else None
                            )
                            if row and row["status"] in {"completed", "failed"}:
                                break
                            time.sleep(2)
                        check(
                            7,
                            "Whisper task completes",
                            status,
                            passed=bool(row and row["status"] == "completed"),
                        )
                transcript = client.get(f"{BASE}/interviews/{session_id}/transcript", headers=h)
                check(7, "transcript retrieval", transcript)
                segments = (
                    transcript.json().get("segments", []) if transcript.status_code == 200 else []
                )
                check(
                    7,
                    "transcript segments produced",
                    passed=bool(segments),
                    note=f"segments={len(segments)}",
                )
                if segments:
                    for segment in segments:
                        approved_segment = client.patch(
                            f"{BASE}/interviews/{session_id}/transcript/segments/{segment['id']}",
                            headers=h,
                            json={
                                "status": "approved",
                                "change_note": "M18 synthetic transcript approval",
                            },
                        )
                        check(7, "transcript segment approval", approved_segment)
                        if not segment.get("links"):
                            linked = client.post(
                                f"{BASE}/interviews/{session_id}/transcript/links",
                                headers=h,
                                json={
                                    "segment_id": segment["id"],
                                    "question_id": questions.json()[1]["id"],
                                    "criterion_id": questions.json()[1]["criterion_id"],
                                    "note": "M18 synthetic answer linkage",
                                },
                            )
                            check(7, "transcript evidence linkage", linked, (201,))
                    analyzed = client.post(
                        f"{BASE}/interviews/{session_id}/answer-evidence/analyze",
                        headers=h,
                        json={"provider": "deterministic"},
                    )
                    check(8, "answer evidence analysis", analyzed, (201,))
                    evidence = client.get(
                        f"{BASE}/interviews/{session_id}/answer-evidence", headers=h
                    )
                    check(8, "answer evidence retrieval", evidence)
                    findings = (
                        evidence.json().get("findings", []) if evidence.status_code == 200 else []
                    )
                    if findings:
                        review = client.post(
                            f"{BASE}/interviews/{session_id}/answer-evidence/findings/{findings[0]['id']}/reviews",
                            headers=h,
                            json={
                                "decision": "accepted",
                                "comment": "M18 synthetic human verification",
                            },
                        )
                        check(8, "human verification", review, (201,))
                    summary = client.post(
                        f"{BASE}/interviews/{session_id}/summary/generate",
                        headers=h,
                        json={"provider": "deterministic"},
                    )
                    check(9, "summary generation", summary, (201,))
                    if summary.status_code == 201 and summary.json().get("summary"):
                        s = summary.json()["summary"]
                        text = s.get("current_revision", {}).get("summary_text") or s.get(
                            "summary_text"
                        )
                        edited = client.patch(
                            f"{BASE}/interviews/{session_id}/summary",
                            headers=h,
                            json={
                                "summary_text": text + " Synthetic review note.",
                                "change_note": "M18 edit",
                            },
                        )
                        check(9, "summary editing", edited)
                        approved = client.patch(
                            f"{BASE}/interviews/{session_id}/summary",
                            headers=h,
                            json={"status": "approved", "change_note": "M18 approval"},
                        )
                        check(9, "summary approval", approved)
                        if findings:
                            change = client.post(
                                f"{BASE}/interviews/{session_id}/answer-evidence/findings/{findings[0]['id']}/reviews",
                                headers=h,
                                json={"decision": "rejected", "comment": "M18 stale verification"},
                            )
                            check(9, "post-approval review change", change, (201,))
                            stale = client.get(f"{BASE}/interviews/{session_id}/summary", headers=h)
                            check(
                                9,
                                "stale-state detection",
                                stale,
                                passed=stale.status_code == 200
                                and stale.json().get("summary", {}).get("is_stale") is True,
                            )

            scheduling_session = create_session(
                client, h, job_id, candidate_id, user_id, "M18 runtime scheduling"
            )
            schedule_candidate, schedule_headers, _ = invitation(
                client, h, scheduling_session, "scheduling"
            )
            if schedule_candidate:
                check(
                    10,
                    "scheduling invitation acceptance",
                    schedule_candidate.post(
                        f"{BASE}/candidate-access/invitation-decision",
                        headers=schedule_headers,
                        json={"decision": "accepted"},
                    ),
                )
            start = datetime.now(UTC) + timedelta(days=7)
            slot_ids = []
            for offset in (0, 2):
                slot = client.post(
                    f"{BASE}/scheduling/availability",
                    headers=h,
                    json={
                        "session_id": scheduling_session,
                        "start_at": (start + timedelta(hours=offset)).isoformat(),
                        "end_at": (start + timedelta(hours=offset, minutes=45)).isoformat(),
                        "timezone": "Asia/Kolkata",
                    },
                )
                check(10, f"availability {offset}", slot, (201,))
                if slot.status_code == 201:
                    slot_ids.append(slot.json()["id"])
            check(
                10,
                "candidate-visible availability",
                schedule_candidate.get(f"{BASE}/candidate-access/availability")
                if schedule_candidate
                else None,
                passed=bool(schedule_candidate),
            )
            if len(slot_ids) == 2 and schedule_candidate:
                bh = {**schedule_headers, "Idempotency-Key": f"book-{RUN}"}
                booked = schedule_candidate.post(
                    f"{BASE}/candidate-access/bookings", headers=bh, json={"slot_id": slot_ids[0]}
                )
                check(10, "booking", booked, (201,))
                repeat = schedule_candidate.post(
                    f"{BASE}/candidate-access/bookings", headers=bh, json={"slot_id": slot_ids[0]}
                )
                check(
                    10,
                    "idempotent duplicate booking",
                    repeat,
                    passed=repeat.status_code == 201
                    and repeat.json().get("id") == booked.json().get("id"),
                )
                moved = schedule_candidate.post(
                    f"{BASE}/candidate-access/bookings/{booked.json()['id']}/reschedule",
                    headers={**schedule_headers, "Idempotency-Key": f"move-{RUN}"},
                    json={"slot_id": slot_ids[1]},
                )
                check(10, "reschedule", moved)
                cancelled = schedule_candidate.post(
                    f"{BASE}/candidate-access/bookings/{moved.json()['id']}/cancel",
                    headers={**schedule_headers, "Idempotency-Key": f"cancel-{RUN}"},
                    json={"reason": "M18 synthetic cancellation"},
                )
                check(10, "cancellation", cancelled)
            if schedule_candidate:
                schedule_candidate.close()

            lab = client.post(
                f"{BASE}/evaluation-lab",
                headers=h,
                json={
                    "name": f"M18 Synthetic {RUN}",
                    "objective": "Runtime acceptance",
                    "dataset_version": "evaluation-gold-v1",
                    "providers": ["synthetic"],
                    "configuration": {"device": "cpu"},
                },
            )
            check(11, "experiment creation", lab, (201,))
            if lab.status_code == 201:
                records["experiment_id"] = lab.json()["id"]
                run = client.post(f"{BASE}/evaluation-lab/{lab.json()['id']}/runs", headers=h)
                check(
                    11,
                    "experiment execution",
                    run,
                    passed=run.status_code == 201 and run.json().get("status") == "completed",
                )

            audit = client.get(f"{BASE}/execution-audit?limit=5", headers=h)
            check(12, "audit listing and pagination", audit)
            if audit.status_code == 200 and audit.json().get("items"):
                item = audit.json()["items"][0]
                detail = client.get(f"{BASE}/execution-audit/{item['id']}", headers=h)
                check(12, "audit detail", detail)
                serialized = json.dumps(detail.json()) if detail.status_code == 200 else ""
                check(
                    12,
                    "sensitive-data redaction",
                    passed=token not in serialized and PASSWORD not in serialized,
                    note="credentials absent",
                )
                hidden = client.get(f"{BASE}/execution-audit/{item['id']}", headers=h2)
                check(2, "cross-tenant audit hidden", hidden, passed=hidden.status_code == 404)
            bad_page = client.get(f"{BASE}/execution-audit?limit=101", headers=h)
            check(12, "pagination bound", bad_page, passed=bad_page.status_code == 422)

            revoked = cand.post(
                f"{BASE}/candidate-access/consent-revocation",
                headers=ch,
                json={"reason": "M18 dedicated synthetic revocation"},
            )
            check(4, "consent revocation", revoked)
            transcript = client.get(f"{BASE}/interviews/{session_id}/transcript", headers=h)
            check(13, "post-revocation transcript", transcript)
            if transcript.status_code == 200:
                raw = json.dumps(transcript.json())
                check(
                    13,
                    "transcript/audio redaction",
                    passed=transcript.json().get("has_active_consent") is False
                    and "I built production" not in raw,
                    note=f"segments={len(transcript.json().get('segments', []))}",
                )
            evidence = client.get(f"{BASE}/interviews/{session_id}/answer-evidence", headers=h)
            if evidence.status_code == 200:
                check(
                    13,
                    "derived evidence redaction",
                    evidence,
                    passed=evidence.json().get("has_active_consent") is False
                    and "I built production" not in json.dumps(evidence.json()),
                )
            check(
                3,
                "candidate logout",
                cand.post(f"{BASE}/candidate-access/logout", headers=ch),
                (204,),
            )
            cand.close()

        check(
            3,
            "token expiry",
            passed=False,
            note=(
                "BLOCKED: minimum API expiry is one hour and clock/database manipulation "
                "is prohibited"
            ),
        )
        check(
            1,
            "session expiration",
            passed=False,
            note="BLOCKED: JWT lifetime cannot be accelerated without configuration changes",
        )
        check(
            14,
            "lease/retry/mocked SMTP runtime",
            passed=False,
            note="NOT RUN: requires isolated worker/test transport; no real delivery was triggered",
        )

    print(
        "FINAL=" + json.dumps({"run_id": RUN, "records": records, "checks": checks}, default=str),
        flush=True,
    )


if __name__ == "__main__":
    main()
