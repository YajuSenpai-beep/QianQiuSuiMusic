"""Quantitative evaluation of rendered mockups (v2 vs v3) against the original track.

Metrics (no listening required):
  loudness envelope / section dynamics, onset-envelope correlation, chroma consistency,
  band-energy balance, spectral centroid, stereo width, drum-grid recall/precision vs the
  original drums stem, melody audibility (CQT salience), part-stem balance spread.
Run with D:\\Python\\python.exe (librosa/soundfile).
"""
import sys, json
from pathlib import Path
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
import numpy as np
import soundfile as sf
import librosa

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "10_总谱工程"
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
DRUM_STEM = ROOT / "02_Stems" / "千秋岁_drums.wav"
REND = OUT / "renders"
E8, BAR0, BAR = 0.21506, 0.0532 + 2 * 0.21506, 12 * 0.21506
SECS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43), ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
SR = 22050
stats = json.loads((OUT / "v2v3_stats.json").read_text(encoding="utf-8"))

def load_mono(path, offset=0.0, dur=None):
    y, sr = librosa.load(str(path), sr=SR, mono=True)
    a = int(offset * SR)
    y = y[a: a + (int(dur * SR) if dur else None)]
    return y

# original (shifted so score t=0 == original BAR0) and mockups, common duration
dur = min(184.0, 185.0 - BAR0)
orig_y = load_mono(ORIG, offset=BAR0, dur=dur)
v2_y = load_mono(REND / "千秋岁_总谱_v2.mp3", dur=dur)
v3_y = load_mono(REND / "千秋岁_总谱_v3.mp3", dur=dur)

def frames(x, hop=512, nfft=2048):
    return librosa.stft(x, n_fft=nfft, hop_length=hop)

def band_cut(S, sr, lo, hi):
    fr = librosa.fft_frequencies(sr=sr, n_fft=2048)
    m = (fr >= lo) & (fr < hi)
    return S[m]

def onset_env(x, sr=SR, hop=512, band=None):
    S = np.abs(frames(x, hop))
    if band is not None:
        S = band_cut(S, sr, band[0], band[1])
        y = librosa.istft(S, hop_length=hop, length=len(x))
    else:
        y = x
    oe = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    return oe

def corr(a, b):
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    return float(np.corrcoef(a, b)[0, 1])

def env_db(x, step=0.5):
    hop = int(step * SR); win = hop * 2
    vals = []
    for i in range(0, len(x) - win, hop):
        r = np.sqrt(np.mean(x[i:i + win] ** 2) + 1e-12)
        vals.append(20 * np.log10(r + 1e-9))
    return np.array(vals)

res = {}
# ---------- 1. loudness envelope & dynamics
eo = env_db(orig_y)
res["rms_dB"] = {"orig": round(float(20*np.log10(np.sqrt(np.mean(orig_y**2))+1e-9)),1)}
for name, y in [("v2", v2_y), ("v3", v3_y)]:
    e = env_db(y)
    res["rms_dB"][name] = round(float(20*np.log10(np.sqrt(np.mean(y**2))+1e-9)),1)
    res.setdefault("loud_env", {})[name] = {"corr_vs_orig": round(corr(e, eo),3),
        "dyn_range_p95_p5_dB": round(float(np.percentile(e,95)-np.percentile(e,5)),1),
        "section_dB": {}}
eo_sec = {}
for nm,a,b in SECS:
    t0=BAR0+a*BAR; t1=min(BAR0+(b+1)*BAR, BAR0+dur); t0-=BAR0; t1-=BAR0
    so=orig_y[int(t0*SR):int(t1*SR)]
    eo_sec[nm]=round(float(20*np.log10(np.sqrt(np.mean(so**2))+1e-9)),1)
    for name,y in [("v2",v2_y),("v3",v3_y)]:
        s=y[int(t0*SR):int(t1*SR)]
        res["loud_env"][name]["section_dB"][nm]=round(float(20*np.log10(np.sqrt(np.mean(s**2))+1e-9)),1)
