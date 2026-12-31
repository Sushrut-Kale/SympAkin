# Production Frontend Serving

FastAPI mounts `frontend/dist/assets` and serves `index.html` SPA fallback with path-traversal protection and loopback-only binding (`127.0.0.1`).
