from importlib import reload

from linkvault import resources
from linkvault.desktop import dialogs, main_window


def test_resource_path_uses_frozen_bundle(monkeypatch, tmp_path) -> None:
    source_eula_path = dialogs.EULA_PATH
    (tmp_path / "EULA.md").write_text("Bundled terms", encoding="utf-8")
    monkeypatch.setattr(resources.sys, "_MEIPASS", str(tmp_path), raising=False)

    assert resources.resource_path("EULA.md") == tmp_path / "EULA.md"
    frozen_dialogs = reload(dialogs)
    try:
        assert frozen_dialogs.EULA_PATH == tmp_path / "EULA.md"
        assert frozen_dialogs._read_eula(frozen_dialogs.EULA_PATH) == "Bundled terms"
    finally:
        frozen_dialogs.EULA_PATH = source_eula_path


def test_frozen_server_command_relaunches_application_headless(monkeypatch) -> None:
    monkeypatch.setattr(main_window.sys, "frozen", True, raising=False)
    monkeypatch.setattr(main_window.sys, "executable", "/opt/linkvault/linkvault")

    assert main_window._server_command() == [
        "/opt/linkvault/linkvault",
        "--headless",
        "--host",
        "0.0.0.0",
        "--port",
        "8768",
    ]


def test_source_server_command_uses_uvicorn(monkeypatch) -> None:
    monkeypatch.setattr(main_window.sys, "frozen", False, raising=False)
    monkeypatch.setattr(main_window.sys, "executable", "/usr/bin/python3")

    assert main_window._server_command() == [
        "/usr/bin/python3",
        "-m",
        "uvicorn",
        "linkvault.web.server:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8768",
    ]