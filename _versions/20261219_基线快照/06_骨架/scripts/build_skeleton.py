"""Build the 千秋岁 skeleton from the dettato draft (05_Dettato/千秋岁_dettato.json).

Outputs into 06_骨架/:
  grid.json                   grid constants + section map
  千秋岁_量化草稿.mid           dettato tracks snapped to the detected 12/8 grid
  千秋岁_主旋律.mid             top voice of the lead tracks (string ensemble + synth lead)
  千秋岁_和弦走位.mid           detected chords as sustained blocks (for listening / import)
  千秋岁_骨架报告.md            chord chart, melody in numbered notation (1=Bb), caveats

Grid (measured from the dettato onsets, 99% within 25 ms):
  eighth = 0.21506 s  (quarter = 139.5 BPM; dotted-quarter = 93.0 BPM)
  bar = 12 eighths (12/8 = 4 dotted-quarter beats) = 2.5807 s
  bar 0 starts at 0.4833 s; drums put snare on beat 2/4 and kick on beat 1/4 here.
Key: G minor / Bb major (1 flat) -- dettato note durations are 99% on {G,A,Bb,C,D,Eb,F}.
"""
import json
import os
import sys
import collections
from pathlib import Path

sys.path.append(r"D:\Anaconda3\Lib\site-packages")  # pretty_midi lives in the Anaconda env
import numpy as np
import pretty_midi
import soundfile as sf
import librosa

ROOT = Path(__file__).resolve().parents[2]
DET_JSON = ROOT / "05_Dettato" / "千秋岁_dettato.json"
FLAC = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
OUT = ROOT / "06_骨架"
OUT.mkdir(exist_ok=True)

E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BAR = 12 * E8
BPM = 60.0 / (2 * E8)
N_BARS = 72
SECTIONS = [
    ("前奏 Intro", 0, 4),
    ("A", 5, 18),
    ("B", 19, 34),
    ("C", 35, 43),
    ("D", 44, 50),
    ("E", 51, 67),
    ("尾奏 Outro", 68, 71),
]
NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
FLAT = {'A#': 'B♭', 'D#': 'E♭', 'G#': 'A♭', 'C#': 'D♭', 'F#': 'F#'}
GMINOR_SCALE = {7, 9, 10, 0, 2, 3, 5}  # G A Bb C D Eb F

def disp_pc(pc):
    n = NAMES[pc % 12]
    return FLAT.get(n, n)

def disp_label(lab):
    if lab in ('-', ''):
        return lab
    root = lab[:2] if lab[1:2] == '#' else lab[:1]
    return FLAT.get(root, root) + lab[len(root):]
# G minor (1 = Bb): pitch class relative to Bb -> jianpu degree
JIANPU = {10: '1', 0: '2', 2: '3', 3: '4', 5: '5', 7: '6', 9: '7'}  # pcs: Bb=1 C=2 D=3 Eb=4 F=5 G=6 A=7
JIANPU_BASE = 58  # Bb3 = 1 (middle register); 70 = Bb4 = high 1

raw = json.loads(DET_JSON.read_text(encoding="utf-8"))
tracks = {t["name"]: np.array(t["notes"], dtype=float) for t in raw["tracks"]}

# ---------------------------------------------------------------- quantize
def q_idx(t):
    return int(round((t - BAR0) / E8))

q_tracks = {}
for name, notes in tracks.items():
    is_drum = name == "Drums"
    out = []
    for on, off, p, vel in notes:
        qs = max(0, q_idx(on))
        qe = max(qs + 1, q_idx(off))
        if is_drum:
            qe = qs + 1  # one-eighth hit marker
        out.append((qs, qe, int(p), int(vel)))
    q_tracks[name] = out

# ---------------------------------------------------------------- quantized MIDI
def write_midi(path, track_notes, tempo=BPM, beats_per_bar=12, beat_unit=8):
    pm = pretty_midi.PrettyMIDI(initial_tempo=tempo)
    pm.time_signature_changes.append(pretty_midi.TimeSignature(beats_per_bar, beat_unit, 0.0))
    progs = {t["name"]: (t["program"], t["is_drum"]) for t in raw["tracks"]}
    for name, notes in track_notes.items():
        prog, is_drum = progs.get(name, (0, False))
        inst = pretty_midi.Instrument(program=int(prog), is_drum=bool(is_drum), name=name)
        for qs, qe, p, vel in notes:
            inst.notes.append(pretty_midi.Note(velocity=max(1, min(127, vel)), pitch=p,
                                               start=BAR0 + qs * E8, end=BAR0 + qe * E8))
        pm.instruments.append(inst)
    pm.write(str(path))

