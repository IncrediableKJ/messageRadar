#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
mkdir -p var
python3 - <<'PY'
from pathlib import Path
from secrets import token_urlsafe
p = Path("var/web-access.key")
if not p.exists():
    with p.open("x") as stream:
        stream.write(token_urlsafe(32) + "\n")
PY
docker compose up -d --build
# An existing, non-revoked dedicated NGA profile can resume in the background.
# Initial login and reauthorization remain a user-performed graphical action.
if [ -d var/nga-session/profile ] && [ ! -f var/nga-session/revoked ]; then
  ./ops/start-nga-session.sh --headless || echo "NGA 授权服务需要人工检查；其他来源继续运行。"
fi
