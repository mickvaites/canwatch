// canwatch_core.h - the v2 per-ID rate detector (thesis Chapter 6) for a microcontroller.
// Plain C++ with no Arduino dependencies, so the same file is compiled on the ESP32
// and in the host test (tests/core_test.cpp) that checks it against the Python version.
//
// Every one-second window it scores  max_k max(0, c_k - m_k) / s_k  over the learned IDs
// (c = frames this second, m = learned median, s = learned upward spread) and alerts when
// the score is above the threshold, or when an ID never seen during learning appears.
#pragma once
#include <stdint.h>
#include <string.h>

#ifndef CW_MAX_IDS
#define CW_MAX_IDS 512
#endif

struct CwWindow {
  uint32_t window;      // window number since traffic started
  uint64_t t_us;        // start time of the window (receive clock, microseconds)
  double score;         // largest rise above normal, in spreads
  uint32_t top_id;      // the ID that gave it
  uint16_t top_count;   // frames from that ID this second
  double top_median;    // its learned median
  uint32_t unseen_id;   // first never-seen ID this second (if any)
  uint16_t unseen_n;    // how many frames had never-seen IDs
  uint32_t frames;      // all frames this second
  bool alert;
};

class CanwatchCore {
 public:
  CanwatchCore(const uint32_t* ids, const double* med, const double* spr, uint16_t n,
               double threshold, uint32_t quiet_us = 3000000UL)
      : ids_(ids), med_(med), spr_(spr), n_(n), thr_(threshold), quiet_us_(quiet_us) {
    reset_window();
  }

  // Feed one received frame. Closed windows (0, 1 or more) are written to out[]
  // (up to max_out) and their number returned.
  int push(uint64_t t_us, uint32_t can_id, CwWindow* out, int max_out) {
    int k = 0;
    if (started_ && t_us - last_us_ > quiet_us_) started_ = false;  // bus was quiet: restart clock
    last_us_ = t_us;
    if (!started_) { started_ = true; t0_ = t_us; cur_ = 0; reset_window(); }
    uint32_t w = (uint32_t)((t_us - t0_) / 1000000ULL);
    while (w > cur_) {
      if (k < max_out) close_window(&out[k++]); else close_window(&scratch_);
      cur_++;
    }
    int i = find(can_id);
    if (i < 0) { if (unseen_n_++ == 0) unseen_id_ = can_id; }
    else if (c_[i] < 0xFFFF) c_[i]++;
    frames_++;
    return k;
  }

  uint16_t size() const { return n_; }
  double threshold() const { return thr_; }

 private:
  const uint32_t* ids_; const double* med_; const double* spr_; uint16_t n_; double thr_;
  uint32_t quiet_us_;
  bool started_ = false; uint64_t t0_ = 0, last_us_ = 0; uint32_t cur_ = 0;
  uint16_t c_[CW_MAX_IDS]; uint32_t frames_ = 0, unseen_id_ = 0; uint16_t unseen_n_ = 0;
  CwWindow scratch_;

  void reset_window() { memset(c_, 0, sizeof(c_)); frames_ = 0; unseen_n_ = 0; unseen_id_ = 0; }

  int find(uint32_t id) const {          // binary search: ids_ is sorted
    int lo = 0, hi = (int)n_ - 1;
    while (lo <= hi) {
      int mid = (lo + hi) >> 1;
      if (ids_[mid] == id) return mid;
      if (ids_[mid] < id) lo = mid + 1; else hi = mid - 1;
    }
    return -1;
  }

  void close_window(CwWindow* r) {
    double best = -1.0; int arg = 0;
    for (int k = 0; k < n_; k++) {
      double d = (double)c_[k] - med_[k];
      double s = d > 0 ? d / spr_[k] : 0.0;
      if (s > best) { best = s; arg = k; }   // first maximum, like numpy argmax
    }
    r->window = cur_; r->t_us = t0_ + (uint64_t)cur_ * 1000000ULL;
    r->score = n_ ? best : 0.0; r->top_id = n_ ? ids_[arg] : 0;
    r->top_count = n_ ? c_[arg] : 0; r->top_median = n_ ? med_[arg] : 0;
    r->unseen_id = unseen_id_; r->unseen_n = unseen_n_; r->frames = frames_;
    r->alert = (r->score > thr_) || unseen_n_ > 0;
    reset_window();
  }
};
