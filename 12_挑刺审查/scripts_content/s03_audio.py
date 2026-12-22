# -*- coding: utf-8 -*-
"""Extract audio evidence from original FLAC, v5 render, demucs stems, parts_v4 stems.
Run with D:\Python (librosa/numpy/scipy/soundfile)."""
import json, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral")
OUT = ROOT / "12_挑刺审查/scripts_content/data"
OUT.mkdir(parents=True, exist_ok=True)
SR = 22050
HOP = 256
NFFT = 2048
E8 = 0.21506
BAR0 = 0.48332
BAR = 12 * E8
N_BARS = 72
N_SLOT = N_BARS * 12
N_BEAT = N_BARS * 4
SLOT_FRAMES = E8 * SR / HOP  # 18.52

import soundfile as sf
import librosa

def load_mono(path, sr=SR):
    y, fs = librosa.load(str(path), sr=sr, mono=True)
    return y.astype(np.float32)

def load_stereo(path, sr=22050):
    y, fs = librosa.load(str(path), sr=sr, mono=False)
    if y.ndim == 1:
        y = np.stack([y, y])
    return y.astype(np.float32)

BANDS = [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]

def frame_features(y, sr=SR, hop=HOP, nfft=NFFT):
    S = np.abs(librosa.stft(y, n_fft=nfft, hop_length=hop)) ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=nfft)
    band_p = []
    for lo, hi in BANDS:
        m = (freqs >= lo) & (freqs < hi)
        band_p.append(S[m].sum(0))
    band_p = np.array(band_p)  # (5, T)
    P = S.sum(0) + 1e-12
    centroid = (freqs[:, None] * S).sum(0) / P
    # flatness per frame
    M = np.abs(librosa.stft(y, n_fft=nfft, hop_length=hop))
    flat = librosa.feature.spectral_flatness(S=M)[0]
    rms = librosa.feature.rms(y=y, frame_length=nfft, hop_length=hop)[0]
    # spectral flux (positive diff of log-mag)
    mag = np.log1p(10 * M)
    flux = np.maximum(0, np.diff(mag, axis=1)).sum(0)
    flux = np.concatenate([[0], flux])
    # band-limited flux
    bflux = []
    for lo, hi in BANDS:
        m = (freqs >= lo) & (freqs < hi)
        f = np.maximum(0, np.diff(mag[m], axis=1)).sum(0)
        bflux.append(np.concatenate([[0], f]))
    bflux = np.array(bflux)
    return dict(band_p=band_p, total_p=P, centroid=centroid, flat=flat, rms=rms, flux=flux, bflux=bflux, mag=M, freqs=freqs)

def slot_agg(feat, t0, slot_dur=E8, n_slots=N_SLOT, offset=0.0):
    # aggregate frame features into slots starting at t0 (orig time of slot 0)
    fps = SR / HOP
    T = feat["band_p"].shape[1]
    out = {}
    b = np.zeros((5, n_slots)); c = np.zeros(n_slots); fl = np.zeros(n_slots); r = np.zeros(n_slots)
    fx = np.zeros(n_slots); bfx = np.zeros((5, n_slots))
    for s in range(n_slots):
        a = t0 + s * slot_dur
        i0 = int(round(a * fps)); i1 = int(round((a + slot_dur) * fps))
        i0 = max(0, i0); i1 = min(T, i1)
        if i1 <= i0:
            continue
        b[:, s] = feat["band_p"][:, i0:i1].mean(1)
        c[s] = feat["centroid"][i0:i1].mean()
        fl[s] = feat["flat"][i0:i1].mean()
        r[s] = np.sqrt((feat["rms"][i0:i1] ** 2).mean())
        fx[s] = feat["flux"][i0:i1].max()
        bfx[:, s] = feat["bflux"][:, i0:i1].max(1)
    out.update(band_p=b, centroid=c, flat=fl, rms=r, flux=fx, bflux=bfx)
    return out

