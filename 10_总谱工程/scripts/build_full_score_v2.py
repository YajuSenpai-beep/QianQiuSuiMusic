"""Step 2 of 10_总谱工程: cleaned, true-duration multi-voice full score v2.

Changes vs v1
  - cross-part de-duplication of exact duplicates (same grid slot + same pitch),
    priority: Lead Melody > Bass > Strings > Banjo/Pluck > Piano > Guitar
  - out-of-range low notes lifted +12 semitones (Guitar < E2=40, Bass < E1=28)
  - chord-reduction no longer stretches short notes: notes with the same (onset, duration)
    form a chord; overlapping chord-units are packed into up to N real voices per measure
  - percussion noteheads: x for hats / cymbals / tambourine
Outputs: 千秋岁_总谱_v2.musicxml, 总谱v2_质检.md
"""
import sys, json, collections
from pathlib import Path

sys.path.insert(0, r"D:\transcribe_work\pkgs")
sys.path.insert(0, r"D:\Anaconda3\Lib\site-packages")
import pretty_midi
import numpy as np
from music21 import (stream, note, chord, meter, key, tempo, clef, instrument, pitch, tie,
                     percussion, metadata)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "10_总谱工程"
MIDI = ROOT / "07_成品" / "千秋岁_总谱.mid"

E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BPM_Q = 60.0 / (2 * E8)
N_BARS = 72
BAR8 = 12

pm = pretty_midi.PrettyMIDI(str(MIDI))
def qidx(t):
    return int(round((t - BAR0) / E8))

raw_tracks = {}
for inst in pm.instruments:
    if inst.is_drum:
        continue
    raw_tracks[inst.name] = sorted((max(0, qidx(n.start)), max(1, qidx(n.end)), int(n.pitch)) for n in inst.notes)
drum_inst = [i for i in pm.instruments if i.is_drum][0]
drums = [(max(0, qidx(n.start)), int(n.pitch)) for n in drum_inst.notes]

# ---------------------------------------------------------------- cleanup
RANGES = {"Lead Melody": (60, 96), "Strings": (36, 96), "Piano": (21, 108),
          "Guitar": (40, 84), "Banjo/Pluck": (46, 86), "Bass": (28, 55)}
PRIORITY = ["Lead Melody", "Bass", "Strings", "Banjo/Pluck", "Piano", "Guitar"]

clean = {}
range_log = {}
for nm, notes in raw_tracks.items():
    lo, hi = RANGES[nm]
    moved = dropped = 0
    out = []
    for s, e, p in notes:
        if p < lo:
            p2 = p + 12
            while p2 < lo:
                p2 += 12
            if p2 <= hi:
                p = p2; moved += 1
            else:
                dropped += 1; continue
        elif p > hi:
            dropped += 1; continue
        out.append((s, e, p))
    clean[nm] = out
    range_log[nm] = (moved, dropped, len(notes))

dedupe_log = {}
seen = {}
winner = {}
kept = {}
for nm in PRIORITY:
    k = []
    for s, e, p in clean[nm]:
        kp = (s, p)
        if kp in winner:
            dedupe_log.setdefault(nm, collections.Counter())[winner[kp]] += 1
            continue
        winner[kp] = nm
        k.append((s, e, p))
    kept[nm] = k
    dedupe_log.setdefault(nm, collections.Counter())
    dedupe_log[nm]["(kept)"] = len(k)

# residual same-slot same-pitch overlap check
sets = {nm: set((s, p) for s, e, p in kept[nm]) for nm in PRIORITY}
overlaps = {}
for i, a in enumerate(PRIORITY):
    for b in PRIORITY[i + 1:]:
        n = len(sets[a] & sets[b])
        if n:
            overlaps[f"{a}|{b}"] = n

# ---------------------------------------------------------------- helpers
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

def add_header(m, inst_obj, clef_obj):
    m.insert(0, meter.TimeSignature('12/8'))
    m.insert(0, key.Key('g', 'minor'))
    m.insert(0, tempo.MetronomeMark(number=round(BPM_Q, 1)))
    if inst_obj is not None:
        m.insert(0, inst_obj)
    if clef_obj is not None:
        m.insert(0, clef_obj)

def fill_container(container, keys_list, units):
    pos_ql = 0.0
    for key in sorted(keys_list, key=lambda k: (k[0], k[1])):
        pos, dur, t_stop, t_start = key
        pitches = sorted(set(units[key]))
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

