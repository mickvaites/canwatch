// app.h - the canwatch_esp32 program (kept out of the .ino so the Arduino
// build does not need to generate function prototypes).
#pragma once
#include <Arduino.h>
#include "config.h"
#include "model.h"
#include "canwatch_core.h"
#include "driver/twai.h"
#include "esp_timer.h"
#if CW_WIFI
#include <WiFi.h>
#include <WebServer.h>
WebServer server(80);
#endif

// Status LED: one colour at a time. 0 = off, 'g' = green, 'r' = red, 'b' = blue.
// Feather ESP32-S3: on-board NeoPixel. Nano ESP32: on-board RGB LED (active low).
// Other boards: LED_BUILTIN lights for red only.
static char led_now = 1;
static void led(char c) {
  if (c == led_now) return;
  led_now = c;
#if defined(CW_NO_LED)
  (void)c;
#elif defined(PIN_NEOPIXEL)
  rgbLedWrite(PIN_NEOPIXEL, c == 'r' ? 40 : 0, c == 'g' ? 40 : 0, c == 'b' ? 40 : 0);
#elif defined(LED_RED) && defined(LED_GREEN) && defined(LED_BLUE)
  digitalWrite(LED_RED, c == 'r' ? LOW : HIGH);
  digitalWrite(LED_GREEN, c == 'g' ? LOW : HIGH);
  digitalWrite(LED_BLUE, c == 'b' ? LOW : HIGH);
#else
  digitalWrite(LED_BUILTIN, c == 'r' ? HIGH : LOW);
#endif
}
static void led_begin() {
#if defined(CW_NO_LED)
#elif defined(PIN_NEOPIXEL)
#ifdef NEOPIXEL_POWER
  pinMode(NEOPIXEL_POWER, OUTPUT); digitalWrite(NEOPIXEL_POWER, HIGH);
#endif
#elif defined(LED_RED) && defined(LED_GREEN) && defined(LED_BLUE)
  pinMode(LED_RED, OUTPUT); pinMode(LED_GREEN, OUTPUT); pinMode(LED_BLUE, OUTPUT);
#else
  pinMode(LED_BUILTIN, OUTPUT);
#endif
  led(0);
}

static CanwatchCore core(CW_IDS, CW_MEDIAN, CW_SPREAD, CW_N, CW_THRESHOLD);
static volatile bool recording = (CW_N == 0) || CW_START_RECORDING;
static SemaphoreHandle_t lock;
static CwWindow last_w;                    // last closed window
static CwWindow alert_log[20];             // most recent alerts
static int alert_head = 0, alert_count = 0;
static uint32_t windows_total = 0, alerts_total = 0;
static volatile uint32_t last_alert_ms = 0, last_window_ms = 0;
static volatile bool have_window = false;

static void reason(const CwWindow& r, char* buf, size_t n) {
  if (r.unseen_n) snprintf(buf, n, "unexpected ID %03lX", (unsigned long)r.unseen_id);
  else snprintf(buf, n, "ID %03lX sent %u frames in 1 s (normally %.0f)",
                (unsigned long)r.top_id, r.top_count, r.top_median);
}

static void print_window_json(const CwWindow& r) {
  char why[80]; reason(r, why, sizeof why);
  Serial.printf("{\"window\":%lu,\"t\":%.3f,\"score\":%.2f,\"threshold\":%.2f,\"top_id\":\"%03lX\","
                "\"top_count\":%u,\"frames\":%lu,\"alert\":%s,\"reason\":\"%s\"}\n",
                (unsigned long)r.window, r.t_us / 1e6, r.score, (double)CW_THRESHOLD,
                (unsigned long)r.top_id, r.top_count, (unsigned long)r.frames,
                r.alert ? "true" : "false", r.alert ? why : "");
}

static void publish(const CwWindow& r) {
  xSemaphoreTake(lock, portMAX_DELAY);
  last_w = r; have_window = true; windows_total++; last_window_ms = millis();
  if (r.alert) {
    alert_log[alert_head] = r; alert_head = (alert_head + 1) % 20;
    if (alert_count < 20) alert_count++;
    alerts_total++; last_alert_ms = millis();
  }
  xSemaphoreGive(lock);
  if (r.alert) { Serial.print("ALERT "); print_window_json(r); }
}

// Receives frames on core 1 so that Wi-Fi and the web page never delay counting.
static void can_task(void*) {
  twai_message_t m; CwWindow out[4]; char line[48];
  for (;;) {
    if (twai_receive(&m, pdMS_TO_TICKS(200)) != ESP_OK) continue;
    uint64_t t = esp_timer_get_time();
    if (recording) {
      int p = snprintf(line, sizeof line, m.extd ? "(%llu.%06llu) can0 %08lX#" : "(%llu.%06llu) can0 %03lX#",
                       t / 1000000ULL, t % 1000000ULL, (unsigned long)m.identifier);
      for (int i = 0; i < m.data_length_code && i < 8 && !m.rtr; i++) p += snprintf(line + p, sizeof line - p, "%02X", m.data[i]);
      line[p++] = '\n';
      Serial.write((const uint8_t*)line, p);
    } else if (CW_N > 0) {
      int k = core.push(t, m.identifier, out, 4);
      for (int i = 0; i < k; i++) publish(out[i]);
    }
  }
}

