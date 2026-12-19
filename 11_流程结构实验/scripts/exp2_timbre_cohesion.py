"""E2: do model-assigned instrument labels actually form coherent timbre/spatial clusters?

For one excerpt (bars 27-34, 70.18-90.83 s):
  notes = pitched notes matched between dettato and MuScriptor-base (same pitch, onset <=60 ms)
  features per note from the original audio: pan (L/R balance in f0 band), spectral centroid,
    flatness, harmonicity, attack, decay, MFCC(1..13).
  -> silhouette score of each model's family partition; k-means on features vs model labels (ARI);
  -> cluster profiles.
"""
import sys, json, collections
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
from pathlib import Path
import numpy as np
import soundfile as sf
import librosa
import pretty_midi
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score, adjusted_rand_score
from sklearn.cluster import KMeans

ROOT = Path(__file__).resolve().parents[2]
FLAC = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BAR = 12 * E8
B0, NB = 44, 8
A = BAR0 + B0 * BAR
T = NB * BAR
FAM = {"synth bass": "bass", "electric bass": "bass", "electric guitar": "guitar",
       "distorted electric guitar": "guitar", "banjo": "pluck", "piano": "keys",
       "acoustic piano": "keys", "synth lead": "lead", "string ensemble": "strings",
       "voice": "voice", "synth strings": "strings", "synth pad": "pad"}

def load(path):
    m = pretty_midi.PrettyMIDI(str(path))
    out = []
    for i in m.instruments:
        if i.is_drum: continue
        for n in i.notes:
            out.append((float(n.start), float(n.end), int(n.pitch), FAM.get(i.name, i.name)))
    return out

D = load(ROOT / "05_Dettato" / "千秋岁_dettato.mid")
M = load(ROOT / "05_MuScriptor" / "千秋岁_muscriptor-small.mid")
C = load(ROOT / "08_工具调试" / "muscriptor_condA_full.mid")

def in_ex(notes): return [n for n in notes if A <= n[0] < A + T]
Dx, Mx, Cx = in_ex(D), in_ex(M), in_ex(C)

def matcher(B, tol=0.06):
    Bs = sorted(B, key=lambda x: x[0]); bt = np.array([x[0] for x in Bs])
    def f(t, p):
        lo = np.searchsorted(bt, t - tol); hi = np.searchsorted(bt, t + tol)
        for k in range(lo, hi):
            if Bs[k][2] == p: return Bs[k]
        return None
    return f

mb = matcher(Mx); mc = matcher(Cx)
notes = []
for t, e, p, fd in Dx:
    b = mb(t, p)
    if b is None: continue
    c = mc(t, p)
    notes.append(dict(t=t - A, e=b[1] - A, p=p, det=fd, base=b[3], cond=c[3] if c else None))
print(f"matched dettato*base notes in excerpt: {len(notes)}")
print("det families:", dict(collections.Counter(n["det"] for n in notes)))
print("base families:", dict(collections.Counter(n["base"] for n in notes)))

# ---------- features
y, sr = sf.read(FLAC, dtype="float32")
seg = y[int(A * sr): int((A + T) * sr)]
if seg.ndim == 1: seg = np.stack([seg, seg], 1)
sr2 = 22050
L = librosa.resample(seg[:, 0], orig_sr=sr, target_sr=sr2)
R = librosa.resample(seg[:, 1], orig_sr=sr, target_sr=sr2)
mono = (L + R) / 2
nfft, hop = 2048, 256
SL = np.abs(librosa.stft(L, n_fft=nfft, hop_length=hop))
SR = np.abs(librosa.stft(R, n_fft=nfft, hop_length=hop))
SM = np.abs(librosa.stft(mono, n_fft=nfft, hop_length=hop))
freqs = librosa.fft_frequencies(sr=sr2, n_fft=nfft)
fr_t = librosa.frames_to_time(np.arange(SM.shape[1]), sr=sr2, hop_length=hop)
MEL = librosa.feature.melspectrogram(S=SM ** 2, sr=sr2, n_fft=nfft, hop_length=hop)
MFCC = librosa.feature.mfcc(S=librosa.power_to_db(MEL + 1e-10), n_mfcc=13)[1:]  # drop mfcc0 (loudness)
cent = librosa.feature.spectral_centroid(S=SM, sr=sr2)
flat = librosa.feature.spectral_flatness(S=SM)
harm, perc = librosa.effects.hpss(mono)
SH = np.abs(librosa.stft(harm, n_fft=nfft, hop_length=hop)) ** 2
SP = np.abs(librosa.stft(perc, n_fft=nfft, hop_length=hop)) ** 2
rms = librosa.feature.rms(S=SM, frame_length=nfft, hop_length=hop)[0]

