"""S5 spatial mix for v11: keep mastered MuseScore mid (mono sum) + stem-derived spatial side.

Approach:
  mid  = (L+R)/2 of the mastered MuseScore v11 mp3 (preserves loudness envelope / band balance /
         dynamics / no limiter distortion)
  side = stem-derived spatial field: seat panning + synthetic stereo hall reverb sends from the
         7 isolated v11 stems (aligned to the mp3's +46 ms MuseScore latency), scaled so the final
         side/mid energy ratio matches the original (0.389 -> L/R corr ~0.44).
  L = mid + side; R = mid - side; overall stereo RMS calibrated to the original stereo segment.
This is a production/mix stage only; the score (v11) is unchanged.
"""
import sys, json
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve, butter, sosfilt
from scipy.ndimage import maximum_filter1d

ROOT = Path(__file__).resolve().parents[3]
PARTS = ROOT / "10_总谱工程" / "renders" / "parts_v11"
MP3 = ROOT / "10_总谱工程" / "renders" / "千秋岁_总谱_v11_full.wav"
OUT_WAV = ROOT / "10_总谱工程" / "renders" / "千秋岁_总谱_v11_空间化.wav"
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
OUT_DIR = ROOT / "10_总谱工程" / "audits"

LAYOUT = [
    ("01_Lead",    -0.18, 1.00, 0.30),
    ("02_Strings", -0.55, 0.92, 0.45),
    ("03_Piano",   +0.28, 0.90, 0.35),
    ("04_Guitar",  +0.50, 0.85, 0.30),
    ("05_Banjo",   +0.38, 0.85, 0.40),
    ("06_Bass",     0.00, 0.95, 0.05),
    ("07_Drums",   +0.04, 0.95, 0.25),
]
TARGET_SIDE_MID = 0.389
MOCK_LAT = 0.046
REV_GAIN = 0.35
REV_DECAY = 0.55
REV_LEN = 2.2
BAR0 = 0.0532 + 2 * 0.21506


