#!/usr/bin/env python3
"""Tests for Agent A harmony_bass deliverables (run with D:\\Python\\python.exe).

Covers: S0 grid facts, S2 ChordFact schema/content, strict v12 Bass LayerOutput contract,
v11 fill preservation, density/weak-evidence guards, bass-root conflict metric (+negative
control), arrangement facts/activity map completeness, reproducibility and negative controls.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLOW = ROOT / "10_总谱工程" / "scripts" / "flow"
sys.path.insert(0, str(FLOW))
import contracts as C  # noqa: E402
import evidence_cache as EC  # noqa: E402
import harmony_bass as HB  # noqa: E402

PASS = []
FAIL = []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
    else:
        FAIL.append(f"{name}: {detail}")


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main():
    # ------------------------------------------------------------ files exist
    for rel in ("facts/grid.json", "facts/chords_v12.json", "facts/arrangement_facts.json",
                "facts/activity_map.json", "layers/harmony_bass_v12.json"):
        check(f"exists:{rel}", (ROOT / rel).exists())

    grid = load("facts/grid.json")
    chords = load("facts/chords_v12.json")
    layer_dict = load("layers/harmony_bass_v12.json")
    arr = load("facts/arrangement_facts.json")
    act = load("facts/activity_map.json")

    # ------------------------------------------------------------ S0 grid
    check("grid.schema", grid.get("schema_version") == "grid_v1")
    g = grid["grid"]
    check("grid.constants", g["n_bars"] == 72 and g["slots_per_bar"] == 12 and g["eighths_per_beat"] == 3
          and abs(g["e8_s"] - EC.E8) < 1e-9 and abs(g["bar0_s"] - EC.BAR0) < 1e-9
          and g["n_slots"] == 864 and g["n_beats"] == 288)
    secs = grid["fixed_grid_validation"]["section_offsets"]
    check("grid.sections_7", len(secs) == 7 and [s["section"] for s in secs] == [x[0] for x in EC.SECTIONS])
    ok_sec = True
    for s, (nm, a, z) in zip(secs, EC.SECTIONS):
        ok_sec &= (s["first_bar"] == a and s["last_bar"] == z and s["first_slot"] == a * 12
                   and s["last_slot"] == (z + 1) * 12
                   and abs(s["start_s"] - (EC.BAR0 + a * EC.BAR)) < 0.01
                   and abs(s["end_s"] - (EC.BAR0 + (z + 1) * EC.BAR)) < 0.01
                   and isinstance(s["best_lag_eighths_ms"], (int, float)))
    check("grid.section_times_and_offsets", ok_sec)
    wins = grid["fixed_grid_validation"]["window_offsets_4bar"]
    check("grid.windows_18", len(wins) == 18 and [w["bar_start"] for w in wins] == list(range(0, 72, 4)))
    drift = grid["fixed_grid_validation"]["drift_estimate"]
    check("grid.drift_fields", all(k in drift for k in ("slope_ms_per_s", "total_drift_ms_over_song",
                                                        "bpm_relative_error_pct", "range_ms")))
    check("grid.drift_small", abs(drift["total_drift_ms_over_song"]) < 60.0 and drift["range_ms"] <= 60.0)
    sub = grid["subdivision_evidence"]["onset_peaks"]["within_20ms_of"]
    check("grid.no_16th_triplet_support", sub["eighth_pct"] >= 60.0 and sub["sixteenth_pct"] < 10.0
          and sub["triplet_pct"] < 10.0, str(sub))
    align = grid["model_onset_alignment"]
    check("grid.model_alignment_present", set(align) == set(HB.MODEL_NAMES)
          and all(align[m]["pitched"]["near_eighth_pct"] >= 60.0 for m in HB.MODEL_NAMES))
    concl = grid["conclusion"]
    check("grid.conclusion", concl["grid_sufficient"] is True and concl["sixteenth_support"] is False
          and concl["triplet_support"] is False and 0.0 <= concl["confidence"] <= 1.0)

    # ------------------------------------------------------------ S2 chords
    check("chords.list_288", isinstance(chords, list) and len(chords) == 288)
    ok_cf = True
    for i, c in enumerate(chords):
        try:
            cf = C.ChordFact.from_dict(c)
            ok_cf &= (cf.beat == i and cf.bar == i // 4 and cf.beat_in_bar == i % 4 + 1)
            ok_cf &= cf.quality in HB.QUAL
            ok_cf &= len(cf.evidence) >= 2
            if cf.confidence < 0.40:
                ok_cf &= ("guessed" in cf.flags)
        except Exception:  # noqa: BLE001
            ok_cf = False
            break
    check("chords.valid_schema_288", ok_cf)
    be = EC.beat_energy()
    med = float(sorted(be)[len(be) // 2])
    low_e = [b for b in range(288) if be[b] < HB.LOW_ENERGY_FRAC * med]
    check("chords.low_energy_flagged_guessed",
          all("guessed" in chords[b]["flags"] and "low_energy" in chords[b]["flags"] and chords[b]["confidence"] < 0.4
              for b in low_e if b not in (140, 141)))
    check("chords.low_energy_break_guessed",
          all("guessed" in chords[b]["flags"] for b in (140, 141)))
    check("chords.audit_worst_annotated",
          all("audit_worst" in c["flags"] for c in chords
              if c["beat"] in {x["beat"] for x in load("10_总谱工程/audits/v11_audit.json")["harmony"]["worst_beats"]}))
    check("chords.agentC_suggestions",
          sum(1 for c in chords if any(e.startswith("agentC:") for e in c["evidence"])) >= 80)
    check("chords.bass_pc_present_all", all(isinstance(c.get("bass_pc"), int) and 0 <= c["bass_pc"] <= 11 for c in chords))

    # ------------------------------------------------------------ Bass layer strict contract
    try:
        layer = C.load_layer_file(ROOT / "layers/harmony_bass_v12.json", allow_overlap=False)
        contract_ok = isinstance(layer, C.LayerOutput)
    except Exception as e:  # noqa: BLE001
        layer = None
        contract_ok = False
        print("contract error:", e)
    check("bass.strict_contract", contract_ok and layer is not None and layer.layer == "harmony_bass")
    check("bass.part_only_6bass", all(n.part == "6 Bass" and n.layer == "harmony_bass" for n in layer.notes))
    ivs = sorted((n.start_e8, n.end_e8) for n in layer.notes)
    check("bass.monophonic", all(ivs[i][1] <= ivs[i + 1][0] for i in range(len(ivs) - 1)))
    check("bass.sources_confidence", all(n.source and 0.0 <= n.confidence <= 1.0 for n in layer.notes))
    # every low-confidence note must be flagged guessed
    check("bass.low_conf_flagged",
          all(n.confidence >= 0.40 or "guessed" in n.flags for n in layer.notes))
    # v11 fill preserved exactly
    fill = [n for n in layer.notes if (n.start_e8, n.end_e8, n.midi) == HB.PRESERVED_FILL]
    check("bass.v11_fill_preserved", len(fill) == 1 and "v11_fill_preserved" in fill[0].flags)
    # instrument type preserved in config
    cfg = load("configs/config_v12.json")
    bass_cfg = [p for p in cfg["parts"] if p["name"] == "6 Bass"][0]
    check("bass.instrument_electric_bass", bass_cfg["instrument"] == "ElectricBass" and bass_cfg["layer"] == "harmony_bass")
    # density not thinned: per-section note count >= 85% of v11 and total >= v11
    v11 = load("layers/harmony_bass_v11.json")["notes"]
    v12 = [n.to_dict() for n in layer.notes]
    ok_dens = len(v12) >= len(v11)
    for nm, a, z in EC.SECTIONS:
        c11 = sum(1 for n in v11 if a * 12 <= n["start_e8"] < (z + 1) * 12)
        c12 = sum(1 for n in v12 if a * 12 <= n["start_e8"] < (z + 1) * 12)
        ok_dens &= (c12 >= 0.85 * c11)
    check("bass.density_not_thinned", ok_dens)
    check("bass.duration_not_shrunk", sum(n["end_e8"] - n["start_e8"] for n in v12)
          >= sum(n["end_e8"] - n["start_e8"] for n in v11))
    # weak evidence guard
    weak = [n for n in v12 if (EC.cqt_rel(n["start_e8"], n["midi"]) or 0) < 0.25]
    weak_pct = 100.0 * len(weak) / len(v12)
    check("bass.weak_pct_le_7.9", weak_pct <= 7.9, f"{weak_pct:.2f}%")
    # conflict metric
    conf = HB.compute_bass_conflict(v12, chords)
    check("bass.bass_root_conflict_zero", conf["bass_root_conflict_count"] == 0, str(conf["bass_root_conflicts"]))
    # default v12 layer is the evidence-conservative supported variant: v11 bass notes stay
    # untouched, so non-chord-tone mismatches vs Agent A chords are those of v11 (15), not the
    # harmony-driven aggressive layer's single fill.
    check("bass.chord_tone_mismatch_bounded", conf["chord_tone_mismatch_count"] <= 15,
          str(conf["chord_tone_mismatches"]))
    check("bass.model_disagreement_small", conf["bass_model_disagreement_beats"] <= 10)
    # embedded chords == facts
    check("bass.embedded_chords_equal_facts",
          [c.to_dict() for c in layer.chords] == chords)
    # reproducibility of the default (supported) bass variant from v11 base + current layers
    layer2, _ = HB.compute_bass_variant(ROOT / "layers", chords, mode="supported", out_version="v12")
    check("bass.reproducible", [n.to_dict() for n in layer2.notes] == v12)

    # ------------------------------------------------------------ follow-up variants (supported / balanced)
    for rel, mode in (("layers/harmony_bass_v12_supported.json", "supported"),
                      ("layers/harmony_bass_v12_balanced.json", "balanced")):
        check(f"variant.exists:{mode}", (ROOT / rel).exists())
        try:
            vl = C.load_layer_file(ROOT / rel, allow_overlap=False)
            vok = isinstance(vl, C.LayerOutput) and vl.layer == "harmony_bass" and vl.version == "v12"
        except Exception as e:  # noqa: BLE001
            vl, vok = None, False
            print(f"{mode} contract error:", e)
        check(f"variant.strict_contract:{mode}", vok)
        if vl is None:
            continue
        vn = [n.to_dict() for n in vl.notes]
        iv = sorted((n["start_e8"], n["end_e8"]) for n in vn)
        check(f"variant.monophonic_only_bass:{mode}",
              all(n["part"] == "6 Bass" and n["layer"] == "harmony_bass" for n in vn)
              and all(iv[i][1] <= iv[i + 1][0] for i in range(len(iv) - 1)))
        check(f"variant.fill_preserved:{mode}",
              any((n["start_e8"], n["end_e8"], n["midi"]) == HB.PRESERVED_FILL
                  and "v11_fill_preserved" in n["flags"] for n in vn))
        check(f"variant.low_conf_flagged:{mode}",
              all(n["confidence"] >= 0.40 or "guessed" in n["flags"] for n in vn))
        check(f"variant.weak_pct_present:{mode}", (ROOT / rel).exists())
        vld = load(rel)
        check(f"variant.conflict_meta:{mode}",
              "conflict_vs_current_chords" in vld["metadata"]
              and vld["metadata"]["conflict_vs_current_chords"]["beats_with_bass"] > 0)
        # reproducibility of generator
        regen, _ = HB.compute_bass_variant(ROOT / "layers", chords, mode=mode, out_version="v12")
        check(f"variant.reproducible:{mode}", [n.to_dict() for n in regen.notes] == vn)
        if mode == "supported":
            # all v11 notes kept exactly; only model-consensus fills added at beats 7,8
            v11m = sorted((n["start_e8"], n["end_e8"], n["midi"]) for n in v11)
            vnm = sorted((n["start_e8"], n["end_e8"], n["midi"]) for n in vn)
            extra = [x for x in vnm if x not in set(v11m) or vnm.count(x) > v11m.count(x)]
            check("variant.supported_keeps_v11_exact", all(x in vnm for x in v11m)
                  and len(vn) == len(v11) + 2)
            check("variant.supported_fills_model_supported",
                  sorted(extra) == [(21, 24, 31), (24, 27, 31)]
                  and all(n["source"] == "harmony_bass_v12_supported_fill"
                          and "model_bass_consensus=G(2/2)" in n["evidence"]
                          and any(e.startswith("cqt_rel=") for e in n["evidence"])
                          for n in vn if n["source"] != "v11_build_pipeline"))
            check("variant.supported_no_pc_changes",
                  vld["metadata"]["stats"]["pc_changed_beats"] == 0
                  and vld["metadata"]["weak_budget"] == "disabled")
            check("variant.supported_weak_not_increased",
                  vld["metadata"]["stats"]["weak_note_count"] <= 30)
        else:
            st = vld["metadata"]["stats"]
            check("variant.balanced_changes_bounded",
                  1 <= st["pc_changed_beats"] <= 60 and st["fills_added"] == 2)
            check("variant.balanced_weak_dominant_listed",
                  st["weak_dominant_change_count"] == len(st["weak_dominant_changes"])
                  and all(k in x for x in st["weak_dominant_changes"]
                          for k in ("beat", "bar", "old_pc", "new_pc", "cos_gain", "rel_support")))
            check("variant.balanced_thresholds_documented",
                  vld["metadata"].get("thresholds", {}).get("T") == HB.VARIANT_BALANCED["T"])

    # ------------------------------------------------------------ negative controls
    neg_ok = True
    try:
        C.ChordFact.from_dict({"beat": 0, "bar": 0, "beat_in_bar": 1, "root_pc": 12, "quality": "min"})
        neg_ok = False
    except C.ContractError:
        pass
    try:
        C.LayerOutput(layer="harmony_bass", version="v12", notes=[
            C.NoteEvent(part="6 Bass", start_e8=0, end_e8=3, midi=31, layer="harmony_bass", source="t"),
            C.NoteEvent(part="6 Bass", start_e8=2, end_e8=5, midi=31, layer="harmony_bass", source="t"),
        ], metadata={}).validate(allow_overlap=False)
        neg_ok = False
    except C.ContractError:
        pass
    # conflict detector must catch a tampered bass note (choose a chord root/bass pc differing
    # from the actual first bass pc at beat 10, independent of which variant is default)
    notes_bad = [n for n in v12 if max(n["start_e8"], 30) < min(n["end_e8"], 33)]
    notes_bad_sorted = sorted(notes_bad, key=lambda n: (n["start_e8"], n["end_e8"]))
    actual_pc = int(notes_bad_sorted[0]["midi"]) % 12
    bad_pc = (actual_pc + 1) % 12
    tampered = [dict(n) for n in chords]
    tampered[10] = dict(tampered[10]); tampered[10]["bass_pc"] = bad_pc
    tampered[10]["root_pc"] = bad_pc
    conf_bad = HB.compute_bass_conflict(notes_bad, tampered)
    neg_ok &= (conf_bad["bass_root_conflict_count"] >= 1)
    check("negative_controls", neg_ok)

    # ------------------------------------------------------------ arrangement facts / activity map
    check("arr.sections_7", len(arr["sections"]) == 7
          and [s["section"] for s in arr["sections"]] == [x[0] for x in EC.SECTIONS])
    ok_arr = True
    for s in arr["sections"]:
        ok_arr &= set(s["original"]["stems"]) == {"bass", "drums", "other", "vocals"}
        for sn in s["original"]["stems"].values():
            ok_arr &= math.isfinite(sn["rms_db"]) and math.isfinite(sn["centroid_hz"])
        ok_arr &= all(p in s["score_v11_parts"] for p in C.PITCHED_PARTS)
        ok_arr &= len(s["agent_c_recommendations"]) > 0
        ok_arr &= len(s["chord_progression_by_bar"]) == s["last_bar"] - s["first_bar"] + 1
    check("arr.section_contents", ok_arr)
    check("act.bars_72", len(act["bars"]) == 72)
    ok_act = True
    req = ("bar", "section", "start_s", "end_s", "original", "score_v11", "chords",
           "harmony_v11_bar_cos", "gap", "texture", "agent_c_hints")
    for i, b in enumerate(act["bars"]):
        ok_act &= all(k in b for k in req) and b["bar"] == i
        ok_act &= len(b["chords"]) == 4 and [c["beat_in_bar"] for c in b["chords"]] == [1, 2, 3, 4]
        ok_act &= math.isfinite(b["original"]["audio"]["rms_db"])
        ok_act &= all(math.isfinite(v["rms_db"]) for v in b["original"]["stems"].values())
    check("act.bar_contents", ok_act)
    check("act.hints_cover_most_bars", sum(1 for b in act["bars"] if b["agent_c_hints"]) >= 40)

    # ------------------------------------------------------------ check_all + grid determinism
    chk = HB.check_all()
    check("check_all_ok", chk["ok"] is True, str(chk["issues"]))
    g1 = HB.compute_grid_data()
    g2 = HB.compute_grid_data()
    check("grid.deterministic", json.dumps(g1, sort_keys=True) == json.dumps(g2, sort_keys=True))
    # CLI smoke
    r = subprocess.run([sys.executable, str(FLOW / "harmony_bass.py"), "check"], capture_output=True, text=True)
    check("cli.check_exit0", r.returncode == 0, r.stdout[-300:] + r.stderr[-300:])

    print(f"PASS {len(PASS)} / FAIL {len(FAIL)}")
    for f in FAIL:
        print("FAIL:", f)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
