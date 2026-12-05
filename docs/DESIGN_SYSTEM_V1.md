# HireFlow AI Design System v1.0

Status: proposed, awaiting implementation approval
Audit date: 2026-12-05
Scope: visual language and shared frontend primitives only. No business logic, API or schema change is authorized by this document.

## Design principles

1. **Evidence before inference.** AI-assisted content is labeled, source-linked and visually distinct from recruiter decisions.
2. **Calm enterprise clarity.** Use restrained color, strong hierarchy and generous whitespace instead of decorative density.
3. **Human control is visible.** Review, approval, consent, revocation and stale states must be explicit.
4. **Absence is not deficiency.** Use “Not evidenced” and explain that missing evidence is not proof of a missing skill.
5. **Accessible by default.** Keyboard focus, contrast, 44px targets, readable type and responsive layouts are component requirements.

## Foundations

### Color tokens

| Token | Value | Intended use |
|---|---:|---|
| `--color-brand-navy` | `#101828` | Sidebar, primary text, high-emphasis headings |
| `--color-action` | `#2563EB` | Primary actions, links, focus rings |
| `--color-action-hover` | `#1D4ED8` | Primary-button hover |
| `--color-accent-teal` | `#0F766E` | Evidence provenance and restrained accent |
| `--color-canvas` | `#F8FAFC` | Application background |
| `--color-surface` | `#FFFFFF` | Cards, dialogs, menus |
| `--color-text-primary` | `#101828` | Main text |
| `--color-text-secondary` | `#475467` | Supporting text |
| `--color-text-muted` | `#667085` | Metadata and captions |
| `--color-border` | `#E4E7EC` | Dividers and control borders |
| `--color-success` | `#15803D` | Completed/accepted states |
| `--color-warning` | `#B45309` | Stale, needs attention, partial evidence |
| `--color-error` | `#B42318` | Errors, destructive warnings, revoked state |
| `--color-info` | `#2563EB` | Informational and AI-assisted state |

Semantic colors communicate state, never candidate rank. Every colored badge also includes text and, where useful, an icon.

### Typography

- Family: Inter with system sans-serif fallback.
- Display: 32px/40px, 700.
- H1: 28px/36px, 700.
- H2: 22px/30px, 650–700.
- H3: 18px/26px, 600.
- Body large: 16px/24px.
- Body: 14px/22px.
- Caption: 12px/18px; never smaller for meaningful UI text.
- Avoid excessive negative letter spacing and all-caps labels below 12px.

### Spacing and layout

- Base unit: 4px.
- Compact: 8px; standard: 12px; component: 16px; card/page: 24px; section: 32px.
- Page content maximum: 1440px with 32px desktop, 24px tablet and 16px mobile gutters.
- Inputs: 8px radius; cards: 12px; dialogs: 16px.
- Minimum pointer target: 44×44px.

### Elevation

- Default cards use a border, not a heavy shadow.
- Floating menus: subtle shadow with a visible border.
- Dialogs: stronger but restrained shadow; backdrop retains context.

## Shared components

### Button

Variants: primary, secondary, tertiary, danger and icon-only. All have 44px minimum height, visible `:focus-visible`, clear hover/active/disabled states and an accessible name. Primary means one dominant action per region.

### Fields

Text input, select and textarea share label, optional hint, error message and disabled state. Errors use text plus icon, not color alone. Controls use 8px radius and a royal-blue focus ring.

### Card and panel

Cards use the shared surface, border, radius and spacing tokens. Dense evidence or audit cards may use 16px padding; standard page cards use 24px.

### Status badge

Badges wrap safely, use at least 12px text and never rank candidates. Canonical evidence labels:

- Demonstrated
- Partially demonstrated
- Requires human verification
- Not evidenced

“Not evidenced” must carry supporting copy when context could be misread as candidate deficiency.

### AI-assisted label

AI-generated or deterministic machine-generated output uses an information badge such as “AI-assisted” or “Deterministic analysis.” Human decisions use “Recruiter reviewed” or “Approved by reviewer.” Do not blend the two states.

### Evidence reference

Evidence references show source type, page/timestamp, snippet and provenance. Related evidence is distinct from direct evidence. Redacted content keeps an audit-safe placeholder.

### Consent and revocation

Consent displays notice version, purposes, status and timestamp. Revocation uses explicit warning language and explains what processing is blocked and what audit history remains.

### Stale warning

A stale summary warning is persistent, high visibility and action-oriented. It must not delete or overwrite an approved revision.

### Dialog

Dialogs use a 16px radius, labeled title, focus entry, focus trap, Escape dismissal where safe, return focus and vertically stacked mobile actions.

### Empty, loading and error states

- Empty: explain why the area is empty and the next safe action.
- Loading: preserve approximate layout and announce progress.
- Error: distinguish request failure from an empty result and offer a retry where safe.
- Toast: short confirmation only; persistent consequences remain inline.

## Application shell

- Deep navy sidebar with clear active state and Lucide outline icons.
- White header, organization switcher and consistent page heading.
- Mobile navigation button is 44×44px and opens an accessible drawer.
- Page titles, descriptions and primary actions use the same layout contract on every route.
- Planned functionality should not compete visually with working routes.

## Responsive contract

- 375px: single-column controls and cards; no horizontal document overflow.
- 768px: compact shell, two-column content only where readable.
- 1440px: persistent sidebar and balanced content width.
- Long organization, candidate, job, token and evidence text wraps or truncates with accessible full text.

## Verification requirements for implementation

- Contrast review for text, controls, badges and focus rings.
- Keyboard navigation and dialog focus behavior.
- All interactive targets at least 44px where touch interaction is expected.
- No horizontal page overflow at 375px on every major route.
- Existing Vitest and Playwright journeys pass.
- Production build passes.
- Browser screenshots captured at 375px, 768px and 1440px after implementation.
