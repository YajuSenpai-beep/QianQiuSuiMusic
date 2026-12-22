#!/usr/bin/env python3
"""Unit tests for eval_golden.py (stdlib only): parsing, determinism, human override, octave mode,
drum GM key conversion, baseline comparison. Uses temp dirs.

Run with any Python 3 (D:\\Python\\python.exe or MinerU python).
"""
import copy
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
import eval_golden as G  # noqa: E402

V11_XML = ROOT / "10_总谱工程" / "千秋岁_总谱_v11.musicxml"
GOLDEN = ROOT / "golden"
OUT_DIR = ROOT / "agents" / "eval"

CFG = {"label": "all", "pitch_match": "exact", "onset_tol": 0, "dur_tol": 2, "drum_slot_tol": 0,
       "min_confidence": 0.0, "exclude_review": False,
       "melody_part": "1 Lead Melody", "bass_part": "6 Bass", "drum_part": "7 Drums"}


def main():
    cases = []

    def add(name, ok, detail=""):
        cases.append({"case": name, "pass": bool(ok), "detail": str(detail)[:300]})
        print(("PASS " if ok else "FAIL ") + name + (": " + str(detail)[:200] if detail else ""))

    parsed = G.parse_musicxml(V11_XML)
    attacks = [n for n in parsed["notes"] if n["attack"]]
    drum_keys = sorted({n["drum_key"] for n in attacks if n["part"] == "7 Drums" and n["drum_key"] is not None})
    add("musicxml_drum_keys_are_gm_1based_corrected",
        36 in drum_keys and 38 in drum_keys and 42 in drum_keys and max(drum_keys) <= 55,
        drum_keys)
    mel_att = sum(1 for n in attacks if n["part"] == "1 Lead Melody" and n["midi"] is not None)
    bass_att = sum(1 for n in attacks if n["part"] == "6 Bass" and n["midi"] is not None)
    add("attack_counts_match_v11_audit", mel_att == 232 and bass_att == 394, {"melody": mel_att, "bass": bass_att})

    golden, meta = G.load_golden(GOLDEN, "all")
    counts = {sec: {c: len(golden[sec][c]) for c in ("melody", "bass", "chords", "drums")} for sec in golden}
    silver_counts = {}
    for p in sorted((GOLDEN / "silver").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        silver_counts[d["section"]] = d["counts"]
    ok = (counts["A"]["melody"] == silver_counts["A"]["melody_notes"] and counts["A"]["bass"] == silver_counts["A"]["bass_notes"]
          and counts["A"]["chords"] == silver_counts["A"]["chords"] and counts["A"]["drums"] == silver_counts["A"]["drum_hits"]
          and counts["E"]["melody"] == silver_counts["E"]["melody_notes"] and counts["E"]["bass"] == silver_counts["E"]["bass_notes"]
          and counts["E"]["chords"] == silver_counts["E"]["chords"] and counts["E"]["drums"] == silver_counts["E"]["drum_hits"])
    add("golden_counts_match_silver_files", ok, counts)

    # determinism
    m1 = G.evaluate(parsed, golden, CFG)
    m2 = G.evaluate(parsed, golden, CFG)
    add("deterministic_evaluation", json.dumps(m1, sort_keys=True) == json.dumps(m2, sort_keys=True), m1["overall"]["melody"]["f1"])
    base_doc = {"metrics": m1}

    # octave mode should not reduce melody/bass F1
    cfg_oct = dict(CFG, pitch_match="octave")
    m_oct = G.evaluate(parsed, golden, cfg_oct)
    ok = (m_oct["A"]["melody"]["f1"] >= m1["A"]["melody"]["f1"]
          and m_oct["E"]["melody"]["f1"] >= m1["E"]["melody"]["f1"])
    add("octave_mode_ge_exact", ok, {"A": (m1["A"]["melody"]["f1"], m_oct["A"]["melody"]["f1"]),
                                     "E": (m1["E"]["melody"]["f1"], m_oct["E"]["melody"]["f1"])})

    # human override in temp copy of golden dir
    tmp = Path(tempfile.mkdtemp(prefix="qianqiu_eval_golden_"))
    try:
        gcopy = tmp / "golden"
        shutil.copytree(GOLDEN, gcopy)
        human = {
            "schema": "qianqiugolden/v1", "label": "human", "annotator": "unit_test", "section": "A", "bars": [9, 16],
            "targets": {
                "melody": {"part": "1 Lead Melody", "replace_bars": [10],
                           "notes": [
                               {"bar": 9, "beat": 0, "beat_in_bar": 1, "slot": 108, "slot_in_bar": 0,
                                "start_slot": 108, "end_slot": 109, "midi": 70, "source": "human_listening",
                                "confidence": 1.0, "evidence": ["unit test"], "provenance": ["unit_test"],
                                "label": "human", "flags": [], "review": False, "review_reasons": []}]},
                "bass": {"notes": []}, "chords": {"chords": []}, "drums": {"slots": [], "hits": []},
            },
        }
        (gcopy / "human" / "A_unit.json").write_text(json.dumps(human, ensure_ascii=False, indent=1), encoding="utf-8")
        gall, meta_all = G.load_golden(gcopy, "all")
        ghum, _ = G.load_golden(gcopy, "human")
        gsil, _ = G.load_golden(gcopy, "silver")
        bar9_silver = sum(1 for e in gsil["A"]["melody"] if e["bar"] == 9)
        bar10_silver = sum(1 for e in gsil["A"]["melody"] if e["bar"] == 10)
        ok = (len(gall["A"]["melody"]) == len(gsil["A"]["melody"]) - bar9_silver - bar10_silver + 1
              and any(e["slot"] == 108 and e["midi"] == 70 and e["label"] == "human" for e in gall["A"]["melody"])
              and len(ghum["A"]["melody"]) == 1 and len(ghum.get("E", {}).get("melody", [])) == 0
              and "A_unit.json" in meta_all["human_files"])
        add("human_override_per_bar_and_replace_bars", ok,
            {"silver_A_mel": len(gsil["A"]["melody"]), "all_A_mel": len(gall["A"]["melody"]),
             "bar9_silver": bar9_silver, "bar10_silver": bar10_silver})
        m_h = G.evaluate(parsed, gall, CFG)
        ok2 = m_h["A"]["melody"]["tp"] >= 1 and m_h["A"]["melody"]["golden"] == len(gall["A"]["melody"])
        add("human_override_evaluated", ok2, {"tp": m_h["A"]["melody"]["tp"], "golden": m_h["A"]["melody"]["golden"]})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # baseline compare identical when comparing doc to itself
    cmp = G.compare_baseline({"metrics": m1}, base_doc)
    add("baseline_compare_self_zero", cmp and all(v["delta"] == 0.0 for v in cmp.values()), len(cmp))

    res = {"n_cases": len(cases), "n_pass": sum(1 for c in cases if c["pass"]),
           "n_fail": sum(1 for c in cases if not c["pass"]), "cases": cases}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "eval_golden_tests.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"eval_golden tests: cases={res['n_cases']} pass={res['n_pass']} fail={res['n_fail']}")
    return 0 if res["n_fail"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