def build_multi_voice_part(name, notes, clef_obj, inst_obj=None):
    part = stream.Part(); part.partName = name
    by_bar = collections.defaultdict(list)
    for qs, qe, p in notes:
        for bar, pos, dur, pitch_, t_stop, t_start in split_note_to_bars(qs, qe, p):
            by_bar[bar].append((pos, dur, pitch_, t_stop, t_start))
    voice_counts = []
    for b in range(N_BARS):
        m = stream.Measure(number=b + 1)
        if b == 0:
            add_header(m, inst_obj, clef_obj)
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
        voice_counts.append(len(voices))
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
    return part, voice_counts

# ---------------------------------------------------------------- drums
DRUM_MAP = {36: 'F4', 35: 'F4', 38: 'C5', 40: 'C5', 39: 'C5', 37: 'E4', 45: 'D5', 47: 'E5',
            48: 'E5', 50: 'D5', 43: 'D5', 41: 'E4', 42: 'G5', 44: 'G5', 46: 'G5',
            49: 'A5', 57: 'A5', 51: 'F5', 59: 'F5', 53: 'F5', 52: 'A5', 54: 'B5', 55: 'B5', 56: 'B5'}
X_KEYS = {42, 44, 46, 49, 57, 51, 53, 59, 52, 54, 55, 56}   # hats / cymbals / tambourine -> x notehead

def build_drum_part():
    part = stream.Part(); part.partName = "7 Drums"
    by_bar = collections.defaultdict(list)
    for qs, p in drums:
        bar = qs // BAR8
        if bar < N_BARS:
            by_bar[bar].append((qs - bar * BAR8, p))
    for b in range(N_BARS):
        m = stream.Measure(number=b + 1)
        if b == 0:
            add_header(m, instrument.Percussion(), clef.PercussionClef())
        groups = []
        for pos, p in sorted(by_bar.get(b, [])):
            if groups and groups[-1][0] == pos:
                groups[-1][1].append(p)
            else:
                groups.append((pos, [p]))
        pos_ql = 0.0
        for pos, ps in groups:
            st = pos / 2.0
            if st > pos_ql + 1e-6:
                m.insert(pos_ql, note.Rest(quarterLength=st - pos_ql))
            disp = {}
            for p in ps:
                d = DRUM_MAP.get(p, 'C5')
                disp[d] = disp.get(d, False) or (p in X_KEYS)
            ds = sorted(disp)
            if len(ds) == 1:
                u = note.Unpitched(); u.displayPitch = pitch.Pitch(ds[0]); u.quarterLength = 0.5
                if disp[ds[0]]:
                    u.notehead = 'x'
                m.insert(st, u)
            else:
                us = []
                for d in ds:
                    u = note.Unpitched(); u.displayPitch = pitch.Pitch(d)
                    if disp[d]:
                        u.notehead = 'x'
                    us.append(u)
                pc_ = percussion.PercussionChord(us); pc_.quarterLength = 0.5
                m.insert(st, pc_)
            pos_ql = st + 0.5
        if pos_ql < 6.0 - 1e-6:
            m.insert(pos_ql, note.Rest(quarterLength=6.0 - pos_ql))
        part.append(m)
    return part

# ---------------------------------------------------------------- assemble
SPECS = [
    ("1 Lead Melody", clef.TrebleClef(), instrument.Flute()),
    ("2 Strings", clef.TrebleClef(), instrument.StringInstrument()),
    ("3 Piano", clef.TrebleClef(), instrument.Piano()),
    ("4 Guitar", clef.TrebleClef(), instrument.ElectricGuitar()),
    ("5 Banjo Pluck", clef.TrebleClef(), instrument.Banjo() if hasattr(instrument, 'Banjo') else None),
    ("6 Bass", clef.BassClef(), instrument.ElectricBass()),
]
PMAP = {"1 Lead Melody": "Lead Melody", "2 Strings": "Strings", "3 Piano": "Piano",
        "4 Guitar": "Guitar", "5 Banjo Pluck": "Banjo/Pluck", "6 Bass": "Bass"}

score = stream.Score()
score.metadata = metadata.Metadata()
score.metadata.title = "千秋岁 - 总谱 v2"
score.metadata.composer = "原曲 Erik Couttolenc / VISION SOUND / Vapestor / MSR · 机器扒谱草稿 v2"

metrics = []
part_objs = []
for pname, cl, inst_obj in SPECS:
    src = PMAP[pname]
    p, vcounts = build_multi_voice_part(pname, kept[src], cl, inst_obj)
    part_objs.append(p)
    score.insert(0, p)
    units = collections.defaultdict(list)
    for s, e, pi in kept[src]:
        units[(s, e)].append(pi)
    sizes = [len(v) for v in units.values()]
    spans = [max(v) - min(v) for v in units.values()]
    ps = [pi for _, _, pi in kept[src]]
    metrics.append(dict(
        part=pname, raw=len(raw_tracks[src]), moved=range_log[src][0], dropped=range_log[src][1],
        after_range=len(clean[src]), kept=len(kept[src]),
        removed_dup=len(clean[src]) - len(kept[src]),
        chord_units=len(units), max_chord=max(sizes) if sizes else 0,
        chords_gt4=sum(1 for x in sizes if x > 4), span_gt14=sum(1 for x in spans if x > 14),
        voices_mean=round(float(np.mean(vcounts)), 2), voices_max=int(max(vcounts)),
        voice_dist={int(k): int(v) for k, v in sorted(collections.Counter(vcounts).items())},
        pitch_min=min(ps) if ps else None, pitch_max=max(ps) if ps else None,
    ))

