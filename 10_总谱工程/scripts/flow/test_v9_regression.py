"""Regression tests for v9: melody/drums unchanged from v8; weak filter, fills, expression applied."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_score as A

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
v8 = A.parse_score(OUT / "千秋岁_总谱_v8.musicxml")
v9 = A.parse_score(OUT / "千秋岁_总谱_v9.musicxml")
ns8 = A.notation_scorecard(v8)
ns9 = A.notation_scorecard(v9)
res = []

def check(name, cond, detail=""):
    res.append({"test": name, "pass": bool(cond), "detail": str(detail)})

def sig(parsed, part):
    return sorted((n["bar"], n["slot_in_bar"], n["midi"], n["dur_ql"], tuple(n["tie"]), n["attack"])
                  for n in parsed["notes"] if n["part"] == part)

check("lead_identical_v8_v9", sig(v8, "1 Lead Melody") == sig(v9, "1 Lead Melody"), f"n8={len(sig(v8,'1 Lead Melody'))} n9={len(sig(v9,'1 Lead Melody'))}")
check("drums_identical_v8_v9", sig(v8, "7 Drums") == sig(v9, "7 Drums"), f"n={len(sig(v9,'7 Drums'))}")
# weak filter reduced backing parts
for part in ["2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck"]:
    n8 = len([n for n in v8["notes"] if n["part"] == part and n["attack"]])
    n9 = len([n for n in v9["notes"] if n["part"] == part and n["attack"]])
    check(f"v9_backing_reduced:{part}", n9 <= n8, f"{n8}->{n9}")
# fills exist
bass_fill = [n for n in v9["notes"] if n["part"] == "6 Bass" and n["bar"] == 0 and n["slot_in_bar"] == 6 and n["midi"] == 31]
check("bass_fill_bar0_slot6_G1", len(bass_fill) >= 1, [(n["midi"], n["dur_ql"]) for n in bass_fill])
piano_fill = [n for n in v9["notes"] if n["part"] == "3 Piano" and n["bar"] == 70 and n["slot_in_bar"] == 0 and n["midi"] in (62, 67)]
check("piano_fill_bar70_beat1_D4_G4", len({n["midi"] for n in piano_fill}) == 2, [(n["midi"], n["dur_ql"]) for n in piano_fill])
# no strings fill bars70-71
strs_fill = [n for n in v9["notes"] if n["part"] == "2 Strings" and n["bar"] >= 70 and n["attack"]]
check("no_sustained_strings_fill_bars70_71", len(strs_fill) == 0, len(strs_fill))
# expression marks
em = ns9["expression_marks"]
check("expression_wedges", em["wedge"] >= 2, em["wedge"])
check("expression_slurs", em["slur"] >= 20, em["slur"])
check("expression_pedal", em["pedal"] >= 20, em["pedal"])
check("expression_articulations", em["articulations"] >= 10, em["articulations"])
check("dynamics_count_gt_13", ns9["dynamics_count"] > 13, ns9["dynamics_count"])
check("v9_measures_ok", all(m["n_measures"] == 72 and m["ok_6ql"] for m in ns9["measures"].values()), "")
check("v9_part_count_7", len(v9["part_order"]) == 7, len(v9["part_order"]))
check("v9_drums_stats_same_v8", {k: ns8["drums"][k] for k in ("noteheads", "distinct_keys", "max_keys_per_slot", "slots_ge5_keys")} ==
      {k: ns9["drums"][k] for k in ("noteheads", "distinct_keys", "max_keys_per_slot", "slots_ge5_keys")}, ns9["drums"]["noteheads"])

n_pass = sum(1 for r in res if r["pass"])
summary = {"n_tests": len(res), "n_pass": n_pass, "n_fail": len(res) - n_pass, "tests": res}
outdir = OUT / "audits"
(outdir / "v9_regression_tests.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
L = ["# v9 回归测试", "", f"- 测试 {len(res)}，通过 {n_pass}，失败 {len(res) - n_pass}", "",
     "| 测试 | 结果 | 细节 |", "|---|---|---|"]
for r in res:
    L.append(f"| {r['test']} | {'PASS' if r['pass'] else 'FAIL'} | {r['detail'][:160]} |")
(outdir / "v9_regression_tests.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(f"tests={len(res)} pass={n_pass} fail={len(res)-n_pass}")
for r in res:
    if not r["pass"]:
        print("FAILED", r)