feats = []
for n in notes:
    t0, t1 = n["t"], max(n["t"] + 0.05, min(n["e"], n["t"] + 0.45))
    idx = (fr_t >= t0) & (fr_t < t1)
    if idx.sum() < 2:
        idx = (fr_t >= n["t"]) & (fr_t < n["t"] + 0.08)
    f0 = 440.0 * 2 ** ((n["p"] - 69) / 12.0)
    band = (freqs >= f0 * 0.75) & (freqs <= min(f0 * 1.5, sr2 / 2))
    if not band.any(): band = (freqs >= f0 * 0.6) & (freqs <= f0 * 1.8)
    eL = float((SL[band][:, idx] ** 2).sum()); eR = float((SR[band][:, idx] ** 2).sum())
    pan = (eR - eL) / (eR + eL + 1e-9)
    c = float(cent[0][idx].mean()); fl = float(flat[0][idx].mean())
    mf = MFCC[:, idx].mean(1)
    h = float(SH[:, idx].sum()); p = float(SP[:, idx].sum()); harm_ratio = h / (h + p + 1e-9)
    # attack: peak rms in first 0.12 s minus mean rms 0.05 s before onset
    pre = (fr_t >= n["t"] - 0.06) & (fr_t < n["t"])
    att = (fr_t >= n["t"]) & (fr_t < n["t"] + 0.12)
    attack = float(np.log((rms[att].max() if att.any() else 1e-6) + 1e-5) - np.log((rms[pre].mean() if pre.any() else 1e-4) + 1e-5))
    # decay: slope of log rms over note after 30 ms
    dz = (fr_t >= n["t"] + 0.03) & (fr_t < t1)
    if dz.sum() >= 2:
        xs = fr_t[dz] - fr_t[dz][0]
        decay = float(np.polyfit(xs, np.log(rms[dz] + 1e-5), 1)[0])
    else:
        decay = 0.0
    feats.append([pan, np.log(c + 1), fl, harm_ratio, attack, decay] + list(mf))
X = np.array(feats)
print("feature matrix:", X.shape, "nan:", int(np.isnan(X).sum()))
X = np.nan_to_num(X)
Xs = StandardScaler().fit_transform(X)

def sil(labels):
    keep = [i for i, l in enumerate(labels) if l is not None]
    labs = [labels[i] for i in keep]
    cnt = collections.Counter(labs)
    # silhouette needs >=2 per cluster
    keep2 = [i for i in keep if cnt[labels[i]] >= 2]
    labs2 = [labels[i] for i in keep2]
    if len(set(labs2)) < 2: return float("nan"), len(keep2)
    return float(silhouette_score(Xs[keep2], labs2, metric="cosine")), len(keep2)

L_ = len(notes)
det_l = [n["det"] for n in notes]
base_l = [n["base"] for n in notes]
cond_l = [n["cond"] for n in notes]
vote_l = []
for n in notes:
    ms = [x for x in (n["det"], n["base"], n["cond"]) if x is not None]
    c = collections.Counter(ms).most_common(1)[0]
    vote_l.append(c[0] if c[1] >= 2 else None)

print("\nsilhouette (cosine, standardized features):")
for name, lab in [("dettato family", det_l), ("muscriptor-base family", base_l),
                  ("muscriptor-condA family", cond_l), ("majority-vote family", vote_l)]:
    s, k = sil(lab, )
    print(f"  {name:26s} silhouette={s:.3f}  (n={k}, classes={len(set(x for x in lab if x is not None))})")

# k-means vs labels
print("\nk-means (k=4 / 5) on features vs model labels (ARI):")
valid = [i for i, l in enumerate(vote_l) if l is not None]
for k in (4, 5):
    km = KMeans(n_clusters=k, n_init=10, random_state=0).fit(Xs)
    cl = km.labels_
    for name, lab in [("dettato", det_l), ("base", base_l), ("condA", cond_l)]:
        pairs = [(cl[i], lab[i]) for i in range(L_) if lab[i] is not None]
        if len(set(a for a, b in pairs)) > 1 and len(set(b for a, b in pairs)) > 1:
            ari = adjusted_rand_score([b for a, b in pairs], [a for a, b in pairs])
            print(f"  k={k} {name:8s} ARI={ari:.3f}")
    # cluster profile
    print(f"  k={k} cluster sizes={dict(collections.Counter(cl))}")
    for c in range(k):
        ii = np.where(cl == c)[0]
        cats = collections.Counter(vote_l[i] for i in ii if vote_l[i] is not None)
        print(f"    cluster {c}: pan={X[ii,0].mean():+.2f} logcent={X[ii,1].mean():.2f} harm={X[ii,3].mean():.2f} decay={X[ii,5].mean():+.2f} families={dict(cats.most_common(3))}")

# feature means per dettato family
print("\nfeature means per dettato family:")
for fam in sorted(set(det_l)):
    ii = [i for i, x in enumerate(det_l) if x == fam]
    print(f"  {fam:8s} n={len(ii):3d} pan={X[ii,0].mean():+.2f} logcent={X[ii,1].mean():.2f} harm={X[ii,3].mean():.2f} attack={X[ii,4].mean():+.2f} decay={X[ii,5].mean():+.2f}")

json.dump({"n_notes": L_, "det": dict(collections.Counter(det_l)), "base": dict(collections.Counter(base_l)),
           "condA": dict(collections.Counter(x for x in cond_l if x)),
           "sil_det": sil(det_l)[0], "sil_base": sil(base_l)[0],
           "sil_cond": sil(cond_l)[0], "sil_vote": sil(vote_l)[0]},
          open(ROOT / "11_流程结构实验" / "exp2_timbre_cohesion.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved exp2_timbre_cohesion.json")
