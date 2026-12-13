#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run with sudo: sudo ./scripts/setup-slave.sh <screen-id>" >&2
  exit 1
fi
if ! command -v nmcli >/dev/null 2>&1; then
  echo "NetworkManager (nmcli) is required. This script does not install packages." >&2
  exit 1
fi

RUN_USER="${SUDO_USER:-${USER}}"
RUN_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6)"
WIFI_IFACE="${RPCS_WIFI_IFACE:-wlan0}"
CONNECTION_NAME="RPCS-Master-WiFi"
SCREEN_ID="${1:-}"
if [[ -z "$SCREEN_ID" ]]; then
  read -r -p "Screen ID (for example bass): " SCREEN_ID
fi
if [[ ! "$SCREEN_ID" =~ ^[A-Za-z0-9._-]{1,48}$ ]]; then
  echo "Screen ID may contain letters, numbers, dot, underscore, and dash (up to 48 characters)." >&2
  exit 1
fi
read -r -p "Master Wi-Fi name [RPCS-Stage]: " SSID
SSID="${SSID:-RPCS-Stage}"
read -r -s -p "Master Wi-Fi password: " WIFI_PASSWORD
printf '\n'

nmcli radio wifi on
if nmcli -t -f NAME connection show | grep -Fxq "$CONNECTION_NAME"; then
  nmcli connection delete "$CONNECTION_NAME" >/dev/null
fi
nmcli connection add type wifi ifname "$WIFI_IFACE" con-name "$CONNECTION_NAME" ssid "$SSID" >/dev/null
nmcli connection modify "$CONNECTION_NAME" \
  802-11-wireless.mode infrastructure \
  802-11-wireless.powersave 2 \
  802-11-wireless-security.key-mgmt wpa-psk \
  802-11-wireless-security.psk "$WIFI_PASSWORD" \
  ipv4.method auto \
  ipv6.method disabled \
  connection.autoconnect yes \
  connection.autoconnect-priority 100
unset WIFI_PASSWORD
nmcli connection up "$CONNECTION_NAME"

CHROMIUM=""
if command -v chromium >/dev/null 2>&1; then
  CHROMIUM="$(command -v chromium)"
elif command -v chromium-browser >/dev/null 2>&1; then
  CHROMIUM="$(command -v chromium-browser)"
fi
if [[ -n "$CHROMIUM" && -n "$RUN_HOME" ]]; then
  AUTOSTART_DIR="$RUN_HOME/.config/autostart"
  install -d -o "$RUN_USER" -g "$(id -gn "$RUN_USER")" "$AUTOSTART_DIR"
  install -m 755 "$(dirname "$0")/find_master.py" /usr/local/bin/rpcs-find-master
  cat > "$AUTOSTART_DIR/rpcs-screen.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=RPCS Musician Screen
Exec=/usr/bin/python3 /usr/local/bin/rpcs-find-master $CHROMIUM $SCREEN_ID
X-GNOME-Autostart-enabled=true
EOF
  chown "$RUN_USER:$(id -gn "$RUN_USER")" "$AUTOSTART_DIR/rpcs-screen.desktop"
fi

echo "Slave Wi-Fi reconnect is enabled for $SSID."
echo "Screen URL: http://10.42.0.1:8000/screen/$SCREEN_ID"
if [[ -z "$CHROMIUM" ]]; then
  echo "Chromium was not found, so kiosk autostart was skipped. Open the screen URL manually."
fi
