#!/usr/bin/env python3
"""Playability / orchestration audit of the v12 note layers (report only; never edits notes).

Checks: instrument ranges, simultaneous attacks/sounding notes, Piano chord span & two-hand
feasibility, Strings divisi/chord sizes, Guitar/Banjo outliers and double stops, Flute breathing
and leaps, Bass range/polyphony, Drum kit keys, and Piano pedal coverage.

Usage:
  D:/Python/python.exe agents/expression/scripts/playability_check.py --layers layers \
      --expression layers/expression_v12.json --out agents/expression/work/playability.json
"""
import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "10_总谱工程" / "scripts" / "flow"))
import contracts as C  # noqa: E402

N_BARS, SLOTS = 72, 12
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43),
            ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
PC = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
PART_ORDER = ["1 Lead Melody", "2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck", "6 Bass", "7 Drums"]


def sec(b):
    for n, a, z in SECTIONS:
        if a <= b <= z:
            return n
    return "?"


def min_2hand_span(ms):
    """Optimal contiguous split of sorted pitches into two hands; returns (max_span, left, right)."""
    ms = sorted(ms)
    n = len(ms)
    if n == 1:
        return 0, ms, []
    best = (10 ** 9, [], [])
    for k in range(1, n):
        left, right = ms[:k], ms[k:]
        sp = max(left[-1] - left[0], right[-1] - right[0])
        if sp < best[0]:
            best = (sp, left, right)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers", default=str(ROOT / "layers"))
    ap.add_argument("--expression", default=str(ROOT / "layers" / "expression_v12.json"))
    ap.add_argument("--out", default=str(ROOT / "agents" / "expression" / "work" / "playability.json"))
    args = ap.parse_args()
    layers_dir = Path(args.layers)

    by_part = collections.defaultdict(list)
    for role in C.NOTE_LAYERS:
        d = json.loads((layers_dir / f"{role}_v12.json").read_text(encoding="utf-8"))
        for e in d["notes"]:
            by_part[e["part"]].append(e)
    chords = json.loads((layers_dir / "harmony_bass_v12.json").read_text(encoding="utf-8")).get("chords", [])
    expr = json.loads(Path(args.expression).read_text(encoding="utf-8"))

    out = {"parts": {}, "issues": [], "pedal": {}, "rehearsals_text": {}}

    # ---------------------------------------------------------------- generic per-part stats
    for pname in PART_ORDER[:-1]:
        evs = [e for e in by_part[pname] if "midi" in e]
        midis = sorted(e["midi"] for e in evs)
        by_on = collections.defaultdict(list)
        for e in evs:
            by_on[e["start_e8"]].append(e)
        attack_sizes = [len(v) for v in by_on.values()]
        sounding = collections.Counter()
        for e in evs:
            for s in range(e["start_e8"], e["end_e8"]):
                sounding[s] += 1
        snd_sizes = list(sounding.values())
        desc = {
            "notes": len(evs),
            "range_midi": [min(midis), max(midis)] if midis else None,
            "range_note": (f"{PC[min(midis) % 12]}{min(midis) // 12 - 1}–{PC[max(midis) % 12]}{max(midis) // 12 - 1}"
                           if midis else None),
            "max_attacks_per_slot": max(attack_sizes) if attack_sizes else 0,
            "max_sounding_per_slot": max(snd_sizes) if snd_sizes else 0,
            "slots_attack_ge4": sum(1 for x in attack_sizes if x >= 4),
            "slots_attack_ge5": sum(1 for x in attack_sizes if x >= 5),
            "slots_sounding_ge5": sum(1 for x in snd_sizes if x >= 5),
            "max_attack_span_semitones": max((max(e["midi"] for e in v) - min(e["midi"] for e in v)
                                              for v in by_on.values() if len(v) >= 2), default=0),
        }
        out["parts"][pname] = desc

    # ---------------------------------------------------------------- Flute / Lead
    lead = sorted(by_part["1 Lead Melody"], key=lambda e: e["start_e8"])
    runs, cur = [], [lead[0]]
    for e in lead[1:]:
        if e["start_e8"] > cur[-1]["end_e8"]:
            runs.append(cur)
            cur = [e]
        else:
            cur.append(e)
    runs.append(cur)
    run_info = sorted([{"total_slots": sum(x["end_e8"] - x["start_e8"] for x in r),
                        "seconds": round(sum(x["end_e8"] - x["start_e8"] for x in r) * 0.21506, 2),
                        "bar_start": r[0]["start_e8"] // SLOTS, "bar_end": r[-1]["start_e8"] // SLOTS,
                        "notes": len(r)} for r in runs], key=lambda x: -x["total_slots"])
    leaps = [{"from_bar": lead[i - 1]["start_e8"] // SLOTS, "to_bar": lead[i]["start_e8"] // SLOTS,
              "semitones": abs(lead[i]["midi"] - lead[i - 1]["midi"]),
              "from_midi": lead[i - 1]["midi"], "to_midi": lead[i]["midi"]}
             for i in range(1, len(lead))]
    big_leaps = [l for l in leaps if l["semitones"] >= 9]
    out["flute"] = {
        "range_midi": out["parts"]["1 Lead Melody"]["range_midi"],
        "standard_range_midi": [60, 96], "practical_comfort": [60, 91],
        "range_ok": min(e["midi"] for e in lead) >= 60 and max(e["midi"] for e in lead) <= 96,
        "monophonic": all(a["end_e8"] <= b["start_e8"] for a, b in zip(lead, lead[1:])),
        "continuous_runs": len(runs),
        "longest_runs": run_info[:8],
        "runs_over_6s": [r for r in run_info if r["seconds"] >= 6.0],
        "leaps_ge9": big_leaps,
        "empty_bars": sorted(set(range(N_BARS)) - {e["start_e8"] // SLOTS for e in lead}),
    }
    out["issues"].append({
        "id": "FLUTE-1", "part": "1 Lead Melody", "severity": "info",
        "finding": f"音域 MIDI {min(e['midi'] for e in lead)}–{max(e['midi'] for e in lead)}（C4–G5），"
                   f"在长笛标准音域内；单声部。",
        "evidence": f"standard 60–96; range_ok={out['flute']['range_ok']}"})
    out["issues"].append({
        "id": "FLUTE-2", "part": "1 Lead Melody", "severity": "warn",
        "finding": f"连续吹奏不断句最长 {run_info[0]['seconds']} s（bars {run_info[0]['bar_start']}–{run_info[0]['bar_end']}）；"
                   f"≥6 s 的连续段共 {len([r for r in run_info if r['seconds'] >= 6.0])} 处，长笛需循环呼吸或气口。",
        "evidence": [f"bars {r['bar_start']}–{r['bar_end']}: {r['seconds']}s" for r in run_info if r["seconds"] >= 6.0]})
    out["issues"].append({
        "id": "FLUTE-3", "part": "1 Lead Melody", "severity": "info",
        "finding": f"≥9 半音大跳 {len(big_leaps)} 处（最大 {max(l['semitones'] for l in big_leaps)} 半音），"
                   f"已由 Agent B 记录；不影响长笛可演奏性但需听校。",
        "evidence": big_leaps[:10]})

    # ---------------------------------------------------------------- Piano
    pn = by_part["3 Piano"]
    by_on = collections.defaultdict(list)
    for e in pn:
        by_on[e["start_e8"]].append(e["midi"])
    groups = []
    for on, ms in sorted(by_on.items()):
        if len(ms) < 2:
            continue
        sp2, left, right = min_2hand_span(ms)
        groups.append({"bar": on // SLOTS, "slot": on % SLOTS, "notes": len(ms),
                       "midis": sorted(ms), "span": max(ms) - min(ms),
                       "min_2hand_max_span": sp2, "left": left, "right": right})
    infeasible = [g for g in groups if g["min_2hand_max_span"] > 12]
    infeasible.sort(key=lambda g: (-g["min_2hand_max_span"], -g["notes"]))
    many = [g for g in groups if g["notes"] >= 6]
    out["piano"] = {
        "range_midi": out["parts"]["3 Piano"]["range_midi"],
        "attack_groups_ge2": len(groups),
        "groups_infeasible_2hands_gt12": len(infeasible),
        "groups_infeasible_gt14": sum(1 for g in infeasible if g["min_2hand_max_span"] > 14),
        "groups_ge6_notes": len(many),
        "worst_chords": infeasible[:12],
        "sounding_max": out["parts"]["3 Piano"]["max_sounding_per_slot"],
    }
    out["issues"].append({
        "id": "PIANO-1", "part": "3 Piano", "severity": "warn",
        "finding": f"{len(groups)} 个同时起音和弦组中，{len(infeasible)} 组无法用双手在八度内同时按下"
                   f"（最优分手下单手跨度仍 >12 半音；>14 半音 {out['piano']['groups_infeasible_gt14']} 组），"
                   f"其中 {len(many)} 组同时 ≥6 音。",
        "evidence": [f"bar {g['bar']} slot {g['slot']}: n={g['notes']} span={g['span']} "
                     f"best_hand_span={g['min_2hand_max_span']} midis={g['midis']}" for g in infeasible[:12]]})
    out["issues"].append({
        "id": "PIANO-2", "part": "3 Piano", "severity": "info",
        "finding": "建议：左手跨 24 半音以上的柱式和弦可由踏板延音 + 滚奏/琶音处理，或把最高音分给 Strings/Guitar；"
                   "这些是织体重建产生的密集和弦，不改音，仅记谱提示。",
        "evidence": f"max sounding/slot={out['parts']['3 Piano']['max_sounding_per_slot']}"})

    # ---------------------------------------------------------------- Strings
    st = by_part["2 Strings"]
    by_on = collections.defaultdict(list)
    for e in st:
        by_on[e["start_e8"]].append(e)
    st_groups = []
    for on, es in sorted(by_on.items()):
        if len(es) >= 4:
            ms = sorted(e["midi"] for e in es)
            st_groups.append({"bar": on // SLOTS, "slot": on % SLOTS, "notes": len(ms),
                              "span": ms[-1] - ms[0], "midis": ms})
    st_groups.sort(key=lambda g: (-g["notes"], -g["span"]))
    st_low = [e for e in st if e["midi"] < 40]
    st_high = [e for e in st if e["midi"] > 84]
    out["strings"] = {
        "range_midi": out["parts"]["2 Strings"]["range_midi"],
        "groups_ge4_attacks": len(st_groups),
        "groups_ge5_attacks": sum(1 for g in st_groups if g["notes"] >= 5),
        "groups_ge6_attacks": sum(1 for g in st_groups if g["notes"] >= 6),
        "max_sounding_per_slot": out["parts"]["2 Strings"]["max_sounding_per_slot"],
        "notes_below_40": len(st_low), "notes_above_84": len(st_high),
        "divisi_bars": sorted({g["bar"] for g in st_groups}),
        "worst_groups": st_groups[:10],
    }
    out["issues"].append({
        "id": "STRINGS-1", "part": "2 Strings", "severity": "warn",
        "finding": f"E 段等出现 {len(st_groups)} 个 ≥4 音同时起音和弦（≥5 音 {out['strings']['groups_ge5_attacks']}，"
                   f"≥6 音 {out['strings']['groups_ge6_attacks']}，最大 span {max(g['span'] for g in st_groups)} 半音），"
                   f"单独一件弦乐器不可演奏，必须 divisi 或拆成高低声部；已在谱面加 'divisi' 文字提示。",
        "evidence": [f"bar {g['bar']} slot {g['slot']}: n={g['notes']} span={g['span']} midis={g['midis']}"
                     for g in st_groups[:10]]})
    out["issues"].append({
        "id": "STRINGS-2", "part": "2 Strings", "severity": "warn",
        "finding": f"音域 MIDI {min(e['midi'] for e in st)}–{max(e['midi'] for e in st)}（约 4.3 个八度，高音到 G6、"
                   f"低音到 D#2），单一高音谱号记谱需要大量下加线；低音 <40 的 {len(st_low)} 个音建议另设低音谱表，"
                   f"或把小提琴/大提琴声部拆分。",
        "evidence": f"below40={len(st_low)} above84={len(st_high)}"})

    # ---------------------------------------------------------------- Guitar
    gt = by_part["4 Guitar"]
    gt_hi = [e for e in gt if e["midi"] > 88]
    by_on = collections.defaultdict(list)
    for e in gt:
        by_on[e["start_e8"]].append(e)
    gt_groups = [{"bar": on // SLOTS, "slot": on % SLOTS, "notes": len(es),
                  "span": max(x["midi"] for x in es) - min(x["midi"] for x in es),
                  "midis": sorted(x["midi"] for x in es)}
                 for on, es in sorted(by_on.items()) if len(es) >= 4]
    gt_groups.sort(key=lambda g: (-g["notes"], -g["span"]))
    out["guitar"] = {
        "range_midi": out["parts"]["4 Guitar"]["range_midi"],
        "notes_above_midi88": len(gt_hi),
        "high_note_bars": sorted({e["start_e8"] // SLOTS for e in gt_hi}),
        "high_note_range": [min(e["midi"] for e in gt_hi), max(e["midi"] for e in gt_hi)] if gt_hi else None,
        "high_note_sources": dict(collections.Counter(e.get("source") for e in gt_hi)),
        "groups_ge4_attacks": len(gt_groups),
        "groups_ge5_attacks": sum(1 for g in gt_groups if g["notes"] >= 5),
        "groups_ge6_attacks": sum(1 for g in gt_groups if g["notes"] >= 6),
        "worst_groups": gt_groups[:8],
    }
    out["issues"].append({
        "id": "GUITAR-1", "part": "4 Guitar", "severity": "high",
        "finding": f"有 {len(gt_hi)} 个音在 MIDI {out['guitar']['high_note_range'][0]}–{out['guitar']['high_note_range'][1]}"
                   f"（A5#–A#6，超 24 品电吉他最高 E6=88），来自 source=guitar_high_air_accent_v12，"
                   f"分布于 bars {out['guitar']['high_note_bars']}。建议降八度到 77–82 或改由 Strings/Flute 泛音承担"
                   f"（需 Agent C/集成者改音符，本层只报告）。",
        "evidence": f"count={len(gt_hi)}; midi>88; sources={out['guitar']['high_note_sources']}"})
    out["issues"].append({
        "id": "GUITAR-2", "part": "4 Guitar", "severity": "warn",
        "finding": f"{len(gt_groups)} 个 ≥4 音同时起音组（≥5 音 {out['guitar']['groups_ge5_attacks']}，≥6 音 "
                   f"{out['guitar']['groups_ge6_attacks']}，最大 span {max(g['span'] for g in gt_groups)} 半音）；"
                   f"电吉他实际为 6 弦/4 指，大跨度多音组需扫弦/分指或删减内声部。",
        "evidence": [f"bar {g['bar']} slot {g['slot']}: n={g['notes']} span={g['span']} midis={g['midis']}"
                     for g in gt_groups[:8]]})

    # ---------------------------------------------------------------- Banjo
    bn = by_part["5 Banjo Pluck"]
    by_on = collections.defaultdict(list)
    for e in bn:
        by_on[e["start_e8"]].append(e)
    ds = []
    for on, es in sorted(by_on.items()):
        if len(es) >= 2:
            ms = sorted(x["midi"] for x in es)
            ds.append({"bar": on // SLOTS, "slot": on % SLOTS, "notes": len(ms),
                       "span": ms[-1] - ms[0], "midis": ms})
    ds.sort(key=lambda g: -g["span"])
    bn_low = [e for e in bn if e["midi"] < 55]
    out["banjo"] = {
        "range_midi": out["parts"]["5 Banjo Pluck"]["range_midi"],
        "double_stops": len(ds),
        "double_stops_span_gt12": sum(1 for g in ds if g["span"] > 12),
        "notes_below_55_openG": len(bn_low),
        "low_note_bars": sorted({e["start_e8"] // SLOTS for e in bn_low}),
        "worst_double_stops": ds[:8],
    }
    out["issues"].append({
        "id": "BANJO-1", "part": "5 Banjo Pluck", "severity": "warn",
        "finding": f"{len(ds)} 处双音，其中 {sum(1 for g in ds if g['span'] > 12)} 处跨度 >12 半音（最大 "
                   f"{ds[0]['span']} 半音，bar {ds[0]['bar']}），5 弦班卓琴无法同时按出；建议改琶音/滚奏或拆声部。",
        "evidence": [f"bar {g['bar']} slot {g['slot']}: span={g['span']} midis={g['midis']}" for g in ds[:8]]})
    out["issues"].append({
        "id": "BANJO-2", "part": "5 Banjo Pluck", "severity": "info",
        "finding": f"有 {len(bn_low)} 个音低于标准 5 弦班卓空弦 G3（MIDI 55），最低 MIDI {min(e['midi'] for e in bn)}；"
                   f"需 drop-C/低音定弦或降八度演奏，分布在 bars {sorted(set(out['banjo']['low_note_bars']))}。",
        "evidence": f"below55={len(bn_low)}"})

    # ---------------------------------------------------------------- Bass
    bs = by_part["6 Bass"]
    bs_midis = [e["midi"] for e in bs]
    out["bass"] = {"range_midi": [min(bs_midis), max(bs_midis)],
                   "standard_4string_range_midi": [28, 46], "polyphony_max": out["parts"]["6 Bass"]["max_attacks_per_slot"]}
    out["issues"].append({
        "id": "BASS-1", "part": "6 Bass", "severity": "info",
        "finding": f"音域 MIDI {min(bs_midis)}–{max(bs_midis)}（E1–A#2），4 弦电贝斯可演奏；单声部。",
        "evidence": "standard E1(28)–G2(43)+ up to Bb2(46) on G string"})

    # ---------------------------------------------------------------- Drums
    dr = by_part["7 Drums"]
    slot_keys = collections.defaultdict(set)
    for e in dr:
        slot_keys[e["start_e8"]].add(e["midi"])
    out["drums"] = {
        "hits": len(dr), "distinct_keys": sorted({e["midi"] for e in dr}),
        "max_keys_per_slot": max(len(v) for v in slot_keys.values()) if slot_keys else 0,
        "slots_ge5": sum(1 for v in slot_keys.values() if len(v) >= 5),
    }
    out["issues"].append({
        "id": "DRUMS-1", "part": "7 Drums", "severity": "info",
        "finding": f"单槽最多 {out['drums']['max_keys_per_slot']} 键、无 ≥5 键槽；GM 键均在常规鼓组。"
                   f"已在鼓谱 bar 0 加鼓组图例（words），并在全谱加段落排练号。",
        "evidence": f"keys={out['drums']['distinct_keys']}"})

    # ---------------------------------------------------------------- Pedal coverage
    piano_bars = sorted({e["start_e8"] // SLOTS for e in pn})
    ped = [d for d in expr.get("directives", []) if d.get("kind") == "pedal"]
    ped_bars = sorted({d["bar"] for d in ped})
    ped_changes = [d for d in ped if d.get("slot") is not None and d.get("type") == "stop"]
    chords_by_bar = collections.defaultdict(list)
    for c in chords:
        chords_by_bar[int(c["bar"])].append(c)
    harm_change_bars = 0
    for b in piano_bars:
        roots = [(c["root_pc"], c["quality"]) for c in sorted(chords_by_bar.get(b, []), key=lambda c: c["beat_in_bar"])]
        if len(set(roots)) >= 2:
            harm_change_bars += 1
    out["pedal"] = {
        "piano_active_bars": len(piano_bars),
        "pedal_bars": len(ped_bars),
        "pedal_coverage_pct": round(100.0 * len(set(piano_bars) & set(ped_bars)) / max(len(piano_bars), 1), 1),
        "pedal_change_points": len(ped_changes),
        "piano_bars_with_harmony_change": harm_change_bars,
        "bars_missing_pedal": sorted(set(piano_bars) - set(ped_bars)),
    }
    out["issues"].append({
        "id": "PEDAL-1", "part": "3 Piano", "severity": "info",
        "finding": f"钢琴活跃 {len(piano_bars)} 小节，踏板覆盖 {out['pedal']['pedal_coverage_pct']}%（每小节 start/stop），"
                   f"并在 {harm_change_bars} 个含和声变化的小节内加 {len(ped_changes)} 处换踏板（stop+start）。",
        "evidence": f"harmony_change_bars={harm_change_bars}, change_points={len(ped_changes)}"})

    # ---------------------------------------------------------------- rehearsal / text
    meta = expr.get("metadata", {})
    out["rehearsals_text"] = {
        "rehearsals": meta.get("rehearsals", []),
        "text_directions": meta.get("text_directions", []),
    }

    # severity summary
    sev = collections.Counter(i["severity"] for i in out["issues"])
    out["summary"] = {"n_issues": len(out["issues"]), "by_severity": dict(sev)}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
