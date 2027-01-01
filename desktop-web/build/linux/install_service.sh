#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LINKVAULT_BINARY="${1:-${LINKVAULT_BIN:-/usr/bin/linkvault}}"
SERVICE_FILE="$SCRIPT_DIR/linkvault.service"
USER_BIN_DIR="$HOME/.local/bin"
SERVICE_DIR="$HOME/.config/systemd/user"
LINK="$USER_BIN_DIR/linkvault"

if [[ ! -x "$LINKVAULT_BINARY" ]]; then
    printf 'LinkVault executable not found or not executable: %s\n' "$LINKVAULT_BINARY" >&2
    exit 1
fi
if [[ ! -f "$SERVICE_FILE" ]]; then
    printf 'Service unit not found beside this script: %s\n' "$SERVICE_FILE" >&2
    exit 1
fi

LINKVAULT_BINARY="$(readlink -f -- "$LINKVAULT_BINARY")"
mkdir -p "$USER_BIN_DIR" "$SERVICE_DIR"
if [[ -L "$LINK" ]]; then
    if [[ "$(readlink -f -- "$LINK")" != "$LINKVAULT_BINARY" ]]; then
        printf 'Refusing to replace existing LinkVault symlink: %s\n' "$LINK" >&2
        exit 1
    fi
elif [[ -e "$LINK" ]]; then
    printf 'Refusing to replace existing file: %s\n' "$LINK" >&2
    exit 1
else
    ln -s "$LINKVAULT_BINARY" "$LINK"
fi

install -m 0644 "$SERVICE_FILE" "$SERVICE_DIR/linkvault.service"
systemctl --user daemon-reload
systemctl --user enable --now linkvault.service
printf 'LinkVault user service is enabled. View logs with: journalctl --user -u linkvault.service\n'