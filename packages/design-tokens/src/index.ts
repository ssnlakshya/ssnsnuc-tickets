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
    textPrimary: "#111116",
    textSecondary: "#5E5E6E",
    textMuted: "#848494",
    accentPrimary: "#6B3DF0", // District-inspired Royal Purple
    accentHover: "#5A2EE0",
    accentTint: "#F3EFFD",
    accentSecondary: "#6B6B4F", // Warm Editorial Metadata
    footerBg: "#1E1E24",
    success: "#059669",
    warning: "#D97706",
    danger: "#DC2626",
    info: "#0284C7",
  },
  dark: {
    background: "#0B0B10",
    surface: "#13131A",
    surfaceElevated: "#1C1C26",
    border: "#282834",
    textPrimary: "#FAFAFC",
    textSecondary: "#A4A4B8",
    textMuted: "#747488",
    accentPrimary: "#7C5CFF",
    accentHover: "#6B3DF0",
    accentTint: "#20193A",
    accentSecondary: "#D9A441",
    footerBg: "#111116",
    success: "#10B981",
    warning: "#F59E0B",
    danger: "#EF4444",
    info: "#38BDF8",
  },
} as const;

export const radii = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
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
