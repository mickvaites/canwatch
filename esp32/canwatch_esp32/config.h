// canwatch_esp32 settings. Change these, then upload again.
#pragma once

// CAN bit rate of the bus on the OBD-II port: 500000 on most cars, sometimes 250000.
#define CW_BITRATE 500000

// Which board? Picked from the board chosen in Tools > Board:
//   Adafruit Feather ESP32-S3 2MB PSRAM  -> Feather + CAN Pal (the default build)
//   Arduino Nano ESP32                   -> Nano + CAN Pal
//   ESP32S3 Dev Module                   -> Waveshare ESP32-S3-RS485-CAN
// GPIO numbers below are ESP32-S3 GPIOs, not board labels.
#if defined(ARDUINO_NANO_ESP32)
#define CW_BOARD_NAME "Arduino Nano ESP32 + CAN Pal"
#define CW_GPIO_CAN_TX 17   // Nano pin D8 -> CAN Pal TX
#define CW_GPIO_CAN_RX 18   // Nano pin D9 <- CAN Pal RX
#elif defined(ARDUINO_ESP32S3_DEV)
#define CW_BOARD_NAME "Waveshare ESP32-S3-RS485-CAN"
#define CW_GPIO_CAN_TX 15   // on-board isolated CAN transceiver TXD
#define CW_GPIO_CAN_RX 16   // on-board isolated CAN transceiver RXD
#define CW_NO_LED 1         // no user LED on this board: use the web page or USB output
#else
#define CW_BOARD_NAME "Adafruit Feather ESP32-S3 + CAN Pal"
#define CW_GPIO_CAN_TX 5    // Feather pin 5 -> CAN Pal TX (the transceiver ignores it: SLNT is tied high)
#define CW_GPIO_CAN_RX 6    // Feather pin 6 <- CAN Pal RX
#endif

// Wi-Fi access point with a status page at http://192.168.4.1/ (0 to switch off).
#define CW_WIFI 1
#define CW_WIFI_SSID "canwatch"
#define CW_WIFI_PASSWORD "change-me-please"   // at least 8 characters

// Start in record mode even when a model is loaded (1), or watch (0).
#define CW_START_RECORDING 0
