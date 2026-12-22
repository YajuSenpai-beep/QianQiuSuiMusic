r"""Adversarial audit of quant_eval.py: replicate metrics for v2..v5, test drum-recall tautology,
run adversarial perturbations (pitch-shifted original, shuffled/transposed renders), and fine-grained
CQT salience checks on v5 melody notes.
Run with D:\Python\python.exe (librosa/numpy/soundfile).
Writes audit_eval.json + adversarial audio in ./adv/.
Usage: python audit_eval.py [v5|adv|all]
"""
import sys, json, collections, shutil
from pathlib import Path
import numpy as np
import soundfile as sf
import librosa

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT10 = ROOT / "10_总谱工程"
REND = OUT10 / "renders"
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
DRUM_STEM = ROOT / "02_Stems" / "千秋岁_drums.wav"
E8, BAR0, BAR = 0.21506, 0.0532 + 2 * 0.21506, 12 * 0.21506
SECS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43), ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
SR = 22050
dur = min(184.0, 185.0 - BAR0)

audit = json.loads((HERE / "audit_notes.json").read_text(encoding="utf-8"))

def load_mono(path, offset=0.0, dur=None):
    y, sr = librosa.load(str(path), sr=SR, mono=True)
    a = int(offset * SR)
    return y[a: a + (int(dur * SR) if dur else None)]

orig_y = load_mono(ORIG, offset=BAR0, dur=dur)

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
    return librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)

def corr(a, b):
    n = min(len(a), len(b)); a = a[:n]; b = b[:n]
    return float(np.corrcoef(a, b)[0, 1])

def env_db(x, step=0.5):
    hop = int(step * SR); win = hop * 2
    return np.array([20 * np.log10(np.sqrt(np.mean(x[i:i + win] ** 2) + 1e-12) + 1e-9) for i in range(0, len(x) - win, hop)])

def best_lag_corr(a, b, maxlag=13):
    a = a - a.mean(); b = b - b.mean(); n = min(len(a), len(b)); a = a[:n]; b = b[:n]
    best = (-9.0, 0); c0 = None
    for lag in range(-maxlag, maxlag + 1):
        if lag >= 0:
            c = np.dot(a[:n - lag], b[lag:]) / (np.linalg.norm(a[:n - lag]) * np.linalg.norm(b[lag:]) + 1e-9)
        else:
            c = np.dot(a[-lag:], b[:n + lag]) / (np.linalg.norm(a[-lag:]) * np.linalg.norm(b[:n + lag]) + 1e-9)
        if lag == 0: c0 = float(c)
        if c > best[0]: best = (float(c), lag)
    return round(best[0], 3), round(best[1] * 512 / SR, 3), round(c0, 3)

eo = env_db(orig_y)
S_o = np.abs(frames(orig_y))
CH_o = librosa.feature.chroma_cqt(y=orig_y, sr=SR, hop_length=2048)
oe_o = {tag: onset_env(orig_y, band=band) for band, tag in [(None, "full"), ((30, 200), "low_30_200"), ((200, 2000), "mid_200_2k"), ((2000, 8000), "hf_2_8k")]}

def eval_signal(y, label, do_onset=True):
    out = {}
    out["rms_dB"] = round(float(20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-9)), 1)
    e = env_db(y)
    out["loud_env_corr"] = round(corr(e, eo), 3)
    out["dyn_range_p95_p5"] = round(float(np.percentile(e, 95) - np.percentile(e, 5)), 1)
    if do_onset:
        out["onset"] = {}
        for tag, oe in oe_o.items():
            bc, lag, c0 = best_lag_corr(oe, onset_env(y, band=dict(full=None, low_30_200=(30, 200), mid_200_2k=(200, 2000), hf_2_8k=(2000, 8000))[tag]))
            out["onset"][tag] = {"best_corr": bc, "best_lag_s": lag, "corr_at_lag0": c0}
    CH = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=2048)
    n = min(CH.shape[1], CH_o.shape[1])
    num = (CH[:, :n] * CH_o[:, :n]).sum(0)
    den = np.linalg.norm(CH[:, :n], axis=0) * np.linalg.norm(CH_o[:, :n], axis=0) + 1e-9
    out["chroma_cos"] = round(float(np.mean(num / den)), 3)
    S = np.abs(frames(y)); n = min(S.shape[1], S_o.shape[1]); S = S[:, :n]; So = S_o[:, :n]
    fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    out["bands"] = {}
    for lo, hi, nm in [(30, 150, "low"), (150, 500, "lowmid"), (500, 2000, "mid"), (2000, 6000, "high"), (6000, 11000, "air")]:
        m = (fr >= lo) & (fr < hi)
        out["bands"][nm] = round(float(20 * np.log10(np.sqrt((S[m] ** 2).mean() / ((So[m] ** 2).mean() + 1e-12)))), 1)
    out["centroid_median"] = int(np.median(librosa.feature.spectral_centroid(S=S, sr=SR)[0]))
    return out

