#!/bin/sh
# Bench test with no car: wire CAN_0 H-H, L-L, GND-GND to CAN_1, put BOTH
# 120-ohm termination jumpers ON, then play a recorded capture out of can1
# while canwatch watches can0.
# can0 is brought up in NORMAL mode here, because on a two-node bench someone
# must acknowledge frames; in the car can0 is always listen-only.
# Usage: sudo ./bench-test.sh /path/to/model.json /path/to/capture.log
set -e
MODEL=$1; LOG=$2
for IF in can0 can1; do ip link set $IF down 2>/dev/null || true
  ip link set $IF type can bitrate 500000 restart-ms 100; ip link set $IF up; done
python3 /opt/canwatch/canwatch/canwatch.py watch --model "$MODEL" --channel can0 --web 8080 &
W=$!; sleep 2
# '-I' reads the log; 'can1=can0' sends frames that were logged on can0 out of can1
canplayer -I "$LOG" can1=can0
sleep 2; kill $W
