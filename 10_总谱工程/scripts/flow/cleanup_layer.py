"""S3c/v9 accompaniment cleanup + evidence-based fills."""
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_CQT = None

def _cqt():
    global _CQT
    if _CQT is None:
        _CQT = np.load(ROOT / "12_挑刺审查/scripts_content/data/cqt.npz")["cqt_o_max"].astype(np.float64)
    return _CQT

def rel_at(slot, midi):
    cqt = _cqt()
    idx = midi - 24
    if not (0 <= idx < 96) or not (0 <= slot < cqt.shape[0]):
        return None
    val = cqt[slot, idx]
    denom = cqt[slot, 0:36].max() if midi < 55 else cqt[slot, 36:72].max()
    return float(val / (denom + 1e-9))

def filter_weak(notes, threshold=0.15):
    """Drop notes whose attack-slot CQT relative support is below threshold (weak/no audio evidence)."""
    kept = []
    removed = []
    for s, e, p in notes:
        r = rel_at(int(s), int(p))
        if r is not None and r < threshold:
            removed.append((s, e, p, round(r, 3)))
        else:
            kept.append((s, e, p))
    return kept, removed

def apply_fills(tracks_final):
    """Fill two evidence-flagged empty beats:
    - beat 2 (bar0 beat3, slots 6-8): original first hit is a low thump (CQT low F#/F/G1);
      add a low G1 bass note slot 6-9 leading into the existing G1 at slot 9.
    - beat 280 (bar70 beat1, slots 840+): original fade still has mid G4/D4; add sustained
      Strings G4+D4 over bars 70-71.
    Returns log dict."""
    log = {}
    bass = tracks_final["6 Bass"]
    add = [(6, 9, 31)]
    bass = [x for x in bass if x != add[0]] + add
    tracks_final["6 Bass"] = sorted(bass)
    log["Bass_fill_bar0_slot6_G1"] = add
    # bar70 beat1 fade: use a short decaying Piano G4+D4 rather than sustaining Strings (which
    # made bar71 ~35 dB too loud vs original fade).
    piano = tracks_final["3 Piano"]
    add2 = [(840, 843, 62), (840, 843, 67)]
    piano = [x for x in piano if x not in add2] + add2
    tracks_final["3 Piano"] = sorted(piano)
    log["Piano_fill_bar70_beat1_D4_G4"] = add2
    return log
