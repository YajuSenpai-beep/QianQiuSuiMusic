"""3D/spatialization prototype: mix the 7 MuseScore part stems with seat panning + depth (reverb sends).

Inputs : 10_总谱工程/renders/parts/0*.wav  (MuseScore CLI exports, 188.9 s each)
Output : 10_总谱工程/renders/千秋岁_v2_空间化原型.wav
         prints stereo statistics before/after.
"""
import sys
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve, butter, sosfilt, resample_poly

ROOT = Path(__file__).resolve().parents[2]
PARTS = ROOT / "10_总谱工程" / "renders" / "parts"
OUT = ROOT / "10_总谱工程" / "renders" / "千秋岁_v2_空间化原型.wav"

# name, pan(-1..1), gain, reverb send
LAYOUT = [
    ("01_Lead",    -0.12, 0.95, 0.30, "主旋律(长笛) 中左近"),
    ("02_Strings", -0.55, 0.78, 0.50, "弦乐 左前，中等距离"),
    ("03_Piano",   +0.22, 0.85, 0.30, "钢琴 中右近"),
    ("04_Guitar",  +0.55, 0.80, 0.38, "吉他 右前"),
    ("05_Banjo",   +0.38, 0.80, 0.42, "拨弦 右中"),
    ("06_Bass",     0.00, 0.95, 0.08, "贝斯 正中、干"),
    ("07_Drums",   +0.05, 0.85, 0.28, "鼓 中后"),
]

stems = {}
sr = None
for name, *_ in LAYOUT:
    y, s = sf.read(str(PARTS / f"{name}.wav"), always_2d=True)
    if sr is None: sr = s
    stems[name] = y.astype(np.float32)
    print(f"{name}: shape={y.shape} sr={s} rms={20*np.log10(np.sqrt(np.mean(y**2))+1e-9):.1f} dB  "
          f"L/R corr={np.corrcoef(y[:,0], y[:,1])[0,1]:.2f}")
# all stems same sr; mono sum
n = min(len(v) for v in stems.values())
mono = {k: (v[:n, 0] + v[:n, 1]) * 0.5 for k, v in stems.items()}

# ---------- dry stereo (no spatialization) for comparison
dryL = np.zeros(n, np.float32); dryR = np.zeros(n, np.float32)
for name, *_ in LAYOUT:
    dryL += mono[name]; dryR += mono[name]

# ---------- spatialized mix
L = np.zeros(n, np.float64); R = np.zeros(n, np.float64)
send = np.zeros(n, np.float64)
for name, pan, gain, rev, _ in LAYOUT:
    ang = (pan + 1.0) * np.pi / 4.0
    L += gain * np.cos(ang) * mono[name]
    R += gain * np.sin(ang) * mono[name]
    send += rev * mono[name]

# ---------- synthetic stereo hall IR (decorrelated noise, exponential decay, low-pass)
rng = np.random.default_rng(7)
dur_ir = 2.2
t = np.arange(int(dur_ir * sr)) / sr
decay = np.exp(-t / 0.55)
sos = butter(2, [150, 6000], btype="bandpass", fs=sr, output="sos")
irL = sosfilt(sos, rng.standard_normal(len(t))) * decay
irR = sosfilt(sos, rng.standard_normal(len(t))) * decay
# a touch of common (mono) energy -> realistic correlation
irR = 0.7 * irR + 0.3 * irL
irL /= np.sqrt(np.sum(irL ** 2)); irR /= np.sqrt(np.sum(irR ** 2))
# apply reverb send at -12 dB wet-ish
wetL = fftconvolve(send, irL)[:n] * 0.30
wetR = fftconvolve(send, irR)[:n] * 0.30
L += wetL; R += wetR

# ---------- master: remove DC, normalize peak
peak = max(np.abs(L).max(), np.abs(R).max())
L = L / peak * 0.90; R = R / peak * 0.90
out = np.stack([L, R], 1).astype(np.float32)
sf.write(str(OUT), out, sr, subtype="PCM_16")
print("wrote", OUT, f"{OUT.stat().st_size/1e6:.1f} MB")

# ---------- stereo stats before / after
def stats(x, label):
    l, r = x[:, 0].astype(np.float64), x[:, 1].astype(np.float64)
    side = l - r; mid = l + r
    sm = np.sum(side ** 2) / (np.sum(mid ** 2) + 1e-12)
    print(f"{label}: corr(L,R)={np.corrcoef(l, r)[0,1]:.3f}  side/mid energy={sm:.3f}")
stats(np.stack([dryL, dryR], 1), "dry mono-centre mix ")
stats(out, "spatial prototype  ")
