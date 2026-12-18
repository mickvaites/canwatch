// canwatch_esp32 - listen-only CAN intrusion detector for an Adafruit Feather ESP32-S3
// (or Arduino Nano ESP32) with an Adafruit CAN Pal (TJA1051T/3) transceiver. Thesis Section 9.3, microcontroller version.
//
// Two modes:
//   record  streams every frame over USB in candump -L format, for the learning drives
//           (tools/serial_record.py saves it on a laptop). Starts here when no model is loaded.
//   watch   runs the v2 per-ID rate detector on the model in model.h and raises alerts.
// Type "record", "watch" or "status" in the Serial Monitor (115200 baud) to switch or check.
//
// Listen-only twice over: the CAN Pal's SLNT pin is wired to 3.3 V, which switches its
// transmitter off in hardware, and the ESP32's TWAI controller runs in LISTEN_ONLY mode,
// so it never sends a frame, an acknowledgement or an error frame.

#include "app.h"

void setup() { cw_setup(); }
void loop() { cw_loop(); }
