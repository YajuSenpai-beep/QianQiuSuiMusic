#!/usr/bin/env python3
"""Compose a MusicXML score from contract layer JSONs + config (W0 scaffold).

Single replacement for the copy-pasted build_full_score_v*.py scripts:
  layers/{melody,harmony_bass,accompaniment,drums,expression}_<version>.json + configs/config_<version>.json
    -> MusicXML (6 pitched parts built with music21 + raw drum MusicXML injection + explicit expression spec)

Run with D:\\MinerU\\venv\\Scripts\\python.exe (needs music21 + pretty_midi via D:\\transcribe_work\\pkgs):
  python compose_score.py --layers layers --version v12 --config configs/config_v12.json \
      --out 10_总谱工程/千秋岁_总谱_v12.musicxml [--allow-overlap]
"""
import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\transcribe_work\pkgs")
import numpy as np  # noqa: E402
from music21 import (stream, note, chord, meter, tempo, clef, instrument, pitch, tie,  # noqa: E402
                     metadata, key as m21key)

FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
import contracts as C  # noqa: E402
from expression_layer import apply_expression_spec  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
DRUM_MAP_JSON = OUT / "scripts" / "musescore_drum_map.json"

E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
N_BARS = 72
BAR8 = 12
DIV = 10080
E8D = DIV // 2
DRUM_PART_ID = "PDRUMS"
REST_TYPES = {1: ("eighth", False), 2: ("quarter", False), 3: ("quarter", True),
              4: ("half", False), 6: ("half", True), 8: ("whole", False), 12: ("whole", True)}

MUSE_DRUM = {int(k): v for k, v in json.loads(DRUM_MAP_JSON.read_text(encoding="utf-8")).items()}

CLEFS = {"treble": clef.TrebleClef, "bass": clef.BassClef}
INSTRUMENTS = {
    "Flute": instrument.Flute,
    "StringInstrument": instrument.StringInstrument,
    "Piano": instrument.Piano,
    "ElectricGuitar": instrument.ElectricGuitar,
    "Banjo": getattr(instrument, "Banjo", None),
    "ElectricBass": instrument.ElectricBass,
}


def split_note_to_bars(qs, qe, p):
    out = []
    cur = qs
    first = True
    while cur < qe:
        bar = cur // BAR8
        if bar >= N_BARS:
            break
        pos = cur - bar * BAR8
        end = min(qe, (bar + 1) * BAR8)
        dur = end - cur
        last = end >= qe
        out.append((bar, pos, dur, p, (not first), (not last)))
        first = False
        cur = end
    return out


def add_header(m, inst_obj, clef_obj, cfg):
    m.insert(0, meter.TimeSignature(cfg.get("meter", "12/8")))
    key_tokens = str(cfg.get("key", "g minor")).split()
    m.insert(0, m21key.Key(key_tokens[0], key_tokens[1] if len(key_tokens) > 1 else "major"))
    m.insert(0, tempo.MetronomeMark(number=round(float(cfg.get("tempo_bpm_q", 60.0 / (2 * E8))), 1)))
    if inst_obj is not None:
        m.insert(0, inst_obj)
    if clef_obj is not None:
        m.insert(0, clef_obj)


def fill_container(container, keys_list, units):
    pos_ql = 0.0
    for k in sorted(keys_list, key=lambda x: (x[0], x[1])):
        pos, dur, t_stop, t_start = k
        pitches = sorted(set(units[k]))
        st = pos / 2.0
        if st > pos_ql + 1e-6:
            container.insert(pos_ql, note.Rest(quarterLength=st - pos_ql))
        if len(pitches) == 1:
            el = note.Note(int(pitches[0]), quarterLength=dur / 2.0)
        else:
            el = chord.Chord([pitch.Pitch(midi=int(x)) for x in pitches], quarterLength=dur / 2.0)
        if t_stop or t_start:
            el.tie = tie.Tie("stop") if (t_stop and not t_start) else (
                tie.Tie("start") if (t_start and not t_stop) else tie.Tie("continue"))
        container.insert(st, el)
        pos_ql = st + dur / 2.0
    if pos_ql < 6.0 - 1e-6:
        container.insert(pos_ql, note.Rest(quarterLength=6.0 - pos_ql))


