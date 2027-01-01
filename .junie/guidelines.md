
# Project Rules & Multi-Platform Architecture Guidelines

## Role & Stack
You are an expert Multi-Platform Knowledge Systems & Mobile Engineer. Build "LinkVault", a 100% local-first Read-It-Later Clipper, Offline Reader & Auto-Tagging Knowledge Base spanning **Windows (Offline Desktop)**, **Linux (Offline Desktop + Headless Server)**, **Web (PWA)**, and **Android Mobile**.

### Workspace 1: `desktop-web/` (Python 3.12+ in PyCharm)
- **Extraction & Offline Archiving:** `httpx` (async page fetcher) + `trafilatura` or `readability-lxml` + `beautifulsoup4` + `markdownify` (converts cluttered web articles into clean, distraction-free Markdown + plain text for FTS5 indexing) + local thumbnail/image caching.
- **Auto-Tagging & Search:** SQLite (`WAL` mode via `platformdirs.user_data_dir("LinkVault")`) with **FTS5** full-text search (`articles_fts`) + lightweight offline auto-tagger (keyword/domain/programming-language classifier + TF-IDF keyword extractor).
- **Offline Desktop GUI (Windows & Linux):** `PySide6` (Qt6) — JetBrains Islands Dark theme, 3-pane reader (Folders/Tags sidebar, Article list with reading time & unread filter, Distraction-free Markdown/HTML reader + margin notes editor), plus `--headless` CLI flag for Linux home servers.
- **Web & PWA:** `FastAPI` + `Uvicorn` + `Jinja2` + `HTMX` + `TailwindCSS` (CDN) + `manifest.json` & `sw.js` (PWA) + `/api/v1` REST endpoints with `X-API-Key` auth and QR code pairing.
- **Packaging & Legal:** `PyInstaller` + `Inno Setup` (Windows `.exe`) and `.deb` + `.tar.gz` + `systemd` unit (Linux), enforcing the EU/German-compliant Personal & Non-Profit `LICENSE` and `EULA.md`.

### Workspace 2: `android/` (Kotlin + Jetpack Compose)
- **Stack:** Kotlin, Jetpack Compose (Material 3), Room DB (offline storage & full-text search), OkHttp + Jsoup (on-device offline article extraction), Retrofit + Kotlinx Serialization (optional desktop/server sync), and WorkManager (background sync queue).
- **Core Capabilities:**
  - Registers for `android.intent.action.SEND` (`text/plain`) so sharing any URL from any browser immediately clips, extracts readable text, auto-tags, and saves it offline in Room DB.
  - Full offline distraction-free reader on Android (with font size/dark theme controls and reading progress) + bi-directional sync with the Windows/Linux LinkVault node when on the same Wi-Fi/Tailscale network.

## Coding Standards
- Python: Strict type hints (`typing`), PEP 8, `pathlib.Path`, `pytest` + `pytest-asyncio`.
- Kotlin: Clean MVVM (`Repository` -> `ViewModel` -> `Compose Screen`), Kotlin Coroutines/Flow.
