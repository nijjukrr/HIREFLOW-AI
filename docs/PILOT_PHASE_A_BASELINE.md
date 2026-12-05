# HireFlow AI — Pilot Phase A Baseline

Audit date: 2026-12-05 (Asia/Calcutta)
Scope: read-only Git and runtime inspection. No container was started, stopped, restarted, rebuilt or recreated. No migration, database write, Redis mutation, volume change, email, commit, push or deployment was performed.

## Baseline decision

The local HireFlow AI environment is currently operational for development and controlled synthetic demonstrations. It is not yet ready for a real-candidate pilot. The five runtime containers are running, PostgreSQL and Redis are healthy, the API and frontend return HTTP 200, the Celery worker responds, all four persistent volumes are present, and the database remains at the expected Alembic revision.

The source tree is intentionally but substantially dirty with previously documented, uncommitted M18 work. The running application images predate some of that work. Docker Desktop's prior simultaneous shutdowns remain unexplained and are the highest-priority reliability risk for Phase B.

## Git state

- Branch: `main`
- HEAD: `b65138bf26bf15210383a51c9d711dfbd251438b`
- HEAD subject: `feat(ops): add staging/production config templates, Caddyfile, and M18 tracker`
- Tracked files modified before this report: 16
- Untracked files before this report: 22
- New file created by Phase A: `docs/PILOT_PHASE_A_BASELINE.md`
- No commit or push was performed.

The modified and untracked files align with the uncommitted M18 implementation and documentation described by the existing reports. Phase A did not review every changed line; that belongs to the separately approved Git checkpoint phase.

Modified tracked files observed:

- `.env.example`
- `.env.production.example`
- `.env.staging.example`
- `Caddyfile.example`
- `backend/app/core/config.py`
- `backend/app/db/session.py`
- `backend/app/main.py`
- `backend/tests/test_candidate_invitations.py`
- `backend/tests/test_config.py`
- `backend/tests/test_health.py`
- `backend/tests/test_production_config.py`
- `docs/M18_MASTER_EXECUTION_TRACKER.md`
- `docs/MVP_READINESS_AND_RUNBOOK.md`
- `frontend/src/components/CandidateScheduling.tsx`
- `frontend/src/pages/SchedulingPage.tsx`
- `frontend/src/styles.css`

Untracked implementation and operational material includes the health module, production Compose overlay, runtime smoke test, timezone utilities/tests, backup scripts, runtime acceptance script, and M18/demo/pilot documentation. No secrets review or commit-scope approval is implied by this inventory.

## Docker engine and context

- Context: `desktop-linux`
- Engine: Docker Desktop 29.10.1
- Engine was already available; it was not started or restarted during this audit.
- All five runtime services use restart policy `no`.

## Runtime containers and images

| Service | Container ID | Image ID | Configured image | Current state |
|---|---|---|---|---|
| PostgreSQL | `dbb1baa2bc814c317f555df8b79ef4e8666412a4e482b49bf581340d1470bf88` | `sha256:f9cf3e1f0066f0eb0c48707d864f0ac5941e9ff454a072077d97a4d278d07d73` | `postgres:17-alpine` | Running, healthy |
| Redis | `a67991fd250b876095ab3fbc32a7a35b5dfdccc6584d3862bda5c9ddb18f0261` | `sha256:5af80107c1eeecb484a2269b80a26d12bfa6521787da4663bd9f19f60a163483` | `redis:8-alpine` | Running, healthy |
| API | `53ce0bd0f4d20cb1123bd932f5f309f8b47a5e0070b8554e0cf4d231d9416479` | `sha256:ee511bfc6cef6499d1758064319e5f97d0898ebcca9791b4d4109026b4469f60` | `hireflow-ai-api` | Running, healthy |
| Frontend | `fe8c08e3ba9432bab9081d005932530380c85da2ffbcf1e3d89dd85a85ccd1a3` | `sha256:b3d60d52671b2a48de3cb7a4b3602dc9eb43c9bf77c4fdba78f8457ccef1c54a` | `hireflow-ai-web` | Running, healthy |
| Celery worker | `a6e138a0eaf8ef324d161a1ac4aa40da45aa13999acabd59b3f84d88c4fb4891` | `sha256:bc26462099d81df3e606ce65e209f4025de81a3d33d4be015fceaf1566605b48` | `hireflow-ai-worker` | Running; Celery ping returned `pong` |

The one-shot storage initializer and migration containers are stopped with exit code 0, which is expected for completed one-shot services. The stopped migration container still references an older image identity and must not be assumed reusable.

## Service verification

| Check | Actual result | Status |
|---|---|---|
| PostgreSQL connection | Database `hireflow`; PostgreSQL `17.12` | PASS |
| Alembic revision | `0015_execution_audit` | PASS — matches expected baseline |
| Redis | `PING` returned `PONG` | PASS |
| API | `GET http://localhost:8000/health` returned HTTP 200 with `{"status":"ok","service":"api"}` | PASS |
| Frontend | `GET http://localhost:5173` returned HTTP 200, `text/html` | PASS |
| Celery | One node online; inspect ping returned `pong` | PASS |

