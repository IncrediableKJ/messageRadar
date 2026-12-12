#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then echo "请先安装 Python 3.12+"; exit 1; fi
python3 -c 'import sys; assert sys.version_info >= (3,12), "需要 Python 3.12+"'
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install 'playwright>=1.51,<2'
if ! command -v chromium >/dev/null 2>&1; then .venv/bin/python -m playwright install chromium; fi
exec .venv/bin/python connect.py