drum_part = build_drum_part()
score.insert(0, drum_part)
metrics.append(dict(part="7 Drums", raw=len(drums), moved=0, dropped=0, after_range=len(drums),
                    kept=len(drums), removed_dup=0, chord_units=None, max_chord=None, chords_gt4=None,
                    span_gt14=None, voices_mean=None, voices_max=None, voice_dist=None,
                    pitch_min=None, pitch_max=None))

xml_path = OUT / "千秋岁_总谱_v2.musicxml"
score.write("musicxml", fp=str(xml_path))
print("wrote", xml_path, xml_path.stat().st_size)

# ---------------------------------------------------------------- QA report
L = ["# 千秋岁 总谱 v2 质检（步骤 2：清洗 + 真实时值多声部）", ""]
L.append(f"- 来源：`07_成品/千秋岁_总谱.mid`；输出：`千秋岁_总谱_v2.musicxml`（{xml_path.stat().st_size/1024:.0f} KB）")
L.append("- 规则：")
L.append("  1. 音域外的低音整体上移 12 半音（Guitar < E2=40；Bass < E1=28）；")
L.append("  2. 跨声部去重：同一八分网格槽 + 同一音高只留给优先级最高的声部（主旋律 > 贝斯 > 弦乐 > 拨弦 > 钢琴 > 吉他）；")
L.append("  3. 多声部记谱：同一 (起音, 时值) 的音合成一个和弦，互不重叠的和弦单元装进多个声部（不再拉长短音）；")
L.append("  4. 鼓组：踩镲/镲/铃鼓用 x 符头，其余普通符头。")
L.append("")
L.append("## 清洗账目")
L.append("")
L.append("| 声部 | 07 原始 | 音域外上移 | 丢弃 | 去重删除 | 保留 | 和弦单元 | 最大和弦 | >4 音和弦 | 跨度>14半音 | 每小节声部均值/最大 |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for m in metrics:
    if m["chord_units"] is None:
        L.append(f"| {m['part']} | {m['raw']} | 0 | 0 | 0 | {m['kept']} | — | — | — | — | — |")
    else:
        L.append(f"| {m['part']} | {m['raw']} | {m['moved']} | {m['dropped']} | {m['removed_dup']} | {m['kept']} | {m['chord_units']} | {m['max_chord']} | {m['chords_gt4']} | {m['span_gt14']} | {m['voices_mean']} / {m['voices_max']} |")
L.append("")
L.append("### 去重删除明细（各声部被谁抢走）")
for nm in PRIORITY:
    c = dedupe_log[nm]
    if len(c) > 1 or (c and "(kept)" in c and len(c) > 1):
        L.append(f"- {nm}: " + ", ".join(f"{k}×{v}" for k, v in c.items() if k != "(kept)"))
L.append("")
L.append("### 去重后仍存在的同槽同音重叠")
L.append(f"- 剩余冲突对: {overlaps if overlaps else '无'}")
L.append("")
L.append("### 声部数分布（每小节真实声部数）")
for m in metrics:
    if m["voice_dist"]:
        L.append(f"- {m['part']}: {m['voice_dist']}")
L.append("")
L.append("## 仍需步骤 3+ 处理")
L.append("- 仍有多声部小节（钢琴/吉他最多 3–5 个声部），版面较密；吉他有个别小节 5–7 个声部。")
L.append("- 钢琴/吉他宽和弦（>4 音或跨度 >14 半音）未拆左右手/未删音，只做了计数。")
L.append("- 弦乐/钢琴/吉他中仍有主旋律的八度叠奏（弦乐 64 个、钢琴 46、吉他 39、拨弦 7）——弦乐八度重复是正常配器，保留。")
L.append("- 鼓谱为通用五线显示位置，未指定 MuseScore 鼓组音色映射；x 符头只按类别区分。")
L.append("- 力度/表情/移调乐器未做。")
(OUT / "总谱v2_质检.md").write_text("\n".join(L), encoding="utf-8")
print("metrics:")
for m in metrics:
    print(" ", {k: m[k] for k in ("part", "raw", "moved", "removed_dup", "kept", "chord_units", "voices_mean", "voices_max")})
