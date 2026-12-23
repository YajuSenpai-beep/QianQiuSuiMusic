#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build five-line score (MusicXML/PDF) and DAW MIDI from hook_E project.json.

Run with D:\\MinerU\\venv\\Scripts\\python.exe (music21/pretty_midi via D:\\transcribe_work\\pkgs):
  python 13_制作重建/hook_E/build_hook_sheet.py
Outputs:
  out/hook_E_五线谱.musicxml, out/hook_E_五线谱.pdf, out/hook_E_project.mid
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, r"D:\transcribe_work\pkgs")
from music21 import (stream, note, chord, meter, tempo, clef, instrument, tie, pitch, metadata, key as m21key,
                     dynamics, expressions)
import pretty_midi

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "out"
sys.path.insert(0, str(ROOT / "10_总谱工程" / "scripts" / "flow"))
import compose_score as CS  # noqa: E402

E8 = 0.21506
MUSESCORE = r"E:/musescore4/bin/MuseScore4.exe"


def load_project():
    return json.loads((OUT / "project.json").read_text(encoding="utf-8"))


def notes_to_slots(track_notes, bar_slots=108):
    """Convert project note seconds to local eighth slots [s,e), merging duplicates."""
    out = []
    for a, dur, midi, vel, role in track_notes:
        s = int(round(a / E8))
        e = int(round((a + dur) / E8))
        if e <= s:
            e = s + 1
        s = max(0, min(bar_slots - 1, s))
        e = max(s + 1, min(bar_slots, e))
        out.append((s, e, int(midi)))
    return sorted(set(out))


def main():
    proj = load_project()
    tracks = {t["id"]: t for t in proj["tracks"]}
    n_bars = 9
    CS.N_BARS = n_bars
    cfg = {"meter": "12/8", "key": "g minor", "tempo_bpm_q": proj["bpm_q"]}
    # score order / part specs (same notes as audio project)
    specs = [
        ("lead", "1 Lead Synth", clef.TrebleClef, instrument.Flute, "mf", (0, 36)),
        ("strings", "2 Strings", clef.TrebleClef, instrument.StringInstrument, "mp", (0, 0)),
        ("piano", "3 Piano", clef.TrebleClef, instrument.Piano, "mf", (0, 0)),
        ("guitar", "4 Distortion Guitar", clef.TrebleClef, instrument.ElectricGuitar, "f", (0, 0)),
        ("bass", "5 Synth Bass", clef.BassClef, instrument.ElectricBass, "f", (0, 0)),
        ("pad", "6 Warm Pad", clef.TrebleClef, None, "p", (0, 0)),
    ]
    score = stream.Score()
    score.metadata = metadata.Metadata()
    score.metadata.title = "千秋岁 - E 段 Hook 制作样品 (bars 51–59)"
    score.metadata.composer = "原曲 Erik Couttolenc / VISION SOUND / Vapestor / MSR · 多轨制作样张"

    build_info = []
    for tid, pname, clef_cls, inst_cls, dyn, (bar_off, _) in specs:
        tr = tracks[tid]
        notes_slots = notes_to_slots(tr["notes"], bar_slots=n_bars * 12)
        inst_obj = inst_cls() if inst_cls is not None else None
        part = CS.build_part(pname, notes_slots, clef_cls(), inst_obj, cfg)
        if part.getElementsByClass(stream.Measure):
            part.measure(1).insert(0, dynamics.Dynamic(dyn))
        score.insert(0, part)
        build_info.append((pname, len(notes_slots)))

    # rehearsal mark / section label on lead part
    lead_part = score.parts[0]
    lead_part.measure(1).insert(0, expressions.TextExpression("E — Hook (bars 51–59, 139.5 BPM, 12/8)"))

    xml_path = OUT / "hook_E_五线谱.musicxml"
    score.write("musicxml", fp=str(xml_path))

    # inject readable drum staff using the same MuseScore drum mapping as the full score
    drum_notes = notes_to_slots(tracks["drums"]["notes"], bar_slots=n_bars * 12)
    hits = sorted(set((s, m) for s, e, m in drum_notes))
    CS.inject_drum_part(xml_path, hits, {})

    # PDF via MuseScore CLI
    pdf = OUT / "hook_E_五线谱.pdf"
    p = subprocess.run([MUSESCORE, "-f", "-o", str(pdf), str(xml_path)],
                       capture_output=True, text=True)
    if p.returncode != 0 or not pdf.exists():
        print("MuseScore PDF failed:", p.stderr[-500:])

    # MIDI project (pretty_midi), programs matching SF3 render
    pm = pretty_midi.PrettyMIDI(initial_tempo=float(proj["bpm_q"]))
    programs = {"lead": (0, 81), "bass": (0, 38), "drums": (9, 0), "guitar": (0, 30),
                "strings": (0, 48), "piano": (0, 0), "pad": (0, 89)}
    for tid, tr in tracks.items():
        ch, prog = programs[tid]
        inst = pretty_midi.Instrument(program=prog, is_drum=(tid == "drums"), name=tr["name"])
        seen = set()
        for a, dur, midi, vel, role in tr["notes"]:
            key = (round(a, 3), round(a + dur, 3), int(midi))
            if key in seen:
                continue
            seen.add(key)
            # merge duplicate simultaneous roles ignored
            a2 = max(0.0, float(a)); b2 = min(float(proj["duration_s"]), float(a + dur))
            if b2 <= a2:
                b2 = min(float(proj["duration_s"]), a2 + 0.05)
            inst.notes.append(pretty_midi.Note(velocity=int(max(1, min(127, vel))),
                                               pitch=int(midi), start=a2, end=b2))
        pm.instruments.append(inst)
    mid = OUT / "hook_E_project.mid"
    pm.write(str(mid))

    print("wrote", xml_path, pdf, mid)
    print("parts:", build_info, "drum hits:", len(hits))


if __name__ == "__main__":
    main()
