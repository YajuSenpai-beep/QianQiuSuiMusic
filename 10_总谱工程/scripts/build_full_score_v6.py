"""v6 (W0 emergency fix): same note content as v5, but drums are written as real percussion MusicXML.

Why: v5 exported every drum note as <unpitched> B4 with no <midi-unpitched>/<instrument> mapping
(1442 notes, 138 hits lost to display-pitch collisions), so MuseScore played one drum sound for all.
v6 replaces the music21 drum part with a hand-written MusicXML part:
  - one <score-instrument> + <midi-instrument><midi-unpitched>GM+1</midi-unpitched> per GM drum key
  - every note carries <instrument id> plus its own display-step/octave/notehead (MuseScore 4.7.5
    mapping captured in scripts/musescore_drum_map.json)
  - all hit keys/slots preserved (no collision merge); same dynamics as v5 (f@0, mf@1, f@51).
The 6 pitched parts, melody and dynamics are byte-for-byte the v5 logic (isolates the drum fix).
Outputs: 千秋岁_总谱_v6.musicxml, 总谱v6_质检.md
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

# ================================================================ melody (Viterbi, octave folded)
ev = np.load(str(EVID))
sal = ev["sal_beat"]
mel_max = sal[:, 60:97].max(1) + 1e-9
def sal_rel(slot, p):
    b = min(287, slot // 3)
    return float(sal[b, p] / (mel_max[b] if p >= 60 else 1.0))

det_raw = {t["name"]: t["notes"] for t in json.loads(DET_JSON.read_text(encoding="utf-8"))["tracks"]}
def pool_from(raw, min_dur=0.08):
    tmp = collections.defaultdict(list)
    for n in raw:
        on, off, p = n[0], n[1], int(n[2])
        if off - on < min_dur: continue
        s = qidx(on)
        if s < 0: continue
        tmp[s].append((p, max(s + 1, qidx(off))))
    return {s: max(v) for s, v in tmp.items()}

srcs = {
    "lead": pool_from(det_raw["synth lead"]),
    "str": pool_from(det_raw["string ensemble"]),
    "mstr": pool_from(mus_tracks["string ensemble"]),
}
W = {"lead": 1.1, "str": 0.5, "mstr": 0.8}
beat_chords = json.loads(DATA_JSON.read_text(encoding="utf-8"))["beat_chords"]

def fold(p):
    while p < 67: p += 12
    while p > 82: p -= 12
    return p

slots = sorted(set().union(*[set(d) for d in srcs.values()]))
cand = {}
for s in slots:
    d = collections.defaultdict(lambda: {"w": 0.0, "src": set(), "dur": 1})
    for k, pool in srcs.items():
        if s in pool:
            p, qe = pool[s]
            f = fold(p)
            d[f]["w"] = max(d[f]["w"], W[k])
            d[f]["src"].add(k)
            d[f]["dur"] = max(d[f]["dur"], qe - s)
    cand[s] = d

DP, back = {}, {}
prev_s = None
for s in slots:
    b = min(287, s // 3)
    root = beat_chords[b]["root_pc"]
    ct = {root, (root + 7) % 12, (root + 4) % 12, (root + 3) % 12}
    best = {}
    for p, info in cand[s].items():
        pc = p % 12
        em = info["w"] + 0.5 * sal_rel(s, p) + 0.25 * float(len(info["src"]) >= 2) + 0.02 * min(info["dur"], 6)
        em += 0.12 if pc in ct else 0.0
        em += 0.05 if pc in GMIN else -0.5
        if "lead" not in info["src"] and info["dur"] <= 1:
            em -= 0.15
        if prev_s is not None:
            bs, bp = -1e9, None
            for pp, sc in DP[prev_s].items():
                d = abs(p - pp)
                tr = -0.07 * d - (0.4 if d > 9 else 0.0) - (0.45 if (d == 0 and s - prev_s <= 1) else 0.0)
                if sc + tr > bs:
                    bs, bp = sc + tr, pp
            best[p] = em + bs
            back[(s, p)] = (prev_s, bp)
        else:
            best[p] = em
            back[(s, p)] = (None, None)
    DP[s] = best
    prev_s = s

last = max(DP, key=lambda s: max(DP[s].values()))
p = max(DP[last], key=lambda x: DP[last][x])
path = []
s = last
while s is not None:
    path.append([s, p, dict(cand[s][p])])
    ps, pb = back[(s, p)]
    s, p = ps, pb
path = path[::-1]

# merge consecutive same-pitch notes with small gaps (<=2 eighths) into one sustained note
merged = []
for s, p, info in path:
    if merged and merged[-1][1] == p and s - (merged[-1][0] + merged[-1][2]) <= 2:
        merged[-1][2] = max(merged[-1][2], s - merged[-1][0] + info["dur"])
        merged[-1][3]["src"] |= info["src"]
    else:
        merged.append([s, p, int(info["dur"]), info])
melody_q = [(s, s + dur, p, 100) for s, p, dur, _ in merged]
# monophonic clip
for i in range(len(melody_q) - 1):
    if melody_q[i][1] > melody_q[i + 1][0]:
        melody_q[i] = (melody_q[i][0], melody_q[i + 1][0], melody_q[i][2], 100)
melody_q = [n for n in melody_q if n[1] > n[0]]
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

tracks_final = {
    "1 Lead Melody": [(qs, qe, p) for qs, qe, p, v in melody_q],
    "2 Strings": clean["Strings"],
    "3 Piano": clean["Piano"],
    "4 Guitar": clean["Guitar"],
    "5 Banjo Pluck": clean["Banjo/Pluck"],
    "6 Bass": clean["Bass"],
}

# ================================================================ drums: union + audio hat fill
drums_set = set(det_drums) | set(mus_drums)
fill_slots = json.loads(HAT_FILL.read_text(encoding="utf-8"))["hat_fill_slots"]
for s in fill_slots:
    if int(s) // 12 >= 5:           # no audio-derived hats in the intro (bars 0-4)
        drums_set.add((int(s), 42)) # closed hi-hat
# Intro (bars 0-4): original is a deep low boom; remove snare/clap/hats/cymbals from kit hits
HIGH_KEYS = {38, 40, 39, 37, 42, 44, 46, 49, 51, 52, 53, 54, 55, 56, 57, 59}
drums_set = {(s, p) for (s, p) in drums_set if not (s // 12 <= 4 and p in HIGH_KEYS)}
drums = sorted(drums_set)
print("drum hits (union + hat fill):", len(drums), " fill added:", len(fill_slots))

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
DYN_SOUND = {"f": 88, "mf": 69}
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
    ("1 Lead Melody", clef.TrebleClef(), instrument.Flute(), {0: 'mf', 19: 'f'}),
    ("2 Strings", clef.TrebleClef(), instrument.StringInstrument(), {0: 'p', 5: 'mp', 51: 'mf'}),
    ("3 Piano", clef.TrebleClef(), instrument.Piano(), {0: 'mf'}),
    ("4 Guitar", clef.TrebleClef(), instrument.ElectricGuitar(), {0: 'p', 51: 'mp'}),
    ("5 Banjo Pluck", clef.TrebleClef(), instrument.Banjo() if hasattr(instrument, 'Banjo') else None, {0: 'mp'}),
    ("6 Bass", clef.BassClef(), instrument.ElectricBass(), {0: 'f'}),
]
score = stream.Score()
score.metadata = metadata.Metadata()
score.metadata.title = "千秋岁 - 总谱 v6"
score.metadata.composer = "原曲 Erik Couttolenc / VISION SOUND / Vapestor / MSR · 机器扒谱草稿 v6"

metrics = []
for pname, cl, inst_obj, dyn_map in SPECS:
    notes = tracks_final[pname]
    p, vc = build_part(pname, notes, cl, inst_obj, dyn_map)
    score.insert(0, p)
    metrics.append({"part": pname, "notes": len(notes), "voices_mean": round(float(np.mean(vc)), 2),
                    "voices_max": int(max(vc)), "dyn": dyn_map})

DRUM_DYN = {0: 'f', 1: 'mf', 51: 'f'}
xml_path = OUT / "千秋岁_总谱_v6.musicxml"
score.write("musicxml", fp=str(xml_path))
inject_drum_part(xml_path, drums, DRUM_DYN)
print("wrote", xml_path, xml_path.stat().st_size)
metrics.append({"part": "7 Drums", "notes": len(drums), "voices_mean": None, "voices_max": None,
                "dyn": DRUM_DYN, "keys": len({p for _, p in drums})})

# QA doc
L = ["# 千秋岁 总谱 v6 质检（W0：鼓声部 MusicXML 键位修复）", ""]
L.append(f"- 输出：`千秋岁_总谱_v6.musicxml`（{xml_path.stat().st_size/1024:.0f} KB）；来源 `build_full_score_v6.py`。")
L.append("- 相对 v5 的唯一改动：**重建第 7 声部鼓的 MusicXML 写出**（6 个有音高声部的音符内容与力度逻辑与 v5 完全一致，用于隔离鼓修复效果）。")
L.append("- 修复内容：")
L.append("  1. 每个 GM 鼓键写入独立的 `<score-instrument>` + `<midi-instrument><midi-unpitched>GM+1</midi-unpitched>`（MuseScore 4.7.5 的 midi-unpitched 为 1-based），每个鼓音符带自己的 `<instrument id>`。")
L.append("  2. 每个鼓键使用 MuseScore 对应显示音高/符头（映射表 `scripts/musescore_drum_map.json`，由 MIDI→MusicXML 往返实测得到）；同一槽多键在同一 voice 内用 `<chord/>` 保留，不再因显示音高碰撞丢击。")
L.append("  3. 鼓击数 = %d（v5 XML 只有 1442 个 notehead、丢 138 击）；不同 GM 键 %d 种；力度同 v5：%s。" % (len(drums), len({p for _, p in drums}), DRUM_DYN))
L.append("")
L.append("| 声部 | 音符数 | 每小节声部均值/最大 | 力度 |")
L.append("|---|---|---|---|")
for m in metrics:
    L.append(f"| {m['part']} | {m['notes']} | {m['voices_mean']} / {m['voices_max']} | {m['dyn']} |")
L.append("")
(OUT / "总谱v6_构建摘要.md").write_text("\n".join(L), encoding="utf-8")
print("metrics:", [(m['part'], m['notes']) for m in metrics])
