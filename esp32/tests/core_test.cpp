// Host test: replay a candump -L log through canwatch_core.h with the model in model.h
// and print one line per closed window, for comparison with the Python detector.
// Build: g++ -O2 -std=c++17 -I<dir with model.h> -I../canwatch_esp32 core_test.cpp -o core_test
// Run:   ./core_test < capture.log
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include "model.h"
#include "canwatch_core.h"
int main() {
  CanwatchCore core(CW_IDS, CW_MEDIAN, CW_SPREAD, CW_N, CW_THRESHOLD);
  char line[256]; CwWindow out[64];
  while (fgets(line, sizeof line, stdin)) {
    double ts; char iface[32], frame[96];
    if (sscanf(line, "(%lf) %31s %95s", &ts, iface, frame) != 3) continue;
    uint32_t id = (uint32_t)strtoul(frame, nullptr, 16);
    uint64_t t_us = (uint64_t)llround(ts * 1e6);
    int k = core.push(t_us, id, out, 64);
    for (int i = 0; i < k; i++)
      printf("%u %.4f %03X %d\n", out[i].window, out[i].score, out[i].top_id, out[i].alert ? 1 : 0);
  }
}
