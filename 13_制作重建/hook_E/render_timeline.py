#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render a DAW-style multi-track timeline playback video for the hook_E production sample.

Reads out/project.json + out/hook_E_cover.wav, writes:
  out/hook_E_timeline.mp4  (1280x720, 30 fps, H.264 + AAC)
  out/hook_E_timeline_preview.png

Run: D:/Python/python.exe 13_制作重建/hook_E/render_timeline.py
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
W, H = 1280, 720
FPS = 30
X0, X1 = 224, 1252
TOP = 92
ROW_H = 70
N_TRACKS = 7
LANE_BOTTOM = TOP + ROW_H * N_TRACKS
WAVE_TOP = LANE_BOTTOM + 16
WAVE_BOT = 704
FONT_CN = "C:/Windows/Fonts/msyh.ttc"
FONT_CN_B = "C:/Windows/Fonts/msyhbd.ttc"
FONT_MONO = "C:/Windows/Fonts/consola.ttf"

BG = (13, 17, 23)
PANEL = (22, 27, 36)
LANE_A = (18, 23, 31)
LANE_B = (21, 27, 36)
GRID = (45, 55, 72)
GRID_BAR = (80, 94, 118)
TEXT = (220, 226, 235)
MUTED = (130, 142, 160)
ACCENT = (255, 196, 77)


