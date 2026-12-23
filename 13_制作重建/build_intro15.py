#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Production-style 16 s intro rebuild (0:00-0:16) for 千秋岁 — reference-guided sound design.

This is NOT the playable score render (v12). It rebuilds the opening as an electronic production:
  - sub/kick 808-style drums + accents derived from the original intro onset structure
  - distorted electric-guitar power chords (model-consensus voicings: G2/D3/G3 + G4/Bb4)
  - synth lead (v12 melody notes, synth patch instead of GM flute)
  - detuned pad, subtle pluck, risers/impacts, reverb/delay, sidechain pumping, bus saturation/limiter
Original audio is used only for analysis/alignment/metrics, never copied into the output.

Usage:
  D:/Python/python.exe 13_制作重建/build_intro15.py [--out-dir 13_制作重建/out]
Outputs:
  out/intro15_prod.wav / .mp3, out/intro15_v12spatial.wav, out/intro15_original.wav(for A/B only)
  out/intro15_metrics.json + intro15_report.md
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import librosa
from scipy.signal import butter, sosfilt, sawtooth, fftconvolve
from scipy.ndimage import maximum_filter1d

ROOT = Path(__file__).resolve().parents[1]
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
V12_SPATIAL = ROOT / "10_总谱工程" / "renders" / "千秋岁_总谱_v12_空间化.wav"
SR = 44100
DUR = 16.0
N = int(round(SR * DUR))
RNG = np.random.default_rng(20261223)

E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BEAT = 3 * E8
BAR = 12 * E8


def tslot(slot):
    return BAR0 + slot * E8


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def adsr(n, a=0.01, d=0.1, s=0.8, r=0.1, curve=1.0):
    t = np.arange(n) / SR
    dur = n / SR
    env = np.ones(n)
    if a > 0:
        env = np.minimum(env, np.clip(t / a, 0, 1))
    # decay to sustain
    env *= s + (1 - s) * np.exp(-np.maximum(t - a, 0) / max(d, 1e-4))
    if r > 0:
        env *= np.clip((dur - t) / r, 0, 1) ** curve
    return env


def fade(sig, a=0.003, r=0.01):
    n = len(sig)
    na = min(n, int(a * SR)); nr = min(n, int(r * SR))
    if na > 0:
        sig[:na] *= np.linspace(0, 1, na)
    if nr > 0:
        sig[-nr:] *= np.linspace(1, 0, nr)
    return sig


def add(buf, t0, sig, gain=1.0):
    """Add mono or stereo signal into stereo buffer at time t0 (s)."""
    if sig.ndim == 1:
        sig = np.stack([sig, sig], axis=1)
    i0 = int(round(t0 * SR))
    if i0 >= len(buf):
        return
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), len(buf) - i0)
    if n > 0:
        buf[i0:i0 + n] += gain * sig[:n]


def saw(freq, t, phase=0.0):
    return sawtooth(2 * np.pi * freq * t + phase)


def bp(x, lo, hi, order=2):
    sos = butter(order, [lo, hi], btype="bandpass", fs=SR, output="sos")
    return sosfilt(sos, x)


def lp(x, fc, order=2):
    sos = butter(order, fc, btype="lowpass", fs=SR, output="sos")
    return sosfilt(sos, x)


def hp(x, fc, order=2):
    sos = butter(order, fc, btype="highpass", fs=SR, output="sos")
    return sosfilt(sos, x)


def make_reverb_ir(length=2.2, decay=0.55, lo=180, hi=7000, seed=7):
    rng = np.random.default_rng(seed)
    n = int(length * SR)
    t = np.arange(n) / SR
    d = np.exp(-t / decay)
    sos = butter(2, [lo, hi], btype="bandpass", fs=SR, output="sos")
    l = sosfilt(sos, rng.standard_normal(n)) * d
    r = sosfilt(sos, rng.standard_normal(n)) * d
    r = 0.65 * r + 0.35 * l
    l /= np.sqrt(np.sum(l ** 2)) + 1e-9
    r /= np.sqrt(np.sum(r ** 2)) + 1e-9
    return np.stack([l, r], axis=1)


