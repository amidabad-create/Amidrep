#!/usr/bin/env bash
# راه‌اندازی خودکار سرور دبیرخانه روی لینوکس (systemd).
# اجرا: sudo bash install_server_linux.sh [پورت]
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
PORT="${1:-8080}"
PY="$(command -v python3)"
USER_NAME="${SUDO_USER:-$(whoami)}"
cat > /etc/systemd/system/dabirkhane.service <<UNIT
[Unit]
Description=Dabirkhane server (web UI)
After=network.target

[Service]
Type=simple
User=$USER_NAME
WorkingDirectory=$DIR
Environment=DABIR_NOBROWSER=1
ExecStart=$PY $DIR/main.py server $PORT
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now dabirkhane
echo "سرور روی پورت $PORT اجراست و با هر بار روشن شدن سیستم خودکار بالا می‌آید."
echo "وضعیت: systemctl status dabirkhane   |   لاگ: journalctl -u dabirkhane -f"