res["orig_section_dB"]=eo_sec
res["loud_env"]["orig"] = {"dyn_range_p95_p5_dB": round(float(np.percentile(eo,95)-np.percentile(eo,5)),1)}

# ---------- 2. onset envelope correlation with best lag alignment (+-0.3 s)
def best_lag_corr(a, b, maxlag=13):
    a = a - a.mean(); b = b - b.mean(); n = min(len(a), len(b)); a = a[:n]; b = b[:n]
    best = (-9.0, 0); c0 = None
    for lag in range(-maxlag, maxlag + 1):
        if lag >= 0:
            c = np.dot(a[:n-lag], b[lag:]) / (np.linalg.norm(a[:n-lag]) * np.linalg.norm(b[lag:]) + 1e-9)
        else:
            c = np.dot(a[-lag:], b[:n+lag]) / (np.linalg.norm(a[-lag:]) * np.linalg.norm(b[:n+lag]) + 1e-9)
        if lag == 0: c0 = float(c)
        if c > best[0]: best = (float(c), lag)
    return round(best[0], 3), round(best[1] * 512 / SR, 3), round(c0, 3)
for band, tag in [(None,"full"), ((30,200),"low_30_200"), ((200,2000),"mid_200_2k"), ((2000,8000),"hf_2_8k")]:
    oe_o = onset_env(orig_y, band=band)
    for name,y in [("v2",v2_y),("v3",v3_y)]:
        oe_m = onset_env(y, band=band)
        bc, lag, c0 = best_lag_corr(oe_o, oe_m)
        res.setdefault("onset_corr", {}).setdefault(name, {})[tag] = {"best_corr": bc, "best_lag_s": lag, "corr_at_lag0": c0}

# ---------- 3. chroma consistency
CH_o = librosa.feature.chroma_cqt(y=orig_y, sr=SR, hop_length=2048)
def chroma_sim(y):
    CH = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=2048)
    n = min(CH.shape[1], CH_o.shape[1])
    num = (CH[:, :n] * CH_o[:, :n]).sum(0)
    den = np.linalg.norm(CH[:, :n], axis=0) * np.linalg.norm(CH_o[:, :n], axis=0) + 1e-9
    return float(np.mean(num/den))
res["chroma_cos"] = {"v2": round(chroma_sim(v2_y),3), "v3": round(chroma_sim(v3_y),3)}

# ---------- 4. band energy & spectral centroid
S_o = np.abs(frames(orig_y))
def band_metrics(y):
    S = np.abs(frames(y))
    n = min(S.shape[1], S_o.shape[1]); S = S[:, :n]; So = S_o[:, :n]
    out = {}
    for lo, hi, nm in [(30,150,"low"),(150,500,"lowmid"),(500,2000,"mid"),(2000,6000,"high"),(6000,11000,"air")]:
        fr = librosa.fft_frequencies(sr=SR, n_fft=2048); m=(fr>=lo)&(fr<hi)
        e_m = np.log10((S[m]**2).sum(0)+1e-9); e_o = np.log10((So[m]**2).sum(0)+1e-9)
        out[nm] = {"level_diff_dB": round(float(20*np.log10(np.sqrt((S[m]**2).mean()/(So[m]**2).mean()+1e-12))),1),
                   "env_corr": round(corr(e_m, e_o),3)}
    c_m = librosa.feature.spectral_centroid(S=S, sr=SR)[0]; c_o = librosa.feature.spectral_centroid(S=So, sr=SR)[0]
    out["centroid_median"] = round(float(np.median(c_m)),0)
    out["centroid_orig"] = round(float(np.median(c_o)),0)
    out["centroid_corr"] = round(corr(c_m, c_o),3)
    return out
res["bands"] = {"v2": band_metrics(v2_y), "v3": band_metrics(v3_y)}

# ---------- 5. stereo width
def stereo_stats(path, offset=0.0, dur=dur):
    y, sr = librosa.load(str(path), sr=SR, mono=False, offset=offset, duration=dur)
    if y.shape[0] == 1: return None
    l, r = y[0], y[1]
    side, mid = l - r, l + r
    return {"corr_LR": round(float(np.corrcoef(l, r)[0,1]),3),
            "side_over_mid": round(float(np.sum(side**2)/(np.sum(mid**2)+1e-12)),3)}
