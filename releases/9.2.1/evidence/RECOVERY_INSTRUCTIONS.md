# Recovery & Rollback Instructions (V9.2.1)

- **Local workspace recovery**: Verify `S:/SympAkin-Archive/independent-audit-recovery/ARCHIVE_SHA256SUMS.txt` and extract `project.zip` into a new empty folder (same-volume caveat applies).
- **Previous release rollback**: Frozen `releases/v9.1.0/` (943 checksums), `releases/9.1.1rc1/` (108 checksums), and `releases/9.2.0/` (54 checksums) remain intact.
- **Cloud rollback**: Use Vercel Deployments → Promote Previous Deployment and Render Events → Rollback to previous deploy.
- **Git rollback**: Original private repo history untouched; local backup branches preserved pending Checkpoint A.
