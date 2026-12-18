#!/usr/bin/env python3
"""Save the ESP32's record-mode stream to a candump -L log on a laptop.
Usage: python3 serial_record.py --port /dev/cu.usbmodem101 --tag idle --minutes 10
(Windows: --port COM5; Linux: --port /dev/ttyACM0). Needs: pip install pyserial
The file is named <tag>__<date-time>.log, ready for `canwatch.py build`."""
import argparse, datetime, os, sys, time
import serial
ap = argparse.ArgumentParser(); ap.add_argument('--port', required=True); ap.add_argument('--tag', required=True)
ap.add_argument('--minutes', type=float, default=10); ap.add_argument('--out', default='learn')
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
path = os.path.join(a.out, f'{a.tag}__{datetime.datetime.now():%Y%m%d-%H%M%S}.log')
s = serial.Serial(a.port, 115200, timeout=1); s.write(b'record\n'); end = time.time() + a.minutes * 60; n = 0
print(f'recording "{a.tag}" to {path} for {a.minutes} min; Ctrl-C to stop early', file=sys.stderr)
with open(path, 'w') as f:
    try:
        while time.time() < end:
            line = s.readline().decode(errors='replace')
            if line.startswith('('): f.write(line); n += 1
    except KeyboardInterrupt:
        pass
print(f'{n} frames written', file=sys.stderr)
