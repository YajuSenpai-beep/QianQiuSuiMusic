"""Fast section/global band check on a rendered mp3 (same math as audit_score.py)."""
import sys, json
from pathlib import Path
import numpy as np, librosa

ROOT = Path(__file__).resolve().parents[3]
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
SR = 22050; E8 = 0.21506; BAR0 = 0.0532 + 2 * E8; BAR = 12 * E8; MOCK_LAT = 0.046
BANDS = [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]
BAND_NAMES = ["low", "lowmid", "mid", "high", "air"]
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43),
            ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]

def rms_db(x):
    return float(20 * np.log10(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)) + 1e-9))

def stft_power(y):
    return np.abs(librosa.stft(y, n_fft=2048, hop_length=512)) ** 2

def main():
    render = sys.argv[1]
    y_o, _ = librosa.load(str(ORIG), sr=SR, mono=True, offset=BAR0)
    y_m, _ = librosa.load(str(render), sr=SR, mono=True, offset=MOCK_LAT)
    n = min(len(y_o), len(y_m)); y_o = y_o[:n]; y_m = y_m[:n]
    freqs = librosa.fft_frequencies(sr=SR, n_fft=2048)
    So = stft_power(y_o); Sm = stft_power(y_m)
    T = min(So.shape[1], Sm.shape[1]); So = So[:, :T]; Sm = Sm[:, :T]
    out = {"glob": {}, "sections": {}, "sec_rms": {}, "bad": []}
    for (lo, hi), bn in zip(BANDS, BAND_NAMES):
        m = (freqs >= lo) & (freqs < hi)
        d = 10 * np.log10((Sm[m].mean() + 1e-12) / (So[m].mean() + 1e-12))
        out["glob"][bn] = round(float(d), 2)
    for nm, a, z in SECTIONS:
        t0 = a * BAR; t1 = (z + 1) * BAR
        i0, i1 = int(t0 * SR), int(t1 * SR)
        so, sm = y_o[i0:i1], y_m[i0:i1]
        So2, Sm2 = stft_power(so), stft_power(sm)
        T2 = min(So2.shape[1], Sm2.shape[1])
        diffs = {}
        for (lo, hi), bn in zip(BANDS, BAND_NAMES):
            m = (freqs >= lo) & (freqs < hi)
            diffs[bn] = round(float(10 * np.log10((Sm2[m, :T2].mean() + 1e-12) / (So2[m, :T2].mean() + 1e-12))), 2)
        out["sections"][nm] = diffs
        out["sec_rms"][nm] = round(rms_db(sm) - rms_db(so), 2)
        bad = {b: v for b, v in diffs.items() if abs(v) > 3.0}
        if bad: out["bad"].append({nm: bad})
    out["overall_rms_diff"] = round(rms_db(y_m) - rms_db(y_o), 2)
    print(json.dumps(out, ensure_ascii=False))
    return out

if __name__ == "__main__":
    main()
