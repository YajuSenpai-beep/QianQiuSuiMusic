#!/usr/bin/env python3
"""W0 scaffold self-tests: contracts, evidence cache, v11 layer snapshot, lossless recompose.

Run with D:\\MinerU\\venv\\Scripts\\python.exe:
  python test_w0_scaffold.py
Outputs audits/w0_scaffold_tests.{json,md}.
"""
import json
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
import contracts as C  # noqa: E402
import evidence_cache as EC  # noqa: E402
import export_layers as EL  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
V11_XML = OUT / "千秋岁_总谱_v11.musicxml"
LAYERS = ROOT / "layers"

res = []


def check(name, cond, detail=""):
    res.append({"test": name, "pass": bool(cond), "detail": str(detail)[:300]})


# ---------------------------------------------------------------- contracts positive/negative
def _ev(**kw):
    base = dict(part="2 Strings", start_e8=0, end_e8=3, midi=60, layer="accompaniment", source="test")
    base.update(kw)
    return C.NoteEvent(**base)


try:
    _ev().validate()
    check("contract_valid_note_accepted", True)
except Exception as e:  # noqa: BLE001
    check("contract_valid_note_accepted", False, e)

for name, fn, kw in [
    ("contract_rejects_wrong_layer", lambda: _ev(layer="melody").validate(), "part/layer mismatch"),
    ("contract_rejects_bad_midi", lambda: _ev(midi=200).validate(), "midi range"),
    ("contract_rejects_bad_interval", lambda: _ev(start_e8=5, end_e8=5).validate(), "empty interval"),
    ("contract_rejects_bad_confidence", lambda: _ev(confidence=1.5).validate(), "confidence range"),
    ("contract_rejects_drum_duration", lambda: _ev(part="7 Drums", layer="drums", end_e8=2, midi=36).validate(), "drum 1 slot"),
]:
    try:
        fn(); check(name, False, "no error raised")
    except C.ContractError as e:
        check(name, True, str(e))

try:
    C.LayerOutput.from_dict({"layer": "melody", "version": "t", "notes": [
        _ev(part="1 Lead Melody", layer="melody", start_e8=0, end_e8=4).to_dict(),
        _ev(part="1 Lead Melody", layer="melody", start_e8=2, end_e8=5).to_dict()]})
    check("contract_strict_rejects_overlap", False, "no error")
except C.ContractError as e:
    check("contract_strict_rejects_overlap", True, str(e))

lo = C.LayerOutput.from_dict({"layer": "melody", "version": "t", "notes": [
    _ev(part="1 Lead Melody", layer="melody", start_e8=0, end_e8=4).to_dict(),
    _ev(part="1 Lead Melody", layer="melody", start_e8=2, end_e8=5).to_dict()]}, allow_overlap=True)
check("contract_allow_overlap_baseline_exception", len(lo.notes) == 2, len(lo.notes))

try:
    C.validate_expression_dict({"layer": "expression", "version": "t", "notes": [], "dynamics": []})
    check("contract_expression_rejects_notes", False, "no error")
except C.ContractError as e:
    check("contract_expression_rejects_notes", True, str(e))

# ---------------------------------------------------------------- evidence cache
try:
    c = EC.cqt()
    r = EC.cqt_rel(120, 67)
    rk = EC.cqt_top1_rank(120, 67)
    bc = EC.beat_chroma()
    be = EC.beat_energy()
    check("evidence_cache_cqt_shape", c.shape == (864, 96), c.shape)
    check("evidence_cache_rel_rank", (r is not None and 0 <= r <= 2 and rk is not None), f"rel={r} rank={rk}")
    check("evidence_cache_beat_arrays", bc.shape == (288, 12) and be.shape == (288,), (bc.shape, be.shape))
    check("evidence_cache_models", all(len(EC.model_tracks(k)) > 0 for k in EC.MODEL_FILES), list(EC.MODEL_FILES))
except Exception as e:  # noqa: BLE001
    check("evidence_cache_loads", False, e)

