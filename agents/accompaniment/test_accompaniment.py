#!/usr/bin/env python3
"""Agent C (accompaniment) acceptance tests. Run with D:\\Python\\python.exe."""
import copy
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "10_总谱工程" / "scripts" / "flow"))
sys.path.insert(0, str(ROOT / "agents" / "accompaniment" / "exp"))
import contracts as C  # noqa: E402
import evidence_cache as EC  # noqa: E402
import accompaniment as A  # noqa: E402
import static_metrics as SM  # noqa: E402

FINAL = ROOT / "layers" / "accompaniment_v12.json"
BASE = ROOT / "layers" / "accompaniment_v11.json"
V11_AUDIT = ROOT / "10_总谱工程" / "audits" / "v11_audit.json"

res = []


def check(name, cond, detail=""):
    res.append({"test": name, "pass": bool(cond), "detail": str(detail)[:400]})
    if not cond:
        print("FAIL", name, detail)


def load_final():
    return json.loads(FINAL.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 1. strict contract
d_final = load_final()
try:
    lo = C.LayerOutput.from_dict(d_final, allow_overlap=False)
    check("strict_contract_pass", True, f"notes={len(lo.notes)}")
except Exception as e:  # noqa: BLE001
    check("strict_contract_pass", False, f"{type(e).__name__}: {e}")

try:
    C.LayerOutput.from_dict(json.loads(BASE.read_text(encoding="utf-8")), allow_overlap=False)
    check("v11_baseline_strict_fails_as_documented", False, "no error")
except C.ContractError as e:
    check("v11_baseline_strict_fails_as_documented", True, str(e))

# ---------------------------------------------------------------- 2. overlap resolution rules
def ev(part, s, e, midi, source="unit_test"):
    return {"part": part, "start_e8": s, "end_e8": e, "midi": midi, "layer": "accompaniment",
            "source": source, "confidence": 0.8, "evidence": ["unit"], "flags": []}


try:
    out, logs, summ = A.resolve_overlaps([
        ev("4 Guitar", 100, 110, 43), ev("4 Guitar", 100, 110, 43)], stage="unit")
    check("overlap_unit_duplicate_dropped", len(out) == 1 and summ["exact_duplicates"] == 1, summ)
    out2, logs2, summ2 = A.resolve_overlaps([
        ev("4 Guitar", 100, 110, 43), ev("4 Guitar", 105, 108, 43)], stage="unit")
    check("overlap_unit_trim_earlier_to_next_onset",
          len(out2) == 2 and out2[0]["end_e8"] == 105 and out2[1]["start_e8"] == 105,
          [(x["start_e8"], x["end_e8"]) for x in out2])
    out3, _, _ = A.resolve_overlaps([ev("4 Guitar", 100, 110, 43), ev("3 Piano", 100, 110, 43)], stage="unit")
    check("overlap_unit_cross_part_same_pitch_kept", len(out3) == 2, len(out3))
    # strict contract on resolved unit notes
    C.LayerOutput.from_dict({"layer": "accompaniment", "version": "t", "notes": out2, "metadata": {}},
                            allow_overlap=False)
    check("overlap_unit_resolved_passes_contract", True)
except Exception as e:  # noqa: BLE001
    check("overlap_unit_tests", False, f"{type(e).__name__}: {e}")

# ---------------------------------------------------------------- 3. deterministic rebuild
try:
    with tempfile.TemporaryDirectory() as td:
        tmp_out = Path(td) / "acc.json"
        layer2, rep2 = A.build(BASE, tmp_out, A.DEFAULT_CHORDS, V11_AUDIT, log_path=None)
        d2 = json.loads(tmp_out.read_text(encoding="utf-8"))
        check("rebuild_deterministic_notes_identical", d2["notes"] == d_final["notes"],
              f"{len(d2['notes'])} vs {len(d_final['notes'])}")
        check("rebuild_dropped_overlaps_positive",
              rep2["metadata"]["overlap_resolution"]["initial"]["dropped"] >= 20
              and rep2["metadata"]["overlap_resolution"]["initial"]["trimmed"] > 0,
              rep2["metadata"]["overlap_resolution"]["initial"])
except Exception as e:  # noqa: BLE001
    check("rebuild_deterministic_notes_identical", False, f"{type(e).__name__}: {e}")

# ---------------------------------------------------------------- 4. provenance / flags / ranges
notes = d_final["notes"]
parts = {n["part"] for n in notes}
check("owned_parts_only", parts <= set(C.ACCOMPANIMENT_PARTS), sorted(parts))
bad_prov = [n for n in notes if not n.get("source") or not (0 <= float(n.get("confidence", -1)) <= 1)
            or not isinstance(n.get("evidence"), list)]
check("all_notes_have_valid_provenance", not bad_prov, len(bad_prov))
added = [n for n in notes if n.get("source") != "v11_build_pipeline"]
check("added_notes_have_evidence", all(len(n["evidence"]) > 0 for n in added), len(added))
guessed = [n for n in added if "guessed" in n.get("flags", [])]
check("guessed_notes_conf_below_0.4", all(n["confidence"] < 0.4 for n in guessed), len(guessed))
hi_gtr = [n for n in notes if n["part"] == "4 Guitar" and n["midi"] > 84]
check("high_guitar_extension_flagged",
      all("high_register_extension" in n.get("flags", []) for n in hi_gtr) and len(hi_gtr) > 0,
      len(hi_gtr))
ranges = {"2 Strings": (36, 96), "3 Piano": (21, 108), "4 Guitar": (40, 96), "5 Banjo Pluck": (46, 86)}
oor = [n for n in notes if not (ranges[n["part"]][0] <= n["midi"] <= ranges[n["part"]][1])]
check("instrument_ranges_within_documented", not oor, oor[:3])
check("instrument_types_unchanged_config",
      [p["instrument"] for p in json.loads((ROOT / "configs" / "config_v12.json").read_text(encoding="utf-8"))["parts"]]
      == ["Flute", "StringInstrument", "Piano", "ElectricGuitar", "Banjo", "ElectricBass", "Drums"])

# ---------------------------------------------------------------- 5. music constraints (static)
lay = SM.load_layers(FINAL)
m = SM.metrics(lay)
m_base = SM.metrics(SM.load_layers(BASE))
check("weak_overall_under_15_and_target_13", m["weak_pct"] < 13.0,
      f"{m['weak_pct']}% (v11 {m_base['weak_pct']}%)")
check("guitar_weak_large_drop", m["weak_part"]["4 Guitar"] <= 5.0
      and m["weak_part"]["4 Guitar"] <= m_base["weak_part"]["4 Guitar"] - 20.0,
      f"v11 {m_base['weak_part']['4 Guitar']}% -> v12 {m['weak_part']['4 Guitar']}%")
check("redundancy_p90_le_12_and_PxG_le_200",
      m["simultaneous"]["p90"] <= 12.0 and m["P_G"] <= 200,
      f"p90={m['simultaneous']['p90']} P×G={m['P_G']}")
check("unison_slot_instances_not_up_vs_v11",
      m["unison_slot_instances"] <= m_base["unison_slot_instances"],
      f"{m_base['unison_slot_instances']} -> {m['unison_slot_instances']}")
check("melody_not_doubled_same_midi", m["melody_doubled"] == 0, m["melody_doubled"])
# melody guard unit: added notes never coincide with melody MIDI over their span
mel = lay["melody"]
guard = A.build_melody_guard(mel)
mel_viol = [n for n in added if A.melody_conflict(guard, n["start_e8"], n["end_e8"], n["midi"])]
check("added_notes_avoid_melody_midi_conflict", not mel_viol, len(mel_viol))

# ---------------------------------------------------------------- 6. density floors vs v11 XML audit
v11a = json.loads(V11_AUDIT.read_text(encoding="utf-8"))
S = [s for s, _, _ in EC.SECTIONS]
v11_sec_att = {s: 0 for s in S}
for p in C.ACCOMPANIMENT_PARTS:
    sc = v11a["notation"]["part_stats"][p]["section_counts"]
    for s in S:
        v11_sec_att[s] += sc.get(s, 0)
end = m["accomp_density"]
density_rows = {}
ok_att = True; ok_sim = True
for s in S:
    c_att = end[s]["attacks"]
    ratio = c_att / max(v11_sec_att[s], 1)
    density_rows[s] = (v11_sec_att[s], c_att, round(ratio, 3))
    if ratio < 0.85:
        ok_att = False
    v11_sim = v11a["notation"]["simultaneous_pitched_notes"]["section_mean"][s]
    c_sim = m["simultaneous"]["section_mean"][s]
    if c_sim / max(v11_sim, 1e-9) < 0.85:
        ok_sim = False
check("density_attacks_each_section_ge_85pct", ok_att, density_rows)
check("density_simultaneous_each_section_ge_85pct", ok_sim,
      {s: (v11a["notation"]["simultaneous_pitched_notes"]["section_mean"][s],
           m["simultaneous"]["section_mean"][s]) for s in S})

# ---------------------------------------------------------------- 7. required band-balance evidence groups present
srcs = rep_srcs = {}
for n in added:
    srcs[n["source"]] = srcs.get(n["source"], 0) + 1
for key in ["guitar_intro_lowmid_arp_v12", "strings_intro_lowmid_pad_v12",
            "piano_intro_lowmid_pad_v12", "guitar_high_air_accent_v12",
            "strings_low_pad_v12", "piano_outro_arpeggio_v12", "guitar_weak_revoice_v12"]:
    check(f"source_present_{key}", srcs.get(key, 0) > 0, srcs.get(key, 0))
check("all_added_sources_known", set(srcs) <= {
    "guitar_intro_lowmid_arp_v12", "strings_intro_lowmid_pad_v12", "piano_intro_lowmid_pad_v12",
    "guitar_high_air_accent_v12", "strings_low_pad_v12", "piano_outro_arpeggio_v12",
    "guitar_weak_revoice_v12", "strings_outro_mid_pad_v12"}, sorted(srcs))

# ---------------------------------------------------------------- 8. chord adapter (Agent A path)
try:
    with tempfile.TemporaryDirectory() as td:
        cf = []
        for b in range(EC.N_BEATS):
            cf.append({"beat": b, "bar": b // 4, "beat_in_bar": b % 4 + 1, "root_pc": 7,
                       "quality": "m", "confidence": 0.8, "evidence": ["synthetic_test"]})
        cp = Path(td) / "chords.json"
        cp.write_text(json.dumps({"chords": cf}), encoding="utf-8")
        chords, meta = A.load_chords(cp, lay["harmony_bass"])
        check("external_chords_adapter",
              meta["kind"] == "external_chord_facts" and len(chords) == EC.N_BEATS
              and chords[0]["tones"] == [7, 10, 2] and chords[0]["source"] == "facts/chords_v12.json",
              (meta["kind"], chords[0]["tones"]))
        # external chord plumbing through build (balanced disabled to keep it fast & focused)
        pol = copy.deepcopy(A.DEFAULT_POLICY); pol["enabled"] = False
        out = Path(td) / "acc_ext.json"
        A.build(BASE, out, cp, V11_AUDIT, log_path=None, policy=pol)
        d_ext = json.loads(out.read_text(encoding="utf-8"))
        C.LayerOutput.from_dict(d_ext, allow_overlap=False)
        check("external_chords_build_valid", d_ext["metadata"]["chords_source"]["kind"] == "external_chord_facts"
              and len(d_ext["notes"]) > 0, len(d_ext["notes"]))
except Exception as e:  # noqa: BLE001
    check("external_chords_adapter", False, f"{type(e).__name__}: {e}")

# ---------------------------------------------------------------- output
passed = sum(1 for x in res if x["pass"])
summary = {"total": len(res), "passed": passed, "failed": len(res) - passed, "tests": res}
outp = ROOT / "agents" / "accompaniment" / "tests_result.json"
outp.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"tests: {passed}/{len(res)} PASS")
for x in res:
    print(("PASS " if x["pass"] else "FAIL ") + x["test"] + ((" | " + x["detail"]) if x["detail"] else ""))
sys.exit(0 if passed == len(res) else 1)