def beat_chroma(y, sr=SR, hop=512, t0=BAR0, offset=0.0, n_beats=N_BEAT):
    # chroma per beat using CQT
    hopb = 512
    C = np.abs(librosa.cqt(y, sr=sr, hop_length=hopb, fmin=librosa.note_to_hz("C1"), n_bins=96, bins_per_octave=12))
    fps = sr / hopb
    chroma = np.zeros((n_beats, 12))
    beat_dur = 3 * E8
    for b in range(n_beats):
        a = t0 + offset + b * beat_dur
        i0 = int(round(a * fps)); i1 = int(round((a + beat_dur) * fps))
        i0 = max(0, i0); i1 = min(C.shape[1], i1)
        if i1 <= i0: continue
        v = (C[:, i0:i1] ** 2).mean(1)
        ch = np.zeros(12)
        for k in range(96):
            ch[k % 12] += v[k]
        chroma[b] = ch
    return chroma, C

def cqt_slot(y, sr=SR, hop=512, t0=BAR0, n_slots=N_SLOT, slot_dur=E8):
    C = np.abs(librosa.cqt(y, sr=sr, hop_length=hop, fmin=librosa.note_to_hz("C1"), n_bins=96, bins_per_octave=12))
    fps = sr / hop
    out = np.zeros((n_slots, 96), dtype=np.float32)
    out_max = np.zeros((n_slots, 96), dtype=np.float32)
    for s in range(n_slots):
        a = t0 + s * slot_dur
        i0 = int(round(a * fps)); i1 = int(round((a + slot_dur) * fps))
        i0 = max(0, i0); i1 = min(C.shape[1], i1)
        if i1 <= i0: continue
        out[s] = C[:, i0:i1].mean(1)
        out_max[s] = C[:, i0:i1].max(1)
    return out, out_max, C

def peakcount(env, fps, thresh_rel=0.3, min_sep=0.10):
    # simple peak picker: local maxima above rel*max, min separation
    from scipy.signal import find_peaks
    peaks, _ = find_peaks(env, height=thresh_rel * (np.percentile(env, 99) + 1e-9), distance=int(min_sep * fps))
    return peaks

print("loading audio...", flush=True)
t0 = time.time()
orig = load_mono(ROOT / "01_Source/塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac")
mock = load_mono(ROOT / "10_总谱工程/renders/千秋岁_总谱_v5.mp3")
print("orig len s", len(orig) / SR, "mock len s", len(mock) / SR, flush=True)

MOCK_LAT = 0.046
# frame features
fo = frame_features(orig)
fm = frame_features(mock)
so = slot_agg(fo, BAR0)
sm = slot_agg(fm, MOCK_LAT)

# chroma per beat
print("chroma...", flush=True)
co, Co = beat_chroma(orig, t0=BAR0)
cm, Cm = beat_chroma(mock, t0=MOCK_LAT)

# cqt per slot
print("cqt orig...", flush=True)
cqt_o, cqt_o_max, _ = cqt_slot(orig, t0=BAR0)
print("cqt mock...", flush=True)
cqt_m, cqt_m_max, _ = cqt_slot(mock, t0=MOCK_LAT)
# per-beat salience from slot cqt: use mean over the 3 slots in beat; max over bins spanning that pitch
np.savez_compressed(OUT / "cqt.npz", cqt_o=cqt_o, cqt_o_max=cqt_o_max, cqt_m=cqt_m, cqt_m_max=cqt_m_max)
np.savez_compressed(OUT / "audio_slot.npz", **{f"o_{k}": v for k, v in so.items()}, **{f"m_{k}": v for k, v in sm.items()},
                    o_chroma=co, m_chroma=cm)

# ---- stems ----
stems = {}
for nm in ["drums", "bass", "other", "vocals"]:
    p = ROOT / f"02_Stems/千秋岁_{nm}.wav"
    y = load_mono(p)
    ff = frame_features(y)
    ss = slot_agg(ff, BAR0)
    stems[nm] = ss
    print("stem", nm, "len", len(y) / SR, "rms dB", 20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-9), flush=True)
    np.savez_compressed(OUT / f"stem_{nm}.npz", **ss)

