"""v11 (S3c Piano/Guitar exclusive assignment + Lead dynamics shaping): v10 refined.

Changes vs v10
  - S3c: drop Guitar notes whose pitch overlaps active Piano at the same pitch/time (Guitar has
    weaker CQT evidence and is louder; Piano keeps the harmony). This removes P x G unison slots.
  - Lead dynamics: Intro/A mf, B ff, C mf, D/E ff, Outro mf (bars 0-18 mf, 19 ff, 35 mf, 44 ff, 68 mf).
  - Melody (incl. audio fallback), drums, weak filter, fills, expression same as v10.
Outputs: 千秋岁_总谱_v11.musicxml, 总谱v11_构建摘要.md
"""
import sys, json, collections
from pathlib import Path
from fractions import Fraction

sys.path.insert(0, r"D:\transcribe_work\pkgs")
import numpy as np
import pretty_midi
from music21 import (stream, note, chord, meter, tempo, clef, instrument, pitch, tie,
                     percussion, metadata, dynamics)
from music21 import key as m21key

sys.path.insert(0, str(Path(__file__).resolve().parent / "flow"))
from drum_layer import build_drums_v7
from melody_layer import extract_melody_v8
from cleanup_layer import filter_weak, apply_fills
from expression_layer import apply_expression_v9

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "10_总谱工程"
MIDI07 = ROOT / "07_成品" / "千秋岁_总谱.mid"
MUS_MID = ROOT / "05_MuScriptor" / "千秋岁_muscriptor-small.mid"
DET_JSON = ROOT / "05_Dettato" / "千秋岁_dettato.json"
DATA_JSON = ROOT / "07_成品" / "分析数据.json"
EVID = Path(r"D:\transcribe_work\qianqiu_evidence.npz")
HAT_FILL = OUT / "scripts" / "hat_fill_slots.json"

E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BPM_Q = 60.0 / (2 * E8)
N_BARS = 72
BAR8 = 12
GMIN = {7, 9, 10, 0, 2, 3, 5}

def qidx(t):
    return int(round((t - BAR0) / E8))

# ================================================================ load
pm = pretty_midi.PrettyMIDI(str(MIDI07))
raw_tracks = {}
for inst in pm.instruments:
    if inst.is_drum:
        continue
    raw_tracks[inst.name] = sorted((max(0, qidx(n.start)), max(1, qidx(n.end)), int(n.pitch)) for n in inst.notes)
d1 = [i for i in pm.instruments if i.is_drum][0].notes
det_drums = [(max(0, qidx(n.start)), int(n.pitch)) for n in d1]

pm_m = pretty_midi.PrettyMIDI(str(MUS_MID))
mus_tracks = {i.name: [(float(n.start), float(n.end), int(n.pitch)) for n in i.notes] for i in pm_m.instruments}
mus_drums = [(qidx(n.start), int(n.pitch)) for i in pm_m.instruments if i.is_drum for n in i.notes]

# ================================================================ melody (S3d v8: no fold, CQT-guided)
melody_notes = extract_melody_v8(verbose=True, params={"audio_fallback": True})          # [(slot_start, slot_end, midi)]
melody_q = [(s, e, p, 100) for s, e, p in melody_notes]
print("melody notes:", len(melody_q))

# ================================================================ other tracks (full, range fix only)
RANGES = {"Strings": (36, 96), "Piano": (21, 108), "Guitar": (40, 84), "Banjo/Pluck": (46, 86), "Bass": (28, 55)}
clean = {}
range_log = {}
for nm, notes in raw_tracks.items():
    if nm not in RANGES:
        continue
    lo, hi = RANGES[nm]
    moved = dropped = 0
    out = []
    for s, e, p in notes:
        if p < lo:
            p2 = p
            while p2 < lo: p2 += 12
            if p2 <= hi:
                p = p2; moved += 1
            else:
                dropped += 1; continue
        elif p > hi:
            dropped += 1; continue
        out.append((s, e, p))
    clean[nm] = out
    range_log[nm] = (moved, dropped, len(notes))

