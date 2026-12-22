#!/usr/bin/env python3
"""End-to-end mutation/negative-control tests for audit_score gates (v2, Agent E).

Complements (does not replace) test_audit_checks.py (26 fake-audit unit cases, kept 26/26).
Here we mutate the REAL v11 parsed score and run audit_score's actual functions
(notation_scorecard / note_support_audit / harmony_audit / build_checks) using the frozen
read-only evidence cache (evidence_cache.py) as the audio side. The cache CQT is a frozen slot-level
approximation of audit_score's audio CQT; baseline values here therefore differ slightly from
v11_audit.json (e.g. top1 79.3 vs 69.4) but all baseline gate STATUSES match v11_audit.json.
Production checks are fed with the real v11_audit.json production block so that their values can be
compared exactly and shown to be independent of notation mutations.

Coverage (see reports in agents/eval/audit_gate_v2_tests.*):
  melody shuffle / octave shift / delete high-support notes / single-note octave
  chord root transpose / chord quality flip
  drum section deletion / single-bar deletion / single-hit deletion / over-stack / missing map / non-kit
  low-support noise injection (WARN + FAIL levels)
  melody doubling (unison + redundancy)
  dynamics-only change (notation invariant; Production input unchanged)
  expression removal
  tiny change (no false alarm)
  empty energetic beat
  measure structure break

Run with D:\\Python\\python.exe 10_总谱工程/scripts/flow/test_audit_gate_v2.py
"""
import copy
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
import audit_score as A  # noqa: E402
import evidence_cache as EC  # noqa: E402

V11_XML = ROOT / "10_总谱工程" / "千秋岁_总谱_v11.musicxml"
V11_AUDIT = ROOT / "10_总谱工程" / "audits" / "v11_audit.json"
OUT_DIR = ROOT / "agents" / "eval"

AUDIO = {
    "cqt_slot_max": EC.cqt("cqt_o_max"),
    "orig_beat_chroma": EC.beat_chroma("o"),
    "orig_beat_energy": EC.beat_energy("o"),
}


def load_v11():
    parsed = A.parse_score(V11_XML)
    base_audit = json.loads(V11_AUDIT.read_text(encoding="utf-8"))
    return parsed, base_audit


def run_parsed(parsed, base_audit=None):
    ns = A.notation_scorecard(parsed)
    sup = A.note_support_audit(parsed, AUDIO)
    h = A.harmony_audit(parsed, AUDIO)
    audit = {"notation": ns, "support": sup, "harmony": h}
    if base_audit is not None:
        audit["production"] = base_audit["production"]
        audit["worst_windows"] = base_audit["worst_windows"]
    checks = {c["name"]: c for c in A.build_checks(audit)}
    return ns, sup, h, checks


def find_check(checks, sub):
    for name, c in checks.items():
        if sub in name:
            return name, c
    raise KeyError(f"no check matching {sub!r}")


def status(checks, sub):
    return find_check(checks, sub)[1]["status"]


def value(checks, sub):
    return find_check(checks, sub)[1]["value"]


def scan(parsed):
    ns, sup, h, checks = run_parsed(parsed)
    lead = sup["per_part"].get("1 Lead Melody", {})
    return {
        "top1": lead.get("mid_region_top1_pct"),
        "weak": sup["overall"].get("rel_lt_0.25_pct"),
        "harmony": h.get("mean_cos_nonempty_beats"),
        "doubled": ns["melody"].get("doubled_same_midi_pct"),
        "empty_bars": ns["melody"].get("empty_bars"),
        "p90": ns["simultaneous_pitched_notes"]["p90"],
        "drums_E_slots": (ns.get("drums") or {}).get("section_slots", {}).get("E"),
        "dynamics": ns.get("dynamics_count"),
    }


def check_diff(base_checks, checks):
    return {k: (base_checks[k]["status"], checks[k]["status"], base_checks[k]["value"], checks[k]["value"])
            for k in base_checks
            if k in checks and (base_checks[k]["status"] != checks[k]["status"]
                                or base_checks[k]["value"] != checks[k]["value"])}


