# Clinical Design System Report (V6.0-C)

- **Color Palette (`src/design-system/tokens.ts` & `src/styles/index.css`):**
  - Clinical background: `#F7FBFF`, pure card surface: `#FFFFFF`, subtle surface border: `#DCE8F0`.
  - Primary interactive hospital blue: `#398DC5`, soft clinical sky tint: `#E1EFF8`, clinical teal semantic confirm: `#1E6B52`.
  - Deep slate medical text: `#183247` (`>12:1` on white), secondary text: `#516575` (`>5.7:1` WCAG AA verified).
  - Semantic safety alert red: `#B42318` / `#FEF2F2`; warning/uncertain amber: `#9A5B00` / `#FFF8EB`.
- **Accessibility & Printing:** Includes opt-in high-contrast `.high-contrast` root class, reduced-motion controls, `.sr-only` semantic landmarks (`h1Count=1`), and clean `@media print` rules omitting navigation rails and WebGL canvases for clean paper printout.