# S3c: exact same-pitch accompaniment notes overlapping the new melody are owned by Lead now
mel_active = collections.defaultdict(set)
for s, e, p in melody_notes:
    for k in range(max(0, s), min(864, e)):
        mel_active[k].add(p)
dedupe_log = {}
def dedupe_against_melody(key):
    src = clean[key]; kept = []; removed = 0
    for s, e, p in src:
        dup = False
        for k in range(max(0, int(s)), min(864, int(e))):
            if p in mel_active.get(k, ()):
                dup = True; break
        if dup:
            removed += 1
        else:
            kept.append((s, e, p))
    dedupe_log[key] = (removed, len(src))
    return kept

tracks_final = {
    "1 Lead Melody": [(s, e, p) for s, e, p in melody_notes],
    "2 Strings": dedupe_against_melody("Strings"),
    "3 Piano": dedupe_against_melody("Piano"),
    "4 Guitar": dedupe_against_melody("Guitar"),
    "5 Banjo Pluck": dedupe_against_melody("Banjo/Pluck"),
    "6 Bass": clean["Bass"],
}
print("melody-duplicate dedupe (removed,total):", dedupe_log)

# v9 S3c weak-evidence filter (drop rel < 0.15 accompaniment notes from 4 backing parts)
filter_log = {}
for key in ["2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck"]:
    before = len(tracks_final[key])
    kept, removed = filter_weak(tracks_final[key], threshold=0.15)
    tracks_final[key] = kept
    filter_log[key] = (len(removed), before)
# v11 S3c: drop Guitar notes overlapping active Piano at same pitch (Guitar weak/louder -> Piano keeps)
piano_active = collections.defaultdict(set)
for s0, e0, p0 in tracks_final["3 Piano"]:
    for k in range(max(0, int(s0)), min(864, int(e0))):
        piano_active[k].add(p0)
kept_g = []; removed_g = []
for s0, e0, p0 in tracks_final["4 Guitar"]:
    if any(p0 in piano_active.get(k, ()) for k in range(max(0, int(s0)), min(864, int(e0)))):
        removed_g.append((s0, e0, p0))
    else:
        kept_g.append((s0, e0, p0))
tracks_final["4 Guitar"] = kept_g
print("guitar-vs-piano dedupe:", len(removed_g), "removed /", len(removed_g) + len(kept_g))
fill_log = apply_fills(tracks_final)
print("weak-evidence filter (removed,total):", filter_log)
print("fills:", fill_log)

# ================================================================ drums: v7 S3b layer
INTRO_LOW_ONLY = True
drums = build_drums_v7(DET_JSON, intro_low_only=INTRO_LOW_ONLY, mus_drums=mus_drums)
print("drum hits (v7 dettato-clean):", len(drums), "slots:", len({s for s, _ in drums}),
      "keys:", dict(collections.Counter(p for _, p in drums)))

# ================================================================ builders
def split_note_to_bars(qs, qe, p):
    out = []
    cur = qs
    first = True
    while cur < qe:
        bar = cur // BAR8
        if bar >= N_BARS: break
        pos = cur - bar * BAR8
        end = min(qe, (bar + 1) * BAR8)
        dur = end - cur
        last = end >= qe
        out.append((bar, pos, dur, p, (not first), (not last)))
        first = False
        cur = end
    return out

def add_header(m, inst_obj, clef_obj):
    m.insert(0, meter.TimeSignature('12/8'))
    m.insert(0, m21key.Key('g', 'minor'))
    m.insert(0, tempo.MetronomeMark(number=round(BPM_Q, 1)))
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
            el.tie = tie.Tie('stop') if (t_stop and not t_start) else (tie.Tie('start') if (t_start and not t_stop) else tie.Tie('continue'))
        container.insert(st, el)
        pos_ql = st + dur / 2.0
    if pos_ql < 6.0 - 1e-6:
        container.insert(pos_ql, note.Rest(quarterLength=6.0 - pos_ql))

