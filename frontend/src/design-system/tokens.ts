/**
 * SympAkin V6.0-C Healthcare Design System Tokens
 * Bright hospital white, soft sky blue, light clinical gray, accessible dark navy, restrained semantic accents.
 */

export const DESIGN_TOKENS = {
  colors: {
    primaryBackground: "#F7FBFF",
    hospitalWhite: "#FFFFFF",
    primarySkyBlue: "#65B6DF",
    primaryActionBlue: "#398DC5",
    primaryActionHover: "#2874A8",
    softBlueSurface: "#E1EFF8",
    deepMedicalNavy: "#183247",
    primaryText: "#183247",
    secondaryText: "#516575", // Calibrated from #64798A (4.46:1) -> #516575 (>= 5.9:1 WCAG AA contrast on #FFFFFF and #F7FBFF)
    subtleBorder: "#DCE8F0",
    tealAccent: "#1D7874",
    confirmedEvidence: "#1E6B52", // >= 5.7:1 WCAG AA contrast
    confirmedSurface: "#ECF7F3",
    uncertainEvidence: "#8A5E14", // >= 5.2:1 WCAG AA contrast
    uncertainSurface: "#FDF7EC",
    emergencyAlert: "#B42318",
    emergencySurface: "#FEF3F2",
    rejectedSurface: "#F8FAFC",
    rejectedText: "#516575",
  },
  typography: {
    fontFamilySans: "'Inter Variable', 'Inter', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
    fontFamilyMono: "'Cascadia Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
    scale: {
      xs: "0.75rem",
      sm: "0.875rem",
      base: "1rem",
      lg: "1.125rem",
      xl: "1.25rem",
      "2xl": "1.5rem",
      "3xl": "1.875rem",
    },
  },
  spacing: {
    xs: "0.25rem",
    sm: "0.5rem",
    md: "0.75rem",
    lg: "1rem",
    xl: "1.5rem",
    "2xl": "2rem",
  },
  radii: {
    sm: "8px",
    md: "12px",
    lg: "14px",
    pill: "9999px",
  },
  shadows: {
    card: "0 1px 3px 0 rgba(24, 50, 71, 0.05), 0 1px 2px -1px rgba(24, 50, 71, 0.03)",
    elevated: "0 10px 24px -6px rgba(24, 50, 71, 0.08), 0 4px 10px -6px rgba(24, 50, 71, 0.04)",
    focusRing: "0 0 0 3px rgba(57, 141, 197, 0.38)",
  },
  durationsMs: {
    fast: 150,
    normal: 250,
    slow: 400,
    cameraTransition: 700,
  },
  breakpointsPx: {
    mobile: 640,
    tablet: 768,
    laptop: 1024,
    desktop: 1280,
    wide: 1600,
  },
  zIndex: {
    canvas: 0,
    hud: 10,
    sidebar: 20,
    stickyHeader: 30,
    modal: 40,
    safetyBanner: 50,
  },
} as const;

export type DesignTokens = typeof DESIGN_TOKENS;
