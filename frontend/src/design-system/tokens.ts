/**
 * SympAkin V6.0-A Design System Tokens
 * Clinical-grade light healthcare palette: clean whites, soft sky blues, deep medical navy.
 */

export const DESIGN_TOKENS = {
  colors: {
    primaryBackground: "#F5FAFE",
    hospitalWhite: "#FFFFFF",
    primarySkyBlue: "#65B6DF",
    primaryActionBlue: "#2384B8",
    primaryActionHover: "#1B6E9B",
    softBlueSurface: "#E8F4FC",
    deepMedicalNavy: "#173C55",
    primaryText: "#203B4C",
    secondaryText: "#4D6879", // calibrated > 4.6:1 contrast on #FFFFFF and #F5FAFE
    subtleBorder: "#D9E7EF",
    confirmedEvidence: "#276E57", // WCAG AA >= 5.2:1 text contrast + clean semantic tint
    confirmedSurface: "#ECF7F3",
    uncertainEvidence: "#8F651C", // WCAG AA >= 4.8:1 text contrast on #FFFFFF
    uncertainSurface: "#FDF7EC",
    emergencyAlert: "#B42318",
    emergencySurface: "#FEF3F2",
    rejectedSurface: "#F8FAFC",
    rejectedText: "#5B6D7A",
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
    sm: "10px",
    md: "12px",
    lg: "16px",
    pill: "9999px",
  },
  shadows: {
    card: "0 1px 3px 0 rgba(23, 60, 85, 0.06), 0 1px 2px -1px rgba(23, 60, 85, 0.04)",
    elevated: "0 10px 25px -5px rgba(23, 60, 85, 0.08), 0 4px 10px -6px rgba(23, 60, 85, 0.05)",
    focusRing: "0 0 0 3px rgba(35, 132, 184, 0.35)",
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
