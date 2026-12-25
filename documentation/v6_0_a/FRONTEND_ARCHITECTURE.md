# Frontend Architecture Overview (V6.0-A)

- **Framework:** React `^19.3.1`, TypeScript strict mode (`^5.8.3`), Vite `^4.3.5`, React Three Fiber `^9.8.2`, Drei `^10.7.9`, Three.js `^0.188.0`
- **State Separation:** Server state via `@tanstack/react-query` (`^5.108.9`); client session tokens held strictly in-memory in `useSessionStore` (`zustand ^5.1.1`); animation transitions in `useDoctorAnimationStore`; graphics/accessibility in `usePreferencesStore`.
- **Offline CSP:** Strict `'self'` policy in `frontend/index.html` with local `@fontsource-variable/inter` fonts (`8` WOFF2 files).
