"""Step 1 of 10_总谱工程: build a full multi-part MusicXML score from 07_成品/千秋岁_总谱.mid.

Parts:
  1 Lead Melody   (Flute)      monophonic, explicit durations + ties
  2 Strings       (Strings)    chord-reduced per onset (long sustains, pads)
  3 Piano         (Piano)      chord-reduced per onset
  4 Guitar        (E.Guitar)   chord-reduced per onset
  5 Banjo/Pluck   (Banjo)      chord-reduced per onset
  6 Bass          (E.Bass)     monophonic
  7 Drums         (Percussion) GM drum keys mapped to 5-line percussion staff positions

Outputs into 10_总谱工程/:
  千秋岁_总谱_v1.musicxml
  总谱v1_质检.md
"""
import sys, json, collections
from pathlib import Path
from fractions import Fraction

sys.path.insert(0, r"D:\transcribe_work\pkgs")
sys.path.insert(0, r"D:\Anaconda3\Lib\site-packages")
import pretty_midi
import numpy as np
from music21 import (stream, note, chord, meter, key, tempo, clef, instrument, pitch, tie,
                     percussion, metadata, layout)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "10_总谱工程"
MIDI = ROOT / "07_成品" / "千秋岁_总谱.mid"
DATA = ROOT / "07_成品" / "分析数据.json"

E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BPM_Q = 60.0 / (2 * E8)
N_BARS = 72
BAR8 = 12

data = json.loads(DATA.read_text(encoding="utf-8"))
sections = data["sections"]

pm = pretty_midi.PrettyMIDI(str(MIDI))
def qidx(t):
    return int(round((t - BAR0) / E8))

tracks = {}
for inst in pm.instruments:
    tracks[inst.name] = sorted((max(0, qidx(n.start)), max(1, qidx(n.end)), int(n.pitch)) for n in inst.notes)

# drums keep every hit (not a dict keyed by qs,qe)
drum_inst = [i for i in pm.instruments if i.is_drum][0]
drums = []
for n in drum_inst.notes:
    qs = max(0, qidx(n.start))
    drums.append((qs, qs + 1, int(n.pitch)))

DRUM_MAP = {36: 'F4', 35: 'F4', 38: 'C5', 40: 'C5', 39: 'C5', 37: 'E4', 45: 'D5', 47: 'E5',
            48: 'E5', 50: 'D5', 43: 'D5', 41: 'E4', 42: 'G5', 44: 'G5', 46: 'G5',
            49: 'A5', 57: 'A5', 51: 'F5', 59: 'F5', 53: 'F5', 52: 'A5', 54: 'B5', 55: 'B5', 56: 'B5'}
DRUM_LEGEND = [("36/35", "底鼓", "F4 下加间"), ("38/40/39", "军鼓", "C5 第三线"), ("37/41/43/45/47/48/50", "军鼓2/通鼓", "E4/D5/E5"),
               ("42/44/46", "踩镲(闭/开)", "G5 上加间"), ("49/57", "吊镲", "A5 上加线"), ("51/53/59", "叮叮镲", "F5 第五线"),
               ("54/55/56", "铃鼓/沙锤", "B5 上加线")]

def split_note_to_bars(qs, qe, p):
    """-> list of (bar, pos8, dur8, pitch, tie_stop, tie_start)."""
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

# ---------------------------------------------------------------- monophonic part builder
def add_header(m, first):
    if first:
        m.insert(0, meter.TimeSignature('12/8'))
        m.insert(0, key.Key('g', 'minor'))
        m.insert(0, tempo.MetronomeMark(number=round(BPM_Q, 1)))

def build_mono_part(name, notes, clef_obj, inst_obj=None):
    """notes: [(qs, qe, pitch)] non-overlapping."""
    part = stream.Part(); part.partName = name
    by_bar = collections.defaultdict(list)
    for qs, qe, p in notes:
        for bar, pos, dur, pitch_, t_stop, t_start in split_note_to_bars(qs, qe, p):
            by_bar[bar].append((pos, dur, pitch_, t_stop, t_start))
    for b in range(N_BARS):
        m = stream.Measure(number=b + 1)
        if b == 0:
            add_header(m, True)
            if inst_obj is not None:
                m.insert(0, inst_obj)
            m.insert(0, clef_obj)
        pos_ql = 0.0
        for pos, dur, pitch_, t_stop, t_start in sorted(by_bar.get(b, [])):
            st = pos / 2.0
            if st > pos_ql + 1e-6:
                m.insert(pos_ql, note.Rest(quarterLength=st - pos_ql))
            n = note.Note(int(pitch_), quarterLength=dur / 2.0)
            if t_stop or t_start:
                n.tie = tie.Tie('stop') if t_stop and not t_start else (tie.Tie('start') if t_start and not t_stop else tie.Tie('continue'))
            m.insert(st, n)
            pos_ql = st + dur / 2.0
        if pos_ql < 6.0 - 1e-6:
            m.insert(pos_ql, note.Rest(quarterLength=6.0 - pos_ql))
        part.append(m)
    return part

