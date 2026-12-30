# V9.0 Packaging Requirements (Not Started)

- Include only allowlisted MIT/Apache-2.0/OFL-1.1 runtime components (`DISTRIBUTION_LICENSE_ALLOWLIST.json`).
- Exclude training corpora, Piper non-commercial voices (`ryan`, `alan`), and document `espeak-ng` GPL-3.0 obligations.
- Package isolated `.venv_mt` worker cleanly alongside `.venv`, `.venv_nlp`, and `.venv_voice`.