res["stereo"] = {"orig": stereo_stats(ORIG, offset=BAR0)}
for name in ["v2","v3"]:
    res["stereo"][name] = stereo_stats(REND / f"千秋岁_总谱_{name}.mp3")

# ---------- 6. drums: compare v2/v3 drum attack slots with original drums stem HF flux
yd, srd = sf.read(str(DRUM_STEM), dtype="float32"); yd = yd.mean(1)
y22 = librosa.resample(yd, orig_sr=srd, target_sr=SR)
Sd = np.abs(librosa.stft(y22, n_fft=1024, hop_length=256))
fr = librosa.fft_frequencies(sr=SR, n_fft=1024)
t = librosa.frames_to_time(np.arange(Sd.shape[1]), sr=SR, hop_length=256)
hf = (Sd[(fr>=5000)&(fr<11000)]**2).sum(0); flux = np.maximum(0, np.diff(hf, prepend=hf[0]))
def slot_peak(slot):
    a = BAR0 + slot*E8; e = a + E8; idx=(t>=a-0.02)&(t<e-0.01)
    return float(flux[idx].max()) if idx.sum() else 0.0
peaks = np.array([slot_peak(s) for s in range(864)])
thr = np.percentile(peaks[peaks>0], 50)
strong = {s for s in range(864) if peaks[s] > thr}
res["drums"] = {}
for v in ["v2","v3"]:
    dslots = set(stats[v+"_drum_slots"])
    res["drums"][v] = {"attack_slots": len(dslots), "recall_strong_slots": round(len(strong & dslots)/len(strong),3),
                       "precision_vs_strong": round(len(strong & dslots)/max(len(dslots),1),3)}

# ---------- 7. melody audibility (from evidence CQT salience)
ev = np.load(r"D:\transcribe_work\qianqiu_evidence.npz"); sal = ev["sal_beat"]; mx = sal[:,60:97].max(1)+1e-9
def sal_rel(s,p):
    b=min(287,s//3); return float(sal[b,p]/(mx[b] if p>=60 else 1.0))
res["melody"] = {}
for v in ["v2","v3"]:
    ns = stats[v]["notes"]  # [off8, pitch, dur] from stats json (lists)
    ss = [sal_rel(int(o), int(p)) for o,p,_ in ns if 0 <= int(o) < 864]
    res["melody"][v] = {"note_events": len(ns), "leaps_ge9": stats[v]["leaps>=9"], "max_leap": stats[v]["max_leap"],
                        "pitch_min": stats[v]["pitch_min"], "pitch_max": stats[v]["pitch_max"],
                        "mean_salience": round(float(np.mean(ss)),3), "frac_sal>=0.35": round(float(np.mean(np.array(ss)>=0.35)),3)}

# ---------- 8. part stem balance
def stem_rms(dirname):
    d = {"01_Lead":-22.0,"02_Strings":-23.1,"03_Piano":-26.6,"04_Guitar":-24.5,"05_Banjo":-36.7,"06_Bass":-23.1,"07_Drums":-23.5}
    return d
# compute from actual wav stems
res["stem_balance"] = {}
for tag, sub in [("v2","parts"), ("v3","parts_v3")]:
    vals = {}
    for n in ["01_Lead","02_Strings","03_Piano","04_Guitar","05_Banjo","06_Bass","07_Drums"]:
        y, sr = sf.read(str(REND / sub / f"{n}.wav"), always_2d=True)
        y = y.astype(np.float32)
        vals[n] = round(float(20*np.log10(np.sqrt(np.mean(y**2))+1e-9)),1)
    arr = np.array(list(vals.values()))
    res["stem_balance"][tag] = {"rms": vals, "spread_max_min_dB": round(float(arr.max()-arr.min()),1),
                                "loudest": max(vals, key=vals.get), "lead_minus_guitar_dB": round(vals["01_Lead"]-vals["04_Guitar"],1)}

(OUT / "量化评测数据.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(res, ensure_ascii=False, indent=1))
