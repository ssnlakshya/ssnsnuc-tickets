export const brand = {
  appName: "SSN SNUC Tickets",
  appSlug: "ssnsnuc-tickets",
  managedBy: "SSN Lakshya",
  institutions: ["SSN College of Engineering", "Shiv Nadar University Chennai"] as const,
};

export const palette = {
  dark: {
    background: "#09090B",
    surface: "#121217",
    surfaceElevated: "#18181F",
    border: "#27272F",
    textPrimary: "#FAFAFA",
    textSecondary: "#A1A1AA",
    textMuted: "#71717A",
    accentPrimary: "#6366F1", // Lakshya Electric Indigo
    accentSecondary: "#F59E0B", // Instincts Spotlight Amber
    success: "#10B981",
    warning: "#F59E0B",
    danger: "#EF4444",
    info: "#38BDF8",
  },
  light: {
    background: "#FAFAFA",
    surface: "#FFFFFF",
    surfaceElevated: "#F4F4F5",
    border: "#E4E4E7",
    textPrimary: "#09090B",
    textSecondary: "#52525B",
    textMuted: "#71717A",
    accentPrimary: "#4F46E5",
    accentSecondary: "#D97706",
    success: "#059669",
    warning: "#D97706",
    danger: "#DC2626",
    info: "#0284C7",
  },
} as const;

export const radii = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 22,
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
