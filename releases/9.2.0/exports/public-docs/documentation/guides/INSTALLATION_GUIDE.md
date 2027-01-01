# Installation Guide (Windows)

## Prerequisites
- Windows 10/11 (64-bit)
- **Python 3.13** (`py -3.13 --version`)
- Internet access **once** during dependency installation (afterward offline mode works with no internet)
- 4 GB RAM minimum (16 GB + NVIDIA GPU 6+ GB VRAM recommended for optional Whisper CUDA)

*Note: SympAkin does not yet ship a signed Windows EXE installer due to missing installer tooling and WDAC restrictions.*

## Step-by-Step Core Installation
1. Download `SympAkin-9.2.0-Windows-Core.zip` and `SHA256SUMS.txt`.
2. Verify checksum in PowerShell:
   ```powershell
   Get-FileHash .\SympAkin-9.2.0-Windows-Core.zip -Algorithm SHA256
   ```
3. Extract into a writable folder (e.g., `C:\SympAkin\`).
4. Create environment and install pinned core dependencies:
   ```powershell
   py -3.13 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements_v3_1.lock.txt
   ```
5. Run first-run diagnostics:
   ```powershell
   .\.venv\Scripts\python.exe -m companion.launcher check
   ```
6. Start offline:
   ```powershell
   .\Start-SympAkin.bat
   ```
   *(If extracting into a path with non-ASCII characters, run `.\.venv\Scripts\python.exe scripts\launch_sympakin.py --auto-port`.)*

## Optional Model Packs & Uninstalling
- Install optional packs only through verified manifests (`companion/model_packs.py`).
- To uninstall completely, delete the extracted folder and `%LOCALAPPDATA%\SympAkin\` (where local SQLite session history lives).