# ---------------- 1) metrics for v2,v3,v4,v5
res = {"versions": {}}
for v in ["v2", "v3", "v4", "v5"]:
    p = REND / f"千秋岁_总谱_{v}.mp3"
    if p.exists():
        y = load_mono(p, dur=dur)
        res["versions"][v] = eval_signal(y, v)
        print("eval", v, res["versions"][v]["rms_dB"], res["versions"][v]["loud_env_corr"], res["versions"][v]["chroma_cos"], res["versions"][v]["onset"]["full"]["best_corr"])

# stereo
def stereo_stats(path, offset=0.0):
    y, sr = librosa.load(str(path), sr=SR, mono=False, offset=offset, duration=dur)
    if y.ndim == 1: return None
    l, r = y[0], y[1]
    side, mid = l - r, l + r
    return {"corr_LR": round(float(np.corrcoef(l, r)[0, 1]), 3), "side_over_mid": round(float(np.sum(side ** 2) / (np.sum(mid ** 2) + 1e-12)), 3)}
res["stereo"] = {"orig": stereo_stats(ORIG, offset=BAR0)}
for v in ["v2", "v3", "v4", "v5"]:
    res["stereo"][v] = stereo_stats(REND / f"千秋岁_总谱_{v}.mp3")

# ---------------- 2) drums recall tautology
yd, srd = sf.read(str(DRUM_STEM), dtype="float32"); yd = yd.mean(1)
y22 = librosa.resample(yd, orig_sr=srd, target_sr=SR)
Sd = np.abs(librosa.stft(y22, n_fft=1024, hop_length=256))
fr_d = librosa.fft_frequencies(sr=SR, n_fft=1024)
t_d = librosa.frames_to_time(np.arange(Sd.shape[1]), sr=SR, hop_length=256)
hf = (Sd[(fr_d >= 5000) & (fr_d < 11000)] ** 2).sum(0)
flux = np.maximum(0, np.diff(hf, prepend=hf[0]))

def slot_peak(slot):
    a = BAR0 + slot * E8; e = a + E8; idx = (t_d >= a - 0.02) & (t_d < e - 0.01)
    return float(flux[idx].max()) if idx.sum() else 0.0

peaks = np.array([slot_peak(s) for s in range(864)])
pos = peaks[peaks > 0]
thr = np.percentile(pos, 50)
strong = {s for s in range(864) if peaks[s] > thr}
print("\ndrums: peak>0 slots", len(pos), "audio length slots", int((len(yd) / srd - BAR0) / E8), "median thr", thr, "strong", len(strong))

stats = json.loads((OUT10 / "v2v3_stats.json").read_text(encoding="utf-8"))
v5_drum_slots = sorted(set(int(round(a)) for a, b, p in []))  # fill below
# v5 drum slots from audit_notes? v5_drums has only counts. Recompute from musicxml display can't recover slots; store in audit_notes next run.
v5_slots_json = HERE / "v5_drum_slots.json"
if v5_slots_json.exists():
    v5_drum_slots = json.loads(v5_slots_json.read_text())