write_midi(OUT / "千秋岁_量化草稿.mid", q_tracks)

# ---------------------------------------------------------------- chords
y, sr = sf.read(str(FLAC))
y = y.mean(axis=1)
sr2 = 22050
y2 = librosa.resample(y, orig_sr=sr, target_sr=sr2)
yh = librosa.effects.harmonic(y2, margin=2.0)
CH = librosa.feature.chroma_cqt(y=yh, sr=sr2, hop_length=512, norm=2)
ch_times = librosa.frames_to_time(np.arange(CH.shape[1]), sr=sr2, hop_length=512)
Cq = np.abs(librosa.cqt(y=yh, sr=sr2, hop_length=512, fmin=librosa.note_to_hz('C2'), n_bins=24, bins_per_octave=12))
lowpc = np.stack([Cq[i::12].sum(0) for i in range(12)])

bass = tracks.get("synth bass", np.zeros((0, 4)))
pitched = {k: v for k, v in tracks.items() if k not in ("Drums", "synth bass")}
BEAT = 3 * E8

def beat_chord(b, j):
    a = BAR0 + (b * 12 + 3 * j) * E8
    e = a + BEAT
    idx = (ch_times >= a) & (ch_times < e)
    ca = CH[:, idx].mean(1) if idx.sum() else np.zeros(12)
    ca = ca / (ca.max() + 1e-9)
    lv = lowpc[:, idx].mean(1) if idx.sum() else np.zeros(12)
    # bass pitch class from dettato synth bass (duration weighted)
    ov = collections.Counter()
    for on, off, p, v in bass:
        ol = min(off, e) - max(on, a)
        if ol > 0.05:
            ov[int(p) % 12] += ol
    if ov:
        root = max(ov, key=ov.get)
    elif lv.sum() > 0:
        root = max(GMINOR_SCALE, key=lambda k: lv[k])
    else:
        root = None
    if root is None:
        return None
    # dettato note pitch-class weights inside this beat
    pc = np.zeros(12)
    for t in pitched.values():
        for on, off, p, v in t:
            ol = min(off, e) - max(on, a)
            if ol > 0.03:
                pc[int(p) % 12] += ol
    if pc.sum() > 0:
        pc = pc / pc.sum()
    else:
        pc = np.zeros(12)
    a3 = pc[(root + 4) % 12]
    m3 = pc[(root + 3) % 12]
    # audio chroma fallback contrast
    a3c = ca[(root + 4) % 12] - ca[(root + 3) % 12]
    a3 = a3 + 0.10 * max(0.0, a3c)
    m3 = m3 + 0.10 * max(0.0, -a3c)
    if a3 + m3 < 0.06:
        q = '5'
    elif a3 >= m3:
        q = ''
    else:
        q = 'm'
    lab = NAMES[root] + q
    # optional seventh if very clear on dettato notes
    if pc[(root + 10) % 12] > 0.22 and q != '5':
        lab += '7' if q == '' else '7'
    if not ov:
        lab += '?'   # no dettato bass in this beat -> root guessed from low-band chroma
    return lab, root

beat_lab = []
for b in range(N_BARS):
    row = []
    for j in range(4):
        r = beat_chord(b, j)
        row.append(r[0] if r else '-')
    beat_lab.append(row)

def bar_display(b):
    row = beat_lab[b]
    merged = []
    for j, c in enumerate(row):
        if merged and merged[-1][0] == c:
            merged[-1][2] = j + 1
        else:
            merged.append([c, j + 1, j + 1])
    parts = []
    for c, s, e in merged:
        parts.append(f"{c}" if s == 1 and e == 4 else f"{c}({s}-{e})" if e > s else f"{c}({s})")
    return " ".join(parts)

# ---------------------------------------------------------------- melody (top voice of lead tracks)
lead_tracks = ["string ensemble", "synth lead"]
cand = []
for k in lead_tracks:
    for on, off, p, v in tracks.get(k, []):
        if off - on < 0.12:      # drop gliss / blip fragments
            continue
        qs = max(0, q_idx(on))
        qe = max(qs + 1, q_idx(off))
        cand.append((qs, qe, int(p)))
