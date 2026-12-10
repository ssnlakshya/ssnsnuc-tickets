# UI/UX Design System — SSN SNUC Tickets

## 1. Visual Philosophy & District.in Reference Alignment

SSN SNUC Tickets applies a high-contrast, event-poster-driven editorial layout inspired by District.in while retaining 100% original SSN & SNUC institutional branding (`SSN Lakshya`). Event photography and 3:4 portrait event cards carry the visual emphasis while chrome stays minimal and functional across both consumer and operational workspaces.

*Note on visual research*: Live District.in browser inspection was skipped for this cycle at the project owner's direction; the design tokens and component layouts build cleanly upon `@ssnsnuc/design-tokens` and the established District-inspired theme architecture.

---

## 2. Color Tokens (`@ssnsnuc/design-tokens` & `apps/web/src/app/globals.css`)

| Token | Light Mode | Dark Mode | Usage |
|---|---|---|---|
| `--bg` | `#F8F7FA` | `#0B0B10` | Primary page canvas |
| `--surface` | `#FFFFFF` | `#13131A` | Cards, navigation header, drawers |
| `--surface-elevated` | `#F2EFF9` | `#1C1C26` | Elevated panels, image placeholders |
| `--border` | `#E6E4EE` | `#282834` | Hairline container borders |
| `--text-primary` | `#111116` | `#FAFAFC` | Headings, high-contrast body text |
| `--text-secondary` | `#5E5E6E` | `#A4A4B8` | Supporting labels, captions |
| `--accent` | `#6B3DF0` | `#7C5CFF` | Primary CTA buttons, price bands, active tabs |
| `--accent-hover` | `#5A2EE0` | `#6B3DF0` | Hover state for primary buttons |
| `--accent-tint` | `#F3EFFD` | `#20193A` | Soft badge & pill backgrounds |
| `--accent-warm` | `#6B6B4F` | `#D9A441` | Editorial date/venue metadata highlights |
| `--footer-bg` | `#1E1E24` | `#111116` | Anchored charcoal footer |

Semantic statuses (`StatusBadge.tsx` + `statusStyles` token map):
- `CONFIRMED` / `APPROVED` / `ACTIVE`: Emerald (`#059669` light / `#10B981` dark)
- `PENDING_VERIFICATION` / `ON_HOLD` / `RESUBMISSION_REQUIRED`: Amber (`#D97706` light / `#F59E0B` dark)
- `REJECTED`: Red (`#DC2626` light / `#EF4444` dark)
- `PENDING_PAYMENT` / `REFUNDED`: Sky Info (`#0284C7` light / `#38BDF8` dark)
- `CANCELLED` / `EXPIRED`: Neutral muted border pill

---

## 3. Typography & Font Loading

- **Primary Sans**: `Plus Jakarta Sans` loaded via `next/font/google` (`--font-sans`, weights `400, 500, 600, 700, 800`, `display: "swap"`).
- **Monospace**: `JetBrains Mono` loaded via `next/font/google` (`--font-mono`, weights `500, 600, 700`, `display: "swap"`) for booking references (`SSNSNUC-YYYY-XXXXXX`), UTRs, and ticket codes (`TKT-...`).
- Font variables are bound cleanly at `<html>` in `apps/web/src/app/layout.tsx` to eliminate CLS caused by webfont swaps.

---

## 4. Layout, Motion & Accessibility

- **Shared Card & Button Primitives**: `.ui-card`, `.ui-card-interactive`, `.ui-btn` use GPU-composited `transform` and `opacity` transitions (`150ms–200ms cubic-bezier(0.22, 1, 0.36, 1)`).
- **Reduced Motion**: `globals.css` includes `@media (prefers-reduced-motion: reduce)` disabling non-essential motion, and `FeaturedCarousel` exposes an explicit Pause/Play toggle alongside Previous/Next buttons and dot indicators.
- **Responsive Breakpoints & Touch Targets**: Minimum `44px` interactive controls on mobile buttons/inputs, bottom mobile nav spacing without overlapping fixed checkout CTAs, and `overflow-x: hidden` on document root.
