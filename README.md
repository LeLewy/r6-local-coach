# R6 Local Coach

A local, self-hosted Rainbow Six Siege match replay analyzer and coaching dashboard built on top of `r6-dissect` and a lightweight Python web server.

All replay parsing, match history storage, and performance analytics run 100% locally on your machine - no cloud uploads, subscriptions, or external accounts required.

## Features

- **Local Replay Parsing:** Automatically parses Rainbow Six Siege `.rec` match replay files using `r6-dissect`.
- **Browser Dashboard:** Clean local web UI served at `http://127.0.0.1:8765/dashboard.html` for reviewing match stats, round breakdowns, and operator/map trends.
- **Silent Background Launcher:** Starts silently via `start_coach.vbs` (`pythonw.exe`) without keeping a terminal window open.
- **Clean Local Install:** Automated PowerShell setup (`install.ps1`) installs the app to `%LOCALAPPDATA%\Programs\R6-Local-Coach` and creates shortcuts while keeping local match data separate.

## Prerequisites

- **Windows 10 / 11**
- **Python 3.10+** (installed and available in `PATH`, including `pythonw.exe`)
- **`r6-dissect`** (configured in your `PATH` or inside the project's expected tools folder)
- **Rainbow Six Siege** with Match Replay enabled

## Installation

### Option 1: Download Latest Release / ZIP (Recommended)

1. Go to **Releases** (or click **Code -> Download ZIP**) on GitHub and download the latest version.
2. Extract the ZIP archive to a folder of your choice.
3. Double-click **`install.bat`** inside the extracted folder (or run `powershell -ExecutionPolicy Bypass -File .\install.ps1`).

### Option 2: Clone with Git

    git clone https://github.com/LeLewy/r6-local-coach.git
    cd r6-local-coach
    powershell -ExecutionPolicy Bypass -File .\install.ps1

`install.ps1` copies the application files to `%LOCALAPPDATA%\Programs\R6-Local-Coach` and creates Desktop and Start Menu shortcuts (`R6 Siege Coach`).

## Usage

1. Launch **R6 Siege Coach** from your Desktop or Start Menu shortcut.
2. Open your browser and navigate to `http://127.0.0.1:8765/dashboard.html`.
3. Play matches in Rainbow Six Siege - new replay files are parsed locally and displayed in the dashboard.

## Updating

Download the latest release or ZIP from GitHub, extract it, and double-click **`install.bat`** (or run `install.ps1`) again.

Your local match data in `%LOCALAPPDATA%\R6-Local-Coach` is kept separate from the installed program files.

## Project Structure

    r6-local-coach/
    |-- scripts/
    |   `-- r6_ui_server.py    # Local HTTP server & replay analysis backend
    |-- install.bat            # One-click installer wrapper
    |-- install.ps1            # Installs app to %LOCALAPPDATA% and creates shortcuts
    |-- update.ps1             # Local developer sync helper
    |-- start_coach.vbs        # Silent background launcher (pythonw.exe)
    `-- README.md

## Troubleshooting

- **Dashboard does not open in browser:** Verify that the background server is listening on port `8765`:

    Get-NetTCPConnection -State Listen -LocalAddress 127.0.0.1 -LocalPort 8765

- **VBScript / Python not found on launch:** Make sure Python is installed and `pythonw.exe` is available under `%LOCALAPPDATA%\Microsoft\WindowsApps\pythonw.exe` or in your system `PATH`.
- **Port `8765` already in use:** Another instance of `r6_ui_server.py` is already running in the background; simply open `http://127.0.0.1:8765/dashboard.html` directly.
