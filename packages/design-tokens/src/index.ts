export const brand = {
  appName: "SSN SNUC Tickets",
  appSlug: "ssnsnuc-tickets",
  managedBy: "SSN Lakshya",
  institutions: ["SSN College of Engineering", "Shiv Nadar University Chennai"] as const,
};

export const palette = {
  light: {
    background: "#F8F7FA",
    surface: "#FFFFFF",
    surfaceElevated: "#F2EFF9",
    border: "#E6E4EE",
    borderSubtle: "#EFEFF5",
    textPrimary: "#111116",
    textSecondary: "#5E5E6E",
    textMuted: "#848494",
    accentPrimary: "#6B3DF0", // District-inspired Royal Purple
    accentHover: "#5A2EE0",
    accentTint: "#F3EFFD",
    accentSecondary: "#6B6B4F", // Warm Editorial Metadata
    footerBg: "#1E1E24",
    disabledBg: "#ECEBF2",
    disabledText: "#9E9EAE",
    success: "#059669",
    successBg: "#ECFDF5",
    warning: "#D97706",
    warningBg: "#FFFBEB",
    danger: "#DC2626",
    dangerBg: "#FEF2F2",
    info: "#0284C7",
    infoBg: "#F0F9FF",
  },
  dark: {
    background: "#0B0B10",
    surface: "#13131A",
    surfaceElevated: "#1C1C26",
    border: "#282834",
    borderSubtle: "#1F1F29",
    textPrimary: "#FAFAFC",
    textSecondary: "#A4A4B8",
    textMuted: "#747488",
    accentPrimary: "#7C5CFF",
    accentHover: "#6B3DF0",
    accentTint: "#20193A",
    accentSecondary: "#D9A441",
    footerBg: "#111116",
    disabledBg: "#1F1F2B",
    disabledText: "#5B5B6E",
    success: "#10B981",
    successBg: "#064E3B",
    warning: "#F59E0B",
    warningBg: "#451A03",
    danger: "#EF4444",
    dangerBg: "#450A0A",
    info: "#38BDF8",
    infoBg: "#082F49",
  },
} as const;

export const typography = {
  fontFamily: {
    sans: '"Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    mono: '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace',
  },
  sizes: {
    display: { fontSize: "2.25rem", lineHeight: "1.12", letterSpacing: "-0.03em" },
    h1: { fontSize: "1.875rem", lineHeight: "1.18", letterSpacing: "-0.025em" },
    h2: { fontSize: "1.375rem", lineHeight: "1.25", letterSpacing: "-0.02em" },
    h3: { fontSize: "1.125rem", lineHeight: "1.35", letterSpacing: "-0.01em" },
    body: { fontSize: "0.9375rem", lineHeight: "1.55", letterSpacing: "0" },
    bodySm: { fontSize: "0.875rem", lineHeight: "1.5", letterSpacing: "0" },
    caption: { fontSize: "0.75rem", lineHeight: "1.4", letterSpacing: "0.01em" },
    eyebrow: { fontSize: "0.6875rem", lineHeight: "1.3", letterSpacing: "0.08em" },
  },
} as const;

export const fontWeights = {
  regular: 400,
  medium: 500,
  semibold: 600,
  bold: 700,
  extrabold: 800,
} as const;

export const radii = {
  xs: 6,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  card: 20,
  pill: 9999,
} as const;

export const spacing = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
  xxl: 48,
} as const;

export const shadows = {
  card: "0 1px 2px rgba(17, 17, 22, 0.04), 0 8px 24px rgba(17, 17, 22, 0.05)",
  cardHover: "0 4px 12px rgba(17, 17, 22, 0.06), 0 18px 36px rgba(107, 61, 240, 0.12)",
  floating: "0 12px 32px rgba(17, 17, 22, 0.14)",
  focus: "0 0 0 3px rgba(107, 61, 240, 0.25)",
} as const;

export const componentSizes = {
  controlSm: 36,
  controlMd: 42,
  controlLg: 48,
  touchTargetMin: 44,
  navbarHeight: 64,
  mobileBottomBarHeight: 60,
} as const;

export const breakpoints = {
  xs: 360,
  sm: 640,
  md: 768,
  lg: 1024,
  xl: 1280,
  "2xl": 1440,
} as const;

export const motion = {
  duration: {
    fast: "150ms",
    normal: "200ms",
    slow: "250ms",
  },
  easing: {
    standard: "cubic-bezier(0.22, 1, 0.36, 1)",
    exit: "cubic-bezier(0.4, 0, 1, 1)",
  },
} as const;

export const zIndex = {
  base: 0,
  sticky: 20,
  bottomCta: 30,
  navbar: 40,
  dropdown: 45,
  drawer: 50,
  modal: 60,
  toast: 70,
} as const;

export const statusStyles = {
  CONFIRMED: { label: "Confirmed", tone: "success" },
  APPROVED: { label: "Verified", tone: "success" },
  ACTIVE: { label: "Active", tone: "success" },
  PENDING_VERIFICATION: { label: "Pending Verification", tone: "warning" },
  AWAITING_RECONCILIATION: { label: "Awaiting Review", tone: "warning" },
  UNDER_REVIEW: { label: "Under Review", tone: "warning" },
  ON_HOLD: { label: "On Hold", tone: "warning" },
  RESUBMISSION_REQUIRED: { label: "Correction Needed", tone: "warning" },
  PENDING_PAYMENT: { label: "Awaiting UPI Payment", tone: "info" },
  REJECTED: { label: "Rejected", tone: "danger" },
  CANCELLED: { label: "Cancelled", tone: "muted" },
  EXPIRED: { label: "Expired", tone: "muted" },
  REFUNDED: { label: "Refunded", tone: "info" },
} as const;