def build_part(name, notes, clef_obj, inst_obj, dyn_map):
    part = stream.Part(); part.partName = name
    by_bar = collections.defaultdict(list)
    for qs, qe, p in notes:
        for bar, pos, dur, pitch_, t_stop, t_start in split_note_to_bars(qs, qe, p):
            by_bar[bar].append((pos, dur, pitch_, t_stop, t_start))
    vcounts = []
    for b in range(N_BARS):
        m = stream.Measure(number=b + 1)
        if b == 0:
            add_header(m, inst_obj, clef_obj)
        if b in dyn_map:
            m.insert(0, dynamics.Dynamic(dyn_map[b]))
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
        vcounts.append(len(voices))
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
    return part, vcounts

# ================================================================ drum MusicXML (W0 fix)
# MuseScore 4.7.5 mapping captured from a MIDI->MusicXML roundtrip: GM key p ->
# midi-unpitched = p + 1 (MusicXML 1-based), display position, notation notehead.
DRUM_MAP_JSON = OUT / "scripts" / "musescore_drum_map.json"
MUSE_DRUM = {int(k): v for k, v in json.loads(DRUM_MAP_JSON.read_text(encoding="utf-8")).items()}
DIV = 10080            # divisions per quarter (same as music21 export elsewhere in the score)
E8D = DIV // 2         # one eighth = 5040
DRUM_PART_ID = "PDRUMS"
DYN_SOUND = {"f": 88, "mf": 69, "ff": 100}
REST_TYPES = {1: ("eighth", False), 2: ("quarter", False), 3: ("quarter", True),
              4: ("half", False), 6: ("half", True), 8: ("whole", False), 12: ("whole", True)}

def _drum_iid(gm):
    return f"{DRUM_PART_ID}-I{MUSE_DRUM[gm]['midi_unpitched']}"

def _xml_escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def _drum_list_xml(used_keys):
    out = [f'    <score-part id="{DRUM_PART_ID}">',
           '      <part-name>7 Drums</part-name>',
           '      <part-abbreviation>Perc</part-abbreviation>',
           # MuseScore chooses the base playback instrument from the FIRST <score-instrument>
           # name: "Drum Kit" selects the full drum set (instrument id "drumset"/drum.group.set).
           # Without this, names like "Acoustic Snare" or "Bass Drum 1" can make MuseScore pick
           # toy-piano or a single bass-drum preset, silently breaking percussion playback.
           f'      <score-instrument id="{DRUM_PART_ID}-I0"><instrument-name>Drum Kit</instrument-name></score-instrument>']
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

def _dyn_xml(name):
    return ('      <direction>\n        <direction-type>\n'
            f'          <dynamics default-x="-36" default-y="-80">\n            <{name} />\n          </dynamics>\n'
            f'        </direction-type>\n        <sound dynamics="{DYN_SOUND[name]}" />\n      </direction>\n')

def build_drum_part_xml(drums_hits, dyn_map):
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
                     '        <time>\n          <beats>12</beats>\n          <beat-type>8</beat-type>\n        </time>\n'
                     '        <clef>\n          <sign>percussion</sign>\n        </clef>\n      </attributes>\n')
            L.append('      <direction>\n        <direction-type>\n          <metronome parentheses="no">\n'
                     '            <beat-unit>quarter</beat-unit>\n            <per-minute>139.5</per-minute>\n'
                     '          </metronome>\n        </direction-type>\n        <sound tempo="139.5" />\n      </direction>\n')
        if b in dyn_map:
            L.append(_dyn_xml(dyn_map[b]))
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

def inject_drum_part(xml_path, drums_hits, dyn_map):
    s = xml_path.read_text(encoding="utf-8")
    part_xml, list_xml = build_drum_part_xml(drums_hits, dyn_map)
    if "  </part-list>" not in s or "</score-partwise>" not in s:
        raise RuntimeError("unexpected music21 MusicXML layout; cannot inject drum part")
    s = s.replace("  </part-list>", list_xml + "\n  </part-list>", 1)
    s = s.replace("</score-partwise>", part_xml + "</score-partwise>", 1)
    xml_path.write_text(s, encoding="utf-8")

