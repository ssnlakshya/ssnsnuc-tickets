# Frontend Stabilization Summary (`apps/web`)

## Key Improvements Implemented

1. **Unified Typography & Tokens (`packages/design-tokens`, `apps/web/src/app/layout.tsx`, `globals.css`)**:
   - Replaced system font fallbacks with `Plus Jakarta Sans` + `JetBrains Mono` via `next/font/google` (`display: "swap"`).
   - Added centralized shadows, motion timings (`150ms–200ms`), z-index layers, status tone styles, reduced-motion media queries, and global `:focus-visible` accessibility outlines.
2. **Shared Reusable Components (`apps/web/src/components/ui/`)**:
   - `ToastProvider.tsx`: Non-intrusive accessible toast feedback (`aria-live="polite"`) for copy actions, save toggles, UTR submissions, and Finance operations.
   - `StatusBadge.tsx`: Uniform semantic badges mapped from `@ssnsnuc/design-tokens` across student tickets, bookings, and Super Admin payment tables.
   - `Skeletons.tsx`: Skeleton placeholders (`EventCardSkeleton`, `TableRowSkeleton`, `MetricStripSkeleton`) replacing empty flashes during initial queries.
   - `FeaturedCarousel.tsx`: Keyboard- and button-accessible featured event carousel with Pause/Resume rotation control.
3. **Authentication & Payment UX Fixes**:
   - Added `/api/v1/auth/providers` query in `/login` and `/register` so the Google Sign-In button is hidden cleanly when Google OAuth client credentials are not configured on the server.
   - Added password visibility toggles (`Eye` / `EyeOff`) on Login and Registration forms.
   - Added explicit 3-step indicator and free vs. paid manual UPI summary in `/events/[slug]/book`.
   - Upgraded `/bookings/[id]/pay` with Merchant UPI QR, Copy UPI ID & Copy Amount buttons, deep link, mandatory UTR + acknowledgement form, correction mode for `ON_HOLD` / `RESUBMISSION_REQUIRED`, and controlled polling that stops automatically on terminal states.
   - Rebuilt `/tickets` with 5 categories (`Upcoming`, `Pending Verification`, `Past`, `Cancelled`, `Rejected`), submitted UTR visibility, and gated PDF/QR actions.
   - Upgraded `FinanceReconciliationPanel` (`/super-admin/payments` & `/super-admin/reconciliation`) with paginated tables, `Asia/Kolkata` date range filters, manual bank verification drawer, hold/reject/batch-approve modals, and formula-injection-safe CSV export.
4. **Lint & Build Hygiene**:
   - Configured ESLint (`eslint-config-next`) for `apps/web` alongside TypeScript `--noEmit` across all workspaces and verified production `next build`.
