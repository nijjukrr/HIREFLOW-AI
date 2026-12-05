# Interview Workflow User Guide

This guide is written for a recruiter or founder. HireFlow supports human review; it does not make the hiring decision.

## 1. Prepare the job

1. Sign in and open **Jobs**.
2. Select the role.
3. Open its evidence criteria.
4. Confirm that each criterion describes job-related evidence only.

Success looks like a numbered criteria version with a configured weight. If no criteria appear, finish the job setup before creating the interview.

## 2. Create the interview

1. Open **Interviews**.
2. Select **Create session**.
3. Choose a job and a processed candidate.
4. Enter a short stage name, such as `Technical screen`.
5. Choose the interview type and difficulty.
6. After choosing a job, select competencies. Leaving all unchecked includes every job criterion.
7. Set the maximum number of follow-up questions.
8. Add an optional schedule and confirm the duration.
9. Select **Create session**.

Success looks like a confirmation message and a new session card. If creation appears unavailable, first confirm that a job and a candidate with a completed resume are selected. If the whole page is unavailable, check Docker/API health rather than repeatedly submitting the form.

## 3. Prepare questions

1. Open the new session.
2. Confirm the lead interviewer.
3. Keep **Deterministic** selected unless an approved provider is configured.
4. Select **Generate questions**.
5. Read every question and its evidence rationale.
6. Edit if needed, then approve each question separately.

Missing resume evidence is a reason to clarify, not proof that the candidate lacks the skill.

## 4. Invite the candidate

1. Confirm the synthetic or authorized destination address.
2. Choose an expiry period.
3. Confirm the consent-notice version.
4. Select **Create invitation**.
5. Copy the single-use link immediately. With SMTP disabled, no email will be sent.

Invitation acceptance does not grant recording consent. The candidate makes those decisions separately.

## 5. Candidate consent and interview

1. The candidate opens the invitation link.
2. They accept or decline the invitation.
3. They read the consent notice and independently accept or decline processing.
4. After questions are approved and consent is active, the recruiter marks the session ready.
5. The candidate starts and proceeds question by question.

If microphone access is unavailable, do not claim recording succeeded. Use the approved synthetic WAV fallback and disclose its origin.

## 6. Review transcript and evidence

1. Wait for Whisper status to become completed.
2. Read and, if necessary, edit each transcript segment.
3. Approve segments only after checking them.
4. Link each approved segment to the correct question.
5. Run **Analyze answer evidence**.
6. Review direct, related and semantic-only evidence separately.
7. Accept, reject or correct every finding using a clear comment.

Semantic similarity is a retrieval aid, not proof of competency. Uncertain or semantic-only evidence belongs in human verification.

## 7. Review the summary

1. Generate the deterministic summary.
2. Check the question and criterion sections against the transcript.
3. Edit the proposed narrative if needed.
4. Save the edit as a separate revision.
5. Approve the summary separately.

If evidence later changes, HireFlow displays a stale warning. Regenerate only after reviewing the new evidence. Earlier approved revisions remain in history.

## 8. Revoke consent

Use **Revoke consent** only after confirming the candidate request. Revocation stops future processing, deletes raw audio, redacts transcript/evidence/summary content and preserves the audit history. This action cannot be used merely to clean up a demo.

## Before a presentation

1. Confirm Docker Desktop is running.
2. Confirm PostgreSQL, Redis, API, frontend and worker are healthy.
3. Confirm API and frontend return HTTP 200 and Celery returns `pong`.
4. Keep SMTP and Gemini disabled unless separately approved.
5. Use synthetic records only.
6. Keep the prerecorded synthetic audio fallback ready.
