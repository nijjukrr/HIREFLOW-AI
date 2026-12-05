# HireFlow Pilot Onboarding Guide

## Scope

This guide prepares the first two pilot organizations after a separately authorized staging deployment. It does not imply that DNS, TLS, SMTP, monitoring, backups or production secrets are already configured.

## Before onboarding

1. Assign an accountable pilot owner and support contact for each company.
2. Configure a dedicated domain, valid TLS, strong secrets, PostgreSQL, Redis, private storage, monitoring and encrypted off-host backups.
3. Configure an approved SMTP sender only after privacy and delivery review; verify with synthetic addresses first.
4. Apply pending migrations through the one-shot service after backup and explicit approval.
5. Verify liveness, readiness, worker ping, restore procedure and rollback image.
6. Confirm retention, deletion, candidate notice wording and incident contacts.

## Organization and recruiter workflow

- Create one workspace per company and assign owner, recruiter and reviewer roles using least privilege.
- Create a job and evidence-oriented criteria; upload only synthetic data during training.
- Review evaluation provenance and uncertainty. `Not evidenced` is unknown, not lack of skill.
- Configure the interview, review and approve questions, create availability and confirm the candidate address.
- Invitation acceptance and recording/AI consent are separate decisions.
- Review transcripts, evidence and uncertainty; edit and approve summaries as separate revisions.

## Candidate workflow

- Open the single-purpose invitation, verify details, and accept or decline.
- Read the versioned notice and independently accept or decline processing consent.
- Select a slot with a clearly displayed IANA time zone.
- Complete microphone checks and use retry, recovery or skip when needed.
- Revoke consent through the supported flow if desired; subsequent processing stops and derived content is redacted.
- Log out when finished.

## 10–15 minute demonstration

- 0–2 min: sign in; explain tenant isolation and Responsible AI controls.
- 2–4 min: show a synthetic job, criteria and candidate evidence.
- 4–6 min: show skill gaps and interview configuration.
- 6–8 min: create an invitation and explain separate consent.
- 8–10 min: show scheduling and recovery controls.
- 10–12 min: inspect transcript provenance and answer evidence.
- 12–14 min: edit/approve a summary and show audit history.
- 14–15 min: demonstrate revocation/redaction and state limitations.

## Support and incidents

- Severity 1: tenant exposure, authentication bypass, consent failure or data loss—stop the workflow and escalate immediately.
- Severity 2: failed transcription, scheduling conflict or stuck queue—preserve evidence and disable the affected workflow.
- Severity 3: display or usability issue—record steps, browser and viewport.
- Never put tokens, passwords, resume text or audio in support tickets.

## External prerequisites

Domain/DNS, TLS, production secrets, SMTP credentials, hosting, monitoring/alerting, encrypted backup storage, privacy/legal approval and named support contacts remain external.
