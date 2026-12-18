#!/bin/sh
# Try the usual OBD-II CAN bit rates in listen-only mode (harmless if wrong:
# a listen-only controller sends nothing) and report which one receives frames.
# Run with the ignition on. Usage: sudo ./find-bitrate.sh
DIR=$(dirname "$0")
for B in 500000 250000 125000 1000000; do
  "$DIR/can0-listen-only.sh" $B >/dev/null || exit 1
  N=$(timeout 3 candump -n 200 can0 2>/dev/null | wc -l)
  echo "$B bit/s: $N frames in 3 s"
  [ "$N" -ge 50 ] && { echo "=> use $B"; exit 0; }
done
echo "No traffic at any rate. Check wiring, ignition, and whether the OBD-II port is behind a gateway."
ip link set can0 down
