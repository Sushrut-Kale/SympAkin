# Security Regression Report

Evidence security matrix (`112/112 PASS`, `0` unauthorized mutations) + live Playwright security/restriction scenarios (`22/22` + `105/105`, `403/404/409/422`, `VOICE_LANGUAGE_RESTRICTED`). Verified default backend `rate_limit_per_minute == 120` (unchanged; `600/min` override strictly isolated to stress harness).
