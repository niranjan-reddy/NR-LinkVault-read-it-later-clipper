"""Three-pane, offline-first PySide6 reader and library manager."""

import asyncio
import html
import ipaddress
import json
import os
import socket
import subprocess
import sys
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

import bleach
import qrcode
from markdown_it import MarkdownIt
from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QTextEdit,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from linkvault.config import DATABASE_PATH, load_or_create_api_key
from linkvault.db.database import Database
from linkvault.db.models import Article
from linkvault.db.repository import ArticleRepository
from linkvault.engine.clipper import Clipper
from linkvault.engine.tagger import AutoTagger
from linkvault.web.services import save_clip

_MARKDOWN = MarkdownIt("commonmark", {"html": False, "linkify": False})
_READER_TAGS = {
    "a", "blockquote", "br", "code", "del", "em", "h1", "h2", "h3", "h4",
    "hr", "li", "ol", "p", "pre", "strong", "table", "tbody", "td", "th",
    "thead", "tr", "ul",
}
_READER_ATTRIBUTES = {"a": ["href", "title"], "code": ["class"]}


def _server_command() -> list[str]:
    """Return the server command for source execution or a frozen app."""
    if getattr(sys, "frozen", False):
        return [
            sys.executable,
            "--headless",
            "--host",
            "0.0.0.0",
            "--port",
            "8768",
        ]
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "linkvault.web.server:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8768",
    ]


def _safe_markdown(value: str) -> str:
    rendered = _MARKDOWN.render(value)
    return bleach.clean(
        rendered,
        tags=_READER_TAGS,
        attributes=_READER_ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
    )


class _ClipWorker(QThread):
    completed = Signal(int, bool)
    failed = Signal(str)

    def __init__(self, database_path: str, url: str, parent=None) -> None:
        super().__init__(parent)
        self.database_path = database_path
        self.url = url

    def run(self) -> None:
        database = Database(self.database_path)
        try:
            article, created = asyncio.run(
                save_clip(
                    ArticleRepository(database),
                    Clipper(),
                    AutoTagger(),
                    {"url": self.url},
                )
            )
            if article.id is None:
                raise RuntimeError("The saved article has no database ID")
            self.completed.emit(article.id, created)
        except Exception as error:
            self.failed.emit(str(error))
        finally:
            database.close()


