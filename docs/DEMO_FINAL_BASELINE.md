# HireFlow AI Final Demo Baseline

Audit date: 2026-12-05 (Asia/Calcutta)
Scope: read-only runtime, repository and browser inspection. No service, image, configuration, data or volume was changed.

## Current decision

The local stack is currently usable for a controlled synthetic demonstration. It is not a production deployment. The main live-demo risk is host/runtime continuity, followed by visual consistency and two confirmed mobile overflow defects.

## Runtime baseline

| Check | Result |
|---|---|
| Docker context/engine | `desktop-linux`; Docker Desktop 29.10.1 |
| PostgreSQL | Running and healthy; PostgreSQL 17.12; database `hireflow` |
| Redis | Running and healthy; `PING` → `PONG` |
| API | Running and healthy; `/health` → HTTP 200 |
| Frontend | Running and healthy; `/` → HTTP 200 |
| Celery | Running; one worker returned `pong` |
| Alembic | `0015_execution_audit` |
| Volumes | PostgreSQL, Redis, resume and Hugging Face cache volumes present with expected mounts |

All five runtime containers were already running. None was started, stopped or restarted. All five use restart policy `no`.

## Git baseline

- Branch: `main`
- HEAD: `b65138bf26bf15210383a51c9d711dfbd251438b`
- The worktree still contains the previously documented uncommitted M18 implementation and reports.
- This discovery adds documentation only.
- No commit or push occurred.

## Docker stability evidence

### Confirmed for two recent interruptions

Windows System events at 15:32 and 16:21 on 2026-12-05 show power-off sequences initiated by `Explorer.EXE`, followed by `winlogon.exe` and Event Log shutdown. These host power-offs explain why every Docker container would stop together during those specific incidents; they are not application-container crashes.

### Confirmed for an earlier interruption

Kernel-Power event 41 and Event Log event 6008 show an unclean host shutdown around 14:00 on 2026-12-05.

### Possible contributing factor, not a proven universal cause

Historical Docker logs contain backend exits with status `0x40010004`. Logs from 2026-12-02 also show repeated host memory-pressure callbacks and guest cache drops. Current host inspection showed approximately 11.71GB visible RAM with about 1GB free while the stack was running. Docker is configured for about 4GB VM memory and 1GB swap. Memory pressure may contribute to instability but is not proven to cause every exit.

### Current resource position

- System drive free space: approximately 244.61GB; disk exhaustion is not indicated.
- Docker images: approximately 20.74GB.
- Docker build cache: approximately 22.11GB, with about 1.96GB reported reclaimable.
- No image, cache, container or volume cleanup was performed.

## Current working features

Existing reports and the current browser inspection support a demo of recruiter login, dashboard, jobs, candidates, skill gaps, interview preparation, scheduling, Evaluation Lab and Execution Audit. Prior synthetic live evidence also covers invitation, consent, interview progression, WAV upload, Whisper, evidence review, summaries, staleness and revocation/redaction.

## Current blockers and limitations

1. Skill Gap and Scheduling horizontally overflow at 375px.
2. Physical microphone capture is still not manually verified; synthetic WAV verified the actual upload/Whisper pipeline.
3. SMTP delivery is not configured or verified; invitation delivery must be described as queued/provider-disabled.
4. Gemini remains disabled unless separately configured and verified.
5. Running images predate some uncommitted M18 readiness source changes.
6. Production domain, TLS, secrets, monitoring and off-host backup storage remain outside the local demo.

## Demo readiness

Classification: **READY FOR A CONTROLLED LOCAL SYNTHETIC DEMO, WITH OPERATIONAL RISK.**

Before presenting, keep the host powered, close memory-heavy applications, verify all five services, use the 1440px desktop layout, and keep the prerecorded synthetic WAV/transcript path available. Do not rely on mobile Skill Gap or Scheduling until the overflow fixes are approved and verified.
