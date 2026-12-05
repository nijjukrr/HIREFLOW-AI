# HireFlow AI Demo Troubleshooting

## Mandatory preflight

Run 30–45 minutes before the demo:

1. Confirm Docker Desktop is running and context is `desktop-linux`.
2. Confirm PostgreSQL and Redis are healthy.
3. Confirm database revision is `0015_execution_audit` and Redis returns `PONG`.
4. Confirm API `/health` and frontend return HTTP 200.
5. Confirm Celery inspect returns `pong`.
6. Confirm all four named volumes and expected mounts.
7. Confirm SMTP and Gemini remain disabled.
8. Keep Docker Desktop open; avoid memory-intensive applications and model loads during the presentation.

## Docker Desktop or all services stop together

Symptoms: API/frontend refuse connections; Docker pipe is missing; several containers show exit 255 at the same time.

- Treat this as an engine-level event, not five independent application failures.
- Do not rebuild, recreate, migrate or delete volumes.
- Start Docker Desktop, re-inspect existing containers, then start data services before application services using exact IDs.
- If the backend exits again, preserve Docker Desktop logs and switch to the recorded fallback.

## API unavailable

- Check Docker engine, API container state and `/health`.
- Verify PostgreSQL and Redis first.
- Do not run migrations during the demo.
- If the image is stale or unhealthy, use the recorded fallback; rebuild only in a separately authorized maintenance window.

## Frontend unavailable

- Verify HTTP 200 at `http://localhost:5173` and API health.
- Use a fresh private browser window if cached authentication is stale.
- Do not clear application data or recreate containers during the live presentation.

## Worker or transcription delay

- Confirm Celery `pong`, Redis `PONG`, queue connectivity and the existing Hugging Face cache mount.
- Do not download models during the demo.
- Wait only for a bounded interval; then open the prerecorded synthetic transcript and label it clearly.

## Invitation/email

- SMTP must remain disabled for the local demo.
- Use a retained synthetic invitation or the authorized local development link.
- Never expose the token fragment on screen or send to a real address.

## Consent or privacy issue

- Stop the affected workflow immediately.
- Do not upload audio or run evidence/summary processing without active synthetic consent.
- Use only the dedicated synthetic records for revocation/redaction demonstrations.

## Demo-day resource controls

- Close nonessential memory-heavy applications.
- Avoid simultaneous BGE and Whisper cold starts.
- Keep Celery concurrency at one.
- Keep at least several gigabytes of host disk free; the latest check showed approximately 243.84 GB free.
- Do not change Docker memory settings immediately before the demo.

## Go/no-go checklist

GO only when API, frontend, PostgreSQL, Redis and worker checks all pass and the synthetic demo paths load. Otherwise declare the live runtime NOT READY and use the explicitly labeled recorded fallback.
