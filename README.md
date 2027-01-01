# LinkVault

LinkVault is a local-first read-it-later library: clip web articles or offline notes, search them with SQLite FTS5, read and annotate them on desktop, use the local web/PWA reader, and optionally sync with Android. It is designed to work without a hosted account or telemetry.

> **License notice:** LinkVault is licensed for personal and non-commercial use only. Commercial use and redistribution are prohibited by the accompanying `LICENSE` and `EULA.md`. The legal text is a project draft, not legal advice; obtain qualified German/EU counsel review before distributing this software.

## Four-platform architecture

```mermaid
flowchart TB
    subgraph DesktopNode[Windows Offline Desktop]
        WinClip[URL clip or offline note] --> WinCore[Python extractor + offline tagger]
        WinCore --> WinDB[(Local SQLite WAL + FTS5)]
        WinDB --> WinReader[PySide6 three-pane reader]
        WinDB --> WinServer[FastAPI / Uvicorn server]
    end
    subgraph LinuxNode[Linux Offline Desktop or Headless Server]
        LinuxClip[URL clip or offline note] --> LinuxCore[Python extractor + offline tagger]
        LinuxCore --> LinuxDB[(Local SQLite WAL + FTS5)]
        LinuxDB --> LinuxReader[PySide6 desktop reader]
        LinuxDB --> Server[FastAPI / Uvicorn headless service]
    end
    subgraph WebClient[Web PWA and Bookmarklet]
        WebBrowser[Browser PWA reader] <-->|local web/API| WinServer
        WebBrowser <-->|local web/API| Server
        Bookmarklet[Browser bookmarklet] -->|clip URL| WinServer
        Bookmarklet -->|clip URL| Server
    end
    subgraph AndroidClient[Android Share-Sheet Clipper]
        Share[Share URL from any app] --> Extract[On-device OkHttp + Jsoup]
        Extract --> Room[(Room + FTS4 local library)]
        Room <-->|optional API-key sync| WinServer
        Room <-->|optional API-key sync| Server
    end
```

```mermaid
flowchart LR
    QR[Desktop pairing QR: API URL + key] --> Scan[Android pairing scanner]
    Scan --> Settings[Key saved in private app preferences]
    Settings -->|HTTPS or trusted LAN/VPN| Sync[/api/v1 sync/]
    Sync --> Node[Windows/Linux LinkVault node]
    Sync -. only supported article fields; no deletes or reading progress .-> Room[Android Room database]
```

LinkVault has four user-facing targets: **Windows Offline Desktop** and **Linux Desktop** use the local PySide6 reader; **Linux Headless Server** hosts the same local library’s FastAPI API and PWA; the **Web PWA and bookmarklet** provide a browser reader and quick clip; and **Android** accepts URLs from the native share sheet and extracts them on-device before optional sync. Windows and Linux each keep their own SQLite database; Android stores its own Room database. Pairing syncs supported article fields, but does not synchronize deletes or reading progress.

Article content, notes, tags, and full-text indexes stay local by default. Clipping a URL does make an HTTP request to that page. The optional server binds to all interfaces by default for LAN pairing; use it only on a trusted LAN/VPN or behind correctly configured HTTPS. The API key is a credential—treat pairing QR codes as secrets.

### Android QR pairing

1. Start the server from the desktop toolbar or run `linkvault --headless` on Linux. For a service install, see the Linux service section below.
2. Ensure the desktop and phone can reach one another. Set `LINKVAULT_PUBLIC_URL` to the reachable HTTP(S) origin when the node is behind a proxy or has multiple interfaces.
3. Choose **Android QR Pair** in the desktop app and scan it from LinkVault’s Sync screen. The QR contains the `/api/v1` URL and API key; enter those values manually in Android if scanning is unavailable.
4. Keep HTTP pairing on a trusted network only. Prefer a trusted VPN/Tailscale network or HTTPS reverse proxy across untrusted networks; desktop and Android retain their own local libraries.

### Personal / Non-Profit license summary

The included `LICENSE` and `EULA.md` restrict LinkVault to personal and non-commercial use; commercial use and redistribution are prohibited by the project terms. They describe the free-loan liability approach under German Civil Code §§ 521/599, the §§ 69d/69e UrhG carve-out, and local/offline privacy practices under GDPR. These documents are project drafts, not legal advice, and must be reviewed by qualified German/EU counsel before distribution. The desktop app requires acceptance of the current EULA on first launch and after its text changes.

## Developer setup

Requirements: Python 3.12 or newer and a supported desktop environment for Qt. Work in `desktop-web/`:

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

The source tree uses a `src/` layout and currently runs directly from the workspace:

```bash
# Desktop app; the EULA must be accepted the first time (and after its text changes).
PYTHONPATH=src python -m linkvault.main

# Linux headless server / Raspberry Pi node. Qt is not imported in this mode.
PYTHONPATH=src python -m linkvault.main --headless

# Bind explicitly when the node should only accept local traffic.
PYTHONPATH=src python -m linkvault.main --headless --host 127.0.0.1 --port 8768

# Save an article from a terminal and exit.
PYTHONPATH=src python -m linkvault.main --clip https://example.org/article
```

