# LinkVault

LinkVault is a local-first read-it-later library: clip web articles or offline notes, search them with SQLite FTS5, read and annotate them on desktop, use the local web/PWA reader, and optionally sync with Android. It is designed to work without a hosted account or telemetry.

> **License notice:** LinkVault is licensed for personal and non-commercial use only. Commercial use and redistribution are prohibited by the accompanying `LICENSE` and `EULA.md`. The legal text is a project draft, not legal advice; obtain qualified German/EU counsel review before distributing this software.

## Architecture and data flow

```mermaid
flowchart LR
    Browser[Browser URL] --> Clipper[Async fetch + readable extraction]
    Note[Offline note / code] --> Clipper
    Clipper --> Tagger[Offline rules + TF-IDF]
    Tagger --> Repo[Article repository]
    Repo --> DB[(SQLite WAL + FTS5)]
    DB --> Desktop[PySide6 3-pane reader]
    DB --> Web[FastAPI + HTMX + PWA]
    Mobile[Android client] <-->|X-API-Key sync| API[FastAPI /api/v1]
    API --> Repo
    Web --> Repo
```

```mermaid
flowchart TD
    CLI[CLI: desktop / --headless / --clip] -->|desktop default| EULA[Hash-checked EULA acceptance]
    EULA --> Qt[PySide6 desktop]
    CLI -->|--headless; no Qt import| ASGI[Uvicorn + FastAPI]
    CLI -->|--clip URL| Clip[Shared clip service]
    Qt --> SQLite[(Local LinkVault data directory)]
    ASGI --> SQLite
    Clip --> SQLite
```

The article content, personal notes, tags, and search index are stored in a local SQLite database. URL clipping necessarily makes an HTTP request to the source site. The optional web/sync server exposes network access and should only be enabled on networks you trust or behind correctly configured HTTPS.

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

Build with Android Studio or Gradle 8.9+ on JDK 17 after installing Android SDK platform 35:

```bash
cd android
gradle testDebugUnitTest assembleDebug
```

With an emulator or device available, also run the Room instrumentation checks with `gradle connectedDebugAndroidTest`.

For a LAN-only desktop node, Android requires HTTP cleartext traffic; use only a trusted network. Do not expose the unencrypted API key over untrusted Wi-Fi or the public internet; use a trusted VPN/Tailscale network or configure an HTTPS reverse proxy. The `.gitignore` excludes Android build artifacts, common large media/disk images, and the `large-files/` staging directory. Git ignore patterns cannot enforce a 100 MB per-file size threshold, so check large files before committing (for example, `find . -type f -size +100M -not -path './.git/*'`).

## Current workspace

`desktop-web/` contains the Python clipper, offline tagger, SQLite/FTS5 repository, FastAPI reader/API, and PySide6 desktop reader. `android/` contains the independent offline-capable Android client. The desktop and mobile libraries are separate local databases; only supported article fields are synchronized through the authenticated desktop API.
