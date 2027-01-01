"""Small security helpers shared by the local API."""

import secrets


def generate_api_key() -> str:
    """Return a cryptographically random API key."""
    return secrets.token_urlsafe(32)