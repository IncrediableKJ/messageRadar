#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# Standard user-level desktop entry. It runs only when the user clicks it
# in the graphical desktop; this script does not obtain display credentials.
mkdir -p "$HOME/.local/share/applications" "$HOME/Desktop"
LAUNCHER="$HOME/.local/share/applications/radar-nga-authorize.desktop"
cat >"$LAUNCHER" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Radar NGA Authorization
Name[zh_CN]=Radar NGA 授权
Comment=Open the dedicated browser and authorize NGA
Comment[zh_CN]=打开雷达专属浏览器并在 NGA 官方页面登录
Exec="$PWD/ops/start-nga-session.sh"
Path=$PWD
Icon=$PWD/radar/web_static/icon.svg
Terminal=false
Categories=Utility;
StartupNotify=true
EOF
chmod 755 "$LAUNCHER"
cp "$LAUNCHER" "$HOME/Desktop/Radar-NGA授权.desktop"
chmod 755 "$HOME/Desktop/Radar-NGA授权.desktop"
if command -v desktop-file-validate >/dev/null 2>&1; then desktop-file-validate "$LAUNCHER"; fi
if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database "$HOME/.local/share/applications"; fi
echo "已添加 Radar NGA 授权 到云端桌面和应用菜单。"