# ---------------------------------------------------------------- chord-reduced part builder
def build_chord_part(name, notes, clef_obj, inst_obj=None):
    """Single-voice chord reduction: at every onset, all notes starting there form one chord;
    chord duration = min(next onset, max segment end) - onset.  Long sustains are truncated at the next onset."""
    part = stream.Part(); part.partName = name
    by_bar = collections.defaultdict(list)   # bar -> list of segments
    for qs, qe, p in notes:
        for bar, pos, dur, pitch_, t_stop, t_start in split_note_to_bars(qs, qe, p):
            by_bar[bar].append((pos, dur, pitch_, t_stop, t_start))
    for b in range(N_BARS):
        m = stream.Measure(number=b + 1)
        if b == 0:
            add_header(m, True)
            if inst_obj is not None:
                m.insert(0, inst_obj)
            m.insert(0, clef_obj)
        segs = sorted(by_bar.get(b, []))
        # group by onset pos
        groups = []
        for seg in segs:
            if groups and groups[-1][0] == seg[0]:
                groups[-1][1].append(seg)
            else:
                groups.append((seg[0], [seg]))
        pos_ql = 0.0
        for gi, (pos, gsegs) in enumerate(groups):
            nxt = groups[gi + 1][0] if gi + 1 < len(groups) else BAR8
            max_end = max(pos + s[1] for s in gsegs)
            dur = min(nxt, max_end) - pos
            if dur <= 0:
                continue
            st = pos / 2.0
            if st > pos_ql + 1e-6:
                m.insert(pos_ql, note.Rest(quarterLength=st - pos_ql))
            ps = sorted(set(s[2] for s in gsegs))
            t_stop = any(s[3] for s in gsegs) and pos == 0
            t_start = (pos + dur >= BAR8) and any(s[4] for s in gsegs)
            if len(ps) == 1:
                el = note.Note(int(ps[0]), quarterLength=dur / 2.0)
            else:
                el = chord.Chord([pitch.Pitch(midi=int(q)) for q in ps], quarterLength=dur / 2.0)
            if t_stop or t_start:
                el.tie = tie.Tie('stop') if t_stop and not t_start else (tie.Tie('start') if t_start and not t_stop else tie.Tie('continue'))
            m.insert(st, el)
            pos_ql = st + dur / 2.0
        if pos_ql < 6.0 - 1e-6:
            m.insert(pos_ql, note.Rest(quarterLength=6.0 - pos_ql))
        part.append(m)
    return part

# ---------------------------------------------------------------- drums part
def build_drum_part():
    part = stream.Part(); part.partName = "Drums"
    by_bar = collections.defaultdict(list)
    for qs, qe, p in drums:
        bar = qs // BAR8
        if bar >= N_BARS:
            continue
        by_bar[bar].append((qs - bar * BAR8, p))
    for b in range(N_BARS):
        m = stream.Measure(number=b + 1)
        if b == 0:
            add_header(m, True)
            m.insert(0, instrument.Percussion())
            m.insert(0, clef.PercussionClef())
        segs = sorted(by_bar.get(b, []))
        groups = []
        for pos, p in segs:
            if groups and groups[-1][0] == pos:
                groups[-1][1].append(p)
            else:
                groups.append((pos, [p]))
        pos_ql = 0.0
        for pos, ps in groups:
            st = pos / 2.0
            if st > pos_ql + 1e-6:
                m.insert(pos_ql, note.Rest(quarterLength=st - pos_ql))
            disp = sorted(set(DRUM_MAP.get(p, 'C5') for p in ps))
            if len(disp) == 1:
                u = note.Unpitched(); u.displayPitch = pitch.Pitch(disp[0]); u.quarterLength = 0.5
                m.insert(st, u)
            else:
                us = []
                for d in disp:
                    u = note.Unpitched(); u.displayPitch = pitch.Pitch(d); us.append(u)
                pc_ = percussion.PercussionChord(us); pc_.quarterLength = 0.5
                m.insert(st, pc_)
            pos_ql = st + 0.5
        if pos_ql < 6.0 - 1e-6:
            m.insert(pos_ql, note.Rest(quarterLength=6.0 - pos_ql))
        part.append(m)
    return part

