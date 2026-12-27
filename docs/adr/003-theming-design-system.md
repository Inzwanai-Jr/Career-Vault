# ADR 003: CSS Custom Properties Design System (vs. Tailwind Utilities)

**Date:** 2026-12-09
**Status:** Accepted

## Context

The app initially used Tailwind CSS utility classes directly in components. Issues emerged:
- **Inconsistent theming** — pages had different colors, spacing, border radii
- **Hero section** had custom dark theme (`#0f0f0f` bg, `#f5f0e1` text, `#d4a843` gold accent)
- Other pages used default Tailwind grays/whites — visual disconnect
- **Nav active state bug** — inline styles with `usePathname()` didn't update on client-side navigation
- Hard to maintain — color values scattered across components

## Decision

Create a **CSS Custom Properties design system** in `frontend/app/styles/theme.css` with:

### Design Tokens (CSS Variables)
```css
:root {
  --bg-primary: #0f0f0f;
  --bg-secondary: #1a1a1a;
  --bg-tertiary: #242424;
  --text-primary: #f5f0e1;
  --text-secondary: #d4c8b0;
  --text-muted: #9a8d7a;
  --accent-gold: #d4a843;
  --accent-gold-hover: #e8c56d;
  --border-subtle: rgba(212, 168, 67, 0.15);
  --shadow-card: 0 4px 24px rgba(0, 0, 0, 0.4);
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 16px;
}
```

### Semantic Component Classes
- `.page-container`, `.page-wrapper`, `.page-header`, `.page-title`, `.page-subtitle`
- `.card`, `.card-header`, `.card-body`, `.card-footer`
- `.btn`, `.btn-primary`, `.btn-secondary`, `.btn-ghost`, `.btn-danger`
- `.input`, `.textarea`, `.label`, `.label-required`, `.help-text`
- `.badge`, `.badge-gold`, `.badge-blue`, `.badge-green`, `.badge-yellow`, `.badge-red`, `.badge-gray`
- `.alert`, `.alert-error`, `.alert-warning`, `.alert-success`
- `.nav`, `.nav-list`, `.nav-item`, `.nav-link`, `.nav-link-active`
- `.empty-state`, `.empty-state-title`
- `.score-high`, `.score-medium`, `.score-low`, `.score-bg-*`

### Integration
- Import in `layout.tsx`: `import '@/app/styles/theme.css'`
- Apply base styles to `body`: `bg-[var(--bg-primary)] text-[var(--text-primary)]`
- Replace inline styles with CSS classes (fixes nav active state)

## Consequences

### Positive
- **Single source of truth** — all colors/spacing/radii in one file
- **Consistent UX** — all 6 pages now share hero's dark/gold aesthetic
- **Nav bug fixed** — CSS `:hover` + `.nav-link-active` replaces broken inline styles
- **Theming ready** — dark/light mode via CSS variable override (future)
- **No Tailwind config churn** — tokens in CSS, not `tailwind.config.ts`
- **Browser devtools friendly** — inspect computed custom properties

### Negative
- **Two styling systems** — Tailwind utilities + CSS classes coexist
- **Migration effort** — existing components need class updates
- **Learning curve** — team must know semantic class names

## Alternatives Considered

| Option | Verdict |
|--------|---------|
| Tailwind `extend` in config | Config bloat; harder to override at runtime |
| CSS-in-JS (styled-components) | Extra dep; SSR complexity; overkill |
| Pure Tailwind utilities | Current inconsistency proves it doesn't self-enforce |
| Separate `.css` per component | Fragmented tokens; no global consistency |

## Migration Checklist

- [x] `frontend/app/styles/theme.css` — created with tokens + components
- [x] `frontend/app/layout.tsx` — import + base body styles
- [x] `frontend/app/components/Nav.tsx` — `.nav-link` / `.nav-link-active` classes
- [x] `frontend/app/atoms/page.tsx` — semantic classes
- [x] `frontend/app/import/page.tsx` — semantic classes
- [x] `frontend/app/verify/page.tsx` — semantic classes
- [x] `frontend/app/generate/page.tsx` — semantic classes
- [x] `frontend/app/page.tsx` (hero) — already matched design tokens
