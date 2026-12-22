"""Regression tests for v7: pitched parts identical to v6; drum layer cleaned."""
import sys, json, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_score as A

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
v6 = A.parse_score(OUT / "千秋岁_总谱_v6.musicxml")
v7 = A.parse_score(OUT / "千秋岁_总谱_v7.musicxml")
ns6 = A.notation_scorecard(v6)
ns7 = A.notation_scorecard(v7)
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

for p in ns7["pitched_parts"]:
    s6 = pitched_sig(v6, p); s7 = pitched_sig(v7, p)
    check(f"pitched_part_identical_v6_vs_v7:{p}", s6 == s7, f"n6={len(s6)} n7={len(s7)}")

d6 = ns6["drums"]; d7 = ns7["drums"]
check("v6_drums_had_unphysical_stack", d6["max_keys_per_slot"] == 19 and d6["slots_ge5_keys"] == 59, f"max={d6['max_keys_per_slot']} ge5={d6['slots_ge5_keys']}")
check("v7_drum_hits_1186", d7["noteheads"] == 1186, d7["noteheads"])
check("v7_drum_keys_10", d7["distinct_keys"] == 10, d7["distinct_keys"])
check("v7_drum_no_missing_mapping", d7["missing_mapping"] == 0, d7["missing_mapping"])
check("v7_drum_max_keys_per_slot_le_4", d7["max_keys_per_slot"] <= 4, d7["max_keys_per_slot"])
check("v7_drum_slots_ge5_zero", d7["slots_ge5_keys"] == 0, d7["slots_ge5_keys"])
check("v7_drum_no_non_kit_keys", not d7["non_kit_keys"], d7["non_kit_keys"])
check("v7_drum_keys_core_only", all(35 <= k <= 59 for k in d7["keys_midi_unpitched"]), d7["keys_midi_unpitched"])
raw7 = v7["raw"]
check("v7_first_score_instrument_is_Drum_Kit", '<score-instrument id="PDRUMS-I0"><instrument-name>Drum Kit</instrument-name></score-instrument>' in raw7, "")
check("v7_part_count_7", len(v7["part_order"]) == 7, len(v7["part_order"]))
check("v7_measures_72_each", all(m["n_measures"] == 72 and m["ok_6ql"] for m in ns7["measures"].values()), "")
# drum hits by family sanity: no two same-family keys at one slot
FAM = {36:"kick",38:"snare",42:"hat",46:"hat",49:"crash",51:"ride",54:"tamb",41:"tom",43:"tom",45:"tom"}
slot_fams = collections.defaultdict(list)
for n in v7["notes"]:
    if n["part"] == "7 Drums" and n["unp"] and n["unp"]["midi_unpitched"]:
        gm = n["unp"]["midi_unpitched"] - 1
        slot_fams[n["global_slot"]].append(FAM.get(gm, "?"))
bad_dup = []
for s, v in slot_fams.items():
    if any(v.count(f) > 1 for f in set(v) if f != "tom") or v.count("tom") > 2:
        bad_dup.append((s, v))
check("v7_no_duplicate_family_per_slot(allow<=2 toms)", not bad_dup, bad_dup[:5])
check("v7_intro_low_only", all(FAM.get(n["unp"]["midi_unpitched"] - 1) in ("kick", "tom")
                              for n in v7["notes"] if n["part"] == "7 Drums" and n["unp"] and n["bar"] <= 4 and n["unp"]["midi_unpitched"]),
      "")

n_pass = sum(1 for r in res if r["pass"])
summary = {"n_tests": len(res), "n_pass": n_pass, "n_fail": len(res) - n_pass, "tests": res}
outdir = OUT / "audits"
(outdir / "v7_regression_tests.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
L = ["# v7 回归测试", "", f"- 测试 {len(res)}，通过 {n_pass}，失败 {len(res) - n_pass}", "",
     "| 测试 | 结果 | 细节 |", "|---|---|---|"]
for r in res:
    L.append(f"| {r['test']} | {'PASS' if r['pass'] else 'FAIL'} | {r['detail'][:180]} |")
(outdir / "v7_regression_tests.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(f"tests={len(res)} pass={n_pass} fail={len(res)-n_pass}")
for r in res:
    if not r["pass"]:
        print("FAILED", r)
