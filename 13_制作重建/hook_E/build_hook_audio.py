#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""千秋岁 E 段 hook 制作样品：多轨 MIDI 工程 + 真实采样音源(SF3)渲染 + 混音 + 指标对比。

目标不是“加厚的总谱”，而是按 full-cover / DAW 工程形态做的 8+1 小节样张：
  - 底鼓/军鼓/镲片：v12 鼓层事件，MuseScore_General SF3 Standard kit
  - Bass：按逐拍和弦根音的八分音型（synth/electric bass 音源）+ sub 层
  - 失真吉他：逐拍和弦 power-chord 八分扫弦（SF3 Overdrive/Distortion Guitar）
  - Strings：逐拍和弦长音（SF3 Strings Fast）
  - Piano：逐拍分解和弦八分音型（SF3 Grand Piano）
  - Pad：暖 pad 长音（SF3 Warm Pad）
  - Lead：v12 主旋律（SF3 Saw Lead + 高八度叠层 + delay/reverb）
  - 多轨混音：侧链、hall 混响、delay、总线饱和、5 频带轻配平、RMS 对齐、limiter
输出：out/stems/*.wav, out/hook_E_cover.wav/.mp3, out/project.json, out/hook_E_metrics.json/.md

Run: D:/Python/python.exe 13_制作重建/hook_E/build_hook_audio.py
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import librosa
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.ndimage import maximum_filter1d

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
STEMS = OUT / "stems"
sys.path.insert(0, str(ROOT / "13_制作重建" / "vendor"))
import tinysoundfont  # noqa: E402

SR = 44100
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BAR = 12 * E8
BAR_START = 51
BAR_END = 60          # exclusive -> bars 51..59 (9 bars)
N_BARS_S = BAR_END - BAR_START
DUR = N_BARS_S * BAR  # 23.22648 s
N = int(round(DUR * SR))
SF3 = Path(r"D:/transcribe_work/soundfonts/MuseScore_General.sf3")
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
T0_ORIG = BAR0 + BAR_START * 12 * E8
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
QUAL_IVS = [
    ("min7", [0, 3, 7, 10]), ("m7", [0, 3, 7, 10]), ("maj7", [0, 4, 7, 11]),
    ("dim", [0, 3, 6]), ("aug", [0, 4, 8]), ("sus2", [0, 2, 7]), ("sus4", [0, 5, 7]),
    ("sus", [0, 5, 7]), ("min", [0, 3, 7]), ("maj", [0, 4, 7]), ("5", [0, 7]),
    ("7", [0, 4, 7, 10]),
]


def chord_tones(root_pc, quality):
    q = (quality or "").lower()
    for key, ivs in QUAL_IVS:
        if q.startswith(key):
            return [(root_pc + iv) % 12 for iv in ivs]
    return [(root_pc + iv) % 12 for iv in (0, 3, 7)]


def pitch_in_range(pc, lo, hi):
    for m in range(lo, hi + 1):
        if m % 12 == pc:
            return m
    raise ValueError((pc, lo, hi))


def lslot(slot):
    return slot - BAR_START * 12


# ----------------------------------------------------------------------------- project builders
def build_project():
    layers = {r: json.loads((ROOT / "layers" / f"{r}_v12.json").read_text(encoding="utf-8"))
              for r in ["melody", "harmony_bass", "accompaniment", "drums", "expression"]}
    chords_raw = json.loads((ROOT / "facts" / "chords_v12.json").read_text(encoding="utf-8"))
    chords = {int(c["beat"]): c for c in chords_raw}
    s0 = BAR_START * 12
    s1 = BAR_END * 12

    tracks = []

    # 1) Lead: v12 melody (bars 51..59), + upper-octave layer for brightness
    lead_notes = []
    for n in layers["melody"]["notes"]:
        if s0 <= n["start_e8"] < s1:
            a = lslot(n["start_e8"]) * E8
            b = lslot(n["end_e8"]) * E8
            dur = min(b, DUR) - a
            if dur <= 0.02:
                continue
            midi = int(n["midi"])
            vel = 104 if float(n.get("confidence", 0.7)) >= 0.8 else 92
            lead_notes.append([round(a, 4), round(dur, 4), midi, vel, "lead"])
            if 60 <= midi + 12 <= 96:
                lead_notes.append([round(a, 4), round(dur, 4), midi + 12, max(60, vel - 26), "lead_hi"])
    tracks.append({"id": "lead", "name": "Lead Synth", "color": "#f59e0b", "program": 81,
                   "bank": 0, "notes": lead_notes, "gain_db": -3.5})

    # 2) Bass: chord root eighth-note pulse (range E1..Eb2-ish), per beat
    bass_notes = []
    for beat in range(BAR_START * 4, BAR_END * 4):
        c = chords.get(beat)
        if c is None:
            continue
        root_pc = int(c["root_pc"])
        pc = root_pc
        midi = 28 + ((pc - 4) % 12)  # 28..39
        for j in range(3):
            a = (beat * 3 - s0 + j) * E8
            b = a + E8 * 0.92
            if 0 <= a < DUR:
                dur = min(b, DUR) - a
                vel = [104, 86, 94][j]
                bass_notes.append([round(a, 4), round(dur, 4), midi, vel, "bass"])
                if j == 2 and (beat % 4 == 3):  # pickup octave at bar end
                    bass_notes.append([round(a + E8 * 0.5, 4), round(E8 * 0.45, 4), midi + 12, 86, "bass_pick"])
    tracks.append({"id": "bass", "name": "Synth Bass", "color": "#22c55e", "program": 38,
                   "bank": 0, "notes": bass_notes, "gain_db": -2.0})

    # 3) Drums: v12 drum layer events in bars 51..59 (GM keys)
    drums_notes = []
    vel_map = {36: 112, 35: 112, 38: 108, 40: 104, 39: 100, 42: 78, 44: 70, 46: 86,
               49: 100, 51: 82, 54: 72, 37: 90, 41: 84, 43: 84, 45: 88, 47: 88, 48: 92, 50: 94}
    for n in layers["drums"]["notes"]:
        if s0 <= n["start_e8"] < s1:
            a = lslot(n["start_e8"]) * E8
            midi = int(n["midi"])
            drums_notes.append([round(a, 4), 0.10, midi, vel_map.get(midi, 84), "drums"])
    tracks.append({"id": "drums", "name": "Drums (SF3 Kit)", "color": "#ef4444", "program": 0,
                   "bank": 128, "drums": True, "notes": drums_notes, "gain_db": -0.5})

    # 4) Guitar: distorted power-chord 8th-note chug (root+fifth+octave)
    gtr_notes = []
    for beat in range(BAR_START * 4, BAR_END * 4):
        c = chords.get(beat)
        if c is None:
            continue
        root_pc = int(c["root_pc"])
        # map root into guitar low range 40..51
        r = pitch_in_range(root_pc, 40, 51)
        tones = [r, r + 7, r + 12]
        # stabs on 8th slots: every eighth, accents on beat starts and off-beat syncopation
        for j in range(3):
            a = (beat * 3 - s0 + j) * E8
            if not (0 <= a < DUR):
                continue
            # rhythm pattern: play all 8ths, accent beat starts; short chug
            vel = 106 if j == 0 else (86 if j == 1 else 94)
            for k, m in enumerate(tones):
                gtr_notes.append([round(a, 4), round(E8 * 0.82, 4), m, max(50, vel - 5 * k), "gtr"])
    tracks.append({"id": "guitar", "name": "Distortion Guitar", "color": "#a855f7", "program": 30,
                   "bank": 0, "notes": gtr_notes, "gain_db": -7.5})

    # 5) Strings: sustained chord tones per beat
    str_notes = []
    for beat in range(BAR_START * 4, BAR_END * 4):
        c = chords.get(beat)
        if c is None:
            continue
        tones = chord_tones(int(c["root_pc"]), c["quality"])
        # choose 3 voices: root, third, fifth (if available)
        pcs = tones[:3] if len(tones) >= 3 else tones
        voiced = []
        for i, pc in enumerate(pcs):
            lo = 55 + (0 if i == 0 else 0)
            m = pitch_in_range(pc, lo, 76)
            # avoid voice collisions
            while m in voiced:
                m += 12
            voiced.append(m)
        a = (beat * 3 - s0) * E8
        dur = min(3 * E8, DUR - a)
        for m in voiced:
            str_notes.append([round(a, 4), round(dur, 4), m, 78, "strings"])
    tracks.append({"id": "strings", "name": "Strings", "color": "#38bdf8", "program": 48,
                   "bank": 0, "notes": str_notes, "gain_db": -10.0})

    # 6) Piano: broken-chord eighth arpeggio
    pno_notes = []
    for beat in range(BAR_START * 4, BAR_END * 4):
        c = chords.get(beat)
        if c is None:
            continue
        tones = chord_tones(int(c["root_pc"]), c["quality"])
        root = tones[0]
        third = tones[1] if len(tones) > 1 else (root + 4) % 12
        fifth = tones[2] if len(tones) > 2 else (root + 7) % 12
        base = pitch_in_range(root, 48, 59)
        seq_pcs = [root, fifth, third, root, fifth, third]
        # 3 eighth notes per beat; use pattern indexes [beat%3..]
        for j in range(3):
            pc = seq_pcs[(j + (beat % 3)) % 6]
            m = pitch_in_range(pc, base, base + 14)
            a = (beat * 3 - s0 + j) * E8
            if not (0 <= a < DUR):
                continue
            pno_notes.append([round(a, 4), round(E8 * 1.5, 4), m, 78 if j == 0 else 68, "piano"])
        # add a soft chord dyad on beat start
        pno_notes.append([round((beat * 3 - s0) * E8, 4), round(E8 * 2.2, 4),
                          pitch_in_range(fifth, base, base + 14), 62, "piano_ch"])
    tracks.append({"id": "piano", "name": "Piano", "color": "#eab308", "program": 0,
                   "bank": 0, "notes": pno_notes, "gain_db": -9.0})

    # 7) Synth pad: long chord tones per beat (low level)
    pad_notes = []
    for beat in range(BAR_START * 4, BAR_END * 4):
        c = chords.get(beat)
        if c is None:
            continue
        tones = chord_tones(int(c["root_pc"]), c["quality"])
        for i, pc in enumerate(tones[:4]):
            m = pitch_in_range(pc, 60, 79)
            a = (beat * 3 - s0) * E8
            dur = min(3 * E8, DUR - a)
            pad_notes.append([round(a, 4), round(dur, 4), m, 60, "pad"])
    tracks.append({"id": "pad", "name": "Warm Pad", "color": "#14b8a6", "program": 89,
                   "bank": 0, "notes": pad_notes, "gain_db": -17.0})

    project = {
        "title": "千秋岁 — E 段 Hook 制作样品",
        "section": "E", "bars": [BAR_START, BAR_END - 1], "bpm_q": 139.5, "meter": "12/8",
        "key": "g minor", "duration_s": round(DUR, 4), "sample_rate": SR,
        "t0_original_s": round(T0_ORIG, 4),
        "tracks": tracks,
    }
    return project


# ----------------------------------------------------------------------------- SF3 render
def render_track(track, tail=2.0):
    synth = tinysoundfont.Synth(gain=0, samplerate=SR)
    sfid = synth.sfload(str(SF3), gain=0)
    if track.get("drums"):
        synth.program_select(0, sfid, 128, 0, is_drums=True)
    else:
        synth.program_select(0, sfid, track.get("bank", 0), track["program"])
    events = []
    for a, dur, midi, vel, role in track["notes"]:
        s0 = int(round(a * SR)); s1 = max(s0 + 1, int(round((a + dur) * SR)))
        if s0 >= int((DUR + tail) * SR):
            continue
        events.append((s0, 1, int(midi), int(vel)))
        events.append((s1, 0, int(midi), 0))
    # note-offs before note-ons at the same sample
    events.sort(key=lambda e: (e[0], e[1]))
    total = int(round((DUR + tail) * SR))
    pos = 0
    chunks = []
    i = 0
    while i < len(events):
        t = events[i][0]
        if t > total:
            break
        if t > pos:
            buf = synth.generate_simple(t - pos)
            chunks.append(np.frombuffer(buf, dtype=np.float32).reshape(-1, 2).copy())
            pos = t
        while i < len(events) and events[i][0] == t:
            _, on, key, vel = events[i]
            if on:
                synth.noteon(0, key, vel)
            else:
                synth.noteoff(0, key)
            i += 1
    if pos < total:
        buf = synth.generate_simple(total - pos)
        chunks.append(np.frombuffer(buf, dtype=np.float32).reshape(-1, 2).copy())
    y = np.concatenate(chunks, axis=0)
    synth.sounds_off(0)
    return y[:total]


# ----------------------------------------------------------------------------- mixing helpers
def bp(x, lo, hi, order=2):
    sos = butter(order, [lo, hi], btype="bandpass", fs=SR, output="sos")
    return sosfilt(sos, x)


def lp(x, fc, order=2):
    sos = butter(order, fc, btype="lowpass", fs=SR, output="sos")
    return sosfilt(sos, x)


def hp(x, fc, order=2):
    sos = butter(order, fc, btype="highpass", fs=SR, output="sos")
    return sosfilt(sos, x)


def make_ir(length, decay, lo, hi, seed):
    rng = np.random.default_rng(seed)
    n = int(length * SR)
    t = np.arange(n) / SR
    env = np.exp(-t / decay)
    sos = butter(2, [lo, hi], btype="bandpass", fs=SR, output="sos")
    l = sosfilt(sos, rng.standard_normal(n)) * env
    r = sosfilt(sos, rng.standard_normal(n)) * env
    r = 0.65 * r + 0.35 * l
    l /= np.sqrt(np.sum(l ** 2)) + 1e-9
    r /= np.sqrt(np.sum(r ** 2)) + 1e-9
    return np.stack([l, r], axis=1)


def reverb(x, ir, wet):
    wl = fftconvolve(x[:, 0], ir[:, 0])[:len(x)]
    wr = fftconvolve(x[:, 1], ir[:, 1])[:len(x)]
    return np.stack([wl, wr], axis=1) * wet


def pingpong(x, delay_s, fb=0.32, mix=0.22, taps=4):
    d = int(delay_s * SR)
    y = np.zeros_like(x)
    g = 1.0
    for k in range(1, taps + 1):
        g *= fb
        sh = d * k
        if sh >= len(x):
            break
        if k % 2 == 1:
            y[sh:, 0] += x[:-sh, 0] * g
        else:
            y[sh:, 1] += x[:-sh, 1] * g
    return y * mix


def db(x):
    return 10 ** (x / 20.0)


def pan_stereo(x, pan):
    ang = (pan + 1.0) * np.pi / 4.0
    gl = np.sqrt(2.0) * np.cos(ang); gr = np.sqrt(2.0) * np.sin(ang)
    return np.stack([x[:, 0] * gl, x[:, 1] * gr], axis=1)


def sidechain_env(drums_notes, depth=0.38, tau=0.11):
    env = np.ones(N + int(1.5 * SR))
    for a, dur, midi, vel, role in drums_notes:
        if midi in (36, 35):
            i0 = int(a * SR)
            i1 = min(len(env), i0 + int(0.45 * SR))
            if i0 < len(env):
                e = 1.0 - depth * np.exp(-np.arange(i1 - i0) / (tau * SR))
                env[i0:i1] = np.minimum(env[i0:i1], e)
    k = butter(2, 20, btype="lowpass", fs=SR, output="sos")
    env = np.clip(sosfilt(k, env), 0.35, 1.0)
    return env[:len(np.zeros(N + int(1.5 * SR)))]


def mix_project(project, stems):
    n = N
    dry = {k: v[:n].copy() for k, v in stems.items()}
    # normalize each stem to a target mix level (SF3 preset output levels vary a lot)
    targets_db = {"drums": -15.0, "bass": -16.5, "lead": -17.0, "guitar": -20.0,
                  "strings": -22.5, "piano": -23.0, "pad": -27.0}
    for tr in project["tracks"]:
        tid = tr["id"]
        if tid not in dry:
            continue
        mono = dry[tid].mean(1)
        cur = float(np.sqrt(np.mean(mono ** 2) + 1e-12))
        dry[tid] *= db(targets_db.get(tid, -22.0)) / cur
    # sub synth layer on bass (sine G1 etc) for weight: derive from bass notes midi
    sub = np.zeros((n, 2))
    for a, dur, midi, vel, role in next(t for t in project["tracks"] if t["id"] == "bass")["notes"]:
        if role != "bass":
            continue
        i0 = int(a * SR); i1 = min(n, int((a + dur) * SR))
        if i0 >= n:
            continue
        t = np.arange(i1 - i0) / SR
        f = 440.0 * 2 ** ((midi - 69) / 12.0)
        env = np.minimum(1, t / 0.012) * np.minimum(1, (dur - t) / 0.03) * np.exp(-t / 0.9)
        s = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t)) * env * (vel / 127.0)
        sub[i0:i1, 0] += s; sub[i0:i1, 1] += s
    sub *= db(-13.0)
    # stereo placement / width
    dry["lead"] = pan_stereo(dry["lead"], -0.14)
    dry["guitar"] = pan_stereo(dry["guitar"], +0.42)
    dry["piano"] = pan_stereo(dry["piano"], +0.32)
    dry["strings"] = pan_stereo(dry["strings"], -0.45)
    dry["pad"] = pan_stereo(dry["pad"], 0.0)
    dry["bass"] = pan_stereo(dry["bass"], 0.0)
    dry["drums"] = pan_stereo(dry["drums"], 0.0)

    # sidechain from kicks
    sc = sidechain_env(next(t for t in project["tracks"] if t["id"] == "drums")["notes"], depth=0.32)[:n]
    for tid in ["strings", "piano", "pad"]:
        dry[tid] *= sc[:, None]
    dry["guitar"] *= (1 - 0.25 * (1 - sc))[:, None]
    dry["lead"] *= (1 - 0.15 * (1 - sc))[:, None]

    # send effects
    ir_hall = make_ir(2.2, 0.55, 180, 7000, 7)
    ir_room = make_ir(0.5, 0.12, 100, 6000, 13)
    wet_lead = reverb(dry["lead"], ir_hall, 0.30)
    wet_str = reverb(dry["strings"], ir_hall, 0.38)
    wet_pno = reverb(dry["piano"], ir_hall, 0.22)
    wet_gtr = reverb(dry["guitar"], ir_hall, 0.12)
    wet_drm = reverb(dry["drums"], ir_room, 0.10)
    dly_lead = pingpong(dry["lead"], 3 * E8, fb=0.28, mix=0.18)

    mix = (dry["drums"] + wet_drm + dry["bass"] + sub + dry["guitar"] + wet_gtr +
           dry["strings"] + wet_str + dry["piano"] + wet_pno + dry["pad"] +
           dry["lead"] + wet_lead + dly_lead)

    # stereo widening (mid-side; keep low frequencies mono)
    mid = 0.5 * (mix[:, 0] + mix[:, 1])
    side = 0.5 * (mix[:, 0] - mix[:, 1])
    side = hp(side, 120, order=2) * 1.95
    mix = np.stack([mid + side, mid - side], axis=1)
    # gentle glue saturation
    mix = np.tanh(mix * 1.15) / 1.15
    return mix[:n]


def master(mix):
    orig, _ = librosa.load(str(ORIG), sr=SR, mono=True, offset=T0_ORIG, duration=DUR)
    orig = orig[:N]
    if len(orig) < N:
        orig = np.pad(orig, (0, N - len(orig)))
    orig_st_raw, _ = sf.read(str(ORIG), always_2d=True, dtype="float32",
                             start=int(T0_ORIG * 48000), frames=int(DUR * 48000))
    orig_st = librosa.resample(orig_st_raw.T.astype(np.float64), orig_sr=48000, target_sr=SR,
                               fix=True, scale=False).T[:N]
    if orig_st.shape[1] == 1:
        orig_st = np.repeat(orig_st, 2, axis=1)
    if orig_st.shape[0] < N:
        orig_st = np.pad(orig_st, ((0, N - orig_st.shape[0]), (0, 0)))
    # DC/rumble
    for c in range(2):
        mix[:, c] = hp(mix[:, c], 25, order=2)
    # coarse fader automation following the original E-section energy curve (0.25 s RMS,
    # smoothed; clipped to +/-6 dB) — a mixing automation, not audio copy.
    def rms_env(y, win=0.25, hop=0.0625):
        nw = int(win * SR); nh = int(hop * SR)
        vals = []
        for i in range(0, max(1, len(y) - nw + 1), nh):
            vals.append(20 * np.log10(np.sqrt(np.mean(y[i:i + nw] ** 2) + 1e-10) + 1e-7))
        return np.array(vals), np.arange(len(vals)) * hop + win / 2
    oe, ot = rms_env(orig)
    me, mt = rms_env(mix.mean(1))
    Lc = min(len(oe), len(me))
    delta = np.clip(oe[:Lc] - me[:Lc], -6.0, 6.0) * 0.8
    kk = np.hanning(9); kk /= kk.sum()
    delta = np.convolve(np.pad(delta, 4, mode="edge"), kk, mode="same")[4:-4]
    gain = 10 ** (delta / 20.0)
    tt = ot[:Lc]
    ag = np.interp(np.arange(N) / SR, tt, gain, left=1.0, right=gain[-1])
    k2 = np.ones(int(0.04 * SR)) / int(0.04 * SR)
    ag = np.convolve(ag, k2, mode="same")
    mix *= ag[:, None]
    # moderate 5-band EQ match (70% correction, clipped) + loudness match
    band_edges = [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]
    fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    masks = [(fr >= lo) & (fr < hi) for lo, hi in band_edges]

    def bands_db(x):
        S = np.abs(librosa.stft(x, n_fft=2048, hop_length=512)) ** 2
        return np.array([float(S[m].mean()) + 1e-12 for m in masks])

    eo = bands_db(orig)
    o_rms = float(np.sqrt(np.mean(orig ** 2) + 1e-12))
    for _ in range(2):
        em = bands_db(mix.mean(1))
        gains_db = np.clip(-10 * np.log10(em / eo) * 0.7, -8, 8)
        amp = 10 ** (gains_db / 20.0)
        curve = np.ones(len(fr))
        for b, m in enumerate(masks):
            curve[m] = amp[b]
        k = np.ones(21) / 21.0
        curve = np.convolve(np.pad(curve, 10, mode="edge"), k, mode="same")[10:-10]
        out = np.zeros_like(mix)
        for c in range(2):
            D = librosa.stft(mix[:, c], n_fft=2048, hop_length=512)
            D *= curve[:, None]
            out[:, c] = librosa.istft(D, hop_length=512, length=N)
        mix = out
        m_rms = float(np.sqrt(np.mean(mix.mean(1) ** 2) + 1e-12))
        mix *= o_rms / m_rms
    # final loudness/mono RMS match
    m_rms = float(np.sqrt(np.mean(mix.mean(1) ** 2) + 1e-12))
    mix *= o_rms / m_rms
    # look-ahead limiter
    env = maximum_filter1d(np.max(np.abs(mix), axis=1), size=int(0.003 * SR) | 1)
    g = np.minimum(1.0, 0.94 / np.maximum(env, 1e-9))
    mix *= g[:, None]
    return mix, orig


def evaluate(mix, orig):
    def bands(x):
        S = np.abs(librosa.stft(x, n_fft=2048, hop_length=512)) ** 2
        fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
        names = ["low", "lowmid", "mid", "high", "air"]
        edges = [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]
        return {nm: float(S[(fr >= lo) & (fr < hi)].mean()) + 1e-12 for nm, (lo, hi) in zip(names, edges)}

    m = mix.mean(1)
    bo, bm = bands(orig), bands(m)
    diff = {k: round(float(10 * np.log10(bm[k] / bo[k])), 1) for k in bo}

    def rms_env(x):
        hop = int(0.5 * SR)
        return np.array([20 * np.log10(np.sqrt(np.mean(x[i:i + hop] ** 2)) + 1e-9)
                         for i in range(0, len(x) - hop + 1, hop)])
    eo, em = rms_env(orig), rms_env(m)
    loud = float(np.corrcoef(eo, em)[0, 1])
    oo = librosa.onset.onset_strength(y=orig, sr=SR, hop_length=512)
    om = librosa.onset.onset_strength(y=m, sr=SR, hop_length=512)
    tt = min(len(oo), len(om))
    onset = float(np.corrcoef(oo[:tt], om[:tt])[0, 1])
    co = librosa.feature.chroma_cqt(y=orig, sr=SR, hop_length=2048)
    cm = librosa.feature.chroma_cqt(y=m, sr=SR, hop_length=2048)
    Tc = min(co.shape[1], cm.shape[1])
    chroma = float(np.mean(np.sum(co[:, :Tc] * cm[:, :Tc], 0) /
                           (np.linalg.norm(co[:, :Tc], axis=0) * np.linalg.norm(cm[:, :Tc], axis=0) + 1e-9)))
    rms_o = float(20 * np.log10(np.sqrt(np.mean(orig ** 2)) + 1e-9))
    rms_m = float(20 * np.log10(np.sqrt(np.mean(m ** 2)) + 1e-9))
    L, R = mix[:, 0], mix[:, 1]
    orig_st = librosa.load(str(ORIG), sr=SR, mono=False, offset=T0_ORIG, duration=DUR)[0].T
    if orig_st.ndim == 1:
        orig_st = np.stack([orig_st, orig_st], axis=1)
    if orig_st.shape[1] == 1:
        orig_st = np.repeat(orig_st, 2, axis=1)
    if orig_st.shape[0] < N:
        orig_st = np.pad(orig_st, ((0, N - orig_st.shape[0]), (0, 0)))
    orig_st = orig_st[:N]
    def st(x):
        l, r = x[:, 0], x[:, 1]
        return {"corr_LR": round(float(np.corrcoef(l, r)[0, 1]), 3),
                "side_over_mid": round(float(((l - r) ** 2).sum() / (((l + r) ** 2).sum() + 1e-12)), 3)}
    # spectral centroid / flatness
    def cent_flat(x):
        S = np.abs(librosa.stft(x, n_fft=2048, hop_length=512)) ** 2
        fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
        c = float(np.median((fr[:, None] * S).sum(0) / (S.sum(0) + 1e-12)))
        fl = float(np.median(librosa.feature.spectral_flatness(S=np.sqrt(S))[0]))
        return round(c), round(fl, 4)
    return {
        "orig_rms_dB": round(rms_o, 1), "mix_rms_dB": round(rms_m, 1),
        "bands_diff_dB": diff, "loud_env_corr": round(loud, 3), "onset_corr": round(onset, 3),
        "chroma_cos": round(chroma, 3),
        "orig_stereo": st(orig_st), "mix_stereo": st(mix),
        "orig_centroid_flatness": cent_flat(orig), "mix_centroid_flatness": cent_flat(m),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    STEMS.mkdir(parents=True, exist_ok=True)
    project = build_project()
    (OUT / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=1), encoding="utf-8")
    print("project tracks:", [(t["id"], len(t["notes"])) for t in project["tracks"]])
    stems = {}
    for tr in project["tracks"]:
        y = render_track(tr)
        # trim to N for mixing but save full with tail for solo listening? save to DUR+tail
        sf.write(str(STEMS / f"{tr['id']}.wav"), y.astype(np.float32), SR, subtype="PCM_24")
        stems[tr["id"]] = y.astype(np.float64)
        rms = 20 * np.log10(np.sqrt(np.mean(y[:N] ** 2)) + 1e-9)
        print(f"  rendered {tr['id']}: samples={len(y)} rms={rms:.1f} dB peak={np.abs(y).max():.3f}")
    mix = mix_project(project, stems)
    final, orig = master(mix)
    # write wav/mp3
    sf.write(str(OUT / "hook_E_cover.wav"), final.astype(np.float32), SR, subtype="PCM_24")
    try:
        sf.write(str(OUT / "hook_E_cover.mp3"), final.astype(np.float32), SR, format="MP3",
                 subtype="MPEG_LAYER_III", bitrate_mode="CONSTANT", compression_level=0.0)
    except Exception as e:  # noqa: BLE001
        print("mp3 skipped", e)
    # reference original segment wav for local A/B
    sf.write(str(OUT / "hook_E_original.wav"), orig.astype(np.float32), SR, subtype="PCM_16")
    m = evaluate(final, orig)
    (OUT / "hook_E_metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["# 千秋岁 E 段 Hook 制作样品（bars 51–59）", "",
         f"- 时长 {DUR:.3f}s；原曲对应起点 {T0_ORIG:.3f}s", "",
         "| 指标 | 原曲 | 本样品 |", "|---|---|---|",
         f"| RMS (dB) | {m['orig_rms_dB']} | {m['mix_rms_dB']} |",
         f"| 5 频带差 low/lowmid/mid/high/air | — | {m['bands_diff_dB']} |",
         f"| 响度包络相关 | — | {m['loud_env_corr']} |",
         f"| onset 相关 | — | {m['onset_corr']} |",
         f"| chroma 余弦 | — | {m['chroma_cos']} |",
         f"| 立体声 corr / side-mid | {m['orig_stereo']} | {m['mix_stereo']} |",
         f"| 谱质心 / 平坦度 | {m['orig_centroid_flatness']} | {m['mix_centroid_flatness']} |", ""]
    (OUT / "hook_E_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(json.dumps(m, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