# ---------------------------------------------------------------- mutators
def m_shuffle_melody(p):
    q = copy.deepcopy(p)
    mel = [n for n in q["notes"] if n["part"] == "1 Lead Melody" and n["attack"] and n["midi"] is not None]
    rng = random.Random(7)
    perm = [n["midi"] for n in mel]
    rng.shuffle(perm)
    for n, pm in zip(mel, perm):
        n["midi"] = pm
    return q


def m_octave_up_melody(p):
    q = copy.deepcopy(p)
    for n in q["notes"]:
        if n["part"] == "1 Lead Melody" and n["midi"] is not None:
            n["midi"] += 12
    return q


def m_delete_high_support_melody(p, sup_base):
    q = copy.deepcopy(p)
    hi = {(r["slot"], r["midi"]) for r in sup_base["melody_detail"]
          if r.get("top1") or (r.get("rel") or 0) >= 0.8}
    q["notes"] = [n for n in q["notes"]
                  if not (n["part"] == "1 Lead Melody" and (n["global_slot"], n["midi"]) in hi)]
    return q, len(hi)


def m_single_note_octave(p, sup_base):
    """Pick a melody note whose CQT support is high at original pitch and low an octave up."""
    q = copy.deepcopy(p)
    # map detail by (slot,midi)
    detail = {(r["slot"], r["midi"]): r for r in sup_base["melody_detail"]}
    chosen = None
    for n in q["notes"]:
        if n["part"] == "1 Lead Melody" and n["attack"] and n["midi"] is not None:
            r = detail.get((n["global_slot"], n["midi"]))
            if not r or (r.get("rel") or 0) < 0.7:
                continue
            # look at octave-up support in cache
            C = AUDIO["cqt_slot_max"]
            p2 = n["midi"] + 12
            idx2 = p2 - 24
            if not (0 <= idx2 < 96):
                continue
            val2 = float(C[n["global_slot"], idx2])
            denom = float(C[n["global_slot"], 0:36].max() if p2 < 55 else C[n["global_slot"], 36:72].max()) + 1e-9
            if val2 / denom < 0.25:
                chosen = n
                break
    assert chosen is not None, "no suitable melody note found for single-note octave mutation"
    chosen["midi"] += 12
    return q, {"slot": chosen["global_slot"], "old_midi": chosen["midi"] - 12, "new_midi": chosen["midi"]}


def m_chord_root_transpose6(p):
    q = copy.deepcopy(p)
    for n in q["notes"]:
        if n["part"] in ("2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck", "6 Bass") and n["midi"] is not None:
            n["midi"] += 6
    return q


def m_chord_quality_flip(p):
    q = copy.deepcopy(p)
    bass_by_slot = {}
    for n in q["notes"]:
        if n["part"] == "6 Bass" and n["midi"] is not None:
            for s in range(n["global_slot"], n["global_slot"] + max(1, int(round(n["dur_ql"] * 2)))):
                bass_by_slot[s] = n["midi"] % 12
    for n in q["notes"]:
        if n["part"] in ("2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck") and n["midi"] is not None:
            bpc = bass_by_slot.get(n["global_slot"])
            if bpc is None:
                continue
            pc = n["midi"] % 12
            if pc == (bpc + 4) % 12:
                n["midi"] -= 1
            elif pc == (bpc + 3) % 12:
                n["midi"] += 1
    return q


def m_delete_drum_bars(p, a, z):
    q = copy.deepcopy(p)
    q["notes"] = [n for n in q["notes"] if not (n["part"] == "7 Drums" and a <= n["bar"] <= z)]
    return q


def m_delete_one_drum_hit(p, slot=120):
    q = copy.deepcopy(p)
    for i, n in enumerate(q["notes"]):
        if n["part"] == "7 Drums" and n["global_slot"] == slot:
            q["notes"].pop(i)
            break
    return q


