#!/bin/sh
# Install canwatch on Raspberry Pi OS Lite (Bookworm or later). Run from the
# unpacked prototype folder: sudo ./setup/install.sh
set -e
apt-get update
apt-get install -y python3-numpy python3-can can-utils
mkdir -p /opt/canwatch /var/lib/canwatch/learn /var/lib/canwatch/evidence
cp -r "$(dirname "$0")/../canwatch" "$(dirname "$0")/../setup" /opt/canwatch/
chmod +x /opt/canwatch/setup/*.sh
grep -q mcp251xfd /boot/firmware/config.txt || cat /opt/canwatch/setup/config.txt.snippet >> /boot/firmware/config.txt
cp /opt/canwatch/setup/canwatch.service /etc/systemd/system/
systemctl daemon-reload
echo "Installed. Reboot, then follow the learning steps in README.md before enabling the service:"
echo "  sudo systemctl enable --now canwatch"
