#!/usr/bin/env python3
"""Build Agent B deliverables: layers/melody_v12{,_smooth,_conservative}.json.

Run with D:\\Python\\python.exe from the worktree root:
  python agents/melody/build_melody_v12.py
"""
import collections
import json
import sys
from pathlib import Path

FLOW = Path(__file__).resolve().parents[2] / "10_总谱工程" / "scripts" / "flow"
sys.path.insert(0, str(FLOW))
import contracts as C  # noqa: E402
import melody_layer as M  # noqa: E402

ROOT = M.ROOT
LAYERS = ROOT / "layers"

VARIANTS = {
    "main": {
        "file": "melody_v12.json",
        "params": {},  # V12_DEFAULTS
        "note": "主方案：修 fallback 覆盖/重叠 + fallback 平滑 + 长音跨小节核对(bar69) + 最大跳平滑(645) + 空小节跨小节分音(bar42)",
    },
    "smooth": {
        "file": "melody_v12_smooth.json",
        "params": {"leap_w": 0.10, "big_leap": 1.2, "chord_w": 0.25},
        "note": "备选·平滑：更强的大跳转移惩罚 (big_leap=1.2, chord_w=.25) + 伴奏同音避让，大跳更少但改动的 Viterbi 音更多",
    },
    "conservative": {
        "file": "melody_v12_conservative.json",
        "params": {"smooth_fallback": False, "reconcile_strong_bar": False,
                   "max_leap_target": None, "split_covered_empty_bars": False,
                   "bar_conflict_mode": "truncate_fill"},
        "note": "备选·保守：只修 audio_fallback 重叠/单音契约（长音在冲突小节线截断，v11 fallback 音全部保留，不改音高/不调参）",
    },
}


def load_active():
    """slot -> set(midi) of other pitched parts, read from current v12 layers (excludes melody)."""
    active = {}
    for role in ("accompaniment", "harmony_bass"):
        p = LAYERS / f"{role}_v12.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        for n in d["notes"]:
            for k in range(max(0, n["start_e8"]), min(C.N_SLOTS, n["end_e8"])):
                active.setdefault(k, set()).add(int(n["midi"]))
    return active


def to_layer(notes, variant, params, active):
    events = []
    for n in notes:
        events.append(C.NoteEvent(
            part="1 Lead Melody", start_e8=int(n["start_e8"]), end_e8=int(n["end_e8"]),
            midi=int(n["midi"]), layer="melody", source=n["source"],
            confidence=float(n["confidence"]), evidence=list(n["evidence"]),
            flags=list(n["flags"]),
        ).to_dict())
    src_counts = collections.Counter(n["source"] for n in notes)
    origin_counts = collections.Counter(n["origin"] for n in notes)
    flag_counts = collections.Counter(f for n in notes for f in n["flags"])
    fb_notes = [n for n in notes if "audio_fallback" in n["flags"]]
    smoothed = [n for n in notes if "leap_smoothed" in n["flags"] or
                "fallback_leap_smoothed" in n["flags"] or "doubling_avoided" in n["flags"] or
                "bar_boundary_split" in n["flags"]]
    leaps = [abs(notes[i]["midi"] - notes[i - 1]["midi"]) for i in range(1, len(notes))]
    bars = sorted({n["start_e8"] // 12 for n in notes})
    meta = {
        "owner": "Agent B (melody)",
        "variant": variant,
        "algorithm": "melody_layer.extract_melody_v12",
        "note": VARIANTS[variant]["note"],
        "params": {**M.V12_DEFAULTS, **(params or {})},
        "avoid_active_parts": ["accompaniment_v12", "harmony_bass_v12"],
        "source_counts": dict(src_counts),
        "origin_counts": dict(origin_counts),
        "flag_counts": dict(flag_counts),
        "note_count": len(notes),
        "leaps_ge9": int(sum(1 for x in leaps if x >= 9)),
        "max_leap": int(max(leaps)) if leaps else 0,
        "empty_bars": sorted(set(range(C.N_BARS)) - set(bars)),
        "fallback_notes": [
            {"start_e8": n["start_e8"], "end_e8": n["end_e8"], "midi": n["midi"],
             "source": n["source"], "confidence": n["confidence"], "flags": n["flags"],
             "evidence": n["evidence"]}
            for n in fb_notes
        ],
        "modified_or_split_notes": [
            {"start_e8": n["start_e8"], "end_e8": n["end_e8"], "midi": n["midi"],
             "source": n["source"], "confidence": n["confidence"], "flags": n["flags"],
             "evidence": n["evidence"]}
            for n in smoothed
        ],
        "v11_bug_fix": {
            "problem": "v10/v11 audio_fallback judged missing bars by note-start bar, so sustained notes "
                       "crossing into bar42 (501-514 midi67) and bar69 (825-837 midi79) were overlapped by "
                       "fallback notes; Lead Melody must be monophonic.",
            "fix": "v12 fills only uncovered beat slots of bars with no model-candidate slots; strict "
                   "monophony is asserted. Main/smooth additionally reconcile bar69 to CQT top1 67, split "
                   "the sustained bar42 note at the bar line for a downbeat attack, and smooth leaps.",
        },
    }
    d = {"layer": "melody", "version": "v12", "notes": events, "metadata": meta}
    # strict contract validation (no allow_overlap)
    C.LayerOutput.from_dict(d, allow_overlap=False)
    return d


def main():
    active = load_active()
    for variant, spec in VARIANTS.items():
        notes = M.extract_melody_v12(params=spec["params"], avoid_active=active)
        d = to_layer(notes, variant, spec["params"], active)
        out = LAYERS / spec["file"]
        C.save_json(out, d)
        print(f"{variant}: wrote {out} notes={len(d['notes'])} "
              f"leaps_ge9={d['metadata']['leaps_ge9']} max_leap={d['metadata']['max_leap']} "
              f"empty={d['metadata']['empty_bars']} strict=OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