class MainWindow(QMainWindow):
    """Offline library view with local search, reading and annotation controls."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        super().__init__()
        self.database_path = str(database_path or DATABASE_PATH)
        self.database = Database(self.database_path)
        self.repository = ArticleRepository(self.database)
        self.current_article_id: int | None = None
        self._active_filter: tuple[str, str] = ("view", "all")
        self._clip_worker: _ClipWorker | None = None
        self._server_process: subprocess.Popen | None = None
        self._populating_articles = False

        self.setWindowTitle("LinkVault — Offline Library")
        self.resize(1440, 900)
        self._build_ui()
        self._refresh_library()

    def _build_ui(self) -> None:
        toolbar = self.addToolBar("LinkVault")
        toolbar.setMovable(False)
        for label, callback in (
            ("+ Clip URL", self._prompt_clip_url),
            ("+ New Offline Note", self._prompt_new_note),
            ("Start/Open Web & Sync Server", self._start_or_open_server),
            ("Android QR Pair", self._show_pairing_qr),
            ("Legal / EULA", self._show_eula),
        ):
            action = QAction(label, self)
            action.triggered.connect(callback)
            toolbar.addAction(action)

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        self.sidebar = QTreeWidget()
        self.sidebar.setHeaderHidden(True)
        self.sidebar.setMinimumWidth(190)
        self.sidebar.setMaximumWidth(280)
        self.sidebar.currentItemChanged.connect(self._filter_selected)
        splitter.addWidget(self.sidebar)

        article_panel = QWidget()
        article_layout = QVBoxLayout(article_panel)
        article_layout.setContentsMargins(10, 10, 10, 10)
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search titles, article text, tags, notes…")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self._refresh_articles)
        article_layout.addWidget(self.search_box)
        self.article_list = QListWidget()
        self.article_list.currentItemChanged.connect(self._article_selected)
        article_layout.addWidget(self.article_list, 1)
        splitter.addWidget(article_panel)

        reader_panel = QWidget()
        reader_layout = QVBoxLayout(reader_panel)
        reader_layout.setContentsMargins(18, 12, 18, 12)
        self.reader_browser = QTextBrowser()
        self.reader_browser.setOpenExternalLinks(False)
        self.reader_browser.setOpenLinks(False)
        self.reader_browser.setReadOnly(True)
        reader_layout.addWidget(self.reader_browser, 1)

        self.editor_toggle = QToolButton()
        self.editor_toggle.setText("Margin Notes & Tags ▸")
        self.editor_toggle.setCheckable(True)
        self.editor_toggle.setChecked(False)
        self.editor_toggle.toggled.connect(self._toggle_editor)
        reader_layout.addWidget(self.editor_toggle)

        self.editor_panel = QGroupBox("Personal annotations")
        editor_layout = QVBoxLayout(self.editor_panel)
        flags = QHBoxLayout()
        self.read_checkbox = QCheckBox("Read")
        self.favorite_checkbox = QCheckBox("Favorite")
        self.archived_checkbox = QCheckBox("Archived")
        flags.addWidget(self.read_checkbox)
        flags.addWidget(self.favorite_checkbox)
        flags.addWidget(self.archived_checkbox)
        editor_layout.addLayout(flags)
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText("Comma-separated tags")
        editor_layout.addWidget(self.tags_edit)
        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("Private margin notes…")
        self.notes_edit.setMaximumHeight(120)
        editor_layout.addWidget(self.notes_edit)
        save_row = QHBoxLayout()
        save_row.addStretch(1)
        save_button = QPushButton("Save notes & tags")
        save_button.clicked.connect(self.save_editor_changes)
        save_row.addWidget(save_button)
        export_button = QPushButton("Export to Markdown File")
        export_button.clicked.connect(self._export_dialog)
        save_row.addWidget(export_button)
        editor_layout.addLayout(save_row)
        self.editor_panel.setVisible(False)
        reader_layout.addWidget(self.editor_panel)
        splitter.addWidget(reader_panel)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 3)
        self.setCentralWidget(splitter)
        self.statusBar().showMessage("Ready — your library is stored locally")

    def _toggle_editor(self, expanded: bool) -> None:
        self.editor_panel.setVisible(expanded)
        self.editor_toggle.setText(
            "Margin Notes & Tags ▾" if expanded else "Margin Notes & Tags ▸"
        )

    @staticmethod
    def _matches_view(article: Article, view: str) -> bool:
        if view == "unread":
            return not article.is_read and not article.is_archived
        if view == "favorites":
            return article.is_favorite
        if view == "archived":
            return article.is_archived
        return True

    def _refresh_library(self, preferred_id: int | None = None) -> None:
        articles = self.repository.list_articles(limit=None)
        view_counts = {
            "all": len(articles),
            "unread": sum(not item.is_read and not item.is_archived for item in articles),
            "favorites": sum(item.is_favorite for item in articles),
            "archived": sum(item.is_archived for item in articles),
        }
        tag_counts: dict[str, int] = {}
        for article in articles:
            for tag in article.tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1

        self.sidebar.blockSignals(True)
        self.sidebar.clear()
        selected_item = None
        for key, title in (
            ("all", "All Articles"),
            ("unread", "Unread"),
            ("favorites", "Favorites"),
            ("archived", "Archived"),
        ):
            item = QTreeWidgetItem([f"{title}  ·  {view_counts[key]}"])
            item.setData(0, Qt.ItemDataRole.UserRole, ("view", key))
            self.sidebar.addTopLevelItem(item)
            if self._active_filter == ("view", key):
                selected_item = item

        tag_root = QTreeWidgetItem(["Tags"])
        tag_root.setData(0, Qt.ItemDataRole.UserRole, ("root", "tags"))
        self.sidebar.addTopLevelItem(tag_root)
        for tag, count in sorted(tag_counts.items(), key=lambda entry: entry[0].casefold()):
            item = QTreeWidgetItem([f"{tag}  ·  {count}"])
            item.setData(0, Qt.ItemDataRole.UserRole, ("tag", tag))
            tag_root.addChild(item)
            if self._active_filter == ("tag", tag):
                selected_item = item
        tag_root.setExpanded(True)
        if selected_item is None:
            self._active_filter = ("view", "all")
            selected_item = self.sidebar.topLevelItem(0)
        self.sidebar.setCurrentItem(selected_item)
        self.sidebar.blockSignals(False)
        self._refresh_articles(preferred_id or self.current_article_id)

    def _filter_selected(self, current: QTreeWidgetItem | None, _previous) -> None:
        if current is None:
            return
        selection = current.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(selection, tuple) or selection[0] == "root":
            return
        self._active_filter = selection
        self._refresh_articles()

    def _visible_articles(self) -> list[Article]:
        query = self.search_box.text().strip()
        articles = (
            self.repository.search(query, limit=None)
            if query
            else self.repository.list_articles(limit=None)
        )
        kind, value = self._active_filter
        if kind == "tag":
            return [article for article in articles if value in article.tags]
        if kind == "view":
            return [article for article in articles if self._matches_view(article, value)]
        return articles

    def _refresh_articles(self, _query: str | None = None) -> None:
        preferred_id = self.current_article_id
        articles = self._visible_articles()
        self._populating_articles = True
        self.article_list.clear()
        selected_row = -1
        for row, article in enumerate(articles):
            domain = urlparse(article.url).netloc if article.url else "Offline note"
            tags = ", ".join(article.tags[:4]) or "No tags"
            item = QListWidgetItem(
                f"{article.title}\n{domain}  ·  {article.read_time_min} min\n{tags}"
            )
            item.setData(Qt.ItemDataRole.UserRole, article.id)
            item.setToolTip(article.title)
            self.article_list.addItem(item)
            if article.id == preferred_id:
                selected_row = row
        if articles:
            self.article_list.setCurrentRow(selected_row if selected_row >= 0 else 0)
        else:
            self.current_article_id = None
            self._show_empty_reader()
        self._populating_articles = False
        if articles:
            self._article_selected(self.article_list.currentItem(), None)

    def _article_selected(self, current: QListWidgetItem | None, _previous) -> None:
        if self._populating_articles or current is None:
            return
        article_id = current.data(Qt.ItemDataRole.UserRole)
        if article_id is None:
            return
        article = self.repository.get(int(article_id))
        if article is None:
            self._refresh_library()
            return
        self.current_article_id = article.id
        self._display_article(article)

    def _display_article(self, article: Article) -> None:
        title = html.escape(article.title)
        author = html.escape(article.author or "")
        domain = html.escape(urlparse(article.url).netloc if article.url else "Offline note")
        tags = html.escape(", ".join(article.tags))
        body = _safe_markdown(article.content_markdown or article.content_text)
        self.reader_browser.setHtml(
            "<html><head><meta charset='utf-8'></head><body>"
            f"<h1>{title}</h1><p class='meta'>{domain} · {article.read_time_min} min read"
            f"{(' · ' + author) if author else ''}</p><p class='tags'>{tags}</p><hr>{body}"
            "</body></html>"
        )
        self.notes_edit.setPlainText(article.user_notes)
        self.tags_edit.setText(", ".join(article.tags))
        self.read_checkbox.setChecked(article.is_read)
        self.favorite_checkbox.setChecked(article.is_favorite)
        self.archived_checkbox.setChecked(article.is_archived)

    def _show_empty_reader(self) -> None:
        self.reader_browser.setHtml(
            "<html><body><h2>Nothing selected</h2>"
            "<p>Clip a URL or create a note to start your offline library.</p></body></html>"
        )
        self.notes_edit.clear()
        self.tags_edit.clear()
        self.read_checkbox.setChecked(False)
        self.favorite_checkbox.setChecked(False)
        self.archived_checkbox.setChecked(False)

    def save_editor_changes(self) -> None:
        if self.current_article_id is None:
            return
        article = self.repository.get(self.current_article_id)
        if article is None:
            QMessageBox.warning(self, "Article unavailable", "This article was removed elsewhere.")
            self._refresh_library()
            return
        article.user_notes = self.notes_edit.toPlainText()
        article.tags = list(
            dict.fromkeys(tag.strip() for tag in self.tags_edit.text().split(",") if tag.strip())
        )
        article.is_read = self.read_checkbox.isChecked()
        article.is_favorite = self.favorite_checkbox.isChecked()
        article.is_archived = self.archived_checkbox.isChecked()
        self.repository.update(article)
        self._refresh_library(article.id)
        self.statusBar().showMessage("Notes, tags and status saved locally", 3500)

    def add_offline_note(self, title: str, text: str) -> Article:
        """Create a note without a URL or any network access."""
        clean_title = title.strip() or "Offline note"
        body = text.strip()
        tags = AutoTagger().tag(f"{clean_title}\n{body}")
        article = self.repository.add(
            Article(
                title=clean_title,
                content_markdown=body,
                content_text=body,
                tags=tags,
                read_time_min=max(1, (len(body.split()) + 219) // 220),
            )
        )
        self._refresh_library(article.id)
        return article

    def _prompt_new_note(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("New Offline Note")
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        title = QLineEdit()
        title.setPlaceholderText("Untitled note")
        form.addRow("Title", title)
        layout.addLayout(form)
        body = QTextEdit()
        body.setPlaceholderText("Write a note or paste a code snippet…")
        layout.addWidget(body, 1)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.resize(640, 480)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            if not body.toPlainText().strip():
                QMessageBox.information(self, "Empty note", "Enter some text before saving.")
                return
            self.add_offline_note(title.text(), body.toPlainText())

    def _prompt_clip_url(self) -> None:
        url, accepted = QInputDialog.getText(self, "Clip URL", "URL to save offline:")
        if accepted and url.strip():
            self.clip_url(url.strip())

    def clip_url(self, url: str) -> None:
        if self._clip_worker is not None and self._clip_worker.isRunning():
            QMessageBox.information(self, "Clip in progress", "Please wait for the current clip to finish.")
            return
        self.statusBar().showMessage(f"Fetching {url}…")
        self._clip_worker = _ClipWorker(self.database_path, url, self)
        self._clip_worker.completed.connect(self._clip_completed)
        self._clip_worker.failed.connect(self._clip_failed)
        self._clip_worker.start()

    def _clip_completed(self, article_id: int, created: bool) -> None:
        self._refresh_library(article_id)
        self.statusBar().showMessage(
            "Article saved" if created else "That URL is already in your library", 5000
        )

    def _clip_failed(self, message: str) -> None:
        self.statusBar().showMessage("Clip failed", 5000)
        QMessageBox.warning(self, "Unable to clip URL", message)

    def export_article(self, path: str | Path) -> bool:
        """Export the selected article and its local annotations as Markdown."""
        if self.current_article_id is None:
            return False
        article = self.repository.get(self.current_article_id)
        if article is None:
            return False
        lines = [f"# {article.title}", ""]
        if article.url:
            lines.extend((f"Source: {article.url}", ""))
        if article.tags:
            lines.extend((f"Tags: {', '.join(article.tags)}", ""))
        lines.extend((article.content_markdown or article.content_text, ""))
        if article.user_notes:
            lines.extend(("## Personal notes", "", article.user_notes, ""))
        Path(path).write_text("\n".join(lines), encoding="utf-8")
        return True

    def _export_dialog(self) -> None:
        article = self.repository.get(self.current_article_id) if self.current_article_id else None
        if article is None:
            QMessageBox.information(self, "Export", "Select an article first.")
            return
        suggested = "".join(
            char if char.isalnum() or char in " -_" else "-" for char in article.title
        ).strip() or "linkvault-article"
        path, _selected_filter = QFileDialog.getSaveFileName(
            self, "Export article", f"{suggested}.md", "Markdown (*.md)"
        )
        if path:
            try:
                self.export_article(path)
            except OSError as error:
                QMessageBox.warning(self, "Export failed", str(error))

    def _start_or_open_server(self) -> None:
        base_url = os.environ.get("LINKVAULT_PUBLIC_URL", "http://127.0.0.1:8768").rstrip("/")
        if self._server_process is None or self._server_process.poll() is not None:
            environment = os.environ.copy()
            command = _server_command()
            if not getattr(sys, "frozen", False):
                source_root = str(Path(__file__).resolve().parents[2])
                current_path = environment.get("PYTHONPATH", "")
                environment["PYTHONPATH"] = os.pathsep.join(
                    part for part in (source_root, current_path) if part
                )
            try:
                self._server_process = subprocess.Popen(
                    command,
                    env=environment,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError as error:
                QMessageBox.warning(self, "Server failed", str(error))
                return
            self.statusBar().showMessage("Starting the local web reader and sync server…", 5000)
            QTimer.singleShot(900, lambda: self._open_started_server(base_url))
        else:
            webbrowser.open(base_url)
            self.statusBar().showMessage(f"Opened {base_url}", 3500)

    def _open_started_server(self, base_url: str) -> None:
        if self._server_process is None or self._server_process.poll() is not None:
            QMessageBox.warning(
                self,
                "Server failed",
                "The web server exited during startup. Check whether port 8768 is already in use.",
            )
            return
        webbrowser.open(base_url)

    @staticmethod
    def _pairing_base_url() -> str | None:
        configured = os.environ.get("LINKVAULT_PUBLIC_URL", "").strip().rstrip("/")
        if configured:
            return configured
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.connect(("192.0.2.1", 80))
                host = probe.getsockname()[0]
        except OSError:
            return None
        try:
            if ipaddress.ip_address(host.split("%", maxsplit=1)[0]).is_loopback:
                return None
        except ValueError:
            return None
        return f"http://{host}:8768"

    def _show_pairing_qr(self) -> None:
        base_url = self._pairing_base_url()
        if not base_url:
            QMessageBox.warning(
                self,
                "Pairing URL unavailable",
                "No LAN address was detected. Set LINKVAULT_PUBLIC_URL to an address "
                "reachable by the Android device.",
            )
            return
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            QMessageBox.warning(self, "Pairing URL", "LINKVAULT_PUBLIC_URL must be an HTTP(S) URL.")
            return
        hostname = (parsed.hostname or "").casefold()
        try:
            loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            loopback = hostname == "localhost"
        if loopback:
            QMessageBox.warning(
                self,
                "Pairing URL",
                "A loopback URL is not reachable by Android. Set LINKVAULT_PUBLIC_URL "
                "to the node's LAN or public address.",
            )
            return
        payload = json.dumps(
            {"url": f"{base_url}/api/v1", "api_key": load_or_create_api_key()},
            separators=(",", ":"),
        )
        image = qrcode.make(payload).convert("RGB")
        qimage = QImage(
            image.tobytes(), image.width, image.height, image.width * 3,
            QImage.Format.Format_RGB888,
        ).copy()
        dialog = QDialog(self)
        dialog.setWindowTitle("Pair Android with LinkVault")
        layout = QVBoxLayout(dialog)
        label = QLabel()
        label.setPixmap(QPixmap.fromImage(qimage).scaled(
            360, 360, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        ))
        layout.addWidget(label, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(QLabel("Scan this code in LinkVault for Android. It contains your API key."))
        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignRight)
        dialog.exec()

    def _show_eula(self) -> None:
        from linkvault.desktop.dialogs import show_eula

        try:
            show_eula(self)
        except RuntimeError as error:
            QMessageBox.warning(self, "Legal document unavailable", str(error))

    def closeEvent(self, event) -> None:
        if self._clip_worker is not None and self._clip_worker.isRunning():
            self._clip_worker.wait()
        if self._server_process is not None and self._server_process.poll() is None:
            self._server_process.terminate()
            try:
                self._server_process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._server_process.kill()
        self.database.close()
        event.accept()


def run_desktop(argv: list[str] | None = None) -> int:
    """Start the desktop app only after the user accepts the current EULA."""
    application = QApplication(argv or sys.argv)
    style_path = Path(__file__).with_name("styles.qss")
    if style_path.exists():
        application.setStyleSheet(style_path.read_text(encoding="utf-8"))
    from linkvault.desktop.dialogs import ensure_eula_accepted

    try:
        if not ensure_eula_accepted():
            return 1
    except RuntimeError as error:
        QMessageBox.critical(None, "LinkVault cannot start", str(error))
        return 1
    window = MainWindow()
    window.show()
    return application.exec()