def build_part(name, notes, clef_obj, inst_obj, cfg):
    part = stream.Part()
    part.partName = name
    by_bar = collections.defaultdict(list)
    for qs, qe, p in notes:
        for bar, pos, dur, pitch_, t_stop, t_start in split_note_to_bars(qs, qe, p):
            by_bar[bar].append((pos, dur, pitch_, t_stop, t_start))
    for b in range(N_BARS):
        m = stream.Measure(number=b + 1)
        if b == 0:
            add_header(m, inst_obj, clef_obj, cfg)
        units = collections.defaultdict(list)
        for pos, dur, p, ts, te in sorted(by_bar.get(b, [])):
            units[(pos, dur, bool(ts), bool(te))].append(p)
        keys = sorted(units.keys(), key=lambda k: (k[0], k[1]))
        voices = []
        for k in keys:
            s, d = k[0], k[1]
            e = s + d
            placed = False
            for v in voices:
                if all(not (s < vk[0] + vk[1] and vk[0] < e) for vk in v):
                    v.append(k); placed = True; break
            if not placed:
                voices.append([k])
        if not voices:
            m.insert(0, note.Rest(quarterLength=6.0))
        elif len(voices) == 1:
            fill_container(m, voices[0], units)
        else:
            for vi, vkeys in enumerate(voices):
                v = stream.Voice(id=vi + 1)
                fill_container(v, vkeys, units)
                m.insert(0, v)
        part.append(m)
    return part


# ----------------------------------------------------------------- drum MusicXML (same as build_full_score_v11)
def _drum_iid(gm):
    return f"{DRUM_PART_ID}-I{MUSE_DRUM[gm]['midi_unpitched']}"


def _xml_escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _drum_list_xml(used_keys):
    out = [f'    <score-part id="{DRUM_PART_ID}">',
           '      <part-name>7 Drums</part-name>',
           '      <part-abbreviation>Perc</part-abbreviation>',
           '      <score-instrument id="PDRUMS-I0"><instrument-name>Drum Kit</instrument-name></score-instrument>']
    for gm in sorted(used_keys):
        info = MUSE_DRUM[gm]; iid = _drum_iid(gm)
        out.append(f'      <score-instrument id="{iid}"><instrument-name>{_xml_escape(info["name"])}</instrument-name></score-instrument>')
    out.append(f'      <midi-instrument id="{DRUM_PART_ID}-I0"><midi-channel>10</midi-channel><midi-program>1</midi-program>'
               f'<midi-unpitched>1</midi-unpitched><volume>78.7402</volume><pan>0</pan></midi-instrument>')
    for gm in sorted(used_keys):
        info = MUSE_DRUM[gm]; iid = _drum_iid(gm)
        out.append(f'      <midi-instrument id="{iid}"><midi-channel>10</midi-channel><midi-program>1</midi-program>'
                   f'<midi-unpitched>{info["midi_unpitched"]}</midi-unpitched><volume>78.7402</volume><pan>0</pan></midi-instrument>')
    out.append('    </score-part>')
    return "\n".join(out)


def _drum_note_xml(gm, chord=False):
    info = MUSE_DRUM[gm]; disp = info["display"]
    step, octv = disp[0], int(disp[1:])
    ch = "        <chord />\n" if chord else ""
    nh = info["notehead"]
    nhx = f"        <notehead>{nh}</notehead>\n" if nh and nh != "normal" else ""
    return (f"      <note>\n{ch}        <unpitched><display-step>{step}</display-step>"
            f"<display-octave>{octv}</display-octave></unpitched>\n"
            f"        <duration>{E8D}</duration>\n        <instrument id=\"{_drum_iid(gm)}\" />\n"
            f"        <voice>1</voice>\n        <type>eighth</type>\n{nhx}      </note>\n")


def _drum_rests_xml(n_slots):
    out = []; rem = n_slots
    for k in (12, 8, 6, 4, 3, 2, 1):
        while rem >= k:
            typ, dot = REST_TYPES[k]
            out.append(f"      <note>\n        <rest />\n        <duration>{k * E8D}</duration>\n"
                       f"        <type>{typ}</type>\n" + ("        <dot />\n" if dot else "") + "      </note>\n")
            rem -= k
    return "".join(out)


