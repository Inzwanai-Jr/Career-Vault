# ADR 002: Terminology Change — "Atoms" → "Achievements"

**Date:** 2026-12-09
**Status:** Accepted

## Context

The domain model uses "Atom" as the core entity representing a verifiable career claim (action + context + metrics + tools). This term originated from the technical architecture (atomic units of evidence).

However, user feedback indicated:
- "Atoms" is jargon; non-technical users don't understand it
- Recruiters/hiring managers won't recognize the term
- UI labels like "Manage Atoms", "Create Atom" feel cold/academic
- Need layman-friendly language for broader adoption

## Decision

Rename all **user-facing** terminology from "Atoms" to **"Achievements"**:

| Internal (code) | User-facing (UI) |
|-----------------|------------------|
| `Atom`, `AtomTable`, `AtomCreate` | "Achievement" |
| `/api/v1/atoms` | `/atoms` route stays (API stability) |
| `Nav` label "Atoms" | "Achievements" |
| Page titles: "Manage Atoms" | "Manage Achievements" |
| Buttons: "Create Atom" | "Create Achievement" |
| Empty states: "No atoms found" | "No achievements found" |
| Import: "Bulk Import Atoms" | "Bulk Import Achievements" |
| Verify: "stored atoms" | "stored achievements" |
| Generate: "career atoms" | "career achievements" |

**Internal code identifiers unchanged** — API paths, database tables, schemas, and variable names remain `atom`/`atoms` for stability.

## Consequences

### Positive
- **Accessible UX** — domain language matches user mental model
- **Recruiter-friendly** — portfolio demo uses familiar terms
- **Zero breaking changes** — API contracts unchanged
- **Consistent** — all 5 pages updated in single pass

### Negative
- **Cognitive split** — developers see `atom` in code, `achievement` in UI
- **Documentation sync** — any docs mentioning "atoms" need review

## Alternatives Considered

| Option | Verdict |
|--------|---------|
| Keep "Atoms" everywhere | Technical jargon alienates target users |
| "Claims" or "Evidence" | "Achievements" is more positive/aspirational |
| "Bullets" | Too narrow; achievements feed bullets but aren't bullets |
| Rename in code too | High risk, breaking changes, no user benefit |

## Migration Checklist

- [x] `Nav.tsx` — nav label
- [x] `atoms/page.tsx` — all UI strings
- [x] `import/page.tsx` — page titles, buttons, messages
- [x] `verify/page.tsx` — subtitle
- [x] `generate/page.tsx` — subtitle, labels, help text, empty states
- [x] API paths unchanged (`/api/v1/atoms`)
- [x] Database schema unchanged
- [x] Variable names in code unchanged
