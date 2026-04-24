import time
from vision_app.smoother import GestureSmoother, SmootherConfig

def fast_smoother(window=5, hold=120, cooldown=100, ratio=0.6):
    # small values so tests run quickly
    return GestureSmoother(SmootherConfig(window=window, min_streak=hold, cooldown=cooldown, ratio=ratio))

def _advance(ms):
    time.sleep(ms/1000.0)

def test_emits_after_hold_time_and_majority():
    sm = fast_smoother(window=5, hold=120, cooldown=80, ratio=0.6)
    # feed some noise
    for _ in range(2):
        sm.update("open")
        _advance(30)
        sm.update("close")
        _advance(30)
    # now steady "open"
    start = time.time()
    stable, conf, changed = sm.update("open")
    _advance(130)  # hold passes
    stable, conf, changed = sm.update("open")
    assert stable == "open" and changed is True
    # no immediate re-emit within cooldown
    stable, conf, changed = sm.update("open")
    assert changed is False

def test_cooldown_prevents_spam_on_flipflop():
    sm = fast_smoother(window=5, hold=100, cooldown=200, ratio=0.6)
    # Commit "open"
    for _ in range(5):
        sm.update("open"); _advance(25)
    stable, conf, changed = sm.update("open"); _advance(110)
    stable, conf, changed = sm.update("open")
    assert stable == "open"
    # Try to flip quickly to "close" before cooldown -> no change
    sm.update("close"); _advance(50)
    stable, conf, changed = sm.update("close")
    assert (stable == "open") or (changed is False)

def test_majority_ratio_required():
    sm = fast_smoother(window=5, hold=80, cooldown=80, ratio=0.7)
    # 3/5 majority is only 0.6 -> should NOT commit
    seq = ["open","open","open","close","close"]
    for s in seq:
        sm.update(s); _advance(30)
    stable, conf, changed = sm.update("open"); _advance(90)
    stable, conf, changed = sm.update("open")
    assert (stable is None) or (changed is False)

def test_commits_when_ratio_met():
    sm = fast_smoother(window=5, hold=80, cooldown=80, ratio=0.6)
    seq = ["open","open","open","open","close"]  # 0.8 majority
    for s in seq:
        sm.update(s); _advance(25)
    _advance(90)
    stable, conf, changed = sm.update("open")
    assert stable == "open"
