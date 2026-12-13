#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run with sudo: sudo ./scripts/setup-master-ap.sh" >&2
  exit 1
fi
if ! command -v nmcli >/dev/null 2>&1; then
  echo "NetworkManager (nmcli) is required. This script does not install packages." >&2
  exit 1
fi

WIFI_IFACE="${RPCS_WIFI_IFACE:-wlan0}"
CONNECTION_NAME="RPCS-Offline-AP"
DEFAULT_SSID="${1:-RPCS-Stage}"
read -r -p "RPCS Wi-Fi name [${DEFAULT_SSID}]: " SSID
SSID="${SSID:-$DEFAULT_SSID}"
read -r -s -p "Wi-Fi password (8+ characters): " WIFI_PASSWORD
printf '\n'
if [[ ${#WIFI_PASSWORD} -lt 8 ]]; then
  echo "Wi-Fi password must be at least 8 characters." >&2
  exit 1
fi

nmcli radio wifi on
if nmcli -t -f NAME connection show | grep -Fxq "$CONNECTION_NAME"; then
  nmcli connection delete "$CONNECTION_NAME" >/dev/null
fi
nmcli connection add type wifi ifname "$WIFI_IFACE" con-name "$CONNECTION_NAME" ssid "$SSID" >/dev/null
nmcli connection modify "$CONNECTION_NAME" \
  802-11-wireless.mode ap \
  802-11-wireless.band bg \
  802-11-wireless.channel 6 \
  802-11-wireless-security.key-mgmt wpa-psk \
  802-11-wireless-security.psk "$WIFI_PASSWORD" \
  ipv4.method shared \
  ipv6.method disabled \
  connection.autoconnect yes \
  connection.autoconnect-priority 100
unset WIFI_PASSWORD
nmcli connection up "$CONNECTION_NAME"

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_USER="${SUDO_USER:-${USER}}"
if ! id "$RUN_USER" >/dev/null 2>&1; then
  echo "Could not identify the account that should run RPCS." >&2
  exit 1
fi
if [[ ! -e /etc/rpcs-admin.env ]]; then
  (umask 077; python3 -c 'import secrets; print("RPCS_ADMIN_PASSWORD=" + secrets.token_urlsafe(18))' > /etc/rpcs-admin.env)
fi
cat > /etc/systemd/system/rpcs.service <<EOF
[Unit]
Description=RPCS local song and set-list server
After=NetworkManager.service
Wants=NetworkManager.service

[Service]
Type=simple
User=$RUN_USER
WorkingDirectory="$REPO_DIR"
ExecStart=/usr/bin/python3 "$REPO_DIR/app.py"
Restart=on-failure
RestartSec=2
Environment=RPCS_HOST=0.0.0.0
Environment=RPCS_PORT=8000
EnvironmentFile=/etc/rpcs-admin.env

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable rpcs.service
systemctl restart rpcs.service
echo "Remote leader login is admin. Read the password locally with sudo cat /etc/rpcs-admin.env"

echo "RPCS access point is configured: $SSID"
echo "Master address: http://10.42.0.1:8000"
echo "The hotspot and RPCS service will start automatically at boot."
