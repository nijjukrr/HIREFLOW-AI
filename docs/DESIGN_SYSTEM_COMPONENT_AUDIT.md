# HireFlow AI Design-System Component Audit

Status: discovery complete; no application source changed
Audit date: 2026-12-05

## Architecture findings

- React 19, Vite 8, Tailwind CSS 4 and Lucide React are installed.
- Tailwind is imported, but the visual system is primarily a single custom `frontend/src/styles.css` file.
- No separate Tailwind configuration file is present; Tailwind v4 is used through `@tailwindcss/vite`.
- The stylesheet is 185 physical lines but contains many compressed multi-rule lines, 206 hexadecimal color literals, only five root variables and nine media queries.
- Current typography is DM Sans plus Manrope loaded from Google Fonts, not the requested Inter system.
- Shared page behavior exists in `AppShell`, but reusable visual primitives are mostly CSS class conventions rather than typed React components.

## Reusable components to preserve

| Existing component | Reuse decision |
|---|---|
| `AppShell.tsx` | Preserve navigation, routing and authentication behavior; retheme and improve target sizes. |
| `EvidenceStateBadge.tsx` | Keep the semantic mapping; align labels, size, icons and token usage. |
| Interview evidence/summary sections | Preserve query behavior, review logic, stale warnings and provenance. Standardize layout only. |
| Candidate profile view | Preserve extraction and evidence rendering; improve readable density and source references. |
| Candidate scheduling | Preserve booking logic; fix narrow-layout select overflow and align form primitives. |
| Existing dialogs | Preserve focus-management behavior; standardize visual container and actions. |
| Lucide React | Continue using it; no icon package is needed. |

## Conflicting or fragmented patterns

1. Brand direction is currently dark green rather than the requested navy/royal-blue/muted-teal system.
2. DM Sans/Manrope conflicts with the Inter specification.
3. Many UI text sizes are 8–11px, below the 12px caption floor.
4. Colors and radii are hard-coded repeatedly instead of using semantic tokens.
5. Buttons and fields are standardized only partially; some route-specific buttons are transparent text controls without consistent focus or target dimensions.
6. Navigation links measure 41px high and the sign-out icon button measured approximately 30×17px in the live desktop audit, below the 44px target.
7. There is no clear shared toast system in the inspected architecture.
8. Tabs, dropdowns and table-like content are implemented as route-specific structures rather than consistent primitives.
9. AI-assisted output and human decisions are semantically explained, but the visual distinction is not governed by a central component contract.
10. The stylesheet combines legacy sections and later compact additions, increasing regression risk.

## Live browser findings

The real running application was inspected while authenticated with an existing synthetic recruiter. No records were created or changed.

Routes visually inspected: dashboard, jobs, candidates, skill gaps, interviews, scheduling, Evaluation Lab and Execution Audit. Login was inspected before authentication. Console errors/warnings captured during the route pass: none.

### Responsive measurements

| Route | 375px viewport | 768px | 1440px |
|---|---:|---:|---:|
| Dashboard | no overflow | visually responsive | visually responsive |
| Jobs | no overflow | no overflow | no overflow |
| Candidates | no overflow | no overflow | no overflow |
| Skill Gap | **549px scroll width on 361px client width** | no overflow | no overflow |
| Interviews | no overflow | no overflow | no overflow |
| Scheduling | **648px scroll width on 361px client width** | no overflow | no overflow |
| Evaluation Lab | no overflow | no overflow | no overflow |
| Execution Audit | no overflow | no overflow | no overflow |

Confirmed mobile overflow sources:

- Skill Gap job select and Run analysis button rendered 299px wide from x=250 to x=549.
- Scheduling interview select rendered 609px wide from x=39 to x=648.

The screenshots captured during this audit show the mobile Skill Gap controls clipped beyond the viewport, a clean tablet Scheduling shell, a responsive mobile Execution Audit layout, and the full desktop dashboard. Screenshots were displayed in the browser QA session and were not added to source control.

## Proposed component plan

Introduce the smallest useful primitive layer without rewriting pages:

- `components/ui/Button.tsx`
- `components/ui/Field.tsx` for input/select/textarea framing
- `components/ui/Card.tsx`
- `components/ui/Badge.tsx`
- `components/ui/Alert.tsx`
- `components/ui/EmptyState.tsx`
- `components/ui/LoadingState.tsx`
- `components/ui/Dialog.tsx` only if the existing accessible dialog behavior can be wrapped without regression
- `components/ui/PageHeader.tsx`
- `components/ui/EvidenceReference.tsx`
- `components/ui/SourceLabel.tsx` for AI-assisted versus human-reviewed output

Avoid creating a second parallel design system. Existing route components should adopt these primitives incrementally.

## Planned source changes for approval

### Foundation pass

- `frontend/src/styles.css`: central tokens, Inter stack, focus styles, 44px targets, responsive fixes and transitional compatibility classes.
- `frontend/src/components/AppShell.tsx`: shell styling hooks and accessible mobile navigation treatment only.
- New `frontend/src/components/ui/*` primitives listed above, limited to presentational behavior.

### Route adoption pass

- `DashboardPage.tsx`, `JobsPage.tsx`, `JobCriteriaPage.tsx`
- `CandidatesPage.tsx`, `CandidateProfileView.tsx`, `SkillGapPage.tsx`
- `InterviewsPage.tsx`, `InterviewDetailPage.tsx` and interview section components
- `SchedulingPage.tsx`, `CandidateScheduling.tsx`
- `EvaluationsPage.tsx`, `EvaluationDetailPage.tsx`, `EvaluationLabPage.tsx`
- `ExecutionAuditPage.tsx`, `AuthPage.tsx`, `CandidateJoinPage.tsx`

Only markup/class composition and accessibility attributes should change. API calls, state machines, schemas, consent rules, evaluation logic and routing must remain untouched.

### Test updates

- Existing component/page tests only where semantics or accessible names are intentionally improved.
- Add layout assertions for Skill Gap and Scheduling at 375px.
- Extend existing Playwright journeys for focus visibility, touch targets and no-overflow checks.

## Implementation sequencing

1. Tokens and compatibility layer.
2. Shared buttons/fields/cards/badges/alerts.
3. AppShell and page headers.
4. Fix the two confirmed mobile overflow defects.
5. High-demo-value routes: dashboard, jobs, candidates, interviews, summary/evidence.
6. Scheduling, Evaluation Lab and Execution Audit.
7. Authentication and candidate journey consistency.
8. Automated tests, build and browser regression at three widths.
