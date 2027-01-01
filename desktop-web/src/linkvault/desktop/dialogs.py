"""Desktop dialogs and first-run agreement handling."""

import hashlib
import json
import os
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from linkvault.config import DATA_DIR
from linkvault.resources import resource_path

EULA_PATH = resource_path("EULA.md")
ACCEPTANCE_PATH = DATA_DIR / "eula-acceptance.json"


class EulaDialog(QDialog):
    """Display the local terms and collect a deliberate accept/decline choice."""

    def __init__(self, text: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("LinkVault Personal & Non-Profit EULA")
        self.setMinimumSize(680, 520)

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel("Review the agreement below. LinkVault remains locked unless you accept.")
        )
        document = QTextBrowser(self)
        document.setPlainText(text)
        document.setOpenExternalLinks(False)
        layout.addWidget(document, 1)

        buttons = QDialogButtonBox(self)
        accept = QPushButton("Accept EULA")
        decline = QPushButton("Decline")
        buttons.addButton(accept, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(decline, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(buttons)
        layout.addLayout(row)


def _read_eula(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise RuntimeError(f"Cannot load the LinkVault EULA at {path}") from error


def ensure_eula_accepted(
    parent=None,
    *,
    eula_path: Path = EULA_PATH,
    acceptance_path: Path = ACCEPTANCE_PATH,
) -> bool:
    """Require acceptance of the current EULA text before showing the app."""
    text = _read_eula(Path(eula_path))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    try:
        stored = json.loads(Path(acceptance_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        stored = None
    if isinstance(stored, dict) and stored.get("sha256") == digest:
        return True

    dialog = EulaDialog(text, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return False

    path = Path(acceptance_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"sha256": digest}, indent=2), encoding="utf-8")
    except OSError as error:
        raise RuntimeError("Cannot save EULA acceptance; LinkVault will remain locked") from error
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return True


def show_eula(parent=None, *, eula_path: Path = EULA_PATH) -> None:
    """Open the EULA for reference without changing acceptance state."""
    dialog = EulaDialog(_read_eula(Path(eula_path)), parent)
    dialog.setWindowTitle("LinkVault Legal / EULA")
    dialog.exec()