# ---------------------------------------------------------------- assemble
parts = [
    ("1 Lead Melody", tracks["Lead Melody"], "mono", clef.TrebleClef(), instrument.Flute()),
    ("2 Strings", tracks["Strings"], "chord", clef.TrebleClef(), instrument.StringInstrument()),
    ("3 Piano", tracks["Piano"], "chord", clef.TrebleClef(), instrument.Piano()),
    ("4 Guitar", tracks["Guitar"], "chord", clef.TrebleClef(), instrument.ElectricGuitar()),
    ("5 Banjo Pluck", tracks["Banjo/Pluck"], "chord", clef.TrebleClef(), instrument.Banjo() if hasattr(instrument, 'Banjo') else None),
    ("6 Bass", tracks["Bass"], "mono", clef.BassClef(), instrument.ElectricBass()),
]
score = stream.Score()
score.metadata = metadata.Metadata()
score.metadata.title = "千秋岁 (A Year With A Thousand Autumns) - full score v1 (machine draft)"
score.metadata.composer = "original: Erik Couttolenc / VISION SOUND / Vapestor / MSR"
part_objs = []
metrics = []
for pname, notes, mode, cl, inst_obj in parts:
    if mode == "mono":
        p = build_mono_part(pname, notes, cl, inst_obj)
    else:
        p = build_chord_part(pname, notes, cl, inst_obj)
    part_objs.append(p)
    score.insert(0, p)
    ms = p.getElementsByClass('Measure')
    dur = [round(float(m.duration.quarterLength), 2) for m in ms]
    els = [e for e in p.recurse().notes]
    pitches = []
    for e in els:
        if isinstance(e, note.Note):
            pitches.append(int(e.pitch.midi))
        elif isinstance(e, chord.Chord):
            pitches.extend([int(q.midi) for q in e.pitches])
    metrics.append(dict(part=pname, src_notes=len(notes), events=len(els), measures=len(ms),
                        measure_durs=sorted(set(dur)), min_pitch=min(pitches) if pitches else None,
                        max_pitch=max(pitches) if pitches else None))
drum_part = build_drum_part()
score.insert(0, drum_part)
ms = drum_part.getElementsByClass('Measure')
els = list(drum_part.recurse().notes)
metrics.append(dict(part="7 Drums", src_notes=len(drums), events=len(els), measures=len(ms),
                    measure_durs=sorted(set(round(float(m.duration.quarterLength), 2) for m in ms)),
                    min_pitch=None, max_pitch=None))

# group braces (visual)
try:
    sg = layout.StaffGroup([part_objs[1], part_objs[2], part_objs[3], part_objs[4]], name="Band", symbol="bracket", barTogether=True)
    score.insert(0, sg)
except Exception as ex:
    print("staff group skipped:", ex)

xml_path = OUT / "千秋岁_总谱_v1.musicxml"
score.write("musicxml", fp=str(xml_path))
print("wrote", xml_path, xml_path.stat().st_size)

# ---------------------------------------------------------------- QA report
L = ["# 千秋岁 总谱 v1 质检", ""]
L.append(f"- 来源：`07_成品/千秋岁_总谱.mid`（12/8，四分 {BPM_Q:.1f} BPM，72 小节，G 小调）")
L.append(f"- 输出：`千秋岁_总谱_v1.musicxml`（7 个声部，每声部 72 小节，小节必须 = 6.0 四分音符）")
L.append("")
L.append("| 声部 | 源音符数 | 谱面事件数 | 小节数 | 小节时长集合 | 音域 |")
L.append("|---|---|---|---|---|---|")
for m in metrics:
    rng = f"{m['min_pitch']}–{m['max_pitch']}" if m['min_pitch'] is not None else "—"
    L.append(f"| {m['part']} | {m['src_notes']} | {m['events']} | {m['measures']} | {m['measure_durs']} | {rng} |")
L.append("")
L.append("## 声部设定")
L.append("- 1 Lead Melody：长笛音色，单声部，保留原时值与休止，跨小节用延音线。")
L.append("- 2–5 Strings / Piano / Guitar / Banjo-Pluck：单谱表和弦化简（每个起音位置的所有音集合成一个和弦，时值到下一个起音；长音在下一个起音处截断）。")
L.append("- 6 Bass：单声部。")
L.append("- 7 Drums：打击乐谱，GM 鼓键位映射到五线谱显示位置：")
for k, nm, pos in DRUM_LEGEND:
    L.append(f"  - {k} = {nm} → {pos}")
L.append("")
L.append("## 已知限制（下一步路线见 总谱路线图.md）")
L.append("- 弦乐/钢琴/吉他/拨弦是同一套音符按起音合并的和弦化简，不是真正的多声部记谱；长音在下一个起音处被截断。")
L.append("- 钢琴/吉他原轨 10–12 音同时重叠，化简后一个和弦可能 5–8 个音，可演奏性未整理（超出手指跨度/八度重复等）。")
L.append("- 记谱音高=实际音高（未做移调乐器记谱）。")
L.append("- 鼓谱只映射显示位置，未区分符头样式（x 符头等）。")
L.append("- 力度/dynamics 未写入（全部默认）。")
(OUT / "总谱v1_质检.md").write_text("\n".join(L), encoding="utf-8")
print("metrics:")
for m in metrics:
    print(" ", m)
