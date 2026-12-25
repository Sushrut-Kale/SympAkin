# Frontend Session Security & Token Isolation

Session tokens live strictly in memory (`useSessionStore`); zero `X-Admin-Key` in bundle (`0` occurrences verified in `dist/`); same-origin `/api` & `/health` Vite proxy avoids CORS leakage; optimistic revision locks enforced on every mutation.