def reverb(x, ir, wet=0.3):
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    wl = fftconvolve(x[:, 0], ir[:, 0])[:len(x)]
    wr = fftconvolve(x[:, 1], ir[:, 1])[:len(x)]
    return np.stack([wl, wr], axis=1) * wet


def pingpong(x, delay_s, fb=0.35, mix=0.25, taps=4):
    d = int(delay_s * SR)
    y = np.zeros((len(x), 2))
    mono_l = x[:, 0] if x.ndim == 2 else x
    mono_r = x[:, 1] if x.ndim == 2 else x
    g = 1.0
    for k in range(1, taps + 1):
        g *= fb
        sh = d * k
        if sh >= len(x):
            break
        if k % 2 == 1:
            y[sh:, 0] += mono_l[:-sh] * g
        else:
            y[sh:, 1] += mono_r[:-sh] * g
    return y * mix


# ----------------------------------------------------------------------------- instruments
def kick(amp=1.0, f_start=170.0, f_end=43.0, pitch_tau=0.032, amp_tau=0.30):
    dur = 0.9
    t = np.arange(int(dur * SR)) / SR
    f = f_end + (f_start - f_end) * np.exp(-t / pitch_tau)
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t / amp_tau)
    body = np.sin(ph) * env + 0.22 * np.sin(2 * ph) * np.exp(-t / 0.10)
    click = bp(RNG.standard_normal(len(t)), 800, 5000) * np.exp(-t / 0.006) * 0.35
    sig = (body + click) * np.minimum(1, t / 0.0015)
    sig = np.tanh(sig * 1.55)
    return fade(sig, 0.001, 0.03) * amp


def sub_boom(amp=1.0):
    dur = 1.6
    t = np.arange(int(dur * SR)) / SR
    f = 42 + 14 * np.exp(-t / 0.08)
    ph = 2 * np.pi * np.cumsum(f) / SR
    sig = (np.sin(ph) + 0.3 * np.sin(2 * ph)) * np.exp(-t / 0.55)
    sig += lp(RNG.standard_normal(len(t)), 160) * np.exp(-t / 0.25) * 0.5
    sig = np.tanh(sig * 1.3)
    return fade(sig, 0.002, 0.1) * amp


def snare(amp=1.0, clap=False):
    dur = 0.35
    t = np.arange(int(dur * SR)) / SR
    noise = RNG.standard_normal(len(t))
    n_bp = bp(noise, 200, 6500)
    env = np.exp(-t / (0.085 if clap else 0.11))
    if clap:
        env = env * (0.55 + 0.45 * (np.sin(2 * np.pi * 42 * t) > 0))
    body = np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.055) * 0.55
    sig = n_bp * env * 0.8 + body
    sig = np.tanh(sig * 1.4)
    return fade(sig, 0.001, 0.02) * amp


def hat(amp=1.0, open_=False, decay=None):
    dur = 0.35 if open_ else 0.08
    t = np.arange(int(dur * SR)) / SR
    if decay is None:
        decay = 0.16 if open_ else 0.022
    n = hp(RNG.standard_normal(len(t)), 6500, order=3)
    # metallic partials
    metal = sum(np.sign(np.sin(2 * np.pi * f * t + p)) for f, p in [(5230, 0.1), (7410, 1.7), (9780, 2.9)]) / 3
    sig = (0.7 * n + 0.3 * hp(metal, 5000)) * np.exp(-t / decay)
    return fade(sig, 0.0005, 0.01) * amp


def crash(amp=1.0, dur=1.8, decay=0.55):
    t = np.arange(int(dur * SR)) / SR
    n = hp(RNG.standard_normal(len(t)), 2200, order=2)
    # colored metallic shimmer
    n2 = bp(RNG.standard_normal(len(t)), 3500, 11000)
    sig = (0.55 * n + 0.45 * n2) * np.exp(-t / decay) * np.minimum(1, t / 0.003)
    return fade(sig, 0.001, 0.1) * amp


def riser(dur=0.8, amp=1.0, f0=300, f1=5000):
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = RNG.standard_normal(n)
    sig = np.zeros(n)
    # time-varying bandpass by block filtering
    blocks = 24
    xs = np.array_split(noise, blocks)
    ys = []
    for i, x in enumerate(xs):
        fc = f0 * (f1 / f0) ** (i / max(blocks - 1, 1))
        ys.append(bp(x, fc * 0.6, min(fc * 1.6, SR * 0.45)))
    sig = np.concatenate(ys)
    env = (t / dur) ** 2.2
    return fade(sig * env, 0.01, 0.03) * amp


