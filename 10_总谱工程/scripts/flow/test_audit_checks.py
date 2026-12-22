"""Mutation/unit tests for audit_score.build_checks: verify every gate detects its target defect.

Run with any Python 3 (numpy not needed if audit_score import avoided? audit_score imports librosa;
run with D:\\Python\\python.exe).
"""
import sys, json, copy
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_score as A

def fake_audit():
    bands = ["low_30_150", "lowmid_150_500", "mid_500_2k", "high_2_6k", "air_6_11k"]
    secs = ["Intro", "A", "B", "C", "D", "E", "Outro"]
    return {
        "notation": {
            "measures": {p: {"ok_6ql": True, "n_measures": 72, "ql_values": [6.0]} for p in ["P1", "P2"]},
            "drums": {"missing_mapping": 0, "distinct_keys": 5, "display_positions": {"F4": 1, "C5": 1, "G5": 1, "A5": 1},
                      "max_keys_per_slot": 3, "slots_ge5_keys": 0, "non_kit_keys": {},
                      "key_counts": {}, "noteheads": 100, "slots": 50},
            "melody": {"doubled_same_midi_pct": 0.0, "doubled_same_midi": 0, "notes": 10,
                       "empty_bars": 0, "gaps_ge1beat": 0, "leaps_ge9": 0},
            "cross_part_unison": {"unison_slot_instances": 0, "pairs_top": []},
            "simultaneous_pitched_notes": {"p90": 5.0, "mean": 2.0, "max": 6, "section_mean": {}},
            "expression_marks": {"wedge": 1, "slur": 1, "pedal": 1, "articulations": 1,
                                 "dynamics_direction": 5, "staccato": 0, "accent": 0,
                                 "tenuto": 0, "fermata": 0, "tie_start": 0, "tie_stop": 0},
            "dynamics_count": 5,
        },
        "support": {
            "overall": {"rel_lt_0.25_pct": 5.0, "rel_lt_0.15_pct": 1.0,
                        "lower_octave_dominant_pct": 10.0, "subharm_weak_pct": 10.0},
            "per_part": {"1 Lead Melody": {"mid_region_top1_pct": 80.0, "mean_rel": 0.9,
                                           "rel_lt_0.15_pct": 0.0}},
        },
        "harmony": {"mean_cos_nonempty_beats": 0.9, "median_cos_nonempty": 0.9, "empty_beats": 0,
                    "section_mean_cos": {}, "empty_beats_orig_energetic": []},
        "production": {
            "bands": {b: {"diff_dB": 0.0} for b in bands},
            "sections": {s: {"band_diffs_dB": {b: 0.0 for b in bands},
                             "orig_rms_dB": -15.0, "mock_rms_dB": -15.0} for s in secs},
            "loudness": {"loud_env_corr": 0.95, "orig_dyn_range_p95_p5_dB": 10.0,
                         "mock_dyn_range_p95_p5_dB": 10.0},
            "onset": {"full_best_corr": 0.85, "full_best_lag_s": 0.0, "full_corr_lag0": 0.8},
            "stereo": {"orig": {"corr_LR": 0.5, "side_over_mid": 0.3},
                       "mock": {"corr_LR": 0.55, "side_over_mid": 0.25}},
        },
        "worst_windows": [{"w0": 0, "band_mae_dB": 1.0, "rms_diff_dB": 0.0, "band_diffs_dB": [0.0] * 5}],
    }

def status_of(audit, name_sub):
    out = A.build_checks(audit)
    hit = [c for c in out if name_sub in c["name"]]
    assert hit, f"no check matches {name_sub}: {[c['name'] for c in out]}"
    return hit[0]["status"]

cases = []
def add(name, mutate, target, expected):
    a = fake_audit(); mutate(a)
    got = status_of(a, target)
    cases.append({"case": name, "target_check": target, "expected": expected, "got": got, "pass": got == expected})

# baseline: all PASS
base = A.build_checks(fake_audit())
base_fail = [c["name"] for c in base if c["status"] != "PASS"]
cases.append({"case": "baseline_fake_audit", "target_check": "all", "expected": "PASS", "got": "PASS" if not base_fail else f"FAIL:{base_fail}", "pass": not base_fail})

