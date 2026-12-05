# Interview Creation Root-Cause Report

Date: 2026-12-05 (Asia/Calcutta)

## Reported problem

The founder reported that a recruiter could not create an interview session. Earlier automated tests were not treated as proof that the live workflow worked.

## Reproduction result

The form-level failure did **not** reproduce after the existing Docker runtime was recovered.

Using the real browser and a dedicated synthetic recruiter, the following values were submitted:

- Job: `M18 Synthetic Engineer 202612050812082330a2`
- Candidate: the synthetic processed candidate created by runtime acceptance run `202612050812082330a2`
- Stage: `Founder live demo 2026-12-05`
- Type: Mixed
- Difficulty: Standard
- Competencies: Python and PostgreSQL
- Maximum follow-ups: 2
- Duration: 45 minutes
- Time zone: Asia/Calcutta

The live request `POST /api/v1/interviews` returned HTTP 201 in 36.35 ms. The UI displayed a success message and opened the newly created session.

## Proven root cause

The proven blocker was runtime availability, not the interview-creation transaction:

- Docker Desktop's Linux backend stopped repeatedly.
- API and frontend ports refused connections while the engine was down.
- All five HireFlow containers stopped together with exit code 255.
- Docker Desktop logged backend termination status `0x40010004`; the initiating process or user action was not established.
- The Compose services have restart policy `no`, so they do not recover automatically after an engine interruption.

Once the same existing containers were restarted, the live creation workflow succeeded without a code or schema change.

If the founder previously saw a form-specific validation error while the runtime was healthy, that historical error was not available and could not be reproduced. It would be incorrect to assign a second root cause without evidence.

## Persistence evidence

Created session: `430ccfe2-3fd0-490e-963c-b8a946d41503`

Database verification showed:

- Session, job and candidate share organization `b26d65d7-b871-4349-9b95-8a90d515b5b7`.
- Type `mixed`, difficulty `standard`, maximum follow-ups `2`.
- Both selected competency identifiers persisted.
- Immutable evaluation-configuration and resume-version identifiers persisted.
- One lead interviewer assignment persisted.

## Source-flow review

The current flow is connected correctly:

- `frontend/src/pages/InterviewsPage.tsx` renders the modal, loads jobs/candidates/criteria, validates required selections, constructs the payload, exposes API errors and refreshes the list after success.
- `frontend/src/lib/api.ts` defines the interview payload including type, difficulty and competency IDs.
- `backend/app/api/routes/interviews.py` enforces authentication, RBAC and organization scoping.
- `backend/app/interviews/service.py` validates the job, candidate, profile/configuration versions, interviewer membership and competency identifiers before committing.
- `backend/app/db/models.py` stores the session, selected competencies and interviewer assignment.

## Fix decision

No application source change or migration was justified. The smallest safe recovery was to restart Docker Desktop and only the five verified existing containers. No container, image, database or volume was recreated.

## Remaining operational defect

Docker Desktop stopped again twice during the live verification. This remains a demo-reliability risk. A separate authorized infrastructure task should investigate the host-level termination and decide whether local-development restart policies or an operator preflight should be changed.