# ================================================================ assemble
SPECS = [
    ("1 Lead Melody", clef.TrebleClef(), instrument.Flute(), {0: 'mf', 5: 'f', 19: 'ff', 35: 'mf', 44: 'ff', 68: 'mf'}),
    ("2 Strings", clef.TrebleClef(), instrument.StringInstrument(), {0: 'p', 5: 'mp', 51: 'mf'}),
    ("3 Piano", clef.TrebleClef(), instrument.Piano(), {0: 'mf'}),
    ("4 Guitar", clef.TrebleClef(), instrument.ElectricGuitar(), {0: 'p', 51: 'mp'}),
    ("5 Banjo Pluck", clef.TrebleClef(), instrument.Banjo() if hasattr(instrument, 'Banjo') else None, {0: 'mp'}),
    ("6 Bass", clef.BassClef(), instrument.ElectricBass(), {0: 'f'}),
]
score = stream.Score()
score.metadata = metadata.Metadata()
score.metadata.title = "千秋岁 - 总谱 v11"
score.metadata.composer = "原曲 Erik Couttolenc / VISION SOUND / Vapestor / MSR · 机器扒谱草稿 v11"

metrics = []
for pname, cl, inst_obj, dyn_map in SPECS:
    notes = tracks_final[pname]
    p, vc = build_part(pname, notes, cl, inst_obj, dyn_map)
    score.insert(0, p)
    metrics.append({"part": pname, "notes": len(notes), "voices_mean": round(float(np.mean(vc)), 2),
                    "voices_max": int(max(vc)), "dyn": dyn_map})

DRUM_DYN = {0: 'ff', 1: 'ff', 5: 'mf', 19: 'f', 51: 'ff'}
xml_path = OUT / "千秋岁_总谱_v11.musicxml"
score.write("musicxml", fp=str(xml_path))
inject_drum_part(xml_path, drums, DRUM_DYN)
expr_stats = apply_expression_v9(xml_path)
print("expression:", expr_stats)
print("wrote", xml_path, xml_path.stat().st_size)
metrics.append({"part": "7 Drums", "notes": len(drums), "voices_mean": None, "voices_max": None,
                "dyn": DRUM_DYN, "keys": len({p for _, p in drums})})

# QA doc
L = ["# 千秋岁 总谱 v11 构建摘要（S3c Piano/Guitar 排他 + Lead 力度）", ""]
L.append(f"- 输出：`千秋岁_总谱_v11.musicxml`（{xml_path.stat().st_size/1024:.0f} KB）；来源 `build_full_score_v11.py`。")
L.append("- 相对 v7 的改动：**主旋律重构（S3d，no-fold CQT-guided Viterbi + 模型候选）+ 伴奏中与新旋律同音重叠的音符清理（S3c）**；其余声部/鼓与 v7 一致。")
L.append("- 主旋律：%d 音；伴奏同音清理：%s。" % (len(melody_notes), dedupe_log))
L.append("- 鼓与其余设置：")
L.append("  1. 每个 GM 鼓键写入独立的 `<score-instrument>` + `<midi-instrument><midi-unpitched>GM+1</midi-unpitched>`（MuseScore 4.7.5 的 midi-unpitched 为 1-based），每个鼓音符带自己的 `<instrument id>`。")
L.append("  2. 每个鼓键使用 MuseScore 对应显示音高/符头（映射表 `scripts/musescore_drum_map.json`，由 MIDI→MusicXML 往返实测得到）；同一槽多键在同一 voice 内用 `<chord/>` 保留，不再因显示音高碰撞丢击。")
L.append("  3. 鼓击数 = %d；不同 GM 键 %d 种；力度：%s。" % (len(drums), len({p for _, p in drums}), DRUM_DYN))
L.append("")
L.append("| 声部 | 音符数 | 每小节声部均值/最大 | 力度 |")
L.append("|---|---|---|---|")
for m in metrics:
    L.append(f"| {m['part']} | {m['notes']} | {m['voices_mean']} / {m['voices_max']} | {m['dyn']} |")
L.append("")
(OUT / "总谱v11_构建摘要.md").write_text("\n".join(L), encoding="utf-8")
print("metrics:", [(m['part'], m['notes']) for m in metrics])
