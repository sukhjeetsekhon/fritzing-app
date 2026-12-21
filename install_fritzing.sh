#!/usr/bin/env bash
set -euo pipefail

REPO="sukhjeetsekhon/fritzing-app"
VERSION=""
NO_LAUNCH=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --version|-v)
      VERSION="${2:-}"
      shift 2
      ;;
    --no-launch)
      NO_LAUNCH=1
      shift
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

OS="$(uname -s)"
ARCH="$(uname -m)"

case "$OS" in
  Darwin)
    ASSET_NAME="Fritzing-macos.zip"
    ;;
  Linux)
    if [[ "$ARCH" != "x86_64" && "$ARCH" != "amd64" ]]; then
      echo "Pre-built Linux binaries are currently x86_64 only (detected: $ARCH)." >&2
      exit 1
    fi
    ASSET_NAME="Fritzing-linux-x64.tar.gz"
    ;;
  *)
    echo "Unsupported OS: $OS (use install_fritzing.ps1 on Windows)." >&2
    exit 1
    ;;
esac

echo "[Fritzing Installer] Detecting latest release for $OS ($ARCH)..."

API_URL="https://api.github.com/repos/$REPO/releases?per_page=10"
if [[ -n "$VERSION" ]]; then
  API_URL="https://api.github.com/repos/$REPO/releases/tags/$VERSION"
fi

DOWNLOAD_URL=""
if command -v curl >/dev/null 2>&1; then
  JSON="$(curl -fsSL -H "User-Agent: fritzing-installer/1.0" "$API_URL" 2>/dev/null || true)"
  if [[ -n "$JSON" ]]; then
    DOWNLOAD_URL="$(printf '%s\n' "$JSON" | grep -oE "https://[^\"]+/${ASSET_NAME}" | head -n 1 || true)"
  fi
fi

if [[ -z "$DOWNLOAD_URL" ]]; then
  TAG="${VERSION:-latest}"
  DOWNLOAD_URL="https://github.com/$REPO/releases/download/$TAG/$ASSET_NAME"
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT
ARCHIVE_PATH="$TMP_DIR/$ASSET_NAME"

echo "[Fritzing Installer] Downloading $DOWNLOAD_URL..."
if ! curl -fSL "$DOWNLOAD_URL" -o "$ARCHIVE_PATH"; then
  echo "Failed to download $DOWNLOAD_URL. Check that a release has been published at https://github.com/$REPO/releases (or wait for GitHub Actions to finish)." >&2
  exit 1
fi

if [[ "$OS" == "Darwin" ]]; then
  if [[ -w "/Applications" ]]; then
    APPS_DIR="/Applications"
  else
    APPS_DIR="$HOME/Applications"
    mkdir -p "$APPS_DIR"
  fi

  APP_DEST="$APPS_DIR/Fritzing.app"
  echo "[Fritzing Installer] Extracting to $APP_DEST..."
  rm -rf "$APP_DEST"
  ditto -x -k "$ARCHIVE_PATH" "$APPS_DIR"
  xattr -dr com.apple.quarantine "$APP_DEST" 2>/dev/null || true

  if [[ -d "$HOME/Desktop" ]]; then
    ln -sfn "$APP_DEST" "$HOME/Desktop/Fritzing.app"
  fi

  echo "[Fritzing Installer] Installed to $APP_DEST"
  echo "[Fritzing Installer] Desktop shortcut created at $HOME/Desktop/Fritzing.app"

  if [[ "$NO_LAUNCH" -eq 0 ]]; then
    echo "[Fritzing Installer] Launching Fritzing..."
    open "$APP_DEST"
  fi
else
  INSTALL_DIR="$HOME/.local/share/Fritzing"
  echo "[Fritzing Installer] Extracting to $INSTALL_DIR..."
  rm -rf "$INSTALL_DIR"
  mkdir -p "$HOME/.local/share"
  tar -xzf "$ARCHIVE_PATH" -C "$HOME/.local/share"
  chmod +x "$INSTALL_DIR/Fritzing"

  ICON_PATH="$INSTALL_DIR/fritzing-parts/svg/core/icon/fritzing_icon.png"
  if [[ ! -f "$ICON_PATH" ]]; then
    ICON_PATH="fritzing"
  fi

  APP_MENU_DIR="$HOME/.local/share/applications"
  mkdir -p "$APP_MENU_DIR"
  DESKTOP_ENTRY="[Desktop Entry]
Name=Fritzing
Comment=Electronic Design Automation
Exec=$INSTALL_DIR/Fritzing %F
Icon=$ICON_PATH
Terminal=false
Type=Application
Categories=Development;Electronics;Engineering;
"

  printf '%s' "$DESKTOP_ENTRY" > "$APP_MENU_DIR/fritzing.desktop"
  chmod +x "$APP_MENU_DIR/fritzing.desktop"

  if [[ -d "$HOME/Desktop" ]]; then
    printf '%s' "$DESKTOP_ENTRY" > "$HOME/Desktop/Fritzing.desktop"
    chmod +x "$HOME/Desktop/Fritzing.desktop"
  fi

  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APP_MENU_DIR" >/dev/null 2>&1 || true
  fi

  echo "[Fritzing Installer] Installed to $INSTALL_DIR"
  echo "[Fritzing Installer] Created shortcuts in $APP_MENU_DIR and $HOME/Desktop"

  if [[ "$NO_LAUNCH" -eq 0 ]]; then
    echo "[Fritzing Installer] Launching Fritzing..."
    nohup "$INSTALL_DIR/Fritzing" >/dev/null 2>&1 &
  fi
fi