# drum stem onset peaks: frame env per band; peakcount global
drum_y = load_mono(ROOT / "02_Stems/千秋岁_drums.wav")
fd = frame_features(drum_y)
fps = SR / HOP
# band flux peaks in 3 bands
band_flux = {}
for bname, bi in [("low", 0), ("lowmid", 1), ("mid", 2), ("high", 3), ("air", 4)]:
    env = fd["bflux"][bi]
    pk = peakcount(env, fps, thresh_rel=0.25, min_sep=0.09)
    band_flux[bname] = (pk / fps)  # times in orig time
    print("drum stem flux peaks", bname, len(pk), flush=True)
drums_peaks = {k: v.tolist() for k, v in band_flux.items()}

# overall onset env of original via librosa
on_env_o = librosa.onset.onset_strength(y=orig, sr=SR, hop_length=HOP)
on_env_m = librosa.onset.onset_strength(y=mock, sr=SR, hop_length=HOP)
np.savez_compressed(OUT / "onset_env.npz", o=on_env_o, m=on_env_m, fps=np.array([SR / HOP]))

# ---- stereo width per bar ----
print("stereo...", flush=True)
so_st = load_stereo(ROOT / "01_Source/塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac", sr=22050)
sm_st = load_stereo(ROOT / "10_总谱工程/renders/千秋岁_总谱_v5.mp3", sr=22050)
def stereo_bar(y, t0, offset=0.0):
    L, R = y[0], y[1]
    fps_ = 22050
    res = []
    for b in range(N_BARS):
        a = t0 + offset + b * BAR
        i0 = int(a * fps_); i1 = int((a + BAR) * fps_)
        i0 = max(0, i0); i1 = min(len(L), i1)
        l = L[i0:i1]; r = R[i0:i1]
        if len(l) < 100: res.append((np.nan, np.nan)); continue
        corr = float(np.corrcoef(l, r)[0, 1])
        mid = (l + r) / 2; side = (l - r) / 2
        sm_ = float((side ** 2).sum() / ((mid ** 2).sum() + 1e-12))
        res.append((corr, sm_))
    return np.array(res)
st_o = stereo_bar(so_st, BAR0)
st_m = stereo_bar(sm_st, 0.0, offset=MOCK_LAT)
np.savez_compressed(OUT / "stereo_bar.npz", o=st_o, m=st_m)

# ---- parts_v4 stems ----
print("parts_v4...", flush=True)
parts = {}
for p in sorted((ROOT / "10_总谱工程/renders/parts_v4").glob("*.wav")):
    y = load_mono(p)
    # parts wav may not have same start; measure first nonzero onset and rms
    info = sf.info(str(p))
    rms_db = 20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-12)
    ff = frame_features(y)
    # per bar RMS relative to score time (assume parts rendered from t=0 with same +46ms)
    fps_ = SR / HOP
    bar_rms = []
    for b in range(N_BARS):
        a = MOCK_LAT + b * BAR
        i0 = max(0, int(a * fps_)); i1 = min(ff["band_p"].shape[1], int((a + BAR) * fps_))
        bar_rms.append(float(np.sqrt((ff["rms"][i0:i1] ** 2).mean()) + 1e-12))
    band_db = 10 * np.log10([ff["band_p"][i].mean() + 1e-12 for i in range(5)])
    parts[p.stem] = {"rms_db": float(rms_db), "band_db": [float(x) for x in band_db],
                     "centroid_med": float(np.median(ff["centroid"])),
                     "flat_med": float(np.median(ff["flat"])),
                     "bar_rms": bar_rms, "sr": info.samplerate, "ch": info.channels, "dur": info.duration,
                     "frame_centroid": ff["centroid"], "frame_rms": ff["rms"], "fps": fps_}
    print(p.stem, info.samplerate, info.channels, round(info.duration, 2), "rms", round(float(rms_db), 2), "centroid", round(float(np.median(ff["centroid"])), 1), flush=True)

# save per-part per-bar rms & summary (drop big arrays)
summary = {k: {kk: vv for kk, vv in v.items() if kk not in ("frame_centroid", "frame_rms", "fps")} for k, v in parts.items()}
(OUT / "parts_v4_summary.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")

