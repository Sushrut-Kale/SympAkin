# SympAkin V6.0-C Unified Frontend Architecture

- **Stack:** React 19 + TypeScript + Vite (`tsc -b && vite build`), React Three Fiber / Three.js WebGL2 (`three-vendor` bundle + local fonts `@fontsource/inter` / Inter `.woff2`), Zustand state stores, TanStack Query + Zod strict API validation, Tailwind CSS v4.
- **Zero External Runtime Dependencies:** `BUNDLE_SCAN.json` audited compiled `dist/assets/*.js` & `*.css` (`35` harmless XML namespace / JSON schema / CSS comment strings; zero outbound network calls verified during Playwright E2E).
- **Local Routes Integrated:** `/` (`ReceptionPage`), `/consultation/:sessionId` (`ConsultationPage`), `/body-map/:sessionId` & `/body-map` (`BodyMapPage`), `/notes/:sessionId` (`ConfirmedNotesPage`), `/assessment/:sessionId` (`AssessmentSummaryPage`), `/settings` (`SettingsPage`), `/privacy` (`PrivacyPage`), `/status` (`SystemStatusPage`).
- **Clinical Safety Separation:** Frontend never diagnoses, fabricates posteriors, computes medical inference locally, or auto-confirms extracted evidence.
