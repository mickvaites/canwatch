// canwatch_esp32 settings. Change these, then upload again.
#pragma once

// CAN bit rate of the bus on the OBD-II port: 500000 on most cars, sometimes 250000.
#define CW_BITRATE 500000

// ESP32-S3 GPIO numbers (not Arduino D-numbers) wired to the CAN Pal.
// Arduino Nano ESP32: D8 = GPIO17, D9 = GPIO18.
#define CW_GPIO_CAN_TX 17   // to CAN Pal TX (the transceiver ignores it: SLNT is tied high)
#define CW_GPIO_CAN_RX 18   // from CAN Pal RX

// Wi-Fi access point with a status page at http://192.168.4.1/ (0 to switch off).
#define CW_WIFI 1
#define CW_WIFI_SSID "canwatch"
#define CW_WIFI_PASSWORD "change-me-please"   // at least 8 characters

// Start in record mode even when a model is loaded (1), or watch (0).
#define CW_START_RECORDING 0
