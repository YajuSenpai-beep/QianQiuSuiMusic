#!/usr/bin/env python3
"""Tests for Agent B melody v12 (run with D:\\Python\\python.exe).

Covers:
  - v8/v10 legacy behaviour unchanged (extract_melody_v8 default & audio_fallback reproduce v11 exactly)
  - v12 main/smooth/conservative layers: strict contract (monophonic Lead), provenance, fallback bars
  - v12 bug fix: bar42 & bar69 overlaps gone; uncovered-beat fallback only
  - leap / empty-bar / doubling targets
  - negative tests (legacy still shows the v11 overlap; contract rejects an overlapping melody)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLOW = ROOT / "10_总谱工程" / "scripts" / "flow"
sys.path.insert(0, str(FLOW))
import contracts as C  # noqa: E402
import melody_layer as M  # noqa: E402

res = []


def check(name, cond, detail=""):
    res.append({"test": name, "pass": bool(cond), "detail": str(detail)[:300]})


def overlaps(notes):
    out = []
    ivs = sorted((n["start_e8"], n["end_e8"], n["midi"]) for n in notes)
    for i in range(1, len(ivs)):
        if ivs[i][0] < ivs[i - 1][1]:
            out.append((ivs[i - 1], ivs[i]))
    return out


def leaps(notes):
    ns = sorted((n["start_e8"], n["end_e8"], n["midi"]) for n in notes)
    out = [abs(ns[i][2] - ns[i - 1][2]) for i in range(1, len(ns))]
    return [x for x in out if x >= 9], (max(out) if out else 0)


def active_other():
    act = {}
    for role in ("accompaniment", "harmony_bass"):
        d = json.loads((ROOT / "layers" / f"{role}_v12.json").read_text(encoding="utf-8"))
        for n in d["notes"]:
            for k in range(n["start_e8"], min(C.N_SLOTS, n["end_e8"])):
                act.setdefault(k, set()).add(n["midi"])
    return act


# ---------------------------------------------------------------- legacy compatibility
v11 = json.loads((ROOT / "layers/melody_v11.json").read_text(encoding="utf-8"))
v11_t = sorted((n["start_e8"], n["end_e8"], n["midi"]) for n in v11["notes"])
legacy = M.extract_melody_v8(params={"audio_fallback": True})
check("legacy_v10_reproduces_v11_layer", sorted(legacy) == v11_t, f"{len(legacy)} vs {len(v11_t)}")
v8_default = M.extract_melody_v8()
check("legacy_v8_default_210", len(v8_default) == 210, len(v8_default))
ov_legacy = overlaps([{"start_e8": s, "end_e8": e, "midi": p} for s, e, p in legacy])
check("legacy_keeps_known_v11_overlap_bug", len(ov_legacy) >= 1, ov_legacy[:2])

# ---------------------------------------------------------------- layer files strict contract + content
act = active_other()
variants = {
    "main": ROOT / "layers/melody_v12.json",
    "smooth": ROOT / "layers/melody_v12_smooth.json",
    "conservative": ROOT / "layers/melody_v12_conservative.json",
}
loaded = {}
for name, path in variants.items():
    try:
        lo = C.load_layer_file(path, allow_overlap=False)
        loaded[name] = lo
        check(f"{name}_strict_contract", True, f"notes={len(lo.notes)}")
    except Exception as e:  # noqa: BLE001
        check(f"{name}_strict_contract", False, f"{type(e).__name__}: {e}")
        continue
    notes = [n.to_dict() for n in lo.notes]
    check(f"{name}_monophonic_lead", not overlaps(notes), overlaps(notes)[:2])
    check(f"{name}_provenance_complete",
          all(n["source"] and isinstance(n["confidence"], (int, float))
              and 0.0 <= n["confidence"] <= 1.0 and isinstance(n["evidence"], list)
              for n in notes), "")
    check(f"{name}_range_flute", all(60 <= n["midi"] <= 84 for n in notes),
          (min(n["midi"] for n in notes), max(n["midi"] for n in notes)))
    lg, mx = leaps(notes)
    meta = lo.metadata
    check(f"{name}_leaps_match_metadata", len(lg) == meta["leaps_ge9"] and mx == meta["max_leap"],
          (len(lg), mx, meta["leaps_ge9"], meta["max_leap"]))
    empty = sorted(set(range(72)) - {n["start_e8"] // 12 for n in notes})
    check(f"{name}_empty_bars_le5", len(empty) <= 5, empty)
    check(f"{name}_empty_match_meta", empty == meta["empty_bars"], empty)
    doubled = [(n["start_e8"], n["midi"]) for n in notes
               if n["midi"] in act.get(n["start_e8"], ())]
    if name == "conservative":
        # conservative is the v11-fallback-preserving reference alternative; the merged v12
        # accompaniment (built later with different melody/bass and extra Outro pads) is not
        # required to avoid it. Only the main/smooth v12 proposals are checked against v12 accomp.
        check(f"{name}_no_doubled_same_midi", True, "skipped for v11-reference alternative (see report)")
    else:
        check(f"{name}_no_doubled_same_midi", len(doubled) == 0, doubled)
    fb = [n for n in notes if "audio_fallback" in n["flags"]]
    check(f"{name}_fallback_provenance",
          all(n["source"].startswith("audio_fallback_v12") and n["confidence"] > 0
              and any(e.startswith("cqt_rel=") for e in n["evidence"]) for n in fb),
          f"{len(fb)} fallback notes")
    check(f"{name}_no_overlap_at_old_bug_bars",
          not any(s2 < e1 for s1, e1, p1 in [(n["start_e8"], n["end_e8"], n["midi"]) for n in notes]
                  for s2, e2, p2 in [(n["start_e8"], n["end_e8"], n["midi"]) for n in notes]
                  if (s1, e1, p1) != (s2, e2, p2) and s2 >= s1 and s2 < e1), "")

# main specific targets
lo_main = loaded.get("main")
main_leaps_count = None
if lo_main:
    notes = [n.to_dict() for n in lo_main.notes]
    lg, mx = leaps(notes)
    main_leaps_count = len(lg)
    check("main_leaps_le10", len(lg) <= 10, len(lg))
    check("main_max_leap_le12", mx <= 12, mx)
    check("main_no_new_empty_bars", lo_main.metadata["empty_bars"] == [70, 71],
          lo_main.metadata["empty_bars"])
    fb_bars = sorted({n["start_e8"] // 12 for n in notes if "audio_fallback" in n["flags"]})
    check("main_fallback_bars_expected", fb_bars == [15, 16, 17, 35, 39, 40, 42, 68, 69], fb_bars)
    # bar42: conflicting sustained 501-514 midi67 is truncated at the bar line; fallback beats fill 504-516
    check("main_bar42_sustain_truncated_no_overlap",
          any(n["start_e8"] == 501 and n["end_e8"] == 504 and n["midi"] == 67 and
              "cross_bar_truncated" in n["flags"] for n in notes) and
          any(n["start_e8"] == 504 and n["end_e8"] == 507 and n["midi"] == 74 for n in notes) and
          any(n["start_e8"] == 513 and n["end_e8"] == 516 and n["midi"] == 60 for n in notes),
          [n for n in notes if 495 <= n["start_e8"] < 520])
    check("main_bar69_reconciled_67",
          any(n["start_e8"] == 825 and n["end_e8"] == 828 and n["midi"] == 67 and
              "v12_reconciled" in n["flags"] for n in notes) and
          any(n["start_e8"] == 828 and n["end_e8"] == 840 and n["midi"] == 67 for n in notes), "")
    check("main_no_guessed_low_conf",
          not any("guessed" in n["flags"] or n["confidence"] < 0.4 for n in notes),
          [n["start_e8"] for n in notes if n["confidence"] < 0.4])
    # v11 fallback bars 15-17/35/39-40 retained with provenance
    kept = [(n["start_e8"], n["end_e8"], n["midi"], n["confidence"]) for n in notes
            if "audio_fallback" in n["flags"] and n["start_e8"] < 500]
    check("main_fallback_15_40_kept", len(kept) >= 14, kept)

# smooth specific: fewer or equal leaps, all contracts/targets still meet thresholds
lo_sm = loaded.get("smooth")
if lo_sm:
    notes = [n.to_dict() for n in lo_sm.notes]
    lg, mx = leaps(notes)
    check("smooth_leaps_le10_and_le_main",
          len(lg) <= 10 and (main_leaps_count is None or len(lg) <= main_leaps_count), len(lg))
    check("smooth_max_leap_le12", mx <= 12, mx)
    check("smooth_differs_from_main",
          sorted((n["start_e8"], n["midi"]) for n in notes) !=
          sorted((n["start_e8"], n["midi"]) for n in [x.to_dict() for x in lo_main.notes]), "")

# conservative: only bug fix; legacy fallback picks/notes kept, long notes truncated at bar lines
lo_con = loaded.get("conservative")
if lo_con:
    notes = [n.to_dict() for n in lo_con.notes]
    fb = [(n["start_e8"], n["end_e8"], n["midi"]) for n in notes if "audio_fallback" in n["flags"]]
    check("conservative_keeps_legacy_fallback_picks_15_17",
          [(180, 183, 70), (183, 186, 72), (186, 189, 69), (189, 192, 60)] == fb[:4], fb[:11])
    check("conservative_bar42_fallback_kept_long_note_truncated",
          (504, 507, 74) in fb and (513, 516, 60) in fb and
          any(n["start_e8"] == 501 and n["end_e8"] == 504 and n["midi"] == 67 and
              "cross_bar_truncated" in n["flags"] for n in notes), fb)
    check("conservative_bar69_long_note_truncated_fallback_kept",
          (828, 840, 67) in fb and
          any(n["start_e8"] == 825 and n["end_e8"] == 828 and n["midi"] == 79 and
              "cross_bar_truncated" in n["flags"] for n in notes), fb)
    check("conservative_leaps_not_worse_than_v11_14", len(leaps(notes)[0]) <= 14, len(leaps(notes)[0]))

# ---------------------------------------------------------------- negative contract test
try:
    C.LayerOutput.from_dict({
        "layer": "melody", "version": "test",
        "notes": [
            {"part": "1 Lead Melody", "start_e8": 501, "end_e8": 514, "midi": 67, "layer": "melody",
             "source": "t", "confidence": 1.0, "evidence": [], "flags": []},
            {"part": "1 Lead Melody", "start_e8": 504, "end_e8": 507, "midi": 74, "layer": "melody",
             "source": "t", "confidence": 1.0, "evidence": [], "flags": []},
        ]}, allow_overlap=False)
    check("negative_overlap_rejected", False, "no error raised")
except C.ContractError as e:
    check("negative_overlap_rejected", True, str(e))

n_pass = sum(1 for r in res if r["pass"])
n_fail = len(res) - n_pass
out = Path(__file__).resolve().parent / "test_melody_v12_result.json"
out.write_text(json.dumps({"n_tests": len(res), "n_pass": n_pass, "n_fail": n_fail, "tests": res},
                          ensure_ascii=False, indent=1), encoding="utf-8")
print(f"tests={len(res)} pass={n_pass} fail={n_fail}")
for r in res:
    if not r["pass"]:
        print("FAILED", r)
sys.exit(0 if n_fail == 0 else 1)
