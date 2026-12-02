#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

find_python() {
    if [ -n "${PYTHON:-}" ]; then
        echo "$PYTHON"
        return
    fi
    if [ -x .venv/bin/python ] &&
       .venv/bin/python -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
        echo ".venv/bin/python"
        return
    fi
    local candidate
    for candidate in python3.14 python3.13 python3.12 python3.11 python3.10 python3; do
        if command -v "$candidate" >/dev/null 2>&1 &&
           "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
            echo "$candidate"
            return
        fi
    done
    for candidate in "$HOME"/.workbuddy/binaries/python/versions/*/bin/python3; do
        if [ -x "$candidate" ] &&
           "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
            echo "$candidate"
            return
        fi
    done
    echo ""
}

PYTHON="$(find_python)"
if [ -z "$PYTHON" ]; then
    echo "需要 Python 3.10 或更高版本。请安装后重试，或用 PYTHON=/path/to/python3.12 ./build_mac.sh 指定。" >&2
    exit 1
fi

if ! command -v iconutil >/dev/null 2>&1 || ! command -v sips >/dev/null 2>&1; then
    echo "缺少 macOS 图标工具 iconutil/sips，请在 macOS 上运行本脚本。" >&2
    exit 1
fi

if [ ! -d .venv ]; then
    "$PYTHON" -m venv .venv
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e . 'nuitka>=2.4'

# 从仓库自带的 512x512 PNG 生成 .icns，避免把二进制图标提交进仓库
ICONSET="$(mktemp -d)/MiHome-macOS.iconset"
mkdir -p "$ICONSET"
trap 'rm -rf "$(dirname "$ICONSET")"' EXIT
for size in 16 32 128 256 512; do
    sips -z "$size" "$size" app/ui/icon.png --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
    double=$((size * 2))
    sips -z "$double" "$double" app/ui/icon.png --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o app/ui/icon.icns

JOBS="$(sysctl -n hw.ncpu 2>/dev/null || echo 4)"

.venv/bin/python -m nuitka run.py \
    --standalone \
    --macos-create-app-bundle \
    --enable-plugin=pyside6 \
    --include-module=PySide6.QtMultimedia \
    --include-module=PySide6.QtMultimediaWidgets \
    --include-module=paho.mqtt.client \
    --macos-app-name="MiHome-macOS" \
    --macos-app-version="0.5.0" \
    --macos-app-icon=app/ui/icon.icns \
    --include-data-dir=app/ui=app/ui \
    --output-dir=dist \
    --remove-output \
    --assume-yes-for-downloads \
    --jobs="$JOBS"

echo "构建完成：dist/MiHome-macOS.app"
