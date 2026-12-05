# HireFlow AI Demo Readiness Report

Date: 2026-12-05 (Asia/Calcutta)
Final decision: **READY FOR LIVE DEMO**

## Runtime preflight

| Check | Result | Evidence |
| --- | --- | --- |
| Docker engine | PASS | `desktop-linux`; Docker Engine 29.10.1 |
| PostgreSQL | PASS | Existing container healthy; database `hireflow`; Alembic `0015_execution_audit` |
| Redis | PASS | Existing container healthy; `PING` returned `PONG` |
| API | PASS | `GET /health` returned HTTP 200 and `{"status":"ok","service":"api"}` |
| Frontend | PASS | `http://localhost:5173` returned HTTP 200 |
| Celery | PASS | Existing worker returned `pong`; one node online |
| Persistent storage | PASS | PostgreSQL, Redis, resume and Hugging Face cache volumes retained their original identities and mount points |

No service was rebuilt, recreated or restarted during this smoke test. No migration or storage initialization ran.

## Synthetic run

- Run ID: `202612050812082330a2`
- Organization: `M18 Synthetic primary Org 202612050812082330a2`
- Data origin: newly generated synthetic resume, candidate identity, email destinations, interview answers and WAV audio.
- Records were created only through supported public application APIs and retained for the demo/audit trail.
- A second synthetic tenant was created solely to verify tenant isolation.
- SMTP remained disabled. Invitation notifications were queued but no email was delivered.
- Gemini remained disabled and no paid external call was made.

## Workflow results

| Workflow | Result | Actual result |
| --- | --- | --- |
| Recruiter registration, login and authenticated profile | PASS | Registration returned 201; login and profile returned 200; invalid credentials and unauthenticated access returned 401 |
| Tenant isolation | PASS | Cross-tenant job, interview and audit access returned 404 |
| Job and competencies | PASS | Synthetic technical job created with versioned Python and PostgreSQL criteria; browser rendered version 2 and 100% configured weight |
| Candidate and resume processing | PASS | Synthetic PDF accepted with 202; worker completed private parsing; profile and processing history rendered in the browser |
| Skill Gap Intelligence | PASS | Browser rendered Python as partially demonstrated and PostgreSQL as not evidenced, including Responsible AI language |
| Interview configuration | PASS | Session created with Asia/Kolkata, 45-minute duration, immutable criteria v2 and resume v1 references |
| Question generation and approval | PASS | Two deterministic questions generated and approved; browser rendered evidence grounding and revision 2 history |
| Candidate invitation | PASS | Invitation created and redeemed; replay returned 410; browser showed masked destination, notice version and queued notification |
| Consent acceptance and decline | PASS | Notice rendered; acceptance enabled processing; a separate decline returned 409 when processing was attempted |
| Live interview progression | PASS | Start, recovery transition, retry and skip completed; invalid retry returned 409 |
| Synthetic audio and Whisper | PASS | WAV upload returned 202; `openai/whisper-tiny` task completed and produced one transcript segment |
| Transcript review and evidence linkage | PASS | Segment retrieved, approved and linked to criterion/question evidence |
| Answer evidence and human review | PASS | Deterministic analysis created; findings retrieved; human verification recorded |
| Interview summary | PASS | Deterministic summary generated, edited and approved; later evidence review correctly marked it stale |
| Consent revocation/redaction | PASS | The dedicated synthetic consent was revoked; transcript, audio, evidence and every summary revision were redacted in API and browser views |
| Scheduling | PASS | Two availability slots created; booking, idempotent retry, reschedule and cancellation succeeded; browser rendered Asia/Kolkata history |
| Evaluation Lab | PASS | Synthetic experiment completed; browser showed unsupported claims 0.0000, human-verification recall 1.0000 and reproducibility 1.0000 |
| Execution Audit | PASS | List, detail, pagination bounds, sanitized output and cross-tenant protection passed; browser showed successful resume and benchmark executions |
| Token/JWT expiration timing | BLOCKED | Minimum expiry exceeds this smoke-test window; clock and configuration changes were prohibited |
| Mocked SMTP lease/retry runtime | NOT TESTED | Requires an isolated worker/test transport; real delivery was intentionally disabled |
| Standalone live BGE inference assertion | NOT TESTED | Retrieval/evaluation completed, but this run did not independently prove that a real BGE model rather than deterministic retrieval produced a specific result |

## Browser verification

The following rendered routes were inspected in the actual frontend:

- Login and authenticated recruiter dashboard.
- Jobs list and job criteria/version page.
- Candidate list and candidate evidence/processing-history page.
- Skill Gap Intelligence with selected job and candidate.
- Interview list and full interview detail.
- Invitation, consent, approved questions and revision history.
- Whisper transcript, linked evidence, human review and consent-redacted summary.
- Scheduling availability and booking history.
- Evaluation Lab history and completed run metrics.
- Execution Audit summary, list and detailed timeline.

No browser console warnings or errors were captured during the final inspection. API and browser results agreed on the synthetic records.

## AI and audio status

- **Actually demonstrated:** local Whisper transcription of a newly generated synthetic WAV; deterministic question generation; deterministic answer-evidence analysis; deterministic summary generation; synthetic Evaluation Lab execution.
- **Not claimed:** Gemini, standalone live BGE model loading or paid external AI calls.
- Gemini controls correctly appeared disabled in the browser while deterministic providers remained available.

## Demo credentials

The synthetic recruiter credentials must remain in a private local note or password manager. Do not place them in this report, source control, slides, chat, terminal history or the shared screen. Sign in before screen sharing where practical.

## Known limitations and demo guidance

1. Docker Desktop previously stopped its Linux backend with Windows status `0x40010004`. The initiator was not established. Keep Docker Desktop open and avoid memory-intensive applications during the demo.
2. The completed smoke-test session intentionally ends with revoked consent, so its transcript and summary are redacted. Use it to demonstrate privacy enforcement. Use an active-consent synthetic session for the unredacted summary portion, or use the disclosed prerecorded synthetic fallback.
3. SMTP is intentionally disabled. Demonstrate the queued notification state and explain that no provider is configured.
4. Gemini is intentionally disabled. Use the deterministic provider and state this explicitly.
5. Token-expiry timing was not accelerated, and standalone BGE loading was not independently asserted in this run.

## Backup demonstration plan

- If audio inference becomes slow, show the already completed synthetic Whisper task and label it as a prerecorded synthetic run from this smoke test.
- If Docker becomes unavailable, do not rebuild, migrate or recreate containers during the presentation. Switch to the prepared screenshots/recording and explain that the material is synthetic.
- Keep the deterministic question, evidence and summary paths selected; do not enable Gemini.
- Keep the browser tabs for dashboard, criteria, interview, scheduling, Evaluation Lab and Execution Audit prepared before the audience joins.

## Final classification

**READY FOR LIVE DEMO.** The recovered local stack passed the real synthetic API workflow and rendered the major recruiter surfaces without browser errors. This is local demo readiness, not production, security or independent certification.