def synth_bass_note(midi, dur, amp=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = midi_hz(midi)
    env = adsr(n, a=0.012, d=0.25, s=0.82, r=0.06)
    core = (0.78 * np.sin(2 * np.pi * f * t) + 0.30 * np.sin(2 * np.pi * 2 * f * t)
            + 0.10 * np.sin(2 * np.pi * 3 * f * t) + 0.18 * lp(saw(f, t), 240))
    # gentle 2nd harmonic movement
    core *= 1 + 0.05 * np.sin(2 * np.pi * 0.6 * t)
    sig = lp(core, 320, order=2)
    return np.tanh(sig * 1.1) * env * amp


def synth_guitar_chord(midis, dur, amp=1.0, drive=3.2):
    """Double-tracked distorted power chord; returns stereo (n,2)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    outL = np.zeros(n); outR = np.zeros(n)
    for k, m in enumerate(midis):
        f = midi_hz(m)
        w = 1.0 / (1 + 0.12 * k)
        for side, dets in ((0, (-0.07, 0.06)), (1, (-0.05, 0.09))):
            v = np.zeros(n)
            for j, cents in enumerate(dets):
                ph = 1.3 * j + 0.7 * side + 0.11 * k
                v += saw(f * 2 ** (cents / 12.0), t, ph)
            v += 0.55 * np.sin(2 * np.pi * f * t + 0.3 * k)
            v += 0.25 * saw(f / 2, t, 0.2)
            v *= w
            if side == 0:
                outL += v
            else:
                outR += v
    env = adsr(n, a=0.018, d=0.35, s=0.88, r=0.12)
    # slight rhythmic breath (not gated)
    trem = 1 + 0.05 * np.sin(2 * np.pi * 1.55 * t)
    L = np.tanh(drive * outL * env * trem) / 1.2
    R = np.tanh(drive * outR * env * trem) / 1.2
    L = hp(lp(L, 3900, order=2), 85, order=2)
    R = hp(lp(R, 4100, order=2), 85, order=2)
    # cabinet presence peak
    L += 0.18 * bp(L, 900, 1700)
    R += 0.18 * bp(R, 900, 1700)
    return np.stack([L, R], axis=1) * amp


def synth_lead_note(midi, dur, amp=1.0, prev_midi=None):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = midi_hz(midi)
    f0 = midi_hz(prev_midi) if prev_midi is not None else f
    # short portamento
    fr = f + (f0 - f) * np.exp(-t / 0.022)
    vib = 1 + 0.0045 * np.sin(2 * np.pi * 5.1 * t) * np.clip((t - 0.16) / 0.25, 0, 1)
    fr = fr * vib
    ph = 2 * np.pi * np.cumsum(fr) / SR
    # band-limited-ish saw via additive limited harmonics
    sig = 0.55 * np.sin(ph) + 0.33 * np.sin(2 * ph + 0.2) + 0.20 * np.sin(3 * ph)
    sig += 0.16 * np.sin(4 * ph) + 0.10 * np.sin(5 * ph + 0.4)
    # detuned second oscillator
    ph2 = 2 * np.pi * np.cumsum(fr * 2 ** (7 / 1200.0)) / SR
    sig += 0.35 * np.sin(ph2) + 0.20 * np.sin(2 * ph2 + 0.5)
    env = adsr(n, a=0.02, d=0.22, s=0.82, r=0.14)
    sig = lp(sig, 2800, order=2)
    return np.tanh(sig * 1.2) * env * amp


def synth_pad_chord(midis, dur, amp=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    L = np.zeros(n); R = np.zeros(n)
    for k, m in enumerate(midis):
        f = midi_hz(m)
        for j, cents in enumerate((-0.16, -0.07, 0.0, 0.08, 0.17)):
            det = 2 ** (cents / 12.0)
            ph = 0.7 * j + 0.4 * k
            v = saw(f * det, t, ph)
            if j % 2 == 0:
                L += v
            else:
                R += v
    env = adsr(n, a=0.35, d=0.6, s=0.9, r=0.35)
    L = lp(L, 950, order=2) * env / 6.0
    R = lp(R, 1050, order=2) * env / 6.0
    return np.stack([L, R], axis=1) * amp


def synth_pluck(midi, dur=0.28, amp=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = midi_hz(midi)
    # FM bell/pluck
    mod = np.sin(2 * np.pi * f * 2.0 * t) * 2.2 * np.exp(-t / 0.05)
    sig = np.sin(2 * np.pi * f * t + mod) * np.exp(-t / 0.09)
    sig += 0.3 * saw(f, t) * np.exp(-t / 0.05)
    return fade(lp(sig, 6000), 0.002, 0.02) * amp


# ----------------------------------------------------------------------------- arrangement
def build():
    # buses
    drums = np.zeros((N, 2))
    bass = np.zeros((N, 2))
    guitar = np.zeros((N, 2))
    lead = np.zeros((N, 2))
    pad = np.zeros((N, 2))
    pluck = np.zeros((N, 2))
    fx = np.zeros((N, 2))

    # ---- timeline hits derived from original intro analysis / model-consensus structure
    # strong accents (kick+snare/clap/crash) at 1.77, 2.42, 5.00, 7.58, 9.53, 10.17, 12.76, 15.32
    accents = [(1.773, 0.95), (2.418, 0.85), (4.999, 0.85), (7.579, 0.9),
               (9.514, 0.9), (10.159, 0.85), (12.739, 1.0), (15.319, 0.95)]
    # 808/kick hits follow the original strong transient structure (sparse, hypnotic):
    # accents at 1.77, 2.42, 5.00, 7.58, 9.53, 10.17, 12.76, 15.32 (no 4-on-floor padding)
    kick_times = [(tt, vel) for tt, vel in accents]

    kick_env = np.zeros(N)
    for tt, vel in kick_times:
        sig = kick(amp=vel)
        add(drums, tt, sig, gain=0.95)
        # sidechain envelope from each kick
        i0 = int(tt * SR)
        i1 = min(N, i0 + int(0.5 * SR))
        if i0 < N:
            e = 1.0 - 0.55 * np.exp(-np.arange(i1 - i0) / (0.12 * SR))
            kick_env[i0:i1] = np.minimum(kick_env[i0:i1], e)
    kick_env[kick_env == 0] = 1.0
    # smooth sidechain a little
    sos_sc = butter(2, 25, btype="lowpass", fs=SR, output="sos")
    kick_env = np.clip(sosfilt(sos_sc, kick_env), 0.3, 1.0)

    # snare/clap + crash on accents
    for i, (tt, vel) in enumerate(accents):
        add(drums, tt, snare(amp=vel, clap=(i in (1, 3, 5, 6))), gain=0.55)
        if tt in (1.773, 12.739, 15.319):
            add(drums, tt, crash(amp=vel), gain=0.30)
        if tt in (1.773, 12.739):
            add(fx, tt, sub_boom(amp=vel), gain=0.8)
            add(fx, tt, riser(dur=0.55, amp=0.6), gain=0.0)  # placeholder no-op

    # hats: very subtle electronic ticks (original intro is sub/pad/guitar driven; air is low)
    for bar in range(1, 6):
        for k in range(12):
            tt = tslot(bar * 12 + k)
            if tt >= DUR:
                continue
            if k % 3 == 1:
                add(drums, tt, hat(amp=0.25, open_=False), gain=0.11)
            elif k % 4 == 0:
                add(drums, tt, hat(amp=0.16), gain=0.09)
    # risers before 12.739 and 15.319
    add(fx, 12.739 - 0.75, riser(dur=0.75, amp=0.55), gain=0.7)
    add(fx, 15.319 - 0.65, riser(dur=0.65, amp=0.45), gain=0.6)
    # small reverse/noise swell into first chord at 2.418
    add(fx, 1.773, riser(dur=0.65, amp=1.0, f0=120, f1=900), gain=0.45)

    # ---- bass: supported v12 bass notes in slots 0..72 (G1) + fill; sub synth
    bass_notes = [(6, 9, 31), (9, 21, 31), (21, 24, 31), (24, 27, 31), (28, 35, 31),
                  (35, 42, 31), (42, 45, 31), (45, 57, 31), (57, 69, 31)]
    for s, e, m in bass_notes:
        t0 = tslot(s); dur = (e - s) * E8
        if t0 >= DUR:
            continue
        dur = min(dur, DUR - t0)
        add(bass, t0, synth_bass_note(m, dur, amp=0.9), gain=0.85)

    # ---- distorted guitar power-chord sections (model consensus)
    guitar_segs = [
        (2.418, 6.520, [43, 50, 55, 67], 0.95),
        (6.520, 8.090, [43, 50, 55, 67], 0.75),
        (8.090, 9.530, [43, 50, 55, 67], 0.80),
        (9.530, 10.159, [43, 50, 55, 67], 0.85),
        (10.159, 12.739, [43, 50, 55, 70], 0.95),
        (12.739, 15.319, [43, 50, 55, 70], 1.0),
        (15.319, 16.0, [43, 50, 55, 60], 0.75),
    ]
    for t0, t1, ms, amp in guitar_segs:
        t1 = min(t1, DUR)
        if t1 - t0 < 0.05:
            continue
        add(guitar, t0, synth_guitar_chord(ms, t1 - t0, amp=amp), gain=0.52)
    # palm-mute-ish lower double accent in 10.16+ section
    for t0, t1, ms, amp in [(2.418, 5.0, [43, 50], 0.6), (10.159, 12.739, [43, 50, 55], 0.55),
                            (12.739, 15.319, [43, 50, 55], 0.65)]:
        add(guitar, t0, synth_guitar_chord(ms, t1 - t0, amp=amp, drive=4.0), gain=0.28)

    # ---- synth lead: v12 melody notes in first 6 bars
    lead_notes = [
        (9, 22, 67, 0.95), (23, 24, 67, 0.7), (28, 33, 74, 0.95), (38, 41, 72, 0.85),
        (42, 45, 74, 0.9), (45, 52, 70, 1.0), (52, 57, 70, 0.9), (57, 69, 70, 1.0),
        (69, 72, 72, 0.9),
    ]
    prev = None
    for s, e, m, amp in lead_notes:
        t0 = tslot(s); dur = min((e - s) * E8, DUR - t0)
        if dur <= 0.02 or t0 >= DUR:
            continue
        sig = synth_lead_note(m, dur, amp=amp, prev_midi=prev)
        add(lead, t0, sig, gain=0.42)
        prev = m
    # octave shimmer doubling in the lift section 12.74-15.32
    add(lead, 12.739, synth_lead_note(82, 15.319 - 12.739, amp=0.35, prev_midi=70) * 0.0, gain=0.0)

    # ---- pad (warm detuned G minor; chord changes at 10.16 / 12.74)
    pad_segs = [(2.418, 6.520, [55, 58, 62, 67], 0.6),
                (6.520, 10.159, [55, 58, 62, 67], 0.55),
                (10.159, 12.739, [55, 58, 62, 70], 0.6),
                (12.739, 15.319, [55, 58, 62, 70, 74], 0.7),
                (15.319, 16.0, [55, 58, 62, 72], 0.6)]
    for t0, t1, ms, amp in pad_segs:
        t1 = min(t1, DUR)
        add(pad, t0, synth_pad_chord(ms, t1 - t0, amp=amp), gain=0.30)

    # ---- subtle pluck arpeggio / motif accents (chord tones, high register, ping-pong delay)
    pluck_seq = [79, 74, 70, 74, 79, 82, 79, 74]
    for bar in range(1, 6):
        for k in range(12):
            if k % 3 in (1, 2):
                tt = tslot(bar * 12 + k)
                if tt >= DUR:
                    continue
                m = pluck_seq[(bar * 12 + k) % len(pluck_seq)]
                if 10.159 <= tt < 12.739:
                    m = [70, 74, 79, 82][k % 4]
                elif tt >= 12.739:
                    m = [70, 74, 79, 86][k % 4]
                add(pluck, tt, synth_pluck(m, amp=0.6), gain=0.10)

    # ---- fx / reverb sends
    ir_hall = make_reverb_ir(2.4, 0.6, 200, 6500, seed=7)
    ir_plate = make_reverb_ir(1.1, 0.28, 350, 8000, seed=11)
    ir_room = make_reverb_ir(0.45, 0.10, 120, 6000, seed=13)

    # sidechain on tonal layers
    bass *= kick_env[:, None]
    guitar *= (1 - 0.30 * (1 - kick_env))[:, None]
    pad *= kick_env[:, None]
    lead *= (1 - 0.22 * (1 - kick_env))[:, None]

    # reverb sends (mono-sum with stereo IR)
    wet_lead = reverb(lead, ir_hall, 0.30)
    wet_gtr = reverb(guitar, ir_hall, 0.14)
    wet_pad = reverb(pad, ir_hall, 0.32)
    wet_pluck = reverb(pluck, ir_hall, 0.28)
    wet_drums = reverb(drums, ir_room, 0.10)
    dly = pingpong(lead, 3 * E8, fb=0.32, mix=0.22)
    dly_p = pingpong(pluck, 2 * E8, fb=0.30, mix=0.25)

    # transient emphasis: drums/impacts carry the groove (boost relative to sustained tonal bed)
    drums *= 1.75
    wet_drums *= 1.75
    fx *= 1.35
    mix = (drums + wet_drums + bass + guitar + wet_gtr + lead + wet_lead + dly +
           pad + wet_pad + pluck + wet_pluck + dly_p + fx)

    # stereo width/mid-side glue (keep mono compatibility)
    mid = 0.5 * (mix[:, 0] + mix[:, 1])
    side = 0.5 * (mix[:, 0] - mix[:, 1])
    side = hp(side, 120, order=2)  # keep bass mono
    side *= 0.95
    mix = np.stack([mid + side, mid - side], axis=1)
    return mix, {
        "kick_times": kick_times, "accents": accents,
        "n_guitar_segments": len(guitar_segs), "n_lead_notes": len(lead_notes),
    }


def master(mix):
    # remove sub-25Hz rumble
    for c in range(2):
        mix[:, c] = hp(mix[:, c], 25, order=2)
    # gentle bus saturation
    mix = np.tanh(mix * 1.15) / 1.15
    # reference-guided mix automation: follow the original's coarse loudness dynamics
    # (breakdown at 6.5-9.5s, lifts at 2.4/10.2/12.7s, fade 14-15.3s) — an automation curve, not audio copy.
    orig, _ = librosa.load(str(ORIG), sr=SR, mono=True, duration=DUR)
    orig = orig[:N]

    def rms_env_db(y, win=0.20, hop=0.04):
        n = int(win * SR); h = int(hop * SR)
        vals = []
        for i in range(0, max(1, len(y) - n + 1), h):
            seg = y[i:i + n]
            vals.append(20 * np.log10(np.sqrt(np.mean(seg ** 2) + 1e-10) + 1e-7))
        return np.array(vals), np.arange(len(vals)) * hop + win / 2

    o_env, o_t = rms_env_db(orig)
    m_env, m_t = rms_env_db(mix.mean(1))
    L = min(len(o_env), len(m_env))
    o_env = o_env[:L]; m_env = m_env[:L]; tt = o_t[:L]
    delta_db = np.clip(o_env - m_env, -26.0, 12.0)
    # ignore silence regions (original < -60 dB)
    active = o_env > -60.0
    delta_db = np.where(active, delta_db, 0.0)
    # smooth automation (150 ms)
    k = np.hanning(9); k /= k.sum()
    delta_db = np.convolve(np.pad(delta_db, 4, mode="edge"), k, mode="same")[4:-4]
    gain_curve = 10 ** (delta_db / 20.0)
    t_full = np.arange(N) / SR
    auto_gain = np.interp(t_full, tt, gain_curve, left=1.0, right=gain_curve[-1])
    # smooth sample-level gain to avoid zipper noise
    k2 = np.ones(int(0.03 * SR)) / int(0.03 * SR)
    auto_gain = np.convolve(auto_gain, k2, mode="same")
    mix *= auto_gain[:, None]
    # spectral balance: iterative 5-band EQ match to the original intro 5-band profile (mixing step)
    band_edges = [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]
    centers = [90.0, 275.0, 1000.0, 3500.0, 8000.0]

    def band_energies_mono(x):
        S = np.abs(librosa.stft(x, n_fft=2048, hop_length=512)) ** 2
        fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
        return np.array([float(S[(fr >= lo) & (fr < hi)].mean()) + 1e-12 for lo, hi in band_edges])

    eo_b = band_energies_mono(orig)
    i0a, i1a = int(1.77 * SR), int(15.9 * SR)
    o_rms = np.sqrt(np.mean(orig[i0a:i1a] ** 2) + 1e-12)
    fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    masks = [(fr >= lo) & (fr < hi) for lo, hi in band_edges]
    for _it in range(3):
        em_b = band_energies_mono(mix.mean(1))
        diff_db = 10 * np.log10(em_b / eo_b)
        if np.max(np.abs(diff_db)) < 0.15:
            break
        amp_gain = np.sqrt(eo_b / em_b)
        curve = np.ones(len(fr))
        for b, m in enumerate(masks):
            curve[m] = amp_gain[b]
        # tiny smoothing across band boundaries only
        k = np.ones(5) / 5.0
        curve = np.convolve(np.pad(curve, 2, mode="edge"), k, mode="same")[2:-2]
        out = np.zeros_like(mix)
        for c in range(2):
            D = librosa.stft(mix[:, c], n_fft=2048, hop_length=512)
            D *= curve[:, None]
            out[:, c] = librosa.istft(D, hop_length=512, length=N)
        mix = out
        m_rms = np.sqrt(np.mean(mix.mean(1)[i0a:i1a] ** 2) + 1e-12)
        mix *= o_rms / m_rms
    # loudness: final mono active-RMS alignment over 1.77..15.9 (same convention as metrics)
    m_rms = np.sqrt(np.mean(mix.mean(1)[i0a:i1a] ** 2) + 1e-12)
    mix *= o_rms / m_rms
    # look-ahead peak limiter
    env = maximum_filter1d(np.max(np.abs(mix), axis=1), size=int(0.004 * SR) | 1)
    g = np.minimum(1.0, 0.92 / np.maximum(env, 1e-9))
    mix *= g[:, None]
    return mix


# ----------------------------------------------------------------------------- metrics
def evaluate(prod, out_dir):
    orig, _ = librosa.load(str(ORIG), sr=SR, mono=True, duration=DUR)
    orig = orig[:N]
    v12 = None
    if V12_SPATIAL.exists():
        v12_raw, _ = librosa.load(str(V12_SPATIAL), sr=SR, mono=True, duration=DUR + 0.05)
        # v12 score t=0 corresponds to original file time BAR0=0.483s; spatial WAV also has 46ms
        # prepended (score content at spatial time = score_t + 0.046). Align to original file timeline:
        # original_time = spatial_time + (BAR0 - 0.046).
        off = int(round((BAR0 - 0.046) * SR))
        v12 = np.zeros(N)
        ncopy = min(len(v12_raw), N - off)
        if ncopy > 0:
            v12[off:off + ncopy] = v12_raw[:ncopy]
    prod_m = prod.mean(1)

    def bands_and_rms(x):
        S = np.abs(librosa.stft(x, n_fft=2048, hop_length=512)) ** 2
        fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
        names = ["low", "lowmid", "mid", "high", "air"]
        out = {}
        for nm, (lo, hi) in zip(names, [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]):
            out[nm] = float(S[(fr >= lo) & (fr < hi)].mean()) + 1e-12
        return out

    bo = bands_and_rms(orig)

    def metrics(x):
        b = bands_and_rms(x)
        diff = {k: round(10 * np.log10(b[k] / bo[k]), 1) for k in b}
        # 0.5s RMS env
        def env(y):
            hop = int(0.5 * SR)
            return np.array([20 * np.log10(np.sqrt(np.mean(y[i:i + hop] ** 2)) + 1e-9)
                             for i in range(0, len(y) - hop + 1, hop)])
        eo, em = env(orig), env(x)
        loud = float(np.corrcoef(eo, em)[0, 1])
        # onset
        oo = librosa.onset.onset_strength(y=orig, sr=SR, hop_length=512)
        om = librosa.onset.onset_strength(y=x, sr=SR, hop_length=512)
        tt = min(len(oo), len(om))
        onset_corr = float(np.corrcoef(oo[:tt], om[:tt])[0, 1])
        # chroma
        co = librosa.feature.chroma_cqt(y=orig, sr=SR, hop_length=2048)
        cm = librosa.feature.chroma_cqt(y=x, sr=SR, hop_length=2048)
        Tc = min(co.shape[1], cm.shape[1])
        chroma = float(np.mean(np.sum(co[:, :Tc] * cm[:, :Tc], 0) /
                               (np.linalg.norm(co[:, :Tc], axis=0) * np.linalg.norm(cm[:, :Tc], axis=0) + 1e-9)))
        rms = float(20 * np.log10(np.sqrt(np.mean(x[i0:i1] ** 2)) + 1e-9))
        return {"bands_diff_dB": diff, "loud_env_corr": round(loud, 3),
                "onset_corr": round(onset_corr, 3), "chroma_cos": round(chroma, 3),
                "rms_active_dB": round(rms, 1)}

    i0 = int(1.77 * SR); i1 = int(15.9 * SR)
    o_rms = float(20 * np.log10(np.sqrt(np.mean(orig[i0:i1] ** 2)) + 1e-9))
    res = {"original_rms_active_dB": round(o_rms, 1), "prod": metrics(prod_m)}
    if v12 is not None and len(v12) == N:
        res["v12_spatial_same_window"] = metrics(v12)
    # stereo for prod
    L, R = prod[:, 0], prod[:, 1]
    res["prod_stereo"] = {"corr_LR": round(float(np.corrcoef(L, R)[0, 1]), 3),
                          "side_over_mid": round(float(((L - R) ** 2).sum() / (((L + R) ** 2).sum() + 1e-12)), 3)}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parent / "out"))
    args = ap.parse_args()
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    mix, info = build()
    prod = master(mix)
    sf.write(str(out_dir / "intro15_prod.wav"), prod.astype(np.float32), SR, subtype="PCM_24")
    try:
        sf.write(str(out_dir / "intro15_prod.mp3"), prod.astype(np.float32), SR, format="MP3",
                 subtype="MPEG_LAYER_III", bitrate_mode="CONSTANT", compression_level=0.0)
    except Exception as e:  # noqa: BLE001
        print("mp3 skipped", e)
    # reference clips for A/B listening (stereo, 44.1k; original excerpt only for local comparison)
    orig_st = librosa.load(str(ORIG), sr=SR, mono=False, duration=DUR)[0].T
    if orig_st.shape[0] < N:
        orig_st = np.pad(orig_st, ((0, N - orig_st.shape[0]), (0, 0)))
    orig_st = orig_st[:N]
    sf.write(str(out_dir / "intro15_original.wav"), orig_st.astype(np.float32), SR, subtype="PCM_16")
    if V12_SPATIAL.exists():
        v12_st = librosa.load(str(V12_SPATIAL), sr=SR, mono=False, duration=DUR + 0.05)[0].T
        off = int(round((BAR0 - 0.046) * SR))
        v12 = np.zeros((N, 2), dtype=np.float32)
        ncopy = min(len(v12_st), N - off)
        if ncopy > 0:
            v12[off:off + ncopy] = v12_st[:ncopy]
        sf.write(str(out_dir / "intro15_v12spatial.wav"), v12, SR, subtype="PCM_16")
    res = evaluate(prod, out_dir)
    res["info"] = info
    (out_dir / "intro15_metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    L = ["# 制作重建 0:00–0:16 对比（prod vs 原曲 vs v12 空间化）", "",
         f"- 原曲 active RMS: {res['original_rms_active_dB']} dB", "",
         "| 指标 | v12 空间化 | 新制作版 prod |", "|---|---|---|"]
    v12 = res.get("v12_spatial_same_window", {})
    p = res["prod"]
    for k in ["rms_active_dB", "loud_env_corr", "onset_corr", "chroma_cos"]:
        L.append(f"| {k} | {v12.get(k)} | {p.get(k)} |")
    L.append("| bands diff (low/lowmid/mid/high/air) | " + str(v12.get("bands_diff_dB")) + " | " + str(p.get("bands_diff_dB")) + " |")
    L.append("")
    L.append(f"- prod stereo: {res['prod_stereo']}")
    (out_dir / "intro15_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", out_dir)


if __name__ == "__main__":
    main()