The uncommitted `/health/live` and `/health/ready` implementation is not present in the currently deployed API image according to existing reports. It was not rebuilt or deployed in Phase A.

## Persistent volumes and mounts

| Volume | Mount association | Status |
|---|---|---|
| `hireflow-ai_postgres_data` | PostgreSQL → `/var/lib/postgresql/data` | Present and mounted |
| `hireflow-ai_redis_data` | Redis → `/data` | Present and mounted |
| `hireflow-ai_resume_data` | API and worker → `/data/resumes` | Present and mounted |
| `hireflow-ai_huggingface_cache` | API and worker → `/home/hireflow/.cache/huggingface` | Present and mounted |

No volume was inspected internally, written, recreated, renamed, removed or pruned. No missing-volume or changed-mount condition was detected.

## Backup and recovery baseline

- Backup implementation files exist: `ops/postgres-backup.sh` and `ops/postgres-backup-loop.sh`.
- Documentation reports a successful isolated PostgreSQL 17 migration/backup/restore drill, including a validated custom-format archive, matching revision, and matching 48-table schema.
- No local `*.dump`, `*.backup`, `*.sql.gz` or `*.tar.gz` backup archive was identified in the inspected project paths during this audit.
- No backup was created, restored or modified during Phase A.
- Encrypted off-host backup storage and scheduled restore assurance remain unverified external prerequisites.

## Previously verified application behavior

Existing reports provide actual synthetic runtime evidence for recruiter authentication, tenant isolation, jobs and criteria, resume processing, skill gaps, interview creation, deterministic question generation and approval, candidate invitations, consent separation, interview progression, synthetic WAV upload, Whisper transcription, transcript review, evidence analysis, human verification, summary revision/approval/staleness, consent revocation/redaction, scheduling, Evaluation Lab and Execution Audit.

The latest live interview report records HTTP 201 session creation and correct tenant persistence. It also records full revocation behavior: audio purged, transcript revisions redacted, evidence redacted, summary revisions redacted, structured summary payloads cleared, and audit/consent history preserved.

## Tests already run according to current reports

- Backend Ruff: PASS.
- Full backend suite: PASS — 124 passed, 3 expected skips (reported M18 completion run).
- Focused backend interview suite: PASS — 29 tests.
- Frontend Vitest: PASS — 15 files, 40 tests.
- Frontend production build: PASS — 1,850 modules; non-blocking large-chunk warning remains documented.
- Mocked Playwright journeys: PASS — 6 reported.
- Live responsive checks: PASS — 3 reported.
- Synthetic WAV upload and real local Whisper processing: PASS.
- Disposable PostgreSQL 17 migration, downgrade/re-upgrade, backup and restore drill: PASS as documented.

No automated test suite, build, migration drill, browser journey or model inference was rerun during this read-only Phase A audit.

## Broken, partial or unverified items

1. Docker Desktop's Linux backend has stopped repeatedly in prior runs, taking all five services down together with exit code 255. The initiating cause has not been established.
2. Running API/frontend/worker images predate some uncommitted M18 readiness changes. The deployed API therefore does not yet expose the newer liveness/readiness behavior documented in source.
3. The existing stopped migration container references an old/missing local image and is not a reliable future migration path until an authorized rebuild and isolated validation.
4. Physical browser microphone capture remains unverified because the automation browser could not grant microphone permission. The actual WAV upload and Whisper pipeline has been verified using a synthetic file.
5. Gemini remains disabled by default. SMTP delivery, production DNS/TLS, production secrets, external monitoring and encrypted off-host backups are not verified.
6. The dirty worktree has not yet received a complete diff, secret, generated-file and scope review for a safe checkpoint.

## Differences from previous reports

- `M18_CURRENT_EXECUTION_REPORT.md` and the final M18 report recorded the five runtime containers as stopped after an engine interruption. At this Phase A inspection, those same five services are running again and their current health checks pass.
- The four named volumes and database revision remain unchanged from the documented baseline.
- The Git branch and HEAD remain the expected `main` / `b65138bf26bf15210383a51c9d711dfbd251438b`.
- The source tree remains uncommitted; this audit adds only this baseline report.
- The underlying Docker Desktop shutdown cause remains unresolved despite the current healthy state.

## Top three risks

1. **Runtime continuity:** unexplained Docker Desktop backend termination can stop the entire local stack simultaneously, and all five services currently have restart policy `no`.
2. **Source/runtime drift:** substantial uncommitted M18 work is not represented by the running images or a reviewed Git checkpoint, making recovery and reproducibility harder.
3. **Pilot infrastructure gaps:** real SMTP, public TLS/domain, production secrets, monitoring, privacy/legal approval and encrypted off-host backups are not verified, so real candidate data must not be onboarded yet.

## Phase A conclusion

No stop-condition evidence was found: all volumes are present, the Alembic revision is the expected `0015_execution_audit`, and the dirty Git state is consistent with the previously documented M18 work. The current classification remains **DEVELOPMENT READY / INTERNAL DEMO READY**, not controlled-pilot ready.

Phase B should begin only after explicit approval. It should remain read-only while diagnosing Docker Desktop and Windows/WSL evidence, then present any proposed recovery or configuration change for separate approval.
