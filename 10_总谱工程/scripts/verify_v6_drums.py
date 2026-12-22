"""W0 verification: v6 drum MusicXML fix -> spectral shape / timbre diversity vs v4/v5 & original."""
import sys, json
from pathlib import Path
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
import numpy as np
import soundfile as sf
import librosa

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "10_总谱工程"
REND = OUT / "renders"
SR = 22050
BANDS = [(30,150),(150,500),(500,2000),(2000,6000),(6000,11000)]

def load_mono(path, sr=SR):
    y, s = sf.read(str(path), dtype="float32", always_2d=True)
    return y.mean(1), s

def band_energies(y, sr):
    # resample to SR if needed
    if sr != SR:
        y = librosa.resample(y, orig_sr=sr, target_sr=SR)
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
    fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    vals = []
    for lo, hi in BANDS:
        m = (fr >= lo) & (fr < hi)
        vals.append(float(10 * np.log10(np.mean((S[m] ** 2).sum(0)) + 1e-12)))
    return np.array(vals)

def summarize_stem(path):
    y, sr = load_mono(path)
    rms = 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-9)
    be = band_energies(y, sr)
    rel = be - be[0]
    return {"rms_dB": round(float(rms), 1), "band_dB": [round(float(x), 1) for x in be],
            "rel_to_low": [round(float(x), 1) for x in rel]}, (y, sr)

orig, _ = summarize_stem(ROOT / "02_Stems" / "千秋岁_drums.wav")
v4, _ = summarize_stem(REND / "parts_v4" / "07_Drums.wav")
v6, (y6, sr6) = summarize_stem(REND / "parts_v6" / "07_Drums.wav")
print("ORIG drums:", json.dumps(orig, ensure_ascii=False))
print("v4 drums:  ", json.dumps(v4, ensure_ascii=False))
print("v6 drums:  ", json.dumps(v6, ensure_ascii=False))

# per-onset spectral centroid & k-means (k=3) on [centroid, low/high ratio, flatness]
if sr := 22050:
    pass
x = librosa.resample(y6, orig_sr=SR, target_sr=SR) if False else y6
hop = 256
oe = librosa.onset.onset_strength(y=x, sr=SR, hop_length=hop)
t = librosa.frames_to_time(np.arange(len(oe)), sr=SR, hop_length=hop)
# strong onsets with minimum spacing 0.15s
from scipy.signal import find_peaks
pk, props = find_peaks(oe, height=np.percentile(oe, 90), distance=int(0.15 * SR / hop))
print("detected strong onsets in v6 drum stem:", len(pk))
feats = []
for k in pk:
    a = int(t[k] * SR); seg = x[a:a + int(0.08 * SR)]
    if len(seg) < 512: continue
    S = np.abs(librosa.stft(seg, n_fft=1024))
    freqs = librosa.fft_frequencies(sr=SR, n_fft=1024)
    power = (S ** 2).mean(1)
    cent = float((freqs * power).sum() / (power.sum() + 1e-12))
    low = float(power[(freqs >= 30) & (freqs < 200)].sum() / (power.sum() + 1e-12))
    hi = float(power[(freqs >= 2000) & (freqs < 8000)].sum() / (power.sum() + 1e-12))
    flat = float(librosa.feature.spectral_flatness(S=S).mean())
    feats.append([np.log10(max(cent, 20)), low, hi, flat])
F = np.array(feats)
print("onset centroid percentiles (Hz):", [round(float(10 ** np.percentile(F[:,0], p)), 0) for p in (10,25,50,75,90)])
print("low/high fraction medians:", round(float(np.median(F[:,1])), 2), round(float(np.median(F[:,2])), 2))
# kmeans k=3 on standardized features
Z = (F - F.mean(0)) / (F.std(0) + 1e-9)
rng = np.random.default_rng(0)
C = Z[rng.choice(len(Z), 3, replace=False)]
for _ in range(30):
    d = ((Z[:,None,:] - C[None,:,:]) ** 2).sum(2)
    lab = d.argmin(1)
    C = np.array([Z[lab == j].mean(0) if (lab == j).sum() else C[j] for j in range(3)])
for j in range(3):
    idx = lab == j
    print(f"cluster {j}: n={int(idx.sum())} centroid_med={round(float(10**np.median(F[idx,0])),0)} Hz low_med={round(float(np.median(F[idx,1])),2)} hi_med={round(float(np.median(F[idx,2])),2)}")

# overall mix compare v5 vs v6 vs orig
def quick_mix(path):
    y, sr = librosa.load(str(path), sr=SR, mono=True)
    rms = 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-9)
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
    fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    be = []
    for lo, hi in BANDS:
        m = (fr >= lo) & (fr < hi)
        be.append(float(10 * np.log10((S[m] ** 2).sum(0).mean() + 1e-12)))
    return float(rms), np.array(be)
orig_mix = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
BAR0 = 0.48332
yo, _ = librosa.load(str(orig_mix), sr=SR, mono=True, offset=BAR0, duration=184.0)
y5, _ = librosa.load(str(REND / "千秋岁_总谱_v5.mp3"), sr=SR, mono=True, duration=184.0)
y6m, _ = librosa.load(str(REND / "千秋岁_总谱_v6.mp3"), sr=SR, mono=True, duration=184.0)
def mix_stats(y):
    rms = float(20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-9))
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512)); fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    be = np.array([float(10 * np.log10((S[(fr >= lo) & (fr < hi)] ** 2).sum(0).mean() + 1e-12)) for lo, hi in BANDS])
    return rms, be
so = mix_stats(yo); s5 = mix_stats(y5); s6 = mix_stats(y6m)
print("mix RMS orig/v5/v6:", round(so[0],1), round(s5[0],1), round(s6[0],1))
print("mix band diff v5-orig:", [round(float(x),1) for x in s5[1]-so[1]])
print("mix band diff v6-orig:", [round(float(x),1) for x in s6[1]-so[1]])
print("mix band diff v6-v5:  ", [round(float(x),1) for x in s6[1]-s5[1]])
