"""canwatch model: the v2 per-identifier rate detector of the thesis (Chapter 6),
with an optional operating-state layer (Section 9.3), in plain Python + numpy.

A window is one second of traffic. For every CAN identifier (ID) the model keeps
  m = median frames per window during learning
  s = upward spread = max(1, 99th percentile - median)
and scores a window by the largest rise of any ID above its median, in units of
its spread:  score = max_k max(0, c_k - m_k) / s_k.  The ID that gives the
maximum is named in the alert. An ID never seen during learning is an alert on
its own. The alert threshold is the (1 - budget) quantile of the score on a
separate calibration capture (budget 0.01 = the thesis setting).

The state layer recognises the operating state from WHICH IDs are present in
the window (the presence pattern), as in the state grammar of Section 7.3, and
then uses that state's own medians and spreads."""
import json, collections, numpy as np

WL = 1.0  # window length, seconds


# ---------------------------------------------------------------- log reading
def read_candump(path):
    """Read a candump -L log: '(1600000000.123456) can0 1A2#DEADBEEF'.
    Returns (timestamps float64, ids int64). Bad lines are skipped."""
    ts, ids = [], []
    with open(path, 'r', errors='replace') as f:
        for line in f:
            try:
                a, _, fr = line.split()
                ts.append(float(a[1:-1])); ids.append(int(fr.split('#', 1)[0], 16))
            except ValueError:
                continue
    return np.asarray(ts, float), np.asarray(ids, np.int64)


def window_counts(ts, ids, id_list, wl=WL):
    """Per-window counts for the IDs in id_list (sorted), plus a flag per window
    for frames with an ID not in the list. Only full windows are kept."""
    o = np.argsort(ts, kind='stable'); ts = ts[o] - ts[o][0]; ids = ids[o]
    w = np.floor(ts / wl).astype(np.int64); n = int(np.floor(ts[-1] / wl))
    keep = w < n; w, ids = w[keep], ids[keep]
    idx = np.searchsorted(id_list, ids)
    ok = (idx < len(id_list)) & (id_list[np.minimum(idx, len(id_list) - 1)] == ids)
    C = np.zeros((n, len(id_list))); np.add.at(C, (w[ok], idx[ok]), 1)
    return C, np.bincount(w[~ok], minlength=n) > 0


def _med_spread(C):
    m = np.median(C, 0); return m, np.maximum(1, np.quantile(C, 0.99, 0) - m)