def build_drum_part_xml(drums_hits, cfg):
    valid = [(qs, p) for qs, p in drums_hits if 0 <= qs // BAR8 < N_BARS]
    used = sorted({p for _, p in valid})
    missing = [p for p in used if p not in MUSE_DRUM]
    if missing:
        raise ValueError(f"unmapped GM drum keys: {missing}")
    by_bar = collections.defaultdict(lambda: collections.defaultdict(list))
    for qs, p in valid:
        bar = qs // BAR8
        by_bar[bar][qs - bar * BAR8].append(p)
    L = [f'  <part id="{DRUM_PART_ID}">\n']
    for b in range(N_BARS):
        L.append(f'    <measure implicit="no" number="{b + 1}">\n')
        if b == 0:
            L.append(f'      <attributes>\n        <divisions>{DIV}</divisions>\n        <key>\n'
                     '          <fifths>-2</fifths>\n          <mode>minor</mode>\n        </key>\n'
                     '        <time>\n          <beats>12</beats>\n          <beat-type>8</beat-type>\n'
                     '        </time>\n        <clef>\n          <sign>percussion</sign>\n        </clef>\n      </attributes>\n')
            L.append('      <direction>\n        <direction-type>\n          <metronome parentheses="no">\n'
                     '            <beat-unit>quarter</beat-unit>\n            <per-minute>139.5</per-minute>\n'
                     '          </metronome>\n        </direction-type>\n        <sound tempo="139.5" />\n      </direction>\n')
        slots = by_bar.get(b, {})
        slot = 0
        while slot < BAR8:
            if slot in slots:
                ps = sorted(set(slots[slot]))
                for i, gm in enumerate(ps):
                    L.append(_drum_note_xml(gm, chord=(i > 0)))
                slot += 1
            else:
                run = 1
                while slot + run < BAR8 and (slot + run) not in slots:
                    run += 1
                L.append(_drum_rests_xml(run))
                slot += run
        L.append('    </measure>\n')
    L.append('  </part>\n')
    return "".join(L), _drum_list_xml(used)


def inject_drum_part(xml_path, drums_hits, cfg):
    s = xml_path.read_text(encoding="utf-8")
    part_xml, list_xml = build_drum_part_xml(drums_hits, cfg)
    if "  </part-list>" not in s or "</score-partwise>" not in s:
        raise RuntimeError("unexpected music21 MusicXML layout; cannot inject drum part")
    s = s.replace("  </part-list>", list_xml + "\n  </part-list>", 1)
    s = s.replace("</score-partwise>", part_xml + "</score-partwise>", 1)
    xml_path.write_text(s, encoding="utf-8")


def compose(layers_dir, version, config_path, out_xml, allow_overlap=False, expression=True):
    layers_dir = Path(layers_dir); config_path = Path(config_path); out_xml = Path(out_xml)
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    if cfg.get("version") != version:
        raise C.ContractError(f"config version {cfg.get('version')!r} != requested version {version!r}")
    parts_cfg = cfg.get("parts", [])
    if [p["name"] for p in parts_cfg] != list(C.PART_LAYER.keys()):
        raise C.ContractError(f"config parts must be exactly {list(C.PART_LAYER.keys())}")
    layers = C.validate_layer_set(layers_dir, version, allow_overlap=allow_overlap)
    if "expression" in layers and expression:
        C.validate_expression_dict(layers["expression"])

    tracks = collections.defaultdict(list)
    for role in C.NOTE_LAYERS:
        layer = layers[role]
        for ev in layer.notes:
            if role == "drums":
                tracks[ev.part].append((ev.start_e8, ev.midi))
            else:
                tracks[ev.part].append((ev.start_e8, ev.end_e8, ev.midi))

    score = stream.Score()
    score.metadata = metadata.Metadata()
    score.metadata.title = cfg["title"]
    score.metadata.composer = cfg["composer"]
    for pinfo in parts_cfg:
        name = pinfo["name"]
        if pinfo["layer"] == "drums":
            continue
        if pinfo["layer"] != C.PART_LAYER[name]:
            raise C.ContractError(f"config part {name!r} layer mismatch")
        inst_cls = INSTRUMENTS.get(pinfo["instrument"])
        inst_obj = inst_cls() if inst_cls is not None else None
        cl_cls = CLEFS[pinfo["clef"]]
        part = build_part(name, tracks.get(name, []), cl_cls(), inst_obj, cfg)
        score.insert(0, part)
    out_xml.parent.mkdir(parents=True, exist_ok=True)
    score.write("musicxml", fp=str(out_xml))
    inject_drum_part(out_xml, tracks.get(C.DRUM_PART, []), cfg)
    expr_stats = {}
    if "expression" in layers and expression:
        expr_stats = apply_expression_spec(out_xml, layers["expression"])
    summary = {
        "version": version, "out": str(out_xml), "bytes": out_xml.stat().st_size,
        "notes": {k: len(tracks.get(k, [])) for k in C.PART_LAYER},
        "expression": expr_stats,
    }
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers", required=True, help="directory with *_<version>.json")
    ap.add_argument("--version", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--allow-overlap", action="store_true",
                    help="baseline replay only: allow duplicate/overlapping notes from v11")
    ap.add_argument("--no-expression", action="store_true")
    args = ap.parse_args()
    summary = compose(args.layers, args.version, args.config, args.out,
                      allow_overlap=args.allow_overlap, expression=not args.no_expression)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
