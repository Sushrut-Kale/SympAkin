# Optional `sympakin://connect` Protocol Specification

Status: **Optional / Not auto-registered** (portable ZIP builds cannot safely alter `HKCR` without an approved installer).

- Allowed URI form: `sympakin://connect` (no shell commands, no file paths, no URLs, no tokens).
- Purpose: Brings an already-installed Local Companion window to foreground and initiates the standard user-approved loopback pairing flow on `127.0.0.1:8000`.
- Mandatory fallback: Users can always launch `Start-SympAkin.bat` or `python -m companion.launcher start` manually and click **Connect Local Engine** in the browser.
