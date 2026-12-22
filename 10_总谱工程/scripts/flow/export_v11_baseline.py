#!/usr/bin/env python3
"""Export the frozen v11 baseline into layer JSONs from the exact v11 build pipeline.

MusicXML tie reconstruction is ambiguous for v11's overlapping same-pitch accompaniment voices
(Guitar 528 pipeline notes -> 514 XML attack chains), so the baseline snapshot is taken from the
same pipeline data build_full_score_v11.py fed into the score builder. Expression markings are
extracted from the frozen v11 MusicXML.

Run with D:\\MinerU\\venv\\Scripts\\python.exe:
  python export_v11_baseline.py --layers-dir layers --xml 10_总谱工程/千秋岁_总谱_v11.musicxml
"""
import argparse
import collections
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, r"D:\transcribe_work\pkgs")
import pretty_midi  # noqa: E402

FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
import contracts as C  # noqa: E402
from drum_layer import build_drums_v7  # noqa: E402
from melody_layer import extract_melody_v8  # noqa: E402
from cleanup_layer import filter_weak, apply_fills  # noqa: E402
from export_layers import export_expression, _part_names  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
MIDI07 = ROOT / "07_成品" / "千秋岁_总谱.mid"
MUS_MID = ROOT / "05_MuScriptor" / "千秋岁_muscriptor-small.mid"
DET_JSON = ROOT / "05_Dettato" / "千秋岁_dettato.json"
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8


def qidx(t):
    return int(round((t - BAR0) / E8))


def build_v11_tracks():
    pm = pretty_midi.PrettyMIDI(str(MIDI07))
    raw_tracks = {}
    for inst in pm.instruments:
        if inst.is_drum:
            continue
        raw_tracks[inst.name] = sorted((max(0, qidx(n.start)), max(1, qidx(n.end)), int(n.pitch)) for n in inst.notes)
    pm_m = pretty_midi.PrettyMIDI(str(MUS_MID))
    mus_drums = [(qidx(n.start), int(n.pitch)) for i in pm_m.instruments if i.is_drum for n in i.notes]

    melody_notes = extract_melody_v8(verbose=False, params={"audio_fallback": True})
    RANGES = {"Strings": (36, 96), "Piano": (21, 108), "Guitar": (40, 84), "Banjo/Pluck": (46, 86), "Bass": (28, 55)}
    clean = {}
    for nm, notes in raw_tracks.items():
        if nm not in RANGES:
            continue
        lo, hi = RANGES[nm]
        out = []
        for s, e, p in notes:
            if p < lo:
                p2 = p
                while p2 < lo:
                    p2 += 12
                if p2 <= hi:
                    p = p2
                else:
                    continue
            elif p > hi:
                continue
            out.append((s, e, p))
        clean[nm] = out

    mel_active = collections.defaultdict(set)
    for s, e, p in melody_notes:
        for k in range(max(0, s), min(864, e)):
            mel_active[k].add(p)

    def dedupe_against_melody(key):
        kept = []
        for s, e, p in clean[key]:
            if any(p in mel_active.get(k, ()) for k in range(max(0, int(s)), min(864, int(e)))):
                continue
            kept.append((s, e, p))
        return kept

    tracks_final = {
        "1 Lead Melody": [(s, e, p) for s, e, p in melody_notes],
        "2 Strings": dedupe_against_melody("Strings"),
        "3 Piano": dedupe_against_melody("Piano"),
        "4 Guitar": dedupe_against_melody("Guitar"),
        "5 Banjo Pluck": dedupe_against_melody("Banjo/Pluck"),
        "6 Bass": clean["Bass"],
    }
    for key in ["2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck"]:
        tracks_final[key] = filter_weak(tracks_final[key], threshold=0.15)[0]
    piano_active = collections.defaultdict(set)
    for s0, e0, p0 in tracks_final["3 Piano"]:
        for k in range(max(0, int(s0)), min(864, int(e0))):
            piano_active[k].add(p0)
    tracks_final["4 Guitar"] = [
        (s0, e0, p0) for s0, e0, p0 in tracks_final["4 Guitar"]
        if not any(p0 in piano_active.get(k, ()) for k in range(max(0, int(s0)), min(864, int(e0))))]
    apply_fills(tracks_final)
    drums = build_drums_v7(DET_JSON, intro_low_only=True, mus_drums=mus_drums)
    return tracks_final, drums