# ---------------------------------------------------------------- v11 snapshot
try:
    layers = C.validate_layer_set(LAYERS, "v11", allow_overlap=True)
    counts = {k: len(v.notes) for k, v in layers.items() if not isinstance(v, dict)}
    expr = layers.get("expression", {})
    expect = {"melody": 232, "accompaniment": 1999, "harmony_bass": 394, "drums": 1186}
    check("v11_layer_counts", counts == expect, f"{counts} expected {expect}")
    check("v11_expression_counts",
          (len(expr.get("dynamics", [])), len(expr.get("directives", [])), len(expr.get("note_marks", []))) == (23, 92, 281),
          f"dyn={len(expr.get('dynamics', []))} dir={len(expr.get('directives', []))} marks={len(expr.get('note_marks', []))}")
    try:
        C.validate_layer_set(LAYERS, "v11", allow_overlap=False)
        check("v11_strict_contract_fails_known_overlaps", False, "v11 unexpectedly passed strict contract")
    except C.ContractError as e:
        check("v11_strict_contract_fails_known_overlaps", True, str(e))
except Exception as e:  # noqa: BLE001
    check("v11_layers_validate", False, e)


# ---------------------------------------------------------------- lossless recompose
def xml_sig(path):
    root = ET.parse(str(path)).getroot()
    names = EL._part_names(root)
    parts = {names[p.get("id")]: p for p in root.findall("part")}
    drum_map = json.loads((OUT / "scripts" / "musescore_drum_map.json").read_text(encoding="utf-8"))
    unp2gm = {int(v["midi_unpitched"]): int(k) for k, v in drum_map.items()}
    pitched = {}
    for pname in C.PITCHED_PARTS:
        evs, raw, _d = EL.export_pitched_notes(parts[pname])
        pitched[pname] = (evs, raw)
    hits, rawd = EL.export_drums(parts[C.DRUM_PART], unp2gm)
    expr = EL.export_expression(root, names)
    return {"pitched": pitched, "drums": (hits, rawd),
            "expr": {k: expr[k] for k in ("dynamics", "directives", "note_marks")}}


try:
    import compose_score as CS  # needs music21 (MinerU python)
    with tempfile.TemporaryDirectory() as td:
        out_xml = Path(td) / "v11_replay.musicxml"
        summ = CS.compose(LAYERS, "v11", ROOT / "configs" / "config_v11.json", out_xml, allow_overlap=True)
        check("recompose_expression_targets", summ["expression"].get("missing_targets") == 0, summ["expression"])
        check("recompose_notes_counts", summ["notes"]["1 Lead Melody"] == 232 and summ["notes"]["7 Drums"] == 1186,
              summ["notes"])
        s1 = xml_sig(V11_XML)
        s2 = xml_sig(out_xml)
        check("recompose_pitched_events_identical", s1["pitched"] == s2["pitched"],
              {k: (len(s1["pitched"][k][0]), len(s2["pitched"][k][0])) for k in C.PITCHED_PARTS})
        check("recompose_drums_identical", s1["drums"] == s2["drums"], (len(s1["drums"][0]), len(s2["drums"][0])))
        check("recompose_expression_identical", s1["expr"] == s2["expr"],
              {k: len(s1["expr"][k]) for k in s1["expr"]})
        # structural spot check
        root = ET.parse(str(out_xml)).getroot()
        sp = next(s for s in root.find("part-list").findall("score-part") if s.findtext("part-name") == "7 Drums")
        check("recompose_drum_kit_first",
              sp.findall("score-instrument")[0].findtext("instrument-name") == "Drum Kit",
              sp.findall("score-instrument")[0].findtext("instrument-name"))
except Exception as e:  # noqa: BLE001
    import traceback
    check("recompose_runs", False, f"{type(e).__name__}: {e} | {traceback.format_exc()[-400:]}")

n_pass = sum(1 for r in res if r["pass"])
n_fail = len(res) - n_pass
outdir = OUT / "audits"
outdir.mkdir(parents=True, exist_ok=True)
(outdir / "w0_scaffold_tests.json").write_text(json.dumps(
    {"n_tests": len(res), "n_pass": n_pass, "n_fail": n_fail, "tests": res}, ensure_ascii=False, indent=1), encoding="utf-8")
L = ["# W0 脚手架自测", "", f"- 测试 {len(res)}，通过 {n_pass}，失败 {n_fail}", "",
     "| 测试 | 结果 | 细节 |", "|---|---|---|"]
for r in res:
    L.append(f"| {r['test']} | {'PASS' if r['pass'] else 'FAIL'} | {r['detail'][:200]} |")
(outdir / "w0_scaffold_tests.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(f"tests={len(res)} pass={n_pass} fail={n_fail}")
for r in res:
    if not r["pass"]:
        print("FAIL", r["test"], r["detail"])
sys.exit(0 if n_fail == 0 else 1)