cand.sort()
by_onset = collections.defaultdict(list)
for qs, qe, p in cand:
    by_onset[qs].append((qe, p))
melody = []
for qs in sorted(by_onset):
    # top voice: highest pitch at this onset
    qe, p = max(by_onset[qs], key=lambda x: x[1])
    melody.append([qs, qe, p])
# truncate overlapping notes (monophonic line)
for i in range(len(melody) - 1):
    if melody[i][1] > melody[i + 1][0]:
        melody[i][1] = melody[i + 1][0]
melody = [m for m in melody if m[1] > m[0]]

pm_mel = pretty_midi.PrettyMIDI(initial_tempo=BPM)
pm_mel.time_signature_changes.append(pretty_midi.TimeSignature(12, 8, 0.0))
inst = pretty_midi.Instrument(program=73, name="Melody (top voice)")
for qs, qe, p in melody:
    inst.notes.append(pretty_midi.Note(velocity=100, pitch=p, start=BAR0 + qs * E8, end=BAR0 + qe * E8))
pm_mel.instruments.append(inst)
pm_mel.write(str(OUT / "千秋岁_主旋律.mid"))

# chord block MIDI
pm_ch = pretty_midi.PrettyMIDI(initial_tempo=BPM)
pm_ch.time_signature_changes.append(pretty_midi.TimeSignature(12, 8, 0.0))
inst = pretty_midi.Instrument(program=0, name="Chords")
QUAL_IV = {'': [0, 4, 7], 'm': [0, 3, 7], '5': [0, 7], '7': [0, 4, 7, 10], 'm7': [0, 3, 7, 10]}
for b in range(N_BARS):
    row = beat_lab[b]
    j = 0
    while j < 4:
        lab = row[j]
        k = j
        while k + 1 < 4 and row[k + 1] == lab:
            k += 1
        lab = lab.rstrip('?')
        if lab != '-':
            base = lab[:2] if lab[1:2] == '#' else lab[:1]
            root = NAMES.index(base)
            q = lab[len(base):]
            iv = QUAL_IV.get(q, [0, 4, 7])
            for o in (48,):  # octave 3
                for i in iv:
                    inst.notes.append(pretty_midi.Note(velocity=70, pitch=o + root + i,
                                                       start=BAR0 + (b * 12 + 3 * j) * E8,
                                                       end=BAR0 + (b * 12 + 3 * (k + 1)) * E8))
        j = k + 1
pm_ch.instruments.append(inst)
pm_ch.write(str(OUT / "千秋岁_和弦走位.mid"))

# ---------------------------------------------------------------- jianpu text
def jianpu_of(p):
    rel = p - JIANPU_BASE
    octv = rel // 12
    pc = p % 12
    deg = JIANPU.get(pc, '?')
    mark = ''
    if octv > 0:
        mark = "'" * octv
    elif octv < 0:
        mark = ',' * (-octv)
    return deg + mark

def dur_word(n8):
    # in 12/8, beat = 3 eighths
    if n8 == 1: return '八分'
    if n8 == 2: return '四分'
    if n8 == 3: return '附点四分'
    if n8 == 6: return '二分(×2拍)'
    if n8 == 12: return '全小节'
    return f'{n8}个八分'

mel_by_bar = collections.defaultdict(list)
for qs, qe, p in melody:
    b = qs // 12
    mel_by_bar[b].append((qs % 12, qe - qs, p))

# ---------------------------------------------------------------- report
L = []
L.append("# 千秋岁 · 骨架报告（机器初稿，需人工核对）")
L.append("")
L.append(f"- 来源：`05_Dettato/千秋岁_dettato.json`（dettato 多乐器转谱，{raw['seconds']:.1f}s）")
L.append(f"- 节拍网格：八分 = {E8:.4f}s（四分 {BPM:.1f} BPM，附点四分 93.0 BPM），每小节 12 个八分（12/8，4 个附点四分拍）")
L.append(f"- 第 0 小节起点 = {BAR0:.3f}s，每小节 {BAR:.4f}s，共 {N_BARS} 小节")
L.append(f"- 调性判断：G 小调 / 降 B 大调（1=♭B）。dettato 音符时值的 99% 落在 G A B♭ C D E♭ F 上；自动调性脚本早期给的 D 小调与这里的实际低音/和弦不符，以本报告为准并请耳听确认。")
L.append("")
L.append("## 段落（小节号 0 起；起始时间已吸附到小节线）")
L.append("")
L.append("| 段落 | 小节 | 时间 | 和弦走位（每小节） |")
L.append("|---|---|---|---|")
for sname, s0, s1 in SECTIONS:
    t0 = BAR0 + s0 * BAR
    t1 = BAR0 + (s1 + 1) * BAR
    prog = " | ".join(f"{b}:{' '.join(disp_label(x) for x in bar_display(b).split(' '))}" for b in range(s0, s1 + 1))
    L.append(f"| {sname} | {s0}–{s1} | {t0:.1f}–{min(t1,185):.1f}s | {prog} |")