def overlap_report(events):
    by_pm = collections.defaultdict(list)
    for ev in events:
        by_pm[(ev.part, ev.midi)].append((ev.start_e8, ev.end_e8))
    overlaps = []
    for (part, midi), ivs in sorted(by_pm.items()):
        ivs.sort()
        for (s1, e1), (s2, e2) in zip(ivs, ivs[1:]):
            if s2 < e1:
                overlaps.append({"part": part, "midi": midi, "a": [s1, e1], "b": [s2, e2]})
    return overlaps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers-dir", default=str(ROOT / "layers"))
    ap.add_argument("--xml", default=str(OUT / "千秋岁_总谱_v11.musicxml"))
    args = ap.parse_args()
    out_dir = Path(args.layers_dir); out_dir.mkdir(parents=True, exist_ok=True)
    tracks_final, drums = build_v11_tracks()

    by_layer = {r: [] for r in C.NOTE_LAYERS}
    for pname, notes in tracks_final.items():
        layer = C.PART_LAYER[pname]
        for s, e, p in notes:
            by_layer[layer].append(C.NoteEvent(
                part=pname, start_e8=int(s), end_e8=int(e), midi=int(p), layer=layer,
                source="v11_build_pipeline", confidence=1.0,
                evidence=["build_full_score_v11_pipeline_replay", "v11_baseline_frozen"],
                flags=[]).to_dict())
    by_layer["drums"] = [
        C.NoteEvent(part=C.DRUM_PART, start_e8=int(s), end_e8=int(s) + 1, midi=int(gm), layer="drums",
                    source="v11_build_pipeline", confidence=1.0,
                    evidence=["drum_layer.build_drums_v7", "v11_baseline_frozen"], flags=[]).to_dict()
        for s, gm in drums]

    metas = {
        "melody": {"owner": "Agent B (melody)", "exported_from": "build_full_score_v11.py pipeline",
                   "known_bug": "audio_fallback overlaps sustained bar-boundary notes at bars 41/42 & 68/69"},
        "harmony_bass": {"owner": "Agent A (facts/harmony_bass)", "exported_from": "build_full_score_v11.py pipeline",
                         "note": "no chords exported; Agent A writes chords_v12/v12 ChordFacts"},
        "accompaniment": {"owner": "Agent C (accompaniment)", "exported_from": "build_full_score_v11.py pipeline"},
        "drums": {"owner": "frozen baseline (drum layer)", "exported_from": "build_full_score_v11.py pipeline"},
    }
    for layer in C.NOTE_LAYERS:
        lo = C.LayerOutput(layer=layer, version="v11",
                           notes=[C.NoteEvent.from_dict(d) for d in by_layer[layer]],
                           metadata=metas[layer])
        ov = overlap_report(lo.notes)
        if ov:
            lo.metadata["known_contract_exceptions"] = {"same_pitch_overlaps": ov}
        lo.validate(allow_overlap=True)
        C.save_json(out_dir / C.layer_filename(layer, "v11"), lo.to_dict())
        print(f"{layer}: notes={len(lo.notes)} same_pitch_overlaps={len(ov)}")

    root = ET.parse(args.xml).getroot()
    expr = export_expression(root, _part_names(root))
    expr["version"] = "v11"
    expr["metadata"]["source"] = "exported from frozen 千秋岁_总谱_v11.musicxml"
    C.validate_expression_dict(expr)
    C.save_json(out_dir / C.layer_filename("expression", "v11"), expr)
    print(f"expression: dynamics={len(expr['dynamics'])} directives={len(expr['directives'])} "
          f"note_marks={len(expr['note_marks'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
