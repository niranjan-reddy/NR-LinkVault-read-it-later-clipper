import builtins
import sys
import types

import pytest

from linkvault.main import main


def test_headless_mode_uses_server_defaults_without_importing_qt(monkeypatch) -> None:
    calls = []
    fake_uvicorn = types.ModuleType("uvicorn")
    fake_uvicorn.run = lambda *args, **kwargs: calls.append((args, kwargs))
    monkeypatch.setitem(sys.modules, "uvicorn", fake_uvicorn)
    original_import = builtins.__import__

    def reject_qt(name, *args, **kwargs):
        if name.startswith("PySide6"):
            raise AssertionError("headless mode must not import Qt")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", reject_qt)
    main(["--headless"])

    assert calls == [
        (("linkvault.web.server:app",), {"host": "0.0.0.0", "port": 8768})
    ]


def test_headless_mode_accepts_explicit_bind_settings(monkeypatch) -> None:
    calls = []
    fake_uvicorn = types.ModuleType("uvicorn")
    fake_uvicorn.run = lambda *args, **kwargs: calls.append(kwargs)
    monkeypatch.setitem(sys.modules, "uvicorn", fake_uvicorn)

    main(["--headless", "--host", "127.0.0.1", "--port", "9123"])

    assert calls == [{"host": "127.0.0.1", "port": 9123}]


def test_clip_option_dispatches_and_exits_without_starting_ui(monkeypatch) -> None:
    saved = []
    monkeypatch.setattr("linkvault.main._quick_clip", saved.append)

    main(["--clip", "https://example.test/article"])

    assert saved == ["https://example.test/article"]


def test_desktop_is_the_default_mode(monkeypatch) -> None:
    fake_module = types.ModuleType("linkvault.desktop.main_window")
    fake_module.run_desktop = lambda: 7
    monkeypatch.setitem(sys.modules, "linkvault.desktop.main_window", fake_module)

    with pytest.raises(SystemExit) as result:
        main([])

    assert result.value.code == 7