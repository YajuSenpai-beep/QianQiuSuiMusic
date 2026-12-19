"""Build the final 千秋岁 transcription (07_成品) from the two model drafts.

Inputs
  05_Dettato/千秋岁_dettato.json                dettato raw output
  05_MuScriptor/千秋岁_muscriptor-small.mid      MuScriptor-small output
  01_Source/...flac                              original audio (for CQT evidence)
  06_骨架/grid.json                              grid constants (12/8, 139.5 BPM quarter)

Outputs (07_成品/)
  千秋岁_总谱.mid           final merged quantized multi-track MIDI (12/8, 139.5 BPM)
  千秋岁_主旋律.mid         adjudicated lead melody (with confidence in analysis json)
  千秋岁_和弦参考.mid       chord blocks
  lead_sheet.musicxml       melody + chord symbols + bass, for MuseScore
  千秋岁_简谱和弦谱.md       readable lead sheet (median + chords)
  千秋岁_简谱和弦谱.html     printable version
  分析数据.json             beats/chords/melody/bass with confidence flags
  成品说明.md               what was done + caveats
"""
import sys
import os
import json
import collections
from pathlib import Path

sys.path.append(r"D:\Anaconda3\Lib\site-packages")           # pretty_midi, music21(for xml via MinerU env below)
sys.path.insert(0, r"D:\transcribe_work\pkgs")                # music21 lives here

import numpy as np
import pretty_midi

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "07_成品"
OUT.mkdir(exist_ok=True)
DET_JSON = ROOT / "05_Dettato" / "千秋岁_dettato.json"
MUS_MID = ROOT / "05_MuScriptor" / "千秋岁_muscriptor-small.mid"
FLAC = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"