def hex2rgb(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def font(path, size):
    return ImageFont.truetype(path, size)


def fmt_time(t):
    m = int(t // 60); s = t - 60 * m
    return f"{m:02d}:{s:05.2f}"


def main():
    proj = json.loads((OUT / "project.json").read_text(encoding="utf-8"))
    tracks = proj["tracks"]
    dur = float(proj["duration_s"])
    bar_len = 12 * 0.21506
    n_bars = proj["bars"][1] - proj["bars"][0] + 1
    f_title = font(FONT_CN_B, 24)
    f_sub = font(FONT_CN, 13)
    f_track = font(FONT_CN_B, 14)
    f_small = font(FONT_CN, 11)
    f_mono = font(FONT_MONO, 15)
    f_big = font(FONT_MONO, 20)
    f_note = font(FONT_MONO, 9)

    # audio waveform envelope
    y, sr = sf.read(str(OUT / "hook_E_cover.wav"), always_2d=True, dtype="float32")
    mono = np.abs(y.mean(1))
    n_bins = X1 - X0
    bin_len = max(1, len(mono) // n_bins)
    env = mono[:bin_len * n_bins].reshape(n_bins, bin_len).max(1)
    env = np.clip(env / (env.max() + 1e-9), 0, 1)

    def t2x(t):
        return X0 + (X1 - X0) * max(0.0, min(1.0, t / dur))

    # ---------------------------------------------------------------- static base
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # top bar
    d.rectangle([0, 0, W, 66], fill=(17, 22, 30))
    d.rectangle([0, 66, W, 68], fill=(48, 60, 80))
    d.text((18, 10), proj["title"], font=f_title, fill=TEXT)
    d.text((18, 42), f"制作工程 · 多轨时间轴预览   |   {proj['bpm_q']:.1f} BPM   12/8   G minor   bars {proj['bars'][0]}–{proj['bars'][1]}   |   SF3 + Python mix",
           font=f_sub, fill=MUTED)
    # sidebar background
    d.rectangle([0, 68, X0 - 1, H], fill=PANEL)
    d.rectangle([X0 - 2, 68, X0 - 1, H], fill=(48, 60, 80))
    # ruler
    r_top = 68; r_bot = TOP - 2
    d.rectangle([X0, r_top, X1, r_bot], fill=(17, 22, 30))
    for b in range(n_bars + 1):
        x = X0 + (X1 - X0) * (b * bar_len / dur)
        d.line([(x, r_top), (x, r_bot)], fill=GRID_BAR, width=1)
        if b < n_bars:
            d.text((x + 6, r_top + 4), f"bar {proj['bars'][0] + b}", font=f_small, fill=MUTED)
    # track rows / lanes
    for i, tr in enumerate(tracks):
        y0 = TOP + i * ROW_H
        bg = LANE_A if i % 2 == 0 else LANE_B
        d.rectangle([0, y0, X0 - 3, y0 + ROW_H - 2], fill=(24, 30, 40) if i % 2 == 0 else (21, 26, 35))
        d.rectangle([X0, y0, X1, y0 + ROW_H - 2], fill=bg)
        col = hex2rgb(tr.get("color", "#888888"))
        # track colour strip + name + counts
        d.rounded_rectangle([10, y0 + 12, 16, y0 + ROW_H - 14], radius=3, fill=col)
        d.text((26, y0 + 12), tr["name"], font=f_track, fill=TEXT)
        prog = tr.get("program", 0)
        role_txt = f"{'SF3 std kit' if tr.get('drums') else 'SF3 GM ' + str(prog)} · {len(tr['notes'])} notes"
        d.text((26, y0 + 34), role_txt, font=f_small, fill=MUTED)
        # small mute/solo chips
        for j, lab in enumerate(("M", "S")):
            cx = 178 + j * 18
            d.rounded_rectangle([cx, y0 + 30, cx + 14, y0 + 46], radius=3, outline=(70, 82, 102), fill=(30, 37, 50))
            d.text((cx + 4, y0 + 32), lab, font=f_small, fill=MUTED)
    # beat lines inside lanes (dotted quarter = 3 eighths = .64518s)
    beat_len = 3 * 0.21506
    for bi in range(int(round(dur / bar_len)) + 1):
        for k in range(1, 4):
            tt = bi * bar_len + k * beat_len
            if tt >= dur:
                continue
            x = t2x(tt)
            d.line([(x, TOP), (x, LANE_BOTTOM)], fill=(31, 39, 51), width=1)
    for b in range(n_bars + 1):
        x = X0 + (X1 - X0) * (b * bar_len / dur)
        d.line([(x, TOP), (x, LANE_BOTTOM)], fill=GRID, width=2 if b in (0, n_bars) else 1)
    # note blocks, piano-roll vertical placement within each lane
    for i, tr in enumerate(tracks):
        y0 = TOP + i * ROW_H
        lane_top = y0 + 6; lane_h = ROW_H - 14
        col = hex2rgb(tr.get("color", "#888888"))
        notes = tr["notes"]
        if tr.get("drums"):
            keys = sorted({n[2] for n in notes})
            ymap = {k: lane_top + lane_h * (idx + 0.5) / max(1, len(keys)) for idx, k in enumerate(keys)}
            for a, ndur, midi, vel, role in notes:
                xa = t2x(a); xb = max(xa + 3, t2x(a + max(0.08, ndur)))
                cy = ymap.get(midi, lane_top + lane_h / 2)
                c = tuple(min(255, int(v * 0.75 + 60)) for v in col)
                d.rounded_rectangle([xa, cy - 5, xb, cy + 5], radius=2, fill=c)
        else:
            pitches = [n[2] for n in notes]
            lo, hi = min(pitches), max(pitches)
            span = max(1, hi - lo)
            for a, ndur, midi, vel, role in notes:
                xa = t2x(a); xb = max(xa + 4, t2x(a + max(0.08, ndur)))
                frac = (midi - lo) / span
                cy = lane_top + lane_h * (1 - frac) * 0.9 + lane_h * 0.05
                hgt = 7 if (hi - lo) > 18 else 10
                shade = 0.55 + 0.45 * (vel / 127.0)
                c = tuple(min(255, int(v * shade + 25 * shade)) for v in col)
                # bright edge for lead notes
                d.rounded_rectangle([xa, cy - hgt / 2, xb, cy + hgt / 2], radius=2, fill=c,
                                    outline=tuple(min(255, int(v * 1.25)) for v in col) if tr["id"] == "lead" else None)
    # waveform strip
    d.rectangle([X0, WAVE_TOP, X1, WAVE_BOT], fill=(15, 20, 28))
    mid_y = (WAVE_TOP + WAVE_BOT) // 2
    for idx, v in enumerate(env):
        x = X0 + idx
        h = int(v * (WAVE_BOT - WAVE_TOP) / 2 * 0.92)
        if h > 0:
            shade = 110 + int(90 * v)
            d.line([(x, mid_y - h), (x, mid_y + h)], fill=(shade, shade + 20, min(255, shade + 55)))
    d.text((X0 + 6, WAVE_TOP + 3), "混音波形", font=f_small, fill=MUTED)
    d.text((X1 - 90, WAVE_TOP + 3), fmt_time(dur), font=f_small, fill=MUTED)

    base = img.copy()

    # ---------------------------------------------------------------- video output
    out_mp4 = OUT / "hook_E_timeline.mp4"
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    wav = str(OUT / "hook_E_cover.wav")
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n_frames = int(round(dur * FPS))
    preview_saved = False
    for fi in range(n_frames):
        t = fi / FPS
        frame = base.copy()
        dr = ImageDraw.Draw(frame, "RGBA")
        xp = t2x(t)
        # dim future part of timeline and waveform
        if xp < X1:
            dr.rectangle([xp, TOP, X1, LANE_BOTTOM + 8], fill=(10, 13, 18, 118))
            dr.rectangle([xp, WAVE_TOP, X1, WAVE_BOT], fill=(10, 13, 18, 132))
        # active clip highlight (notes currently sounding get white rim)
        for i, tr in enumerate(tracks):
            y0 = TOP + i * ROW_H
            col = hex2rgb(tr.get("color", "#888888"))
            for a, ndur, midi, vel, role in tr["notes"]:
                if a <= t <= a + max(ndur, 0.1):
                    xa = t2x(a); xb = max(xa + 4, t2x(a + max(0.08, ndur)))
                    dr.rectangle([xa - 1, y0 + 4, xb + 1, y0 + ROW_H - 8], outline=(255, 255, 255, 95), width=1)
        # playhead glow + line
        if xp >= X0:
            dr.rectangle([xp - 3, TOP - 8, xp + 3, LANE_BOTTOM], fill=(255, 210, 90, 45))
            dr.line([(xp, 68), (xp, WAVE_BOT)], fill=(255, 215, 100, 235), width=2)
            dr.polygon([(xp - 6, 68), (xp + 6, 68), (xp, 78)], fill=(255, 215, 100, 255))
        # dynamic header / transport
        bar_idx = min(n_bars - 1, int(t // bar_len))
        beat_pos = (t % bar_len) / beat_len
        beat_in_bar = int(beat_pos) + 1
        eighth = int(((t % bar_len) % beat_len) / 0.21506) + 1
        dr.text((W - 250, 10), fmt_time(t), font=f_big, fill=ACCENT)
        dr.text((W - 250, 38), f"bar {proj['bars'][0] + bar_idx} · beat {beat_in_bar} · 8th {eighth}", font=f_small, fill=TEXT)
        dr.text((W - 390, 44), "PLAY ▶", font=f_small, fill=(110, 230, 140))
        # level meter (current short RMS)
        i0 = int(t * sr); i1 = min(len(y), i0 + int(0.05 * sr))
        if i1 > i0:
            rms = float(np.sqrt(np.mean(y[i0:i1].mean(1) ** 2)))
            lv = min(1.0, rms / 0.35)
            bx = W - 120
            dr.rounded_rectangle([bx, 12, bx + 104, 26], radius=3, fill=(30, 38, 50))
            for k in range(int(lv * 20)):
                c = (80, 220, 130) if k < 14 else ((250, 200, 70) if k < 18 else (240, 80, 80))
                dr.rectangle([bx + 3 + k * 5, 15, bx + 5 + k * 5, 23], fill=c)
            dr.text((W - 250, 52), "mix L/R", font=f_small, fill=MUTED)
        frame_np = np.asarray(frame, dtype=np.uint8)
        proc.stdin.write(frame_np.tobytes())
        if not preview_saved and t >= 3 * bar_len + 1.0:
            frame.save(str(OUT / "hook_E_timeline_preview.png"))
            preview_saved = True
    proc.stdin.close()
    proc.wait()
    print("wrote", out_mp4, "ffmpeg rc", proc.returncode)


if __name__ == "__main__":
    main()