def main():
    y_mp3, sr = sf.read(str(MP3), always_2d=True, dtype="float32")
    y_mp3 = y_mp3.astype(np.float64)
    n = len(y_mp3)
    mid = 0.5 * (y_mp3[:, 0] + y_mp3[:, 1])
    side0 = 0.5 * (y_mp3[:, 0] - y_mp3[:, 1])

    stems = {}
    for name, *_ in LAYOUT:
        y, s = sf.read(str(PARTS / f"{name}.wav"), always_2d=True, dtype="float32")
        assert s == sr
        stems[name] = y.astype(np.float64)
    ns = min(len(v) for v in stems.values())
    # full wav and stems both have 0 MuseScore latency (mp3 has +46 ms); keep them aligned here,
    # then prepend 46 ms silence to the final output to match the mp3/original-aligned timeline.
    pad = 0
    Ls = np.zeros(ns, np.float64); Rs = np.zeros(ns, np.float64)
    send = np.zeros(ns, np.float64)
    for name, pan, gain, rev in LAYOUT:
        y = stems[name][:ns]
        ang = (pan + 1.0) * np.pi / 4.0
        gl = np.sqrt(2.0) * np.cos(ang); gr = np.sqrt(2.0) * np.sin(ang)
        Ls += gain * gl * y[:, 0]
        Rs += gain * gr * y[:, 1]
        send += gain * rev * 0.5 * (y[:, 0] + y[:, 1])
    rng = np.random.default_rng(7)
    t = np.arange(int(REV_LEN * sr)) / sr
    decay = np.exp(-t / REV_DECAY)
    sos = butter(2, [150, 6000], btype="bandpass", fs=sr, output="sos")
    irL = sosfilt(sos, rng.standard_normal(len(t))) * decay
    irR = sosfilt(sos, rng.standard_normal(len(t))) * decay
    irR = 0.7 * irR + 0.3 * irL
    irL /= np.sqrt(np.sum(irL ** 2)); irR /= np.sqrt(np.sum(irR ** 2))
    wetL = fftconvolve(send, irL)[:len(send)] * REV_GAIN
    wetR = fftconvolve(send, irR)[:len(send)] * REV_GAIN
    Ls += wetL; Rs += wetR
    side_stems = 0.5 * (Ls - Rs)
    if len(side_stems) < n:
        side_stems = np.pad(side_stems, (0, n - len(side_stems)))
    side_stems = side_stems[:n]
    mid_energy = float(np.sum(mid ** 2))
    side_energy = float(np.sum(side_stems ** 2)) + 1e-12
    side = side_stems * np.sqrt(TARGET_SIDE_MID * mid_energy / side_energy)
    L = mid + side; R = mid - side
    yo, sro = sf.read(str(ORIG), always_2d=True, dtype="float32")
    t0o = int(BAR0 * sro)
    orig_seg = yo[t0o:t0o + int(184.48 * sro)]
    orig_rms = float(20 * np.log10(np.sqrt(np.mean(orig_seg.astype(np.float64) ** 2)) + 1e-9))
    a0 = int(MOCK_LAT * sr); a1 = min(n, int((MOCK_LAT + 184.48) * sr))
    mix_rms = float(20 * np.log10(np.sqrt(np.mean(0.5 * (L[a0:a1] ** 2 + R[a0:a1] ** 2))) + 1e-9))
    g = 10 ** ((orig_rms - mix_rms) / 20.0)
    L *= g; R *= g
    peak = float(max(np.abs(L).max(), np.abs(R).max()))
    # look-ahead peak limiter to keep peaks <= 0.99 without changing the loudness envelope
    env0 = maximum_filter1d(np.maximum(np.abs(L), np.abs(R)), size=2 * max(1, int(sr * 0.002)) + 1)
    glim = np.minimum(1.0, 0.99 / np.maximum(env0, 1e-9))
    L *= glim; R *= glim
    print(f"peak {peak:.3f} -> limited to {max(np.abs(L).max(), np.abs(R).max()):.3f} (gain<1 on {(glim<0.999).mean()*100:.2f}% samples, min gain {glim.min():.2f})")
    out_active = np.stack([L, R], 1).astype(np.float32)
    fpad = int(round(MOCK_LAT * sr))
    out = np.vstack([np.zeros((fpad, 2), np.float32), out_active])
    sf.write(str(OUT_WAV), out, sr, subtype="PCM_24")
    print("wrote", OUT_WAV, f"{OUT_WAV.stat().st_size/1e6:.1f} MB")

    def stats(x):
        l, r = x[:, 0].astype(np.float64), x[:, 1].astype(np.float64)
        side_ = l - r; mid_ = l + r
        return {"corr_LR": round(float(np.corrcoef(l, r)[0, 1]), 3),
                "side_over_mid": round(float(np.sum(side_ ** 2) / (np.sum(mid_ ** 2) + 1e-12)), 3),
                "rms_dB_stereo": round(float(20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-9)), 1),
                "peak": round(float(np.abs(x).max()), 3),
                "mid_from_full_musescore_wav": True}
    st = {"spatial_mix": stats(out_active), "orig_stereo_rms_segment": round(orig_rms, 2),
          "target_side_mid": TARGET_SIDE_MID,
          "mp3_side_over_mid": round(float(np.sum(side0 ** 2) / (np.sum(mid ** 2) + 1e-12)), 3),
          "side_energy_scale": round(float(np.sqrt(TARGET_SIDE_MID * mid_energy / side_energy)), 3)}
    (OUT_DIR / "v11_spatial_mix.json").write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(st, ensure_ascii=False, indent=1))
    try:
        mp3 = OUT_WAV.with_suffix(".mp3")
        sf.write(str(mp3), out, sr, format="MP3", subtype="MPEG_LAYER_III", bitrate_mode="CONSTANT", compression_level=0.5)
        print("wrote", mp3)
    except Exception as e:
        print("mp3 write skipped:", type(e).__name__, str(e)[:120])


if __name__ == "__main__":
    main()