E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BEAT = 3 * E8
BPM_Q = 60.0 / (2 * E8)        # quarter BPM 139.5
N_BARS = 72
N_BEAT = N_BARS * 4
NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
FLAT = {'C#': 'D♭', 'D#': 'E♭', 'F#': 'F♯', 'G#': 'A♭', 'A#': 'B♭'}
GMIN_SCALE = {7, 9, 10, 0, 2, 3, 5}      # G A Bb C D Eb F
# diatonic triad quality in G natural minor, used only to fill missing thirds (marked *)
DIATONIC_Q = {7: 'm', 9: '', 10: '', 0: 'm', 2: 'm', 3: '', 5: ''}  # G,A,Bb,C,D,Eb,F
SECTIONS = [("前奏 Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43),
            ("D", 44, 50), ("E", 51, 67), ("尾奏 Outro", 68, 71)]
PC_SOLFA = {10: '1', 0: '2', 2: '3', 3: '4', 5: '5', 7: '6', 9: '7'}  # 1 = Bb
SOLFA_BASE = 58  # Bb3 = 1 (middle register)

def disp(lab):
    if lab in ('-', ''):
        return lab
    root = lab[:2] if lab[1:2] == '#' else lab[:1]
    return FLAT.get(root, root) + lab[len(root):]

def disp_note(p):
    p = int(p)
    n = NAMES[p % 12]
    return FLAT.get(n, n) + str(p // 12 - 1)

def qidx(t):
    return int(round((t - BAR0) / E8))

def quantize(notes, min_dur=0.0):
    """[(on, off, pitch, vel)] -> [(qs, qe, pitch, vel)] on the 8th grid, clamped at 0."""
    out = []
    for on, off, p, v in notes:
        if off - on < min_dur:
            continue
        qs = max(0, qidx(on))
        qe = max(qs + 1, qidx(off))
        out.append((qs, qe, int(p), int(round(v))))
    return out

# ---------------------------------------------------------------- load sources
raw = json.loads(DET_JSON.read_text(encoding="utf-8"))
det_perf = {t["name"]: np.array(t["notes"], dtype=float) for t in raw["tracks"]}
mus_raw = pretty_midi.PrettyMIDI(str(MUS_MID))
mus_perf = {i.name: np.array([[n.start, n.end, n.pitch, n.velocity] for n in i.notes], dtype=float)
            for i in mus_raw.instruments}
DET_DRUM = "Drums"
MUS_DRUM = "drums"

# ---------------------------------------------------------------- audio evidence (computed by audio_evidence.py)
EVID = Path(r"D:\transcribe_work\qianqiu_evidence.npz")
_ev = np.load(str(EVID))
low_beat = _ev["low_beat"]       # (288, 12) per-beat low-band chroma (C1..B3), normalized
sal_beat = _ev["sal_beat"]       # (288, 128) per-beat CQT pitch salience, normalized
mid_chroma = _ev["mid_chroma"]   # (288, 12) per-beat mid-register chroma, normalized
_mel_max = sal_beat[:, 60:97].max(1) + 1e-9

def sal_rel(b, p):
    return float(sal_beat[b, p] / (_mel_max[b] if p >= 60 else 1.0))

# ---------------------------------------------------------------- beat-level bass adjudication
def bass_pc_in_beat(notes, a, e):
    ov = collections.Counter()
    for on, off, p, v in notes:
        ol = min(off, e) - max(on, a)
        if ol > 0.05:
            ov[int(p) % 12] += ol
    return max(ov, key=ov.get) if ov else None

bass_decision = []   # per beat: (root_pc, source)  source: both/lowchroma/det/mus/guess
for b in range(N_BEAT):
    a = BAR0 + b * BEAT
    e = a + BEAT
    d = bass_pc_in_beat(det_perf["synth bass"], a, e)
    m = bass_pc_in_beat(mus_perf["electric bass"], a, e)
    if d is not None and m is not None:
        if d == m:
            root, src = d, "both"
        else:
            root, src = (d, "det(chroma)") if low_beat[b, d] >= low_beat[b, m] else (m, "mus(chroma)")
    elif d is not None:
        root, src = d, "det"
    elif m is not None:
        root, src = m, "mus"
    else:
        root = max(GMIN_SCALE, key=lambda k: low_beat[b, k])
        src = "guess"
    bass_decision.append([int(root), src])

# ---------------------------------------------------------------- combined-note chord detection
PITCHED_DET = ["electric guitar", "piano", "banjo", "string ensemble", "synth lead"]
PITCHED_MUS = ["distorted electric guitar", "acoustic piano", "string ensemble"]

def pcs_in_beat(track_lists, a, e):
    tot = np.zeros(12)
    for notes in track_lists:
        w = collections.Counter()
        for on, off, p, v in notes:
            ol = min(off, e) - max(on, a)
            if ol > 0.04:
                w[int(p) % 12] += ol
        s = sum(w.values())
        if s > 0:
            for k, val in w.items():
                tot[k] += val / s
    return tot / (tot.sum() + 1e-9)

beat_chords = []   # dict per beat
for b in range(N_BEAT):
    a = BAR0 + b * BEAT
    e = a + BEAT
    root, bsrc = bass_decision[b]
    pc = pcs_in_beat([det_perf[k] for k in PITCHED_DET] + [mus_perf[k] for k in PITCHED_MUS], a, e)
    # audio mid-register chroma (C3..C6)
    cs = mid_chroma[b]
    maj_w = pc[(root + 4) % 12] + 0.10 * max(0.0, cs[(root + 4) % 12] - cs[(root + 3) % 12])
    min_w = pc[(root + 3) % 12] + 0.10 * max(0.0, cs[(root + 3) % 12] - cs[(root + 4) % 12])
    if maj_w + min_w < 0.06:
        q = '5'
        suggested = False
    else:
        q = '' if maj_w >= min_w else 'm'
        suggested = False
    if q != '5' and pc[(root + 10) % 12] > 0.22:
        q += '7'
    detect = disp(NAMES[root] + q) + ('?' if bsrc == 'guess' else '')
    disp_lab = detect
    if q == '5':
        # display a playable triad from the G-minor scale, marked with *
        sq = DIATONIC_Q.get(root, '')
        disp_lab = disp(NAMES[root] + sq) + '*' + ('?' if bsrc == 'guess' else '')
    beat_chords.append({
        "beat": b, "bar": b // 4, "beat_in_bar": b % 4 + 1, "root_pc": int(root), "bass_src": bsrc,
        "detected": detect, "display": disp_lab,
        "maj3": round(float(maj_w), 3), "min3": round(float(min_w), 3),
    })

def bar_chord_display(b):
    rows = [beat_chords[b * 4 + j]["display"] for j in range(4)]
    merged = []
    for j, c in enumerate(rows):
        if merged and merged[-1][0] == c:
            merged[-1][2] = j + 1
        else:
            merged.append([c, j + 1, j + 1])
    parts = []
    for c, s, e in merged:
        if s == 1 and e == 4:
            parts.append(c)
        elif s == e:
            parts.append(f"{c}({s})")
        else:
            parts.append(f"{c}({s}-{e})")
    return " ".join(parts), rows

def chord_symbol_for_xml(disp_lab):
    s = disp_lab.rstrip('?').replace('*', '')
    s = s.replace('B♭', 'B-').replace('E♭', 'E-').replace('A♭', 'A-').replace('D♭', 'D-').replace('F♯', 'F#')
    # 'G7' etc fit music21; 'Gm7' fits; 'G5' fits (power chord symbol may be understood as 'G5'? use 'G' fallback)
    if s.endswith('5') and not s.endswith('m5'):
        s = s[:-1]
    return s

# ---------------------------------------------------------------- melody adjudication
def top_voice_pool(track_list, min_dur):
    pool = collections.defaultdict(list)
    for notes in track_list:
        for on, off, p, v in notes:
            if off - on < min_dur:
                continue
            qs = qidx(on)
            if qs < 0:
                continue
            qe = max(qs + 1, qidx(off))
            pool[qs].append((int(p), qe))
    out = {}
    for s, lst in pool.items():
        p, qe = max(lst, key=lambda x: x[0])
        out[s] = (p, qe)
    return out

det_top = top_voice_pool([det_perf["string ensemble"], det_perf["synth lead"]], 0.12)
mus_top = top_voice_pool([mus_perf["string ensemble"]], 0.08)
slots = sorted(set(det_top) | set(mus_top))

melody = []
prev = None
for s in slots:
    b = s // 3
    root = beat_chords[b]["root_pc"]
    cands = {}
    for name, pool in (("det", det_top), ("mus", mus_top)):
        if s in pool:
            p, qe = pool[s]
            if p in cands:
                cands[p]["dur"] = max(cands[p]["dur"], qe - s)
                cands[p]["src"] += "+" + name
            else:
                cands[p] = {"dur": qe - s, "src": name}
    scored = []
    for p, info in cands.items():
        pc = p % 12
        rel = sal_rel(b, p)
        sc = rel
        others = [q for q in cands if q != p]
        agree = any(q % 12 == pc for q in others)
        if agree:
            sc += 0.35
        sc += 0.05 if pc in GMIN_SCALE else -0.35
        if pc in (root, (root + 7) % 12, (root + 4) % 12, (root + 3) % 12):
            sc += 0.15
        if p > 86:
            sc -= 0.10
        if p < 60:
            sc -= 0.10
        if prev is not None:
            sc -= 0.0015 * min(abs(p - prev), 24)
        scored.append((sc, p, info, agree))
    scored.sort(key=lambda x: -x[0])
    sc, p, info, agree = scored[0]
    alt = [disp_note(x[1]) for x in scored[1:3]]
    pcc = p % 12
    chordtone = pcc in (root, (root + 7) % 12, (root + 4) % 12, (root + 3) % 12)
    rel = sal_rel(b, p)
    if agree:
        conf = "H"
    elif rel >= 0.45 or (rel >= 0.22 and pcc in GMIN_SCALE and chordtone):
        conf = "M"
    else:
        conf = "L"
    melody.append({"slot": int(s), "bar": s // 12, "pos": s % 12, "pitch": int(p),
                   "midi": int(p), "dur8": int(info["dur"]), "src": info["src"],
                   "conf": conf, "score": round(float(sc), 2), "alt": alt})
    prev = p

# ---------------------------------------------------------------- build merged tracks
def merge_dedupe(track_lists, min_dur=0.0):
    """Quantize several performance track lists into one list; drop exact duplicates (same slot+pitch)."""
    best = {}
    for notes in track_lists:
        for qs, qe, p, v in quantize(notes, min_dur):
            key = (qs, p)
            if key not in best or qe > best[key][1]:
                best[key] = (qs, qe, p, v)
    return sorted(best.values())

q_strings = merge_dedupe([det_perf["string ensemble"], mus_perf["string ensemble"]], 0.08)
q_piano = merge_dedupe([det_perf["piano"], mus_perf["acoustic piano"]], 0.05)
q_guitar = merge_dedupe([det_perf["electric guitar"], mus_perf["distorted electric guitar"]], 0.05)
q_banjo = merge_dedupe([det_perf["banjo"]], 0.05)
q_drums = quantize(det_perf[DET_DRUM])

# final bass: per beat use the winner model's bass notes (onset in that beat)
det_bass_q = quantize(det_perf["synth bass"])
mus_bass_q = quantize(mus_perf["electric bass"])
q_bass = []
for b in range(N_BEAT):
    src = bass_decision[b][1]
    use_det = src in ("both", "det", "det(chroma)", "guess")
    notes = det_bass_q if use_det else mus_bass_q
    sel = [n for n in notes if n[0] // 3 == b]
    if not sel and src in ("det(chroma)", "guess"):
        # no dettato note in this beat after all -> fall back to muscriptor
        sel = [n for n in mus_bass_q if n[0] // 3 == b]
    q_bass.extend(sel)
q_bass = sorted(set(q_bass))
# keep the bass monophonic: trim any note that overlaps the next onset
_bass_mono = []
for i, (qs, qe, pch, v) in enumerate(q_bass):
    if i + 1 < len(q_bass) and q_bass[i + 1][0] < qe:
        qe = q_bass[i + 1][0]
    if qe > qs:
        _bass_mono.append((qs, qe, pch, v))
q_bass = _bass_mono

# melody track
q_melody = [(m["slot"], m["slot"] + m["dur8"], m["pitch"], 100) for m in melody]
# clip overlaps so melody stays monophonic
for i in range(len(q_melody) - 1):
    if q_melody[i][1] > q_melody[i + 1][0]:
        q_melody[i] = (q_melody[i][0], q_melody[i + 1][0], q_melody[i][2], q_melody[i][3])
q_melody = [n for n in q_melody if n[1] > n[0]]
# keep the melody metadata (dur8) in sync with the clipped monophonic notes
_dur_by_slot = {(qs, p): qe - qs for qs, qe, p, v in q_melody}
for m in melody:
    m["dur8"] = int(_dur_by_slot.get((m["slot"], m["pitch"]), 1))

# chord blocks (suggested triads for display; fall back to detected 5 if root not diatonic)
PC_FROM_DISP = {'B♭': 10, 'E♭': 3, 'A♭': 8, 'D♭': 1, 'F♯': 6}

def chord_intervals(lab):
    s = lab.rstrip('?').replace('*', '')
    root = s[:2] if s[1:2] in ('#', '♭', '♯') else s[:1]
    q = s[len(root):]
    if root in PC_FROM_DISP:
        root_pc = PC_FROM_DISP[root]
    else:
        root_pc = NAMES.index(root)
    iv = {'': [0, 4, 7], 'm': [0, 3, 7], '7': [0, 4, 7, 10], 'm7': [0, 3, 7, 10], 'maj7': [0, 4, 7, 11]}.get(q)
    if iv is None:  # e.g. 'dim'
        iv = [0, 3, 7] if root_pc in GMIN_SCALE else [0, 4, 7]
    return root_pc, iv

q_chordblocks = []
b = 0
while b < N_BEAT:
    lab = beat_chords[b]["display"]
    e = b
    while e + 1 < N_BEAT and beat_chords[e + 1]["display"] == lab:
        e += 1
    if lab != '-':
        rpc, iv = chord_intervals(lab)
        for off in (48,):   # octave 3
            for i in iv:
                q_chordblocks.append((b * 3, (e + 1) * 3, off + rpc + i, 70))
    b = e + 1

# ---------------------------------------------------------------- write MIDI files
def write_midi(path, tracks, tempo=BPM_Q):
    pm = pretty_midi.PrettyMIDI(initial_tempo=tempo)
    pm.time_signature_changes.append(pretty_midi.TimeSignature(12, 8, 0.0))
    for name, prog, is_drum, notes in tracks:
        inst = pretty_midi.Instrument(program=prog, is_drum=is_drum, name=name)
        for qs, qe, p, v in notes:
            inst.notes.append(pretty_midi.Note(velocity=max(1, min(127, int(v))), pitch=int(p),
                                               start=BAR0 + qs * E8, end=BAR0 + qe * E8))
        pm.instruments.append(inst)
    pm.write(str(path))

write_midi(OUT / "千秋岁_总谱.mid", [
    ("Lead Melody", 73, False, q_melody),
    ("Strings", 48, False, q_strings),
    ("Piano", 0, False, q_piano),
    ("Guitar", 29, False, q_guitar),
    ("Banjo/Pluck", 105, False, q_banjo),
    ("Bass", 33, False, q_bass),
    ("Drums", 0, True, q_drums),
])
write_midi(OUT / "千秋岁_主旋律.mid", [("Lead Melody", 73, False, q_melody)])
write_midi(OUT / "千秋岁_和弦参考.mid", [("Chords", 0, False, q_chordblocks)])

# ---------------------------------------------------------------- music21 lead sheet (MusicXML)
from music21 import stream, note, chord, meter, key, tempo, harmony, clef, metadata, layout, bar

def solfa_of(p):
    rel = p - SOLFA_BASE
    octv = rel // 12
    pc = p % 12
    deg = PC_SOLFA.get(pc, '?')
    if pc not in PC_SOLFA:
        # chromatic: raise/lower nearest degree
        if (pc - 1) % 12 in PC_SOLFA:
            deg = '#' + PC_SOLFA[(pc - 1) % 12]
        elif (pc + 1) % 12 in PC_SOLFA:
            deg = 'b' + PC_SOLFA[(pc + 1) % 12]
    mark = "'" * octv if octv > 0 else "," * (-octv)
    return deg + mark

from music21 import tie as m21tie

def build_m21_part(name, notes_q, clef_obj, with_chords=False, with_header=False):
    """Measure-by-measure music21 Part on the 12/8 grid (octave/eighth = 0.5 quarterLength)."""
    part = stream.Part()
    part.partName = name
    part.partId = name
    by_bar = collections.defaultdict(list)   # bar -> list of (pos8, dur8, pitch, tie_tag)
    for qs, qe, pitch, vel in sorted(notes_q, key=lambda x: x[0]):
        qs = max(0, int(qs))
        qe = int(qe)
        if qe <= qs:
            continue
        first = True
        cur = qs
        while cur < qe and cur < N_BARS * 12:
            bar = cur // 12
            pos = cur % 12
            seg = min(qe - cur, 12 - pos)
            last = (cur + seg) >= qe
            tag = "none" if (first and last) else ("start" if first else ("stop" if last else "continue"))
            by_bar[bar].append((pos, seg, int(pitch), tag))
            first = False
            cur += seg
    for b in range(N_BARS):
        m = stream.Measure(number=b + 1)
        if with_header and b == 0:
            m.insert(0, clef_obj)
            m.insert(0, key.Key('g', 'minor'))
            m.insert(0, meter.TimeSignature('12/8'))
            m.insert(0, tempo.MetronomeMark(number=round(BPM_Q, 1)))
        if with_chords:
            prev_lab = None
            for j in range(4):
                lab = beat_chords[b * 4 + j]["display"]
                if lab != prev_lab and lab != '-':
                    cs = harmony.ChordSymbol(chord_symbol_for_xml(lab))
                    m.insert((j * 3) / 2.0, cs)
                prev_lab = lab
        pos_ql = 0.0
        for pos8, dur8, pitch, tag in sorted(by_bar.get(b, []), key=lambda x: x[0]):
            st = pos8 / 2.0
            if st > pos_ql + 1e-6:
                m.insert(pos_ql, note.Rest(quarterLength=st - pos_ql))
            n = note.Note(pitch, quarterLength=dur8 / 2.0)
            if tag != "none":
                n.tie = m21tie.Tie(tag)
            m.insert(st, n)
            pos_ql = st + dur8 / 2.0
        if pos_ql < 6.0 - 1e-6:
            m.insert(pos_ql, note.Rest(quarterLength=6.0 - pos_ql))
        part.append(m)
    return part

mel_part = build_m21_part("Lead Melody (with chords)", q_melody, clef.TrebleClef(), with_chords=True, with_header=True)
bass_part = build_m21_part("Bass", q_bass, clef.BassClef(), with_chords=False, with_header=True)
bass_part.insert(0, clef.BassClef())
sc = stream.Score()
sc.metadata = metadata.Metadata()
sc.metadata.title = "千秋岁 (A Year With A Thousand Autumns) - transcription draft"
sc.metadata.composer = "原曲 Erik Couttolenc / VISION SOUND / Vapestor / MSR · 机器扒谱"
sc.insert(0, mel_part)
sc.insert(0, bass_part)
try:
    sc.write('musicxml', fp=str(OUT / "lead_sheet.musicxml"))
    print("musicxml written (music21)")
except Exception as ex:
    print("musicxml write failed:", ex)

# ---------------------------------------------------------------- write JSON data
data = {
    "grid": {"eighth_s": E8, "bar0_s": BAR0, "bar_s": 12 * E8, "quarter_bpm": BPM_Q, "bar_eighths": 12, "n_bars": N_BARS},
    "sections": [{"name": n, "first_bar": a, "last_bar": b} for n, a, b in SECTIONS],
    "key": "G minor / Bb major (1 = Bb)",
    "beat_chords": beat_chords,
    "melody": melody,
    "bass_decision": bass_decision,
    "track_counts": {
        "melody": len(q_melody), "strings": len(q_strings), "piano": len(q_piano),
        "guitar": len(q_guitar), "banjo": len(q_banjo), "bass": len(q_bass), "drums": len(q_drums),
        "chordblocks": len(q_chordblocks),
    },
}
(OUT / "分析数据.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

# ---------------------------------------------------------------- markdown lead sheet
def dur_word(n8):
    return {1: '八分', 2: '四分', 3: '附点四分', 4: '四分+八分', 6: '两拍', 9: '三拍', 12: '全小节'}.get(n8, f'{n8}个八分')

L = []
L.append("# 千秋岁 · 成品扒谱（机器完成，未经人耳校对）")
L.append("")
L.append(f"- 调性：**G 小调 / 降 B 大调**（1 = ♭B，简谱中 `1`=B♭ 3 `2`=C4 `3`=D4 `4`=E♭4 `5`=F4 `6`=G4 `7`=A4；数字后 `'` 为高八度、`,` 为低八度）")
L.append(f"- 速度/拍号：四分音符 {BPM_Q:.1f} BPM；**12/8**（每小节 4 个附点四分拍），八分音符 = {E8:.3f}s")
L.append(f"- 小节起点：第 0 小节 = {BAR0:.3f}s，每小节 2.581s，共 {N_BARS} 小节")
L.append("- 和弦：`X*` 表示两个模型都只给出了根音+五度（检测为 X5），带 `*` 的三音是按 G 小调音阶补的；`?` 表示该拍没有低音证据、根音是按低频能量猜的。")
L.append("- 主旋律：括号内是位置（0–11，单位八分）和时值；无标记=中置信，`?`=低置信（两模型一致的高置信音符在 HTML 版里加粗）。")
L.append("")
for sname, s0, s1 in SECTIONS:
    t0 = BAR0 + s0 * 12 * E8
    t1 = min(BAR0 + (s1 + 1) * 12 * E8, 185.0)
    L.append(f"## {sname}（小节 {s0}–{s1}，{t0:.1f}–{t1:.1f}s）")
    L.append("")
    L.append("| 小节 | 时间 | 和弦（拍1 拍2 拍3 拍4） | 主旋律（位置:简谱/音名,时值） |")
    L.append("|---|---|---|---|")
    for b in range(s0, s1 + 1):
        rows = [beat_chords[b * 4 + j]["display"] for j in range(4)]
        t = BAR0 + b * 12 * E8
        mels = [m for m in melody if m["bar"] == b]
        if mels:
            ms = " ".join(f"{m['pos']}:{solfa_of(m['pitch'])}({disp_note(m['pitch'])},{dur_word(m['dur8'])}){'?' if m['conf'] == 'L' else ''}" for m in mels)
        else:
            ms = "—"
        L.append(f"| {b:02d} | {t:.1f} | {' / '.join(disp(r) for r in rows)} | {ms} |")
    L.append("")
L.append("## 说明")
L.append("")
L.append("- 贝斯逐拍清单与置信来源、全部 288 拍的和弦检测细节见 `分析数据.json`。")
L.append("- 多轨总谱见 `千秋岁_总谱.mid`（主旋律/弦乐/钢琴/吉他/拨弦/贝斯/鼓）；五线谱见 `lead_sheet.musicxml`。")
(OUT / "千秋岁_简谱和弦谱.md").write_text("\n".join(L), encoding="utf-8")

# ---------------------------------------------------------------- HTML lead sheet
def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

h = []
h.append("<!DOCTYPE html><html lang='zh'><head><meta charset='utf-8'><title>千秋岁 · 扒谱</title>")
h.append("""<style>
body{font-family:"Microsoft YaHei","PingFang SC",Segoe UI,sans-serif;margin:24px;color:#222;font-size:13px;}
h1{font-size:22px;margin:0 0 4px} h2{font-size:15px;margin:18px 0 6px;border-left:4px solid #1f6feb;padding-left:8px}
.meta{color:#555;margin-bottom:10px;line-height:1.6}
.row{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:6px}
.bar{border:1px solid #999;border-radius:4px;padding:3px 5px;min-width:132px;background:#fff}
.bar .n{font-size:10px;color:#888;float:right}
.ch{display:flex;font-weight:600;color:#0b4f9c;font-size:12.5px;gap:2px}
.ch span{flex:1;text-align:center;white-space:nowrap}
.ml{display:flex;gap:2px;margin-top:4px;min-height:20px;font-family:Consolas,"Courier New",monospace}
.ml span{flex:1;text-align:center;white-space:nowrap}
.h{font-weight:700}.l{color:#8a8a8a}.q{color:#b00}
.legend{font-size:12px;color:#555;background:#f5f7fa;border:1px solid #ddd;padding:8px 10px;border-radius:4px;margin:10px 0 14px;line-height:1.6}
@media print{body{margin:8mm;font-size:11px}.bar{min-width:118px} h2{page-break-after:avoid}}
</style></head><body>""")
h.append("<h1>千秋岁 · 扒谱（Lead Sheet）</h1>")
h.append(f"<div class='meta'>调性：G 小调 / 降 B 大调（1 = ♭B）｜ 速度：四分 {BPM_Q:.1f} BPM ｜ 拍号 12/8（每小节 4 拍，每拍 = 3 个八分）｜ 共 {N_BARS} 小节 ｜ 第 0 小节 {BAR0:.2f}s</div>")
h.append("<div class='legend'>每格 = 1 小节。上排：4 拍的和弦（粗蓝字）；下排：主旋律简谱 1=♭B，<span class='h'>粗体</span>=两模型一致，<span class='l'>灰字</span>=单模型，<span class='q'>?</span>=低置信。和弦带 <b>*</b>：两模型都只检测到根音+五度（X5），三音按 G 小调音阶补全；带 <b>?</b>：该拍无低音证据，根音为低频能量猜测。</div>")
for sname, s0, s1 in SECTIONS:
    t0 = BAR0 + s0 * 12 * E8
    t1 = min(BAR0 + (s1 + 1) * 12 * E8, 185.0)
    h.append(f"<h2>{esc(sname)}（小节 {s0}–{s1} · {t0:.1f}–{t1:.1f}s）</h2>")
    h.append("<div class='row'>")
    for b in range(s0, s1 + 1):
        rows = [beat_chords[b * 4 + j]["display"] for j in range(4)]
        cells = []
        for j in range(4):
            c = esc(rows[j]).replace('*', '<sup>*</sup>')
            if j > 0 and rows[j] == rows[j - 1]:
                c = "&nbsp;"
            cells.append(f"<span>{c}</span>")
        mels = [m for m in melody if m["bar"] == b]
        # place melody notes in beat columns (0-2 -> beat0, 3-5 -> beat1 ...)
        mcols = [[] for _ in range(4)]
        for m in mels:
            j = min(3, m["pos"] // 3)
            cls = "h" if m["conf"] == "H" else ("l" if m["conf"] == "L" else "")
            mark = "?" if m["conf"] == "L" else ""
            txt = f"{solfa_of(m['pitch'])}{mark}"
            mcols[j].append(f"<span class='{cls}'>{esc(txt)}</span>")
        for j in range(4):
            if not mcols[j]:
                mcols[j] = ["<span>&nbsp;</span>"]
        h.append("<div class='bar'><span class='n'>" + str(b) + "</span><div class='ch'>" + "".join(cells) + "</div><div class='ml'>" + "".join("<span>" + " ".join(x) + "</span>" for x in mcols) + "</div></div>")
    h.append("</div>")
h.append("<div class='legend'>文件：<code>千秋岁_总谱.mid</code>（多轨：主旋律/弦乐/钢琴/吉他/拨弦/贝斯/鼓），<code>千秋岁_主旋律.mid</code>，<code>千秋岁_和弦参考.mid</code>，<code>lead_sheet.musicxml</code>（MuseScore 可开），<code>分析数据.json</code>（逐拍置信度）。</div>")
h.append("</body></html>")
(OUT / "千秋岁_简谱和弦谱.html").write_text("\n".join(h), encoding="utf-8")

print("tracks:", data["track_counts"])
print("melody conf:", collections.Counter(m["conf"] for m in melody))
print("chord display counts:", collections.Counter(c["display"] for c in beat_chords).most_common(8))
print("wrote", OUT)