# drums stem: per-onset spectrum sameness analysis using v5 XML drum onsets
v5 = json.loads((OUT / "v5_notes.json").read_text(encoding="utf-8"))
dn = [n for n in v5["notes"] if n["part"] == "7 Drums"]
# unique onset slots
d_onsets = sorted(set(round(n["t0"], 4) for n in dn))
yd = load_mono(ROOT / "10_总谱工程/renders/parts_v4/07_Drums.wav")
# STFT mag at 2048/256
Md = np.abs(librosa.stft(yd, n_fft=2048, hop_length=256))
freqs = librosa.fft_frequencies(sr=SR, n_fft=2048)
fpsd = SR / 256
specs = []; cents = []; lowratio = []; hiratio = []; onset_found = []
for t in d_onsets:
    # parts_v4 has MuseScore latency +0.046? find local energy peak within +-0.10 s around t+0.046
    c0 = int((t + MOCK_LAT) * fpsd)
    lo = max(0, c0 - 8); hi = min(Md.shape[1], c0 + 20)
    if hi <= lo: continue
    # take frame with max energy in window
    fr = lo + int(np.argmax(Md[:, lo:hi].sum(0)))
    # window spectrum 2 frames
    v = Md[:, fr:min(Md.shape[1], fr + 4)].mean(1)
    p = v ** 2
    specs.append(v / (np.linalg.norm(v) + 1e-9))
    cents.append(float((freqs * p).sum() / (p.sum() + 1e-12)))
    lowratio.append(float(p[freqs < 150].sum() / (p.sum() + 1e-12)))
    hiratio.append(float(p[freqs > 5000].sum() / (p.sum() + 1e-12)))
specs = np.array(specs)
sim = specs @ specs.T
print("rendered drum stem onsets analyzed:", len(specs), "mean pairwise spectral cosine:", float(sim[np.triu_indices(len(sim), 1)].mean()),
      "centroid median", float(np.median(cents)), "IQR", float(np.percentile(cents, 75) - np.percentile(cents, 25)),
      "lowratio median", float(np.median(lowratio)), "hiratio median", float(np.median(hiratio)), flush=True)
# fraction of "same-sound" via nearest neighbor distance
np.savez_compressed(OUT / "drum_render.npz", cents=np.array(cents), lowratio=np.array(lowratio), hiratio=np.array(hiratio), specs=specs.astype(np.float32), freqs=freqs)

# rendered drums overall band energy & compare to demucs drums stem
ffd = frame_features(yd)
rms_part = 20 * np.log10(np.sqrt((yd ** 2).mean()) + 1e-12)
tot = ffd["band_p"].mean(1)
print("07_Drums band dB:", [round(float(10 * np.log10(x + 1e-12)), 1) for x in tot], "rms", round(float(rms_part), 1), flush=True)
tot_ds = stems["drums"]["band_p"].mean(1)
print("demucs drums stem band dB:", [round(float(10 * np.log10(x + 1e-12)), 1) for x in tot_ds], flush=True)
tot_o = fo["band_p"].mean(1)
print("orig mix band dB:", [round(float(10 * np.log10(x + 1e-12)), 1) for x in tot_o], flush=True)
tot_m = fm["band_p"].mean(1)
print("v5 mix band dB:", [round(float(10 * np.log10(x + 1e-12)), 1) for x in tot_m], flush=True)

json.dump({"drum_peaks": drums_peaks,
           "summary": {"orig_band_db": [float(10 * np.log10(x + 1e-12)) for x in tot_o],
                       "mock_band_db": [float(10 * np.log10(x + 1e-12)) for x in tot_m],
                       "demucs_drums_band_db": [float(10 * np.log10(x + 1e-12)) for x in tot_ds],
                       "part_drums_band_db": [float(10 * np.log10(x + 1e-12)) for x in tot],
                       "part_drums_rms_db": float(rms_part)}},
          open(OUT / "audio_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("done in", round(time.time() - t0, 1), "s")
