from __future__ import annotations
from dataclasses import dataclass
from collections import Counter, deque
from typing import Deque, Optional, Tuple
from time import monotonic

@dataclass
class SmootherConfig:
    window: int = 7           # number of recent samples to consider
    min_streak: int = 250     # ms to hold before commit
    cooldown: int = 250       # ms after commit to ignore re-emits
    ratio: float = 0.6        # majority ratio required (0..1)

class GestureSmoother:
    """
    Debounce/majority smoothing for gesture labels (strings or None).

    update(raw_label) -> (stable_label, confidence, changed)
      - stable_label: current committed label (or None)
      - confidence: current majority ratio in the window
      - changed: True iff a new label was just committed
    """
    def __init__(self, cfg: SmootherConfig):
        self.cfg = cfg
        self.window: Deque[Optional[str]] = deque(maxlen=cfg.window)
        self._current: Optional[str] = None
        self._last_candidate: Optional[str] = None
        self._candidate_since: float = monotonic()
        self._match_since: Optional[float] = None
        self._last_emit: float = 0.0

    def _majority(self) -> Tuple[Optional[str], float]:
        vals = [v for v in self.window if v is not None]
        if not vals:
            return None, 0.0
        lab, cnt = Counter(vals).most_common(1)[0]
        return lab, cnt / max(1, len(vals))

    def update(self, raw_label: Optional[str]) -> Tuple[Optional[str], float, bool]:
        now = monotonic()

        if raw_label is not None:
            self.window.append(raw_label)

        label, ratio = self._majority()

        # Not confident: reset candidate & match timers
        if label is None or ratio < self.cfg.ratio:
            self._last_candidate = None
            self._candidate_since = now
            self._match_since = None
            return self._current, ratio, False

        # New candidate?
        if label != self._last_candidate:
            self._last_candidate = label
            self._candidate_since = now
            self._match_since = now if raw_label == label else None
        else:
            # same candidate: maintain continuous-match timer
            if raw_label == label:
                if self._match_since is None:
                    self._match_since = now
            else:
                self._match_since = None

        # Cooldown?
        if (now - self._last_emit) * 1000.0 < self.cfg.cooldown:
            return self._current, ratio, False

        # Commit if either:
        #  (A) continuous match streak on candidate has held long enough, OR
        #  (B) candidate has been dominant long enough AND current sample matches candidate
        cont_ok = (self._match_since is not None and (now - self._match_since) * 1000.0 >= self.cfg.min_streak)
        cand_ok = ((now - self._candidate_since) * 1000.0 >= self.cfg.min_streak)

        if cont_ok or (cand_ok and raw_label == label):
            if label != self._current:
                self._current = label
                self._last_emit = now
                return self._current, ratio, True
            else:
                return self._current, ratio, False

        return self._current, ratio, False
