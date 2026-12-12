#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
# Always use the project's own Python environment. Desktop launchers may have
# a different PATH from the deployment terminal, so never rely on that PATH
# for the optional browser dependency.
if [ -x "$PWD/.venv/bin/python" ]; then
  RADAR_PYTHON="$PWD/.venv/bin/python"
else
  RADAR_PYTHON="python3"
fi
if ! "$RADAR_PYTHON" -c 'import playwright' >/dev/null 2>&1; then
  echo "未找到项目的 Playwright 依赖，请由部署者运行 uv sync --extra nga --locked"
  exit 1
fi
if [ "${1:-}" = "--stop" ]; then
  exec "$RADAR_PYTHON" -m radar.nga_session --stop
fi
if [ "${1:-}" = "--foreground" ]; then
  shift
  exec "$RADAR_PYTHON" -m radar.nga_session "$@"
fi
mkdir -p var/nga-session
chmod 700 var/nga-session
# Ask only our own authorization service. An existing graphical service can
# immediately open the official login window; a headless one is stopped
# cleanly before switching to graphical mode via an explicit desktop click.
SESSION_STATE=$("$RADAR_PYTHON" -c 'from radar.cli import config; from radar.nga_auth import session_status; s=session_status(config("config.toml",None)); print("interactive" if s.get("interactive") else s.get("state","offline"))' 2>/dev/null || printf offline)
if [ "$SESSION_STATE" = busy ]; then
  echo "NGA 授权服务正在处理请求，请稍候再点击。"
  exit 0
fi
if [ "$SESSION_STATE" != offline ]; then
  if [ "${1:-}" = "--headless" ]; then
    echo "NGA 授权服务已经运行。"
    exit 0
  fi
  if [ "$SESSION_STATE" = interactive ]; then
    "$RADAR_PYTHON" -c 'from radar.cli import config; from radar.nga_auth import session_call; session_call(config("config.toml",None),"begin")'
    echo "已打开 NGA 官方登录窗口。"
    exit 0
  fi
  "$RADAR_PYTHON" -m radar.nga_session --stop
  for attempt in 1 2 3 4 5 6 7 8 9 10; do
    [ ! -S var/nga-session/session.sock ] && break
    sleep 1
  done
fi
if command -v setsid >/dev/null 2>&1; then
  setsid -f "$RADAR_PYTHON" -m radar.nga_session "$@" >var/nga-session/service.log 2>&1 </dev/null
else
  nohup "$RADAR_PYTHON" -m radar.nga_session "$@" >var/nga-session/service.log 2>&1 </dev/null &
fi
for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  if "$RADAR_PYTHON" -c 'from radar.cli import config; from radar.nga_auth import session_call; session_call(config("config.toml",None),"status")' 2>/dev/null; then
    echo "NGA 授权服务已启动。图形模式下请在专属浏览器登录 NGA。"
    exit 0
  fi
  sleep 1
done
echo "NGA 授权服务未能启动。请检查 var/nga-session/service.log"
exit 1
