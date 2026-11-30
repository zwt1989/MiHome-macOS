#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

find_python() {
    if [ -n "${PYTHON:-}" ]; then
        echo "$PYTHON"
        return
    fi
    # 已创建好的虚拟环境优先，避免重复寻找系统解释器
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
    # 兼容工作区里安装的独立 Python 运行时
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
    echo "需要 Python 3.10 或更高版本。请安装后重试，或用 PYTHON=/path/to/python3.12 ./start_mac.sh 指定。" >&2
    exit 1
fi

if [ ! -d .venv ]; then
    "$PYTHON" -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e .

exec .venv/bin/python run.py
