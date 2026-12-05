# HireFlow AI 10–15 Minute Demo Script

Use synthetic data only. Do not display tokens, passwords, candidate contact details, raw storage paths or infrastructure secrets.

## Before the audience joins

- Complete the runtime preflight in `DEMO_TROUBLESHOOTING.md`.
- Confirm SMTP is disabled and Gemini is disabled.
- Sign in using a synthetic recruiter account from a private local credential note; never place the password in slides, source control or screen-shared terminals.
- Open the dashboard, demo job, candidate, interview, scheduling, Evaluation Lab and Execution Audit in separate tabs.
- Keep a prerecorded synthetic transcript/evidence path ready if live audio is slow.

## Minute 1–2 — Product framing

“HireFlow turns resume and interview material into traceable evidence for recruiter review. It does not automatically reject candidates or infer personality, emotion or honesty. Missing evidence means unknown—not lack of skill.”

Show the recruiter dashboard and point out organization isolation, human review and auditability.

## Minute 3–4 — Job and criteria

Open the synthetic technical job for **HireFlow Demo Technologies**. Show five competencies with explicit terms, weights and required/optional status. Explain that criteria are versioned and evaluations preserve the configuration used.

## Minute 5–6 — Invitation and consent

Open a synthetic candidate interview. Show the masked invitation destination and single-purpose link state. Explain that accepting an invitation is separate from accepting recording/transcription/AI-processing consent. Show the versioned notice and revocation behavior.

Do not send an email during the demo. Use an already-created synthetic invitation or the local development link.

## Minute 7–9 — Interview preparation

Show interview type, difficulty, competency selection and follow-up limit. Generate or open deterministic questions, inspect their criterion/evidence provenance, then show proposed and approved revisions. Emphasize that candidate qualifications are never invented.

## Minute 10–12 — Evidence and summary

Use the prepared synthetic interview. Show transcript timestamps, approved segment linkage, direct/related/human-verification/not-evidenced states and reviewer action. Open the summary, evidence references, criterion coverage and revision history. Explain stale-summary detection after an evidence review changes.

## Minute 13–15 — Human control, audit and scheduling

Show separate summary approval, Execution Audit correlation/redaction, and candidate scheduling in Asia/Kolkata with UTC persistence. Demonstrate booking history, reschedule/cancellation states and idempotency conceptually. Close with consent revocation/redaction and the absence of automatic hiring decisions.

## Credentials handling

- Store the synthetic recruiter email/password only in a private local note or password manager.
- Paste credentials before screen sharing where possible.
- Never show bearer tokens, invitation fragments, SMTP credentials or `.env` files.
- Rotate or delete demo credentials through an approved process after the event.

## Backup demonstration plan

If live audio/model processing is slow or unavailable:

1. State clearly: “This is a prerecorded synthetic processing result from the same local workflow.”
2. Use the retained synthetic transcript, answer-evidence and summary records.
3. Demonstrate provenance, human review, staleness, audit and scheduling—these do not require a new model call.
4. Do not imply that a skipped live inference succeeded.

If the entire local stack is unavailable, use screenshots or a recording from the verified synthetic acceptance run and label the session **recorded fallback—not live runtime**.