dr_slots = {"v2": set(stats["v2_drum_slots"]), "v3": set(stats["v3_drum_slots"]), "v5": set(v5_drum_slots)}
res["drums_recall"] = {"n_slots_audio": int((len(yd) / srd - BAR0) / E8), "n_peaks_pos": int(len(pos)), "strong_n": len(strong),
                       "strong_frac_of_864": round(len(strong) / 864, 3)}
# threshold sensitivity: top q quantile of positive peaks
for q in [50, 75, 90, 95]:
    tq = np.percentile(pos, q)
    sq = {s for s in range(864) if peaks[s] > tq}
    print(f"  thr q{q}: |strong|={len(sq)}")
    res["drums_recall"][f"q{q}"] = {"strong_n": len(sq),
                                    **{v: {"recall": round(len(sq & sl) / max(len(sq), 1), 3), "prec": round(len(sq & sl) / max(len(sl), 1), 3)}
                                       for v, sl in dr_slots.items() if sl}}
# trivial baselines
all_slots = set(range(864))
res["drums_recall"]["baseline_all_slots_recall"] = 1.0
res["drums_recall"]["baseline_all_slots_prec"] = round(len(strong) / 864, 3)
res["drums_recall"]["baseline_dettato_slots_recall"] = None
# dettato-only drum slots: from 07 midi drums (which is dettato)
for v, sl in dr_slots.items():
    if not sl: continue
    hits_at_strong = strong & sl
    zero_flux = sum(1 for s in sl if peaks[s] == 0)
    res["drums_recall"].setdefault("detail", {})[v] = {
        "slots": len(sl), "strong_hit": len(hits_at_strong), "zero_flux_slots": zero_flux,
        "recall": round(len(hits_at_strong) / max(len(strong), 1), 3), "precision_vs_strong": round(len(hits_at_strong) / len(sl), 3),
        "mean_peak_on_hits": round(float(np.mean([peaks[s] for s in sl])), 2),
        "mean_peak_all": round(float(np.mean(peaks)), 2),
    }
# how many slots have hits in v5: check counts of slots with >=1 hit
res["drums_recall"]["v5_slots"] = len(v5_drum_slots)

# ---------------- 3) fine-grained CQT salience on melody notes (per-slot window, not beat-averaged)
yh = librosa.effects.harmonic(orig_y, margin=2.0)  # orig_y already shifted (t=0 == BAR0)
HOP = 256
C = np.abs(librosa.cqt(y=yh, sr=SR, hop_length=HOP, fmin=librosa.note_to_hz("C1"), n_bins=252, bins_per_octave=36))
tC = librosa.frames_to_time(np.arange(C.shape[1]), sr=SR, hop_length=HOP)
def slot_sal(slot, p):
    a = slot * E8 + 0.02; e = slot * E8 + E8 - 0.02
    idx = (tC >= a) & (tC < e)
    if idx.sum() == 0 or p < 24 or p > 107: return 0.0
    i0 = (p - 24) * 3
    return float(C[i0:i0 + 3, idx].max(1).max())

# reconstruct v5 melody notes from audit_notes raw? We did not save attacks. Re-parse quickly from audit: use music21? heavy; save attacks from audit script instead.
mel_path = HERE / "v5_melody_notes.json"
if mel_path.exists():
    mel = json.loads(mel_path.read_text())  # [[slot, dur, pitch], ...]
    rows = []
    for s, d, p in mel:
        sv = slot_sal(s, p)
        # best pitch in melody register 60..96 at same slot window
        vals = np.array([slot_sal(s, q) for q in range(60, 97)])
        mx = vals.max() + 1e-9
        pc_best = np.argmax(vals) + 60
        # same-pc best across octaves
        rows.append({"slot": s, "p": p, "sal": sv, "rel": sv / mx, "best": int(pc_best), "rank": int((vals > sv).sum()), "pc_in_top": bool((vals > sv).max() if False else False)})
    rels = np.array([r["rel"] for r in rows])
    ranks = np.array([r["rank"] for r in rows])
    res["melody_fine_salience"] = {
        "n": len(rows),
        "frac_rel_ge_0.5": round(float(np.mean(rels >= 0.5)), 3),
        "frac_rel_ge_0.35": round(float(np.mean(rels >= 0.35)), 3),
        "frac_rel_lt_0.15": round(float(np.mean(rels < 0.15)), 3),
        "frac_rank_le_2": round(float(np.mean(ranks <= 2)), 3),
        "frac_rank_gt_10": round(float(np.mean(ranks > 10)), 3),
        "frac_not_argmax_register": round(float(np.mean([r["p"] != r["best"] for r in rows])), 3),
        "worst": sorted(rows, key=lambda r: r["rel"])[:20],
    }
    print("melody fine salience:", {k: v for k, v in res["melody_fine_salience"].items() if k != "worst"})

