# Typed API Client & Runtime Schema Architecture

Strict Zod response schemas (`src/schemas/api.ts`) + correlation-tagged `sympakinApi` client (`src/services/api/client.ts`) mapping HTTP `401/403/404/409/410/413/422/429/503` cleanly via `getApiErrorGuidance`.
