# HireFlow AI Live Interview Demonstration

Date: 2026-12-05 (Asia/Calcutta)

## Demonstration record

- Organization: `M18 Synthetic primary Org 202612050812082330a2`
- Session stage: `Founder live demo 2026-12-05`
- Session ID: `430ccfe2-3fd0-490e-963c-b8a946d41503`
- All candidate identity, resume, email and audio data were synthetic.
- SMTP and Gemini remained disabled.

## Recruiter workflow

| Stage | Result | Live evidence |
| --- | --- | --- |
| Login and dashboard | PASS | Real browser login succeeded and organization-scoped navigation rendered. |
| Job and criteria | PASS | Version 2 configuration displayed Python and PostgreSQL criteria. |
| Create interview session | PASS | Browser form submitted every visible field; API returned 201; session persisted. |
| Interviewer assignment | PASS | Synthetic recruiter persisted as lead interviewer. |
| Question generation | PASS | Deterministic provider generated one grounded question per selected criterion. |
| Question approval | PASS | Both questions advanced to approved revision 2. |
| Candidate invitation | PASS | Invitation created for a masked synthetic address; delivery remained queued with SMTP disabled. |

## Candidate workflow

| Stage | Result | Live evidence |
| --- | --- | --- |
| Redeem invitation | PASS | Candidate page displayed the synthetic job/session and masked destination. |
| Accept invitation | PASS | UI explicitly kept invitation acceptance separate from processing consent. |
| Consent notice | PASS | `interview-processing-v1` and all processing purposes were displayed. |
| Accept consent | PASS | Candidate consent enabled the live interview and recruiter processing controls. |
| Start interview | PASS | Approved questions appeared one at a time with progress state. |
| Browser microphone | BLOCKED | The in-app automation browser remained on `Requesting microphone…` and exposed no permission surface. This is a browser-environment limitation, not proof of an application failure. |
| Skip and completion | PASS | Both skips advanced correctly and the candidate completion screen rendered. |

## Audio, evidence and assessment

| Stage | Result | Live evidence |
| --- | --- | --- |
| Synthetic WAV upload | PASS | Recruiter selected `hireflow-founder-live-demo.wav`; private processing started automatically. |
| Whisper transcription | PASS | `openai/whisper-tiny` completed an 11.897-second file and produced two timestamped segments. |
| Transcript approval | PASS | Both segments were approved and linked to interview questions/criteria. |
| Answer evidence | PASS | Python produced direct term evidence; PostgreSQL produced a 0.54 semantic retrieval signal requiring human verification. |
| Human review | PASS | Python was accepted then re-opened for verification; unsupported PostgreSQL evidence was rejected conservatively. |
| Summary | PASS | Deterministic summary generated, edited and approved as revision 3. |
| Stale-state warning | PASS | A later evidence-review decision immediately displayed the stale-summary warning. |
| Revision history | PASS | Proposed revisions 1 and 2 plus approved revision 3 remained visible. |
| Consent revocation | PASS | Recruiter revocation preserved history while disabling future processing. |
| Redaction | PASS | Audio became `purged_on_revocation`; transcripts, findings and all summary revisions were redacted. |

## Failure handling demonstrated

- Invalid question retry was previously verified to return HTTP 409 until the run enters recovery state.
- Candidate consent decline was previously verified to block consent-dependent processing with HTTP 409.
- Invitation replay was verified to return HTTP 410.
- Question skip, human-verification routing, stale summary and consent redaction were demonstrated live.
- Time-based invitation expiry was not accelerated because changing clocks or database timestamps was prohibited.
- A forced Whisper failure was not introduced into the live environment.

## Runtime interruptions

Docker Desktop stopped twice during this demonstration. Each recovery reused the exact existing container IDs, images, network and four persistent volumes. No Compose recreation, migration, rebuild or storage initialization occurred.

## Demonstration status

The complete supported workflow is usable when the local Docker runtime is available. For a live audience, keep Docker Desktop visible, perform the health preflight immediately before presenting and retain the prerecorded synthetic fallback.
