#!/bin/sh
# Software-only test on any Linux machine (no HAT): a virtual CAN bus.
# Usage: sudo ./vcan-test.sh model.json capture.log
set -e
modprobe vcan; ip link add vcan0 type vcan 2>/dev/null || true; ip link set vcan0 up
python3 "$(dirname "$0")/../canwatch/canwatch.py" watch --model "$1" --channel vcan0 --web 8080 &
W=$!; sleep 2; canplayer -I "$2" vcan0=can0; sleep 2; kill $W
