"""Application configuration and local data paths."""

import json
import os
from pathlib import Path
import tempfile

from platformdirs import user_data_dir

from linkvault.security import generate_api_key

APP_NAME = "LinkVault"
DATA_DIR = Path(user_data_dir(APP_NAME))
DATABASE_PATH = DATA_DIR / "linkvault.sqlite3"
CONFIG_PATH = DATA_DIR / "config.json"


def load_or_create_api_key(config_path: Path | None = None) -> str:
    """Read the persisted API key or create one with private file permissions."""
    path = config_path or CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        api_key = value.get("api_key") if isinstance(value, dict) else None
        if isinstance(api_key, str) and api_key:
            return api_key
    except (OSError, json.JSONDecodeError):
        pass

    api_key = generate_api_key()
    descriptor, temporary_name = tempfile.mkstemp(prefix="linkvault-config-", dir=path.parent)
    try:
        os.chmod(temporary_name, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as config_file:
            json.dump({"api_key": api_key}, config_file)
        os.replace(temporary_name, path)
        os.chmod(path, 0o600)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)
    return api_key