The server defaults to `0.0.0.0:8768` to support LAN pairing; use `--host 127.0.0.1` for loopback-only access. Open `http://127.0.0.1:8768/` locally. The API key and database are kept under the platform-specific `LinkVault` user-data directory (`platformdirs`). Remote API requests require `X-API-Key`; loopback requests may omit it. Set `LINKVAULT_PUBLIC_URL` to the externally reachable HTTP(S) origin when the server is behind a proxy or has multiple interfaces. The desktop QR action displays the API base URL and key for pairing; treat the QR as a secret.

## Development flow and guidelines

- Keep Python code typed, use `pathlib.Path`, and follow PEP 8. Keep extraction, tagging, persistence, UI, and HTTP concerns in their respective modules.
- Preserve the offline-first behavior: do not introduce cloud dependencies or remote reader assets. Keep article text and FTS5 synchronized through the repository/database layer.
- Use request-scoped SQLite connections in web/API handlers and a separate connection for background clipping. Avoid passing SQLite connections across threads.
- Add offline tests for extraction and persistence; mock HTTP for fetch behavior. Test Qt UI changes with `QT_QPA_PLATFORM=offscreen` when PySide6 is available.
- Run tests from `desktop-web/`:

```bash
PYTHONPATH=src python -m pytest -q
```

## Android app

The standalone Android app is in `android/`. It uses Kotlin, Compose Material 3, Room FTS4, and on-device OkHttp/Jsoup extraction. Sharing a URL to LinkVault saves it locally before any optional sync; offline notes and reading progress remain available without a paired desktop. Pair with the desktop QR from the Sync screen or enter its `/api/v1` URL and API key manually. The API key is stored in private app preferences. The desktop protocol currently does not sync reading progress or deletions.

Build with Android Studio or Gradle 8.9+ on JDK 17 after installing Android SDK platform 35. This repository does not currently include the Gradle wrapper, so create it once with an installed Gradle 8.9+ distribution, then use the wrapper for reproducible builds:

```bash
cd android
gradle wrapper --gradle-version 8.9
./gradlew assembleRelease
```

With an emulator or device available, run the Room instrumentation checks with `./gradlew connectedDebugAndroidTest`.

For a LAN-only desktop node, Android requires HTTP cleartext traffic; use only a trusted network. Do not expose the unencrypted API key over untrusted Wi-Fi or the public internet; use a trusted VPN/Tailscale network or configure an HTTPS reverse proxy. The `.gitignore` excludes Android build artifacts, packaging outputs, common large archives/media/disk images, and the `large-files/` staging directory. Git ignore patterns cannot enforce a 100 MB per-file size threshold, so check large files before committing (for example, `find . -type f -size +100M -not -path './.git/*'`).

## Desktop packaging

Build tooling uses PyInstaller `onedir` distributions; the scripts create a private `.venv-packaging` in `desktop-web/` and install the Python requirements there. Run the scripts on the target operating system and architecture (cross-platform PyInstaller builds are not supported). Pillow can regenerate both icons at any time:

```bash
cd desktop-web
python -m pip install Pillow
python build/make_icon.py
```

### Windows installer

On Windows, install Python 3.12+ (64-bit) and Inno Setup 6, then from PowerShell run:

```powershell
cd desktop-web
.\build\windows\build_windows.ps1
```

The script installs build dependencies, generates `build/windows/linkvault.ico`, bundles the QSS, web templates/static files and legal documents into the PyInstaller `onedir` output, creates the installer license-page `EULA.txt`, and invokes Inno Setup. The installer is written to `build/windows/Output/LinkVault-Setup-v1.0.0.exe` and installs per-user without administrator privileges.

### Linux `.deb`, portable archive, and headless service

On a Debian/Ubuntu build host, install Python 3.12 with `venv`, `dpkg-deb`, and `tar`, then run:

```bash
cd desktop-web
chmod +x build/linux/build_linux.sh build/linux/install_service.sh
./build/linux/build_linux.sh
```

The outputs are `build/linux/output/linkvault_<version>_<architecture>.deb` and `build/linux/output/linkvault-linux-<architecture>.tar.gz`. The Debian package places the application in `/opt/linkvault`, adds a desktop launcher, and installs `EULA.md` and `LICENSE` under `/usr/share/doc/linkvault/`. The tar archive contains the app directory, legal documents, and service installation files. Build separately on each target architecture and compatible Linux distribution.

To install the per-user server service after installing the `.deb`:

```bash
/usr/share/linkvault/install_service.sh
systemctl --user status linkvault.service
journalctl --user -u linkvault.service
```

For the portable archive, extract it and pass its executable path to `install_service.sh`, for example `./install_service.sh "$HOME/LinkVault-linux-amd64/linkvault/linkvault"`. The service runs as the current user, starts `linkvault --headless`, and binds to `0.0.0.0:8768` for LAN pairing. Use `systemctl --user edit linkvault.service` to change the bind address or port; enable user lingering if it must remain active after logout. Ensure the host firewall and network exposure match your security policy.

## Current workspace

`desktop-web/` contains the Python clipper, offline tagger, SQLite/FTS5 repository, FastAPI reader/API, PySide6 desktop reader, and platform packaging definitions. `android/` contains the independent offline-capable Android client. The desktop and mobile libraries are separate local databases; only supported article fields are synchronized through the authenticated desktop API.