add("measure_ql_wrong", lambda a: a["notation"]["measures"]["P1"].update(ok_6ql=False), "小节结构", "FAIL")
add("drum_mapping_missing", lambda a: a["notation"]["drums"].update(missing_mapping=1), "鼓 MusicXML 键位映射", "FAIL")
add("drum_only_one_display", lambda a: a["notation"]["drums"].update(display_positions={"B4": 1442}), "鼓 MusicXML 键位映射", "FAIL")
add("drum_stack_19_keys", lambda a: a["notation"]["drums"].update(max_keys_per_slot=19, slots_ge5_keys=5), "鼓槽物理合理性", "FAIL")
add("drum_non_kit_key", lambda a: a["notation"]["drums"].update(non_kit_keys={"60": 1}), "鼓键位均在常规鼓组", "WARN")
add("weak_support_20pct", lambda a: a["support"]["overall"].__setitem__("rel_lt_0.25_pct", 20.0), "弱音频证据", "WARN")
add("weak_support_30pct", lambda a: a["support"]["overall"].__setitem__("rel_lt_0.25_pct", 30.0), "弱音频证据", "FAIL")
add("melody_top1_20pct", lambda a: a["support"]["per_part"]["1 Lead Melody"].update(mid_region_top1_pct=20.0), "主旋律音为原曲中音区最强峰", "FAIL")
add("melody_top1_50pct", lambda a: a["support"]["per_part"]["1 Lead Melody"].update(mid_region_top1_pct=50.0), "主旋律音为原曲中音区最强峰", "WARN")
add("melody_doubling_70pct", lambda a: a["notation"]["melody"].update(doubled_same_midi_pct=70.0), "旋律被伴奏同音叠奏", "FAIL")
add("melody_empty_bars_21", lambda a: a["notation"]["melody"].update(empty_bars=21), "旋律空小节数", "FAIL")
add("harmony_cos_0.70", lambda a: a["harmony"].update(mean_cos_nonempty_beats=0.70), "和声逐拍余弦", "WARN")
add("harmony_cos_0.60", lambda a: a["harmony"].update(mean_cos_nonempty_beats=0.60), "和声逐拍余弦", "FAIL")
add("harmony_empty_energetic", lambda a: a["harmony"].update(empty_beats_orig_energetic=[2]), "谱面空白拍对应原曲有声", "FAIL")
add("redundancy_p90_15", lambda a: a["notation"]["simultaneous_pitched_notes"].update(p90=15.0), "声部冗余", "FAIL")
add("redundancy_piano_guitar_960", lambda a: a["notation"]["cross_part_unison"].update(pairs_top=[{"parts": ["3 Piano", "4 Guitar"], "slots": 960}]), "声部冗余", "FAIL")
add("expression_removed", lambda a: a["notation"]["expression_marks"].update(wedge=0, slur=0, pedal=0, articulations=0), "表情/奏法记号", "FAIL")
add("global_band_5dB", lambda a: a["production"]["bands"]["low_30_150"].update(diff_dB=5.0), "全局频带平衡", "WARN")
add("section_band_5dB", lambda a: a["production"]["sections"]["B"]["band_diffs_dB"].update(high_2_6k=5.0), "分段频带平衡", "FAIL")
add("section_rms_3dB", lambda a: a["production"]["sections"]["Intro"].update(mock_rms_dB=-18.0), "分段 RMS", "FAIL")
add("worst_window_7dB", lambda a: a["worst_windows"][0].update(band_mae_dB=7.0), "最差 4 小节窗口", "FAIL")
add("loud_corr_0.80", lambda a: a["production"]["loudness"].update(loud_env_corr=0.80), "响度包络相关", "WARN")
add("onset_0.70", lambda a: a["production"]["onset"].update(full_best_corr=0.70), "onset 包络相关", "WARN")
add("onset_0.60", lambda a: a["production"]["onset"].update(full_best_corr=0.60), "onset 包络相关", "FAIL")
add("stereo_narrow", lambda a: a["production"]["stereo"]["mock"].update(corr_LR=0.80), "立体声宽度", "WARN")

res = {"n_cases": len(cases), "n_pass": sum(1 for c in cases if c["pass"]), "cases": cases}
out = Path(__file__).resolve().parents[2] / "audits"
out.mkdir(parents=True, exist_ok=True)
(out / "audit_gate_unit_tests.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
L = ["# 审计门禁单元测试（变异测试）", "",
     f"- 用例 {res['n_cases']}，通过 {res['n_pass']}，失败 {res['n_cases'] - res['n_pass']}",
     "- 方法：构造全部 PASS 的假审计对象，然后逐个注入目标缺陷，断言对应门禁翻转为预期状态。", "",
     "| 变异用例 | 目标门禁 | 期望 | 实际 | 结果 |", "|---|---|---|---|---|"]
for c in cases:
    L.append(f"| {c['case']} | {c['target_check']} | {c['expected']} | {c['got']} | {'PASS' if c['pass'] else 'FAIL'} |")
(out / "audit_gate_unit_tests.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(f"cases={res['n_cases']} pass={res['n_pass']} fail={res['n_cases'] - res['n_pass']}")
for c in cases:
    if not c["pass"]:
        print("FAILED", c)