# ---------------- 4) fold tautology: apply fold() to 07 v2 melody and profile
pm_path = HERE / "melody_v2_notes.json"
if pm_path.exists():
    m2 = json.loads(pm_path.read_text())
    def fold(p):
        while p < 67: p += 12
        while p > 82: p -= 12
        return p
    f2 = [(s, e, fold(p)) for s, e, p in m2]
    ps = [p for _, _, p in f2]
    leaps = [abs(ps[i + 1] - ps[i]) for i in range(len(ps) - 1)]
    res["fold_tautology"] = {"v2_after_fold_pitch_min": min(ps), "v2_after_fold_pitch_max": max(ps),
                             "v2_after_fold_leap_ge9": sum(1 for x in leaps if x >= 9), "v2_after_fold_max_leap": max(leaps),
                             "v2_after_fold_step_le1": round(float(np.mean([x <= 2 for x in leaps])), 3),
                             "v2_after_fold_same_repeat": sum(1 for x in leaps if x == 0),
                             "v2_raw_leap_ge9": audit["melody_profiles"][1]["leap_ge9"], "v2_raw_max_leap": audit["melody_profiles"][1]["max_leap"]}
    print("fold tautology:", res["fold_tautology"])

# ---------------- 5) adversarial audio tests
adv_dir = HERE / "adv"; adv_dir.mkdir(exist_ok=True)
res["adversarial"] = {}
mode = sys.argv[1] if len(sys.argv) > 1 else "all"
if mode in ("adv", "all"):
    # (a) pitch-shift original (+2 semitones = out of key); envelope/rhythm unchanged, every note wrong
    for shift in [2, 5]:
        ys = librosa.effects.pitch_shift(orig_y, sr=SR, n_steps=shift)
        r = eval_signal(ys, f"orig+{shift}st")
        res["adversarial"][f"orig_pitchshift+{shift}st"] = r
        print(f"adv orig+{shift}st: chroma={r['chroma_cos']} loud={r['loud_env_corr']} onset={r['onset']['full']['best_corr']} bands={r['bands']}")
    # (b) time-reverse original (envelope reversed)
    yr = orig_y[::-1]
    res["adversarial"]["orig_reversed"] = eval_signal(yr, "rev")
    # (c) rendered adversarial scores (if present)
    for fn, tag in [("adv_shuffle_v5.mp3", "v5_pitch_shuffled"), ("adv_transpose_v5.mp3", "v5_transposed+2st")]:
        p = adv_dir / fn
        if p.exists():
            y = librosa.load(str(p), sr=SR, mono=True)[0][: int(dur * SR)]
            r = eval_signal(y, tag)
            res["adversarial"][tag] = r
            print(f"adv {tag}: rms={r['rms_dB']} chroma={r['chroma_cos']} loud={r['loud_env_corr']} onset={r['onset']['full']['best_corr']} bands={r['bands']} centroid={r['centroid_median']}")
            st = stereo_stats(p); res["adversarial"][tag]["stereo"] = st

(HERE / "audit_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("\nwrote audit_eval.json")
print("stereo:", json.dumps(res["stereo"]))
print("drums recall:", json.dumps({k: v for k, v in res["drums_recall"].items() if k != "detail"}, ensure_ascii=False))
print("drums detail:", json.dumps(res["drums_recall"].get("detail", {}), ensure_ascii=False))