def m_noise_inject(p, n_add=150):
    q = copy.deepcopy(p)
    C = EC.cqt()
    added = 0
    for s in range(19 * 12, 68 * 12):
        rels = []
        for pm in range(36, 92):
            denom = C[s, 0:36].max() if pm < 55 else C[s, 36:72].max()
            rels.append((float(C[s, pm - 24] / (denom + 1e-9)), pm))
        rels.sort()
        pm = rels[0][1]
        q["notes"].append({
            "part": "3 Piano", "bar": s // 12, "onset_ql": (s % 12) / 2.0, "dur_ql": 0.5,
            "slot_in_bar": s % 12, "global_slot": s, "grid_err": 0.0, "midi": pm,
            "unp": None, "tie": [], "attack": True, "notehead": "normal", "part_id": "P3",
        })
        added += 1
        if added >= n_add:
            break
    return q, added


def m_melody_doubling_piano(p):
    q = copy.deepcopy(p)
    for n in list(q["notes"]):
        if n["part"] == "1 Lead Melody" and n["attack"] and n["midi"] is not None:
            nn = copy.deepcopy(n)
            nn["part"] = "3 Piano"
            q["notes"].append(nn)
    return q


def m_tiny_change(p):
    q = copy.deepcopy(p)
    for n in q["notes"]:
        if n["part"] == "1 Lead Melody" and n["attack"] and n["midi"] is not None:
            n["dur_ql"] += 0.5
            break
    return q


def m_dynamics_only(p):
    q = copy.deepcopy(p)
    q["dynamics"].append({"part": "1 Lead Melody", "bar": 52, "pos_ql": 0.0, "type": "fff"})
    q["marks"]["dynamics_direction"] += 1
    return q


def m_expression_removed(p):
    q = copy.deepcopy(p)
    q["marks"]["wedge"] = q["marks"]["slur"] = q["marks"]["pedal"] = q["marks"]["articulations"] = 0
    return q


def m_empty_energetic_beat(p, beat=208):
    q = copy.deepcopy(p)
    s0, s1 = beat * 3, beat * 3 + 3
    q["notes"] = [n for n in q["notes"]
                  if n["midi"] is None or not (s0 <= n["global_slot"] < s1)]
    return q


def m_measure_broken(p):
    q = copy.deepcopy(p)
    for m in q["measures"]:
        if m["part"] == "2 Strings" and m["bar"] == 5:
            m["ql"] = 5.5
            break
    return q


def m_drum_mapping_missing(p):
    q = copy.deepcopy(p)
    cnt = 0
    for n in q["notes"]:
        if n["part"] == "7 Drums" and n["unp"] is not None and n["unp"].get("midi_unpitched") is not None:
            n["unp"]["midi_unpitched"] = None
            cnt += 1
            if cnt >= 3:
                break
    return q


def m_drum_overstack(p, slot=108):
    q = copy.deepcopy(p)
    for i, n in enumerate(q["notes"]):
        if n["part"] == "7 Drums" and n["global_slot"] == slot and n["unp"] is not None:
            q["notes"].pop(i)
            break
    keys = [36, 38, 42, 46, 49, 51, 54]
    for k in keys:
        q["notes"].append({
            "part": "7 Drums", "bar": slot // 12, "onset_ql": (slot % 12) / 2.0, "dur_ql": 0.5,
            "slot_in_bar": slot % 12, "global_slot": slot, "grid_err": 0.0, "midi": None,
            "unp": {"display": "C5", "inst_id": f"PDRUMS-I{k + 1}", "name": "drum",
                    "midi_unpitched": k + 1, "channel": 10},
            "tie": [], "attack": True, "notehead": "normal", "part_id": "PDRUMS",
        })
    return q


def m_drum_nonkit(p, slot=108):
    q = copy.deepcopy(p)
    for n in q["notes"]:
        if n["part"] == "7 Drums" and n["global_slot"] == slot and n["unp"] is not None:
            n["unp"]["midi_unpitched"] = 61  # GM 60 = Hi Bongo (non-kit)
            break
    return q


