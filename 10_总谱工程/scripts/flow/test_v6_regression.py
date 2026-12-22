"""Regression tests for v6: pitched parts identical to v5; drums re-mapped correctly and robustly."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_score as A

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
v5 = A.parse_score(OUT / "千秋岁_总谱_v5.musicxml")
v6 = A.parse_score(OUT / "千秋岁_总谱_v6.musicxml")
ns5 = A.notation_scorecard(v5)
ns6 = A.notation_scorecard(v6)
res = []

def check(name, cond, detail=""):
    res.append({"test": name, "pass": bool(cond), "detail": str(detail)})

def pitched_sig(parsed, part):
    rows = []
    for n in parsed["notes"]:
        if n["part"] != part:
            continue
        rows.append((n["bar"], n["slot_in_bar"], n["midi"], n["dur_ql"], tuple(n["tie"]), n["attack"], n["notehead"]))
    return sorted(rows)

for p in ns6["pitched_parts"]:
    s5 = pitched_sig(v5, p); s6 = pitched_sig(v6, p)
    check(f"pitched_part_identical_v5_vs_v6:{p}", s5 == s6, f"n5={len(s5)} n6={len(s6)}")

d5 = ns5["drums"]; d6 = ns6["drums"]
check("v5_drums_broken_baseline", d5["missing_mapping"] == 1442 and d5["distinct_keys"] == 0, d5)
check("v6_drum_hits_1580", d6["noteheads"] == 1580, d6["noteheads"])
check("v6_drum_keys_23", d6["distinct_keys"] == 23, d6["distinct_keys"])
check("v6_drum_no_missing_mapping", d6["missing_mapping"] == 0, d6["missing_mapping"])
check("v6_drum_display_positions_ge_3", len(d6["display_positions"]) >= 3, len(d6["display_positions"]))
check("v6_drum_instrument_refs_on_every_note", len([n for n in v6["notes"] if n["part"] == "7 Drums" and n["unp"] and n["unp"]["inst_id"]]) == 1580, "")
raw6 = v6["raw"]
check("v6_first_score_instrument_is_Drum_Kit", '<score-instrument id="PDRUMS-I0"><instrument-name>Drum Kit</instrument-name></score-instrument>' in raw6, "")
check("v6_midi_unpitched_present", raw6.count("<midi-unpitched>") == 24, raw6.count("<midi-unpitched>"))  # 23 keys + dummy base
check("v6_part_count_7", len(v6["part_order"]) == 7, len(v6["part_order"]))
check("v6_measures_72_each", all(m["n_measures"] == 72 and m["ok_6ql"] for m in ns6["measures"].values()), "")

# mapping table consistency
mp = json.loads((OUT / "scripts" / "musescore_drum_map.json").read_text(encoding="utf-8"))
mp = {int(k): v for k, v in mp.items()}
used_gm = sorted(k - 1 for k in d6["keys_midi_unpitched"])
check("map_covers_all_used_keys", all(k in mp for k in used_gm), f"{len(used_gm)} keys")
check("map_midi_unpitched_is_gm_plus_1", all(mp[k]["midi_unpitched"] == k + 1 for k in used_gm), "")

n_pass = sum(1 for r in res if r["pass"])
summary = {"n_tests": len(res), "n_pass": n_pass, "n_fail": len(res) - n_pass, "tests": res}
outdir = OUT / "audits"
(outdir / "v6_regression_tests.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
L = ["# v6 回归测试", "", f"- 测试 {len(res)}，通过 {n_pass}，失败 {len(res) - n_pass}", "",
     "| 测试 | 结果 | 细节 |", "|---|---|---|"]
for r in res:
    L.append(f"| {r['test']} | {'PASS' if r['pass'] else 'FAIL'} | {r['detail'][:180]} |")
(outdir / "v6_regression_tests.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(f"tests={len(res)} pass={n_pass} fail={len(res)-n_pass}")
for r in res:
    if not r["pass"]:
        print("FAILED", r)
