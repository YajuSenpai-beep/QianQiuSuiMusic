"""Regression tests for v11: melody/drums unchanged from v10; Guitar-Piano dedupe; expression intact."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_score as A

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
v10 = A.parse_score(OUT / "千秋岁_总谱_v10.musicxml")
v11 = A.parse_score(OUT / "千秋岁_总谱_v11.musicxml")
ns10 = A.notation_scorecard(v10)
ns11 = A.notation_scorecard(v11)
res = []

def check(name, cond, detail=""):
    res.append({"test": name, "pass": bool(cond), "detail": str(detail)})

def sig(parsed, part):
    return sorted((n["bar"], n["slot_in_bar"], n["midi"], n["dur_ql"], tuple(n["tie"]), n["attack"])
                  for n in parsed["notes"] if n["part"] == part)

check("lead_identical_v10_v11", sig(v10, "1 Lead Melody") == sig(v11, "1 Lead Melody"), len(sig(v11, "1 Lead Melody")))
check("drums_identical_v10_v11", sig(v10, "7 Drums") == sig(v11, "7 Drums"), len(sig(v11, "7 Drums")))
check("strings_piano_banjo_bass_identical_v10_v11",
      all(sig(v10, p) == sig(v11, p) for p in ["2 Strings", "3 Piano", "5 Banjo Pluck", "6 Bass"]), "")
g10 = len([n for n in v10["notes"] if n["part"] == "4 Guitar" and n["attack"]])
g11 = len([n for n in v11["notes"] if n["part"] == "4 Guitar" and n["attack"]])
check("guitar_reduced_vs_v10", g11 < g10 - 300, f"{g10}->{g11}")
# no Piano-Guitar unison pair in v11
pairs = ns11["cross_part_unison"]["pairs_top"]
pg = [x for x in pairs if set(x["parts"]) == {"3 Piano", "4 Guitar"}]
check("no_piano_guitar_unison_pair", len(pg) == 0, pg)
# expression/intact
em = ns11["expression_marks"]
check("expression_marks_present", em["wedge"] >= 2 and em["slur"] >= 50 and em["pedal"] >= 50 and em["articulations"] >= 50, em)
check("v11_measures_ok", all(m["n_measures"] == 72 and m["ok_6ql"] for m in ns11["measures"].values()), "")
check("v11_part_count_7", len(v11["part_order"]) == 7, len(v11["part_order"]))
check("v11_melody_232", len([n for n in v11["notes"] if n["part"] == "1 Lead Melody" and n["attack"] and n["midi"] is not None]) == 232, "")
# d drums unchanged stats
check("v11_drums_stats_same_v10", {k: ns10["drums"][k] for k in ("noteheads", "distinct_keys", "max_keys_per_slot", "slots_ge5_keys")} ==
      {k: ns11["drums"][k] for k in ("noteheads", "distinct_keys", "max_keys_per_slot", "slots_ge5_keys")}, ns11["drums"]["noteheads"])

n_pass = sum(1 for r in res if r["pass"])
summary = {"n_tests": len(res), "n_pass": n_pass, "n_fail": len(res) - n_pass, "tests": res}
outdir = OUT / "audits"
(outdir / "v11_regression_tests.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
L = ["# v11 回归测试", "", f"- 测试 {len(res)}，通过 {n_pass}，失败 {len(res) - n_pass}", "",
     "| 测试 | 结果 | 细节 |", "|---|---|---|"]
for r in res:
    L.append(f"| {r['test']} | {'PASS' if r['pass'] else 'FAIL'} | {r['detail'][:160]} |")
(outdir / "v11_regression_tests.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(f"tests={len(res)} pass={n_pass} fail={len(res)-n_pass}")
for r in res:
    if not r["pass"]:
        print("FAILED", r)
