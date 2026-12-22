"""Regression tests for v8: new melody, dedupe, drums unchanged from v7."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_score as A

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
v7 = A.parse_score(OUT / "千秋岁_总谱_v7.musicxml")
v8 = A.parse_score(OUT / "千秋岁_总谱_v8.musicxml")
ns7 = A.notation_scorecard(v7)
ns8 = A.notation_scorecard(v8)
res = []

def check(name, cond, detail=""):
    res.append({"test": name, "pass": bool(cond), "detail": str(detail)})

def sig(parsed, part):
    return sorted((n["bar"], n["slot_in_bar"], n["midi"], n["dur_ql"], tuple(n["tie"]), n["attack"])
                  for n in parsed["notes"] if n["part"] == part)

check("drums_identical_v7_v8", sig(v7, "7 Drums") == sig(v8, "7 Drums"), f"n7={len(sig(v7,'7 Drums'))} n8={len(sig(v8,'7 Drums'))}")
check("bass_identical_v7_v8", sig(v7, "6 Bass") == sig(v8, "6 Bass"), "")
mel = [n for n in v8["notes"] if n["part"] == "1 Lead Melody" and n["attack"] and n["midi"] is not None]
check("v8_melody_count_210", len(mel) == 210, len(mel))
check("v8_melody_range_flute_60_84", min(n["midi"] for n in mel) >= 60 and max(n["midi"] for n in mel) <= 84,
      (min(n["midi"] for n in mel), max(n["midi"] for n in mel)))
check("v8_melody_monophonic_grid", all(n["onset_ql"] % 0.5 == 0 for n in mel), "")
# melody no pitch fold to old narrow register: has notes below 67 / above 82
check("v8_melody_not_old_fold_register", any(n["midi"] < 67 or n["midi"] > 82 for n in mel),
      (min(n["midi"] for n in mel), max(n["midi"] for n in mel)))
# accompaniment reduced vs v7 on parts strings/piano/guitar/banjo
for part in ["2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck"]:
    n7 = len([n for n in v7["notes"] if n["part"] == part and n["attack"]])
    n8 = len([n for n in v8["notes"] if n["part"] == part and n["attack"]])
    check(f"dedupe_reduced:{part}", n8 < n7, f"{n7}->{n8}")
# melody doubling metric from notation scorecard
check("v8_melody_doubling_zero", ns8["melody"]["doubled_same_midi"] == 0, ns8["melody"]["doubled_same_midi"])
# drums v7 stats preserved
d7 = ns7["drums"]; d8 = ns8["drums"]
check("v8_drums_same_stats", (d7["noteheads"], d7["distinct_keys"], d7["max_keys_per_slot"], d7["slots_ge5_keys"]) ==
      (d8["noteheads"], d8["distinct_keys"], d8["max_keys_per_slot"], d8["slots_ge5_keys"]), d8["noteheads"])
check("v8_measures_ok", all(m["n_measures"] == 72 and m["ok_6ql"] for m in ns8["measures"].values()), "")
check("v8_part_count_7", len(v8["part_order"]) == 7, len(v8["part_order"]))

n_pass = sum(1 for r in res if r["pass"])
summary = {"n_tests": len(res), "n_pass": n_pass, "n_fail": len(res) - n_pass, "tests": res}
outdir = OUT / "audits"
(outdir / "v8_regression_tests.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
L = ["# v8 回归测试", "", f"- 测试 {len(res)}，通过 {n_pass}，失败 {len(res) - n_pass}", "",
     "| 测试 | 结果 | 细节 |", "|---|---|---|"]
for r in res:
    L.append(f"| {r['test']} | {'PASS' if r['pass'] else 'FAIL'} | {r['detail'][:160]} |")
(outdir / "v8_regression_tests.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(f"tests={len(res)} pass={n_pass} fail={len(res)-n_pass}")
for r in res:
    if not r["pass"]:
        print("FAILED", r)