def main():
    parsed, base_audit = load_v11()
    base_ns, base_sup, base_h, base_checks = run_parsed(parsed, base_audit)
    base_scan = scan(parsed)

    cases = []

    def add_case(name, ok, target, expected, got, note=""):
        cases.append({"case": name, "target_check": target, "expected": expected,
                      "got": got, "pass": bool(ok), "note": note})

    # 0. baseline: original 19 gate statuses match v11_audit.json; new drum-density gate PASS
    orig_status = {c["name"]: c["status"] for c in base_audit["checks"]}
    mism = []
    for name, st in orig_status.items():
        if name not in base_checks or base_checks[name]["status"] != st:
            mism.append((name, st, base_checks.get(name, {}).get("status")))
    add_case("baseline_statuses_match_v11_audit", not mism, "original 19 gates", "identical statuses",
             "identical" if not mism else mism)
    new_gate_name, new_gate = find_check(base_checks, "鼓分段落活跃槽密度")
    add_case("baseline_new_drum_density_gate_PASS", new_gate["status"] == "PASS", new_gate_name,
             "PASS", new_gate["status"], str(new_gate["value"]))
    # production block of v11_audit.json must be reproduced exactly (independent of notation/EC cache)
    prod_names = [c["name"] for c in base_audit["checks"] if c["name"].startswith(("全局频带", "分段频带", "分段 RMS", "最差 4 小节", "响度包络", "onset", "立体声"))]
    prod_diff = [(n, [c for c in base_audit["checks"] if c["name"] == n][0]["value"], base_checks[n]["value"])
                 for n in prod_names if base_checks[n]["status"] != [c for c in base_audit["checks"] if c["name"] == n][0]["status"]
                 or base_checks[n]["value"] != [c for c in base_audit["checks"] if c["name"] == n][0]["value"]]
    add_case("production_checks_reproduce_v11", not prod_diff, "7 production gates", "identical",
             "identical" if not prod_diff else prod_diff, f"{len(prod_names)} checks")

    # 1. melody shuffle -> top1 FAIL
    ns, sup, h, ch = run_parsed(m_shuffle_melody(parsed), base_audit)
    add_case("melody_shuffle", status(ch, "主旋律音为原曲中音区最强峰") == "FAIL",
             "主旋律 top1", "FAIL", status(ch, "主旋律音为原曲中音区最强峰"),
             f"top1 {base_sup['per_part']['1 Lead Melody']['mid_region_top1_pct']} -> {sup['per_part']['1 Lead Melody']['mid_region_top1_pct']}")

    # 2. melody octave +12 -> top1 FAIL
    ns, sup, h, ch = run_parsed(m_octave_up_melody(parsed), base_audit)
    add_case("melody_octave_up_12", status(ch, "主旋律音为原曲中音区最强峰") == "FAIL",
             "主旋律 top1", "FAIL", status(ch, "主旋律音为原曲中音区最强峰"),
             f"top1 {base_sup['per_part']['1 Lead Melody']['mid_region_top1_pct']} -> {sup['per_part']['1 Lead Melody']['mid_region_top1_pct']}")

    # 3. delete high-support melody notes -> top1 + empty bars FAIL
    q, n_hi = m_delete_high_support_melody(parsed, base_sup)
    ns, sup, h, ch = run_parsed(q, base_audit)
    ok = status(ch, "主旋律音为原曲中音区最强峰") == "FAIL" and status(ch, "旋律空小节数") == "FAIL"
    add_case("melody_delete_high_support", ok, "主旋律 top1 + 旋律空小节数", "FAIL / FAIL",
             f"{status(ch, '主旋律音为原曲中音区最强峰')} / {status(ch, '旋律空小节数')}",
             f"removed {n_hi} high-support notes; top1 -> {sup['per_part']['1 Lead Melody'].get('mid_region_top1_pct')}")

    # 4. single-note octave: target note support drops; no gate status change (no false alarm)
    q, info = m_single_note_octave(parsed, base_sup)
    ns, sup, h, ch = run_parsed(q, base_audit)
    rec = next((r for r in sup["melody_detail"] if r["slot"] == info["slot"] and r["midi"] == info["new_midi"]), None)
    old_rec = next((r for r in base_sup["melody_detail"] if r["slot"] == info["slot"] and r["midi"] == info["old_midi"]), None)
    diff = check_diff(base_checks, ch)
    ok = (rec is not None and old_rec is not None
          and (rec.get("rel") or 0) < (old_rec.get("rel") or 0) - 0.05
          and not any(b != c for b, c, _, _ in diff.values()))
    add_case("single_note_octave_targeted_no_false_alarm", ok, "逐音 CQT 支撑（单音）+ 无门禁状态翻转",
             "rel drops; no status change",
             f"rel {old_rec.get('rel') if old_rec else None}->{rec.get('rel') if rec else None}; diff={diff}",
             f"slot {info['slot']} midi {info['old_midi']}->{info['new_midi']}")

    # 5. chord root transpose +6 -> harmony FAIL
    ns, sup, h, ch = run_parsed(m_chord_root_transpose6(parsed), base_audit)
    add_case("chord_root_transpose6", status(ch, "和声逐拍余弦") == "FAIL",
             "和声逐拍余弦", "FAIL", status(ch, "和声逐拍余弦"),
             f"harmony {base_h['mean_cos_nonempty_beats']} -> {h['mean_cos_nonempty_beats']}")

    # 6. chord quality flip (major<->minor thirds) -> harmony value drops, weak gate WARN
    ns, sup, h, ch = run_parsed(m_chord_quality_flip(parsed), base_audit)
    drop = base_h["mean_cos_nonempty_beats"] - h["mean_cos_nonempty_beats"]
    ok = drop >= 0.01 and status(ch, "有音高音符弱音频证据") == "WARN"
    add_case("chord_quality_flip", ok, "和声逐拍余弦 + 弱音频证据", "harmony ↓≥0.01 & weak=WARN",
             f"harmony -{round(drop, 3)}; weak={status(ch, '有音高音符弱音频证据')}",
             f"{base_h['mean_cos_nonempty_beats']} -> {h['mean_cos_nonempty_beats']}")

    # 7. delete drums bars 52-59 (golden E segment) -> new drum density gate FAIL; E slots drop sharply
    ns, sup, h, ch = run_parsed(m_delete_drum_bars(parsed, 52, 59), base_audit)
    base_e = base_ns["drums"]["section_slots"]["E"]
    got_e = ns["drums"]["section_slots"]["E"]
    ok = status(ch, "鼓分段落活跃槽密度") == "FAIL" and got_e < base_e * 0.6
    add_case("delete_drum_segment_bars52_59", ok, "鼓分段落活跃槽密度（新门禁）", "FAIL; E slots drops ≥40%",
             f"{status(ch, '鼓分段落活跃槽密度')}; E slots {base_e}->{got_e}")

    # 7b. negative controls: delete one bar / one hit -> new gate PASS, no status flips
    q_bar = m_delete_drum_bars(parsed, 55, 55)
    ns, sup, h, ch = run_parsed(q_bar, base_audit)
    diff = check_diff(base_checks, ch)
    add_case("delete_one_drum_bar_no_false_alarm", status(ch, "鼓分段落活跃槽密度") == "PASS" and not diff,
             "鼓分段落活跃槽密度", "PASS; no status change",
             f"{status(ch, '鼓分段落活跃槽密度')}; diff={diff}")
    q_hit = m_delete_one_drum_hit(parsed, 120)
    ns, sup, h, ch = run_parsed(q_hit, base_audit)
    diff = check_diff(base_checks, ch)
    add_case("delete_one_drum_hit_no_false_alarm", status(ch, "鼓分段落活跃槽密度") == "PASS" and not diff,
             "鼓分段落活跃槽密度", "PASS; no status change",
             f"{status(ch, '鼓分段落活跃槽密度')}; diff={diff}")

    # 8. low-support noise injection: 150 -> WARN, 500 -> FAIL
    q150, n150 = m_noise_inject(parsed, 150)
    ns, sup, h, ch = run_parsed(q150, base_audit)
    add_case("noise_inject_150_weak_WARN", status(ch, "有音高音符弱音频证据") == "WARN",
             "有音高音符弱音频证据", "WARN", status(ch, "有音高音符弱音频证据"),
             f"weak {base_sup['overall']['rel_lt_0.25_pct']} -> {sup['overall']['rel_lt_0.25_pct']} (+{n150} notes)")
    q500, n500 = m_noise_inject(parsed, 500)
    ns, sup, h, ch = run_parsed(q500, base_audit)
    add_case("noise_inject_500_weak_FAIL", status(ch, "有音高音符弱音频证据") == "FAIL",
             "有音高音符弱音频证据", "FAIL", status(ch, "有音高音符弱音频证据"),
             f"weak {base_sup['overall']['rel_lt_0.25_pct']} -> {sup['overall']['rel_lt_0.25_pct']} (+{n500} notes)")

    # 9. melody doubling into Piano -> doubling gate FAIL + redundancy p90 FAIL
    ns, sup, h, ch = run_parsed(m_melody_doubling_piano(parsed), base_audit)
    ok = status(ch, "旋律被伴奏同音叠奏") == "FAIL" and status(ch, "声部冗余") == "FAIL"
    add_case("melody_doubling_piano", ok, "旋律被伴奏同音叠奏 + 声部冗余", "FAIL / FAIL",
             f"{status(ch, '旋律被伴奏同音叠奏')} / {status(ch, '声部冗余')}",
             f"doubled {ns['melody']['doubled_same_midi_pct']}% p90={ns['simultaneous_pitched_notes']['p90']}")

    # 10. dynamics only: pitch/notation gate values identical; dynamics count changes
    ns, sup, h, ch = run_parsed(m_dynamics_only(parsed), base_audit)
    diff = check_diff(base_checks, ch)
    ok = not diff and ns["dynamics_count"] == base_ns["dynamics_count"] + 1
    add_case("dynamics_only_notation_invariant", ok, "all notation gates", "no status/value change; dynamics +1",
             f"diff={diff}; dynamics {base_ns['dynamics_count']}->{ns['dynamics_count']}",
             "production block passed to build_checks is unchanged; actual loudness effect requires render")

    # 11. expression marks removed -> expression gate FAIL
    ns, sup, h, ch = run_parsed(m_expression_removed(parsed), base_audit)
    add_case("expression_removed", status(ch, "表情/奏法记号") == "FAIL",
             "表情/奏法记号", "FAIL", status(ch, "表情/奏法记号"))

    # 12. tiny change -> no gate status/value change (no false alarm)
    ns, sup, h, ch = run_parsed(m_tiny_change(parsed), base_audit)
    diff = check_diff(base_checks, ch)
    add_case("tiny_change_no_false_alarm", not diff, "all gates", "no status/value change", f"diff={diff}")

    # 13. empty energetic beat -> gate FAIL
    ns, sup, h, ch = run_parsed(m_empty_energetic_beat(parsed, 208), base_audit)
    add_case("empty_energetic_beat", status(ch, "谱面空白拍对应原曲有声") == "FAIL",
             "谱面空白拍对应原曲有声", "FAIL", status(ch, "谱面空白拍对应原曲有声"),
             f"energetic_empty={h.get('empty_beats_orig_energetic')[:5]}")

    # 14. broken measure -> structure gate FAIL
    ns, sup, h, ch = run_parsed(m_measure_broken(parsed), base_audit)
    add_case("measure_ql_broken", status(ch, "小节结构") == "FAIL",
             "小节结构", "FAIL", status(ch, "小节结构"))

    # 15. drum mapping missing / overstack / non-kit
    ns, sup, h, ch = run_parsed(m_drum_mapping_missing(parsed), base_audit)
    add_case("drum_mapping_missing", status(ch, "鼓 MusicXML 键位映射") == "FAIL",
             "鼓 MusicXML 键位映射", "FAIL", status(ch, "鼓 MusicXML 键位映射"))
    ns, sup, h, ch = run_parsed(m_drum_overstack(parsed), base_audit)
    add_case("drum_overstack_7_keys", status(ch, "鼓槽物理合理性") == "FAIL",
             "鼓槽物理合理性", "FAIL", status(ch, "鼓槽物理合理性"),
             str(value(ch, "鼓槽物理合理性")))
    ns, sup, h, ch = run_parsed(m_drum_nonkit(parsed), base_audit)
    add_case("drum_nonkit_key", status(ch, "鼓键位均在常规鼓组") == "WARN",
             "鼓键位均在常规鼓组", "WARN", status(ch, "鼓键位均在常规鼓组"))

    # 16. pitch mutations must not change Production gate results (same production block input)
    ns, sup, h, ch = run_parsed(m_shuffle_melody(parsed), base_audit)
    prod_diff2 = [(n, base_checks[n]["value"], ch[n]["value"]) for n in prod_names
                  if base_checks[n]["value"] != ch[n]["value"] or base_checks[n]["status"] != ch[n]["status"]]
    add_case("production_independent_of_pitch_mutation", not prod_diff2, "7 production gates", "identical",
             "identical" if not prod_diff2 else prod_diff2)

    # coverage summary: every non-production gate name has >=1 mutation flipping it away from baseline PASS/WARN expectation
    gate_cases = {}
    for c in cases:
        gate_cases.setdefault(c["target_check"], []).append(c["case"])
    triggered = set()
    for c in cases:
        if c["pass"] and c["case"] not in ("baseline_statuses_match_v11_audit",) and "no_false_alarm" not in c["case"]:
            triggered.add(c["target_check"])

    n_pass = sum(1 for c in cases if c["pass"])
    res = {"n_cases": len(cases), "n_pass": n_pass, "n_fail": len(cases) - n_pass,
           "baseline_scan": base_scan, "cases": cases,
           "note": "EC slot-cache CQT is a frozen approximation of audit_score's audio CQT; baseline support values "
                   "differ slightly from v11_audit.json (top1 79.3 vs 69.4) but statuses match. Production checks use "
                   "the real v11_audit.json production block."}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "audit_gate_v2_tests.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["# 审计门禁端到端变异/负对照测试 v2（Agent E）", "",
         f"- 用例 {res['n_cases']}，通过 {res['n_pass']}，失败 {res['n_fail']}",
         "- 方法：在真实 v11 解析谱面上注入缺陷，运行 `audit_score` 真函数（notation_scorecard / note_support_audit / harmony_audit / build_checks），",
         "  音频侧用只读 `evidence_cache` 槽级缓存；Production 门禁喂入 v11_audit.json 真实 production 块。",
         "- 新门禁：`鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁）`（见 audit_changelog.md）。", "",
         "| 用例 | 目标 | 期望 | 实际 | 结果 | 备注 |", "|---|---|---|---|---|---|"]
    for c in cases:
        L.append(f"| {c['case']} | {c['target_check']} | {c['expected']} | {c['got']} | {'PASS' if c['pass'] else 'FAIL'} | {c['note'][:160]} |")
    (OUT_DIR / "audit_gate_v2_tests.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"v2 cases={res['n_cases']} pass={res['n_pass']} fail={res['n_fail']}")
    for c in cases:
        if not c["pass"]:
            print("FAILED", c["case"], "| expected", c["expected"], "| got", c["got"], "|", c["note"])
    return 0 if res["n_fail"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
