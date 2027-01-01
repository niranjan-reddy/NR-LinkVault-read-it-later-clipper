"""Resolve files bundled with LinkVault or stored in the source checkout."""

import sys
from pathlib import Path


def resource_path(*parts: str) -> Path:
    """Return a path relative to the frozen bundle or repository root."""
    bundle_root = getattr(sys, "_MEIPASS", None)
    root = Path(bundle_root) if bundle_root else Path(__file__).resolve().parents[3]
    return root.joinpath(*parts)