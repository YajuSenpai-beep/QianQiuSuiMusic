#!/usr/bin/env python3
"""Read-only unified cache of original-audio / model evidence for agents.

Everyone should read evidence through this module instead of recomputing CQT/stems or
copy-pasting paths. Cached arrays live in 12_挑刺审查/scripts_content/data/ (generated from the
original FLAC with D:\\Python) and are treated as immutable inputs.

Requires numpy (run with D:\\Python\\python.exe or D:\\MinerU\\venv\\Scripts\\python.exe).
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "12_挑刺审查" / "scripts_content" / "data"
ANALYSIS_JSON = ROOT / "07_成品" / "分析数据.json"

# Grid constants shared by every layer
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BAR = 12 * E8
N_BARS = 72
SLOTS_PER_BAR = 12
N_SLOTS = N_BARS * SLOTS_PER_BAR   # 864
N_BEATS = N_BARS * 4               # 288
CQT_MIDI0 = 24                      # cqt bin k corresponds to midi 24+k (96 bins)
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43),
            ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]


def section_of_bar(bar):
    for nm, a, z in SECTIONS:
        if a <= bar <= z:
            return nm
    raise ValueError(f"bar {bar} out of range 0..{N_BARS - 1}")


def section_slots(section):
    for nm, a, z in SECTIONS:
        if nm == section:
            return slice(a * SLOTS_PER_BAR, (z + 1) * SLOTS_PER_BAR)
    raise KeyError(section)


@lru_cache(maxsize=None)
def load_npz(name):
    """Load an npz from the content-audit data dir as a dict of numpy arrays (read-only use)."""
    p = DATA / name
    if not p.exists():
        raise FileNotFoundError(f"evidence cache missing {p}")
    with np.load(p) as z:
        return {k: z[k].copy() for k in z.files}


@lru_cache(maxsize=None)
def load_json(name):
    p = DATA / name if not Path(name).is_absolute() else Path(name)
    if not p.exists():
        raise FileNotFoundError(f"evidence json missing {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def cqt(key="cqt_o_max"):
    """Slot CQT matrix (864, 96) for original audio (cqt_o / cqt_o_max) or mock (cqt_m/cqt_m_max)."""
    return load_npz("cqt.npz")[key]


def cqt_bin(midi):
    idx = int(midi) - CQT_MIDI0
    if not (0 <= idx < 96):
        return None
    return idx


def cqt_rel(slot, midi, key="cqt_o_max"):
    """Relative CQT support at an attack slot; identical convention to audit_score/cleanup_layer.

    denom = max low bins (midi<55) or mid bins 36:72 (midi>=55) of the same slot.
    Returns None when out of range.
    """
    c = cqt(key)
    slot = int(slot); idx = cqt_bin(midi)
    if idx is None or not (0 <= slot < c.shape[0]):
        return None
    val = float(c[slot, idx])
    denom = float(c[slot, 0:36].max() if midi < 55 else c[slot, 36:72].max())
    return val / (denom + 1e-9)


def cqt_top1_rank(slot, midi, key="cqt_o_max"):
    """1-based rank of `midi` inside the 36-bin mid window (midi 60..95) of its slot, else None."""
    c = cqt(key)
    idx = cqt_bin(midi)
    if idx is None or not (36 <= idx < 72):
        return None
    slot = int(slot)
    if not (0 <= slot < c.shape[0]):
        return None
    win = c[slot, 36:72]
    return int(1 + np.sum(win > c[slot, idx]))


def slot_audio():
    """Original/mock slot-level features: band powers, centroid, rms, flux, beat chroma."""
    return load_npz("audio_slot.npz")


def beat_chroma(side="o"):
    """Beat chroma (288, 12) normalized, matching audit_score: from cqt slot max, bins 36:84."""
    key = "cqt_o_max" if side == "o" else "cqt_m_max"
    c = cqt(key)
    out = np.zeros((N_BEATS, 12), dtype=np.float64)
    for b in range(N_BEATS):
        v = (c[3 * b:3 * b + 3, 36:84].astype(np.float64) ** 2).mean(0)
        for k in range(v.shape[0]):
            out[b, k % 12] += v[k]
    out /= (np.linalg.norm(out, axis=1, keepdims=True) + 1e-9)
    return out


def beat_energy(side="o"):
    """Beat energy = norm of unnormalized beat chroma (used by harmony empty-beat gate)."""
    key = "cqt_o_max" if side == "o" else "cqt_m_max"
    c = cqt(key)
    out = np.zeros(N_BEATS, dtype=np.float64)
    for b in range(N_BEATS):
        v = (c[3 * b:3 * b + 3, 36:84].astype(np.float64) ** 2).mean(0)
        out[b] = np.linalg.norm(v)
    return out


def stem(name):
    """Original demucs stem slot features: name in bass|drums|other|vocals (npz dict)."""
    return load_npz(f"stem_{name}.npz")


def onset_envelope():
    return load_npz("onset_env.npz")


def stereo_bars():
    return load_npz("stereo_bar.npz")


# ----------------------------------------------------------------- model track caches (time in original seconds)
MODEL_FILES = {
    "dettato": "dettato_tracks.json",
    "muscriptor": "muscriptor_tracks.json",
    "muscriptor_condA": "muscriptor_condA_tracks.json",
    "midi07": "midi07_tracks.json",
}


def model_tracks(name):
    """Plain list of {name, program, is_drum|drum, notes:[[start_s,end_s,midi,vel],...]} dicts."""
    return load_json(MODEL_FILES[name])


def beat_chords_legacy():
    """Legacy 288-beat chord guesses from 07_成品/分析数据.json (not ground truth)."""
    return load_json(str(ANALYSIS_JSON))


def sec_t(bars):
    """Original-audio seconds for an inclusive bar range (bars, start..end inclusive)."""
    a, z = bars
    return BAR0 + a * BAR, BAR0 + (z + 1) * BAR


if __name__ == "__main__":
    import sys
    print("ROOT", ROOT)
    print("cqt", cqt().shape, "rel(slot=120,midi=67)=", round(cqt_rel(120, 67), 3),
          "rank=", cqt_top1_rank(120, 67))
    print("beat_chroma", beat_chroma().shape, "beat_energy", beat_energy().shape)
    print("models:", {k: len(model_tracks(k)) for k in MODEL_FILES})
    sys.exit(0)