static void start_can() {
  twai_general_config_t g = TWAI_GENERAL_CONFIG_DEFAULT((gpio_num_t)CW_GPIO_CAN_TX, (gpio_num_t)CW_GPIO_CAN_RX,
                                                        TWAI_MODE_LISTEN_ONLY);
  g.rx_queue_len = 512;   // about a quarter of a second of a busy bus
#if CW_BITRATE == 1000000
  twai_timing_config_t tc = TWAI_TIMING_CONFIG_1MBITS();
#elif CW_BITRATE == 250000
  twai_timing_config_t tc = TWAI_TIMING_CONFIG_250KBITS();
#elif CW_BITRATE == 125000
  twai_timing_config_t tc = TWAI_TIMING_CONFIG_125KBITS();
#else
  twai_timing_config_t tc = TWAI_TIMING_CONFIG_500KBITS();
#endif
  twai_filter_config_t f = TWAI_FILTER_CONFIG_ACCEPT_ALL();
  if (twai_driver_install(&g, &tc, &f) != ESP_OK || twai_start() != ESP_OK) {
    Serial.println("ERROR: CAN controller did not start");
    for (;;) { led('r'); delay(150); led(0); delay(150); }
  }
}

static void status_json(String& s) {
  twai_status_info_t st; twai_get_status_info(&st);
  xSemaphoreTake(lock, portMAX_DELAY);
  char buf[160];
  snprintf(buf, sizeof buf, "{\"mode\":\"%s\",\"ids\":%u,\"threshold\":%.2f,\"windows\":%lu,\"alerts\":%lu,"
           "\"rx_missed\":%lu,\"model\":\"%s\",\"last\":",
           recording ? "record" : "watch", (unsigned)CW_N, (double)CW_THRESHOLD, (unsigned long)windows_total,
           (unsigned long)alerts_total, (unsigned long)(st.rx_missed_count + st.rx_overrun_count), CW_MODEL_INFO);
  s = buf;
  auto w = [&](const CwWindow& r) {
    char why[80]; reason(r, why, sizeof why);
    snprintf(buf, sizeof buf, "{\"t\":%.0f,\"score\":%.2f,\"top_id\":\"%03lX\",\"frames\":%lu,\"alert\":%s,\"reason\":\"%s\"}",
             r.t_us / 1e6, r.score, (unsigned long)r.top_id, (unsigned long)r.frames, r.alert ? "true" : "false", r.alert ? why : "");
    s += buf;
  };
  if (have_window) w(last_w); else s += "null";
  s += ",\"recent\":[";
  for (int i = 0; i < alert_count; i++) { if (i) s += ","; w(alert_log[(alert_head - 1 - i + 40) % 20]); }
  s += "]}";
  xSemaphoreGive(lock);
}

#if CW_WIFI
static const char PAGE[] PROGMEM = R"HTML(<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>canwatch</title><style>body{font:16px system-ui;margin:1em;background:#0d1b2a;color:#e0e1dd}
#s{font-size:2em;font-weight:700}.ok{color:#2ec4b6}.al{color:#ff6b6b}td{padding:.2em .5em;border-bottom:1px solid #415a77}</style>
<h1>canwatch (ESP32)</h1><div id=s>...</div><div id=d></div><h2>Recent alerts</h2><table id=a></table><script>
async function f(){const j=await (await fetch('status')).json();const L=j.last,s=document.getElementById('s');
const al=L&&L.alert;s.textContent=j.mode=='record'?'recording':(L?(al?'ALERT':'normal'):'waiting for traffic');s.className=al?'al':'ok';
document.getElementById('d').textContent=L?`score ${L.score} (threshold ${j.threshold}) | ${L.frames} frames/s | top ID ${L.top_id} | missed frames ${j.rx_missed}`:'';
document.getElementById('a').innerHTML=j.recent.map(a=>`<tr><td>${a.t}</td><td>${a.reason}</td></tr>`).join('')}
setInterval(f,1000);f()</script>)HTML";
#endif

static void cw_setup() {
  Serial.begin(115200);
  led_begin();
  lock = xSemaphoreCreateMutex();
  delay(1500);
  Serial.printf("# canwatch_esp32 on " CW_BOARD_NAME ": %u IDs, threshold %.2f, %d bit/s, listen-only. Mode: %s\n",
                (unsigned)CW_N, (double)CW_THRESHOLD, CW_BITRATE, recording ? "record" : "watch");
  start_can();
#if CW_WIFI
  WiFi.softAP(CW_WIFI_SSID, CW_WIFI_PASSWORD);
  server.on("/", [] { server.send_P(200, "text/html", PAGE); });
  server.on("/status", [] { String s; status_json(s); server.send(200, "application/json", s); });
  server.begin();
#endif
  xTaskCreatePinnedToCore(can_task, "can", 6144, nullptr, 5, nullptr, 1);
}

static void cw_loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n'); cmd.trim();
    if (cmd == "record") recording = true;
    else if (cmd == "watch" && CW_N > 0) recording = false;
    else if (cmd == "status") { String s; status_json(s); Serial.println(s); }
  }
  bool alert_on = last_alert_ms && millis() - last_alert_ms < 10000;
  bool watching = millis() - last_window_ms < 2000 && (millis() / 500) % 2;
  if (alert_on) led((millis() / 150) % 2 ? 'r' : 0);   // red flashes for 10 s after an alert
  else if (recording) led('b');                        // blue: recording
  else led(watching ? 'g' : 0);                        // green blinks: watching
#if CW_WIFI
  server.handleClient();
#endif
  delay(5);
}