L.append("")
L.append("## 逐小节和弦（每小节 4 拍，括号里是拍号）")
L.append("")
L.append("| 小节 | 时间(s) | 拍1 | 拍2 | 拍3 | 拍4 | 小节和弦 |")
L.append("|---|---|---|---|---|---|---|")
for b in range(N_BARS):
    t = BAR0 + b * BAR
    r = beat_lab[b]
    L.append(f"| {b:02d} | {t:.1f} | {disp_label(r[0])} | {disp_label(r[1])} | {disp_label(r[2])} | {disp_label(r[3])} | {' '.join(disp_label(x) for x in bar_display(b).split(' '))} |")
L.append("")
L.append("和弦判定规则：根音 = dettato `synth bass` 该拍的低音；三音看 dettato 音符的 +3 / +4 半音（缺三音则标 `5`，即只有根音+五度）；带 `?` 表示该拍 dettato 没有低音，根音是按低频能量在 G 小调音阶内猜的。")
L.append("`5` 和弦的三音可能被转谱漏掉，按 G 小调音阶推断的建议：G→Gm，C→Cm 或 C，D→Dm，F→F，B♭→B♭，E♭→E♭。")
L.append("")
L.append("## 主旋律（`string ensemble` + `synth lead` 的最高声部，1=♭B，数字后 `'` 高八度、`,` 低八度）")
L.append("")
for b in range(N_BARS):
    if b not in mel_by_bar:
        continue
    parts = []
    for pos, n8, p in mel_by_bar[b]:
        parts.append(f"{pos}:{jianpu_of(p)}({disp_pc(p)}{p//12-1},{dur_word(n8)})")
    L.append(f"- 小节 {b:02d}（{BAR0+b*BAR:.1f}s）：" + "  ".join(parts))
L.append("")
L.append("## 文件说明")
L.append("")
L.append("- `千秋岁_量化草稿.mid`：dettato 全部 7 轨吸附到 12/8 网格（速度 139.5，拍号 12/8），可直接拖进 MuseScore 4 / DAW。")
L.append("- `千秋岁_主旋律.mid`：单声部主旋律线（长笛音色）。")
L.append("- `千秋岁_和弦走位.mid`：每小节的和弦块（钢琴音色），用于听和声走向。")
L.append("- `grid.json`：网格常数与分段表。")
L.append("")
L.append("## 已知问题（人工核对时优先看）")
L.append("")
L.append("- 所有 16 分/三连音细分都被吸到八分网格；原曲若有三连音或装饰音会被拉开。")
L.append("- 前奏（0–4 小节）和尾奏 dettato 音符很少，和弦多为根据低音的猜测。")
L.append("- `5` 和弦缺三音；`7` 只在 dettato 音符有明显七音时附加，可能有误。")
L.append("- 主旋律取最高声部，遇到弦乐平行三/六度或合成器叠加时会挑到和声声部；第 44–51 小节高音区音符密集，需重点核对。")
L.append("- 乐器名来自 dettato 的自动分组（electric guitar / banjo / synth lead 等），仅作音色参考，不代表真实编制。")
L.append("")

(OUT / "千秋岁_骨架报告.md").write_text("\n".join(L), encoding="utf-8")
(OUT / "grid.json").write_text(json.dumps({
    "eighth_s": E8, "bar0_s": BAR0, "bar_s": BAR, "quarter_bpm": BPM, "bar_eighths": 12, "n_bars": N_BARS,
    "time_signature": "12/8", "key_guess": "G minor / Bb major",
    "sections_bars": [{"name": n, "first_bar": a, "last_bar": b} for n, a, b in SECTIONS],
}, ensure_ascii=False, indent=2), encoding="utf-8")
print("wrote", OUT)
print("melody notes:", len(melody), " chord beats:", sum(1 for r in beat_lab for x in r if x != '-'))
