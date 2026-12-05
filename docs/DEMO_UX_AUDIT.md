# HireFlow AI Demo UX Audit

Audit date: 2026-12-05
Method: real browser against `http://localhost:5173`, authenticated with an existing synthetic recruiter; read-only route navigation and computed-layout inspection. No application records were created or modified.

## Screens inspected

- Login
- Recruiter dashboard
- Jobs
- Candidates
- Skill Gap Intelligence
- Interviews list
- Scheduling
- Evaluation Lab
- Execution Audit

Prior reports were reviewed for job criteria, candidate detail/resume, interview detail, questions, invitation, consent, live interview, transcript, evidence and summary behavior. Those detail workflows were not mutated or replayed in this audit.

Screenshots were captured inline during the browser session at 375px, 768px and 1440px. They show the mobile dashboard, mobile Execution Audit, tablet Scheduling, desktop dashboard and the mobile Skill Gap overflow. No screenshot was fabricated or added to the repository.

## What already presents well

- Consistent shell, navigation and route naming.
- Clear responsible-intelligence copy on the dashboard.
- Strong white-card/cool-canvas structure.
- Lucide icons are already used.
- Major tablet and desktop routes showed no document overflow.
- Existing evidence labels use explicit text rather than color alone.
- The browser route pass produced no captured console errors or warnings.

## Findings

### Critical demo blockers

1. **Mobile Skill Gap overflow.** At a 375px viewport, the document client width was 361px and scroll width 549px. The job select and Run analysis button extended to x=549.
2. **Mobile Scheduling overflow.** At a 375px viewport, the document client width was 361px and scroll width 648px. The interview select rendered 609px wide.

These do not block a desktop investor demo but block claiming a polished mobile experience.

### High-value visual improvements

3. **Unify the brand system.** Current dark-green styling conflicts with the approved navy/blue/teal direction.
4. **Increase type readability.** Many labels, metadata and badges render at 8–11px. Use a 12px caption floor and Inter.
5. **Standardize controls.** Buttons, inputs, selects and route-specific text controls do not share a complete state/size contract.
6. **Meet touch-target guidance.** Sidebar items measured 41px high and the sign-out control approximately 30×17px in the live desktop inspection.
7. **Clarify machine versus human output visually.** Preserve existing semantics but add consistent “AI-assisted/deterministic” and “Human reviewed” source labels.
8. **Improve content density and hierarchy.** Some evidence and audit surfaces use tiny metadata and dense compressed layouts, reducing demo legibility.
9. **Make empty/configuration states more actionable.** Scheduling initially presents a large empty canvas until an interview is selected; guidance can better explain the next step.
10. **Standardize focus treatment.** Native focus was visible on the mobile navigation button, but there is no unified focus-visible contract for all links, buttons and custom controls.

### Optional enhancements

- Add a restrained toast primitive for transient confirmations while retaining persistent inline outcomes.
- Break the monolithic stylesheet into token, primitive, shell and feature layers after the compatibility pass.
- Add a subtle demo-friendly provenance legend where direct, related and human-verified evidence appear together.

## Responsive results

| Width | Result |
|---|---|
| 375px | Dashboard, Jobs, Candidates, Interviews, Evaluation Lab and Execution Audit fit. Skill Gap and Scheduling overflow. |
| 768px | Audited major routes fit without horizontal document overflow. |
| 1440px | Persistent sidebar and desktop dashboard render cleanly; major routes fit without horizontal overflow. |

## Accessibility observations

- Visible keyboard focus exists through browser defaults for the first mobile navigation button.
- Many touch targets are below 44px.
- Numerous visible text nodes are below 12px.
- Dialog keyboard behavior was previously regression-tested, but was not reopened in this read-only pass.
- A complete contrast calculation and full keyboard traversal remain required after token implementation.

## Top ten implementation order

| Priority | Improvement | Classification |
|---:|---|---|
| 1 | Fix Skill Gap 375px overflow | Critical demo blocker |
| 2 | Fix Scheduling 375px overflow | Critical demo blocker |
| 3 | Introduce central navy/blue/teal semantic tokens | High-value visual improvement |
| 4 | Adopt Inter and a 12px minimum caption size | High-value visual improvement |
| 5 | Standardize buttons and form fields with 44px targets | High-value visual improvement |
| 6 | Polish AppShell, page headings and primary-action placement | High-value visual improvement |
| 7 | Standardize badges, alerts, stale and consent states | High-value visual improvement |
| 8 | Add consistent AI-assisted versus human-reviewed labels | High-value visual improvement |
| 9 | Improve evidence provenance cards and readable metadata | High-value visual improvement |
| 10 | Add consistent empty/loading/error/toast treatments | Optional enhancement |

## Recommended approval scope

Approve a staged frontend-only implementation beginning with tokens, primitives, shell and the two overflow defects. Require tests and browser evidence before broader route adoption. Do not change APIs, business logic, consent rules, evidence calculations, data or Docker configuration.
