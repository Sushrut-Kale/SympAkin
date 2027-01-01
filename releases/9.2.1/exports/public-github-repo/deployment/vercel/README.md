# Vercel Frontend Deployment (SympAkin 9.2.0)

## Official Free-Tier Limits (Verified)
- **Plan**: Hobby (strictly **non-commercial / personal** educational use per Vercel Terms of Service)
- **Fast Data Transfer**: 100 GB / month
- **CDN Requests**: 1,000,000 / month
- **Deployments**: 100 / day

## Settings in Vercel Dashboard
1. Import the clean exported Vercel frontend directory (do **not** upload the 116 GB research repo or `.git` history).
2. **Framework Preset**: `Vite`
3. **Root Directory**: `.` (or `frontend` if importing a monorepo export)
4. **Build Command**: `npm run build`
5. **Output Directory**: `dist`
6. **Environment Variables** (all public — never put secrets in `VITE_*`):
   - `VITE_APP_ENV=production`
   - `VITE_CLOUD_API_BASE_URL=https://<your-render-service>.onrender.com`
   - `VITE_RELEASE_MANIFEST_URL=https://github.com/Sushrut-Kale/SympAkin/releases/latest/download/RELEASE_MANIFEST.json`
   - `VITE_LOCAL_ENGINE_PORT=8000`
   - `VITE_ENABLE_CLOUD_LITE=true`
   - `VITE_ENABLE_LOCAL_ENGINE=true`

`vercel.json` configures SPA rewrites, immutable asset caching, `nosniff`, `DENY` framing, `no-referrer`, and CSP allowing `'self'`, local WASM, Render HTTPS API, and loopback `127.0.0.1` / `localhost` companion pairing.
