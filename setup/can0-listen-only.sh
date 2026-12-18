#!/bin/sh
# Bring can0 up in LISTEN-ONLY mode: the controller never transmits, not even
# acknowledgements or error frames, so the monitor cannot disturb the car.
# Usage: sudo ./can0-listen-only.sh [bitrate]   (default 500000)
set -e
IF=${IF:-can0}; BITRATE=${1:-500000}
ip link set "$IF" down 2>/dev/null || true
ip link set "$IF" type can bitrate "$BITRATE" listen-only on
ip link set "$IF" up
ip -details link show "$IF" | grep -q LISTEN-ONLY && echo "$IF up at $BITRATE bit/s, LISTEN-ONLY" \
  || { echo "ERROR: $IF is not in listen-only mode"; ip link set "$IF" down; exit 1; }
