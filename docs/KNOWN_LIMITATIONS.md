# Known Limitations

## Deployment and operations

- Running local images predate uncommitted liveness/readiness changes; `/health/live` and `/health/ready` return 404 until an authorized rebuild.
- The stopped migration container references a locally missing image digest. Compose can rebuild it when authorized.
- Production DNS, TLS, secrets, SMTP, monitoring and encrypted off-host backup storage are not configured.
- Caddy has not served a real domain or certificate.
- Notification delivery is at-least-once; providers should use stable message identifiers where supported.

## Testing

- Live invitation and JWT expiry were not observed for their full duration.
- Live SMTP was not used; provider behavior is covered with mocked transport.
- Browser tests are not exhaustive accessibility certification.
- No large-scale load, soak, chaos or independent penetration test was performed.

## AI and evidence

- BGE and Whisper Tiny ran locally on CPU. MiniLM live inference remains unverified; Gemini is disabled; FLAN-T5 is not integrated.
- Synthetic benchmark scores do not establish real-world hiring validity.
- Transcription and semantic retrieval require human review. Missing evidence never means a candidate lacks a skill.
- The system must not infer personality, emotion, honesty, protected characteristics or final hiring decisions.

## Product

- The production JavaScript bundle is about 564 kB minified and triggers a code-splitting advisory.
- Candidate delivery requires external SMTP configuration; development otherwise keeps messages queued.
- Some reviewer-role journeys rely more heavily on backend tests than live browser coverage.
- Retention periods, privacy language, deletion SLAs and support contacts require company-specific approval.
