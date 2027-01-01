import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QDialog

from linkvault.db.models import Article
from linkvault.desktop.main_window import MainWindow


@pytest.fixture
def application():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def window(tmp_path, application):
    main_window = MainWindow(tmp_path / "desktop.sqlite3")
    yield main_window
    main_window.close()


def test_offline_note_editor_and_markdown_export(window, tmp_path) -> None:
    article = window.add_offline_note("Local note", "A saved offline body.")
    window.notes_edit.setPlainText("Remember this detail.")
    window.tags_edit.setText("personal, project")
    window.read_checkbox.setChecked(True)
    window.favorite_checkbox.setChecked(True)
    window.save_editor_changes()

    saved = window.repository.get(article.id)
    assert saved.user_notes == "Remember this detail."
    assert saved.tags == ["personal", "project"]
    assert saved.is_read and saved.is_favorite
    assert window._active_filter == ("view", "all")

    export_path = tmp_path / "article.md"
    assert window.export_article(export_path)
    exported = export_path.read_text(encoding="utf-8")
    assert "A saved offline body." in exported
    assert "Remember this detail." in exported


def test_reader_handles_more_than_one_hundred_articles_and_escapes_html(window) -> None:
    for index in range(105):
        window.repository.add(
            Article(
                title=f"Bulk article {index}",
                content_markdown="<script>alert('no')</script>",
                content_text="desktop-filter-token",
            )
        )
    window._refresh_library()

    assert window.article_list.count() == 105
    window.search_box.setText("desktop-filter-token")
    assert window.article_list.count() == 105
    assert "<script>" not in window.reader_browser.toHtml().lower()


def test_eula_acceptance_is_bound_to_current_document(monkeypatch, tmp_path) -> None:
    from linkvault.desktop import dialogs

    eula_path = tmp_path / "EULA.md"
    acceptance_path = tmp_path / "acceptance.json"
    eula_path.write_text("Version one", encoding="utf-8")

    class AcceptedDialog:
        def __init__(self, _text, _parent):
            pass

        def exec(self):
            return QDialog.DialogCode.Accepted

    monkeypatch.setattr(dialogs, "EulaDialog", AcceptedDialog)
    assert dialogs.ensure_eula_accepted(
        eula_path=eula_path,
        acceptance_path=acceptance_path,
    )

    class UnexpectedDialog:
        def __init__(self, *_args):
            raise AssertionError("the accepted current version should not prompt again")

    monkeypatch.setattr(dialogs, "EulaDialog", UnexpectedDialog)
    assert dialogs.ensure_eula_accepted(
        eula_path=eula_path,
        acceptance_path=acceptance_path,
    )

    eula_path.write_text("Version two", encoding="utf-8")
    monkeypatch.setattr(dialogs, "EulaDialog", AcceptedDialog)
    assert dialogs.ensure_eula_accepted(
        eula_path=eula_path,
        acceptance_path=acceptance_path,
    )