# ---------------------------------------------------------------- the model
class Model:
    def __init__(self):
        self.ids = None; self.m = None; self.s = None; self.t = None
        self.protos = None; self.sm = None; self.ss = None; self.st = None
        self.names = []; self.trans = None; self.info = {}

    # ---- learning
    @classmethod
    def learn(cls, captures, use_states=True, min_frac=0.005, merge_h=3, min_state=20):
        """captures: list of (tag, ts, ids). tag names the operating state the
        driver was in while recording (e.g. 'idle'); it is used only to name states."""
        M = cls()
        M.ids = np.unique(np.concatenate([c[2] for c in captures]))
        Cs = [window_counts(c[1], c[2], M.ids)[0] for c in captures]
        C = np.vstack(Cs); M.m, M.s = _med_spread(C)
        M.info = dict(learn_windows=int(len(C)), ids=int(len(M.ids)),
                      captures=[c[0] for c in captures])
        if not use_states:
            return M
        P = C > 0
        pat = collections.Counter(map(bytes, P.astype(np.uint8)))
        cand = [np.frombuffer(p, np.uint8).astype(bool) for p, n in pat.most_common()
                if n >= max(5, min_frac * len(P))]
        protos = []
        for c in cand:
            if all((c != p).sum() > merge_h for p in protos): protos.append(c)
        protos = np.array(protos); lab = M._nearest(P, protos)[0]
        sizes = np.bincount(lab, minlength=len(protos)); big = np.where(sizes >= min_state)[0]
        remap = {k: (k if k in big else big[np.argmin([(protos[k] != protos[b]).sum() for b in big])])
                 for k in range(len(protos))}
        lab = np.array([remap[k] for k in lab]); keep = sorted(set(remap.values()))
        M.protos = protos[keep]; lab = np.searchsorted(keep, lab); S = len(keep)
        M.sm = np.zeros((S, len(M.ids))); M.ss = np.ones_like(M.sm)
        for k in range(S):
            M.sm[k], M.ss[k] = _med_spread(C[lab == k])
        # name each state by the tags of the captures it was seen in
        tags = np.concatenate([[c[0]] * len(Cf) for c, Cf in zip(captures, Cs)])
        M.names = []
        for k in range(S):
            cnt = collections.Counter(tags[lab == k]).most_common(2)
            nm = cnt[0][0] if cnt[0][1] >= 0.6 * (lab == k).sum() else '/'.join(t for t, _ in cnt)
            M.names.append(f'S{k+1} {nm}')
        M.trans = np.zeros((S, S), int); o = 0
        for Cf in Cs:
            seq = lab[o:o + len(Cf)]; o += len(Cf)
            for a, b in zip(seq[:-1], seq[1:]):
                if a != b: M.trans[a, b] += 1
        M.info['state_windows'] = np.bincount(lab, minlength=S).tolist()
        return M

    @staticmethod
    def _nearest(P, protos):
        H = (P[:, None, :] != protos[None, :, :]).sum(2); return H.argmin(1), H.min(1)

    # ---- batch scoring (used to calibrate and to test)
    def score_counts(self, C, use_states):
        if use_states and self.protos is not None:
            st = self._nearest(C > 0, self.protos)[0]
            R = np.maximum(0, C - self.sm[st]) / self.ss[st]
        else:
            st = np.zeros(len(C), int); R = np.maximum(0, C - self.m) / self.s
        return R.max(1), self.ids[R.argmax(1)], st

    def calibrate(self, captures, budget=0.01):
        """captures: list of (ts, ids) of normal driving not used for learning."""
        C = np.vstack([window_counts(ts, ids, self.ids)[0] for ts, ids in captures])
        self.t = float(np.quantile(self.score_counts(C, False)[0], 1 - budget))
        if self.protos is not None:
            self.st = float(np.quantile(self.score_counts(C, True)[0], 1 - budget))
        self.info.update(budget=budget, calibration_windows=int(len(C)))
        return self

    # ---- save / load (JSON, human-readable)
    def save(self, path):
        d = dict(version=1, window_s=WL, ids=[f'{i:03X}' for i in self.ids],
                 median=self.m.tolist(), spread=self.s.tolist(), threshold=self.t, info=self.info)
        if self.protos is not None:
            d['states'] = [dict(name=n, present=[f'{i:03X}' for i in self.ids[p]],
                                median=m.tolist(), spread=s.tolist())
                           for n, p, m, s in zip(self.names, self.protos, self.sm, self.ss)]
            d['state_threshold'] = self.st; d['transitions'] = self.trans.tolist()
        json.dump(d, open(path, 'w'), indent=1)

    @classmethod
    def load(cls, path):
        d = json.load(open(path)); M = cls()
        M.ids = np.array([int(x, 16) for x in d['ids']], np.int64)
        M.m = np.array(d['median']); M.s = np.array(d['spread']); M.t = d['threshold']; M.info = d.get('info', {})
        if 'states' in d:
            pos = {x: k for k, x in enumerate(d['ids'])}
            M.protos = np.zeros((len(d['states']), len(M.ids)), bool)
            for k, st in enumerate(d['states']):
                M.protos[k, [pos[x] for x in st['present']]] = True
            M.sm = np.array([st['median'] for st in d['states']]); M.ss = np.array([st['spread'] for st in d['states']])
            M.names = [st['name'] for st in d['states']]; M.st = d['state_threshold']
            M.trans = np.array(d['transitions'])
        return M


# ---------------------------------------------------------------- streaming detector
class Detector:
    """Feed frames one at a time with push(ts, can_id). Each time a one-second
    window closes, a result dict is returned (else None)."""

    def __init__(self, model, use_states=False, quiet_s=3.0):
        self.M = model; self.use_states = use_states and model.protos is not None
        self.pos = {int(i): k for k, i in enumerate(model.ids)}
        self.n = len(model.ids); self.quiet_s = quiet_s
        self.t0 = None; self.cur = 0; self.last_ts = None
        self._reset_window()

    def _reset_window(self):
        self.c = [0] * self.n; self.unseen = set()

    def push(self, ts, can_id):
        out = []
        if self.last_ts is not None and ts - self.last_ts > self.quiet_s:
            self.t0 = None          # bus went quiet (ignition off): restart the window clock
        self.last_ts = ts
        if self.t0 is None:
            self.t0 = ts; self.cur = 0; self._reset_window()
        w = int((ts - self.t0) // WL)
        while w > self.cur:         # close finished windows (and any empty ones)
            out.append(self._close()); self.cur += 1
        k = self.pos.get(can_id)
        if k is None: self.unseen.add(can_id)
        else: self.c[k] += 1
        return out

    def _close(self):
        C = np.asarray(self.c, float)[None]
        sc, top, st = self.M.score_counts(C, self.use_states)
        thr = self.M.st if self.use_states else self.M.t
        r = dict(window=self.cur, t=self.t0 + self.cur * WL, score=round(float(sc[0]), 2),
                 threshold=round(thr, 2), top_id=f'{int(top[0]):03X}',
                 top_count=int(self.c[self.pos[int(top[0])]]),
                 top_median=float((self.M.sm[st[0]] if self.use_states else self.M.m)[self.pos[int(top[0])]]),
                 state=(self.M.names[st[0]] if self.use_states else None),
                 unseen=[f'{u:03X}' for u in sorted(self.unseen)], frames=sum(self.c) + len(self.unseen))
        r['alert'] = bool(sc[0] > thr) or bool(self.unseen)
        if r['alert']:
            r['reason'] = (f"unexpected ID {', '.join(r['unseen'])}" if self.unseen else
                           f"ID {r['top_id']} sent {r['top_count']} frames in 1 s (normally {r['top_median']:.0f})")
        self._reset_window()
        return r
