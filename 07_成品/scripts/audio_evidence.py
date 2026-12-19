"""Compute per-beat audio evidence for build_final.py (needs librosa -> run with D:\\Python\\python.exe)."""
import numpy as np, soundfile as sf, librosa

FLAC = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\01_Source\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
OUT = r"D:\transcribe_work\qianqiu_evidence.npz"
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BEAT = 3 * E8
N_BEAT = 288

y, sr = sf.read(FLAC)
y = y.mean(1)
sr2 = 22050
y2 = librosa.resample(y, orig_sr=sr, target_sr=sr2)
yh = librosa.effects.harmonic(y2, margin=2.0)
HOP = 256
# low-band chroma C1..B3
Cq_low = np.abs(librosa.cqt(y=yh, sr=sr2, hop_length=HOP, fmin=librosa.note_to_hz('C1'),
                             n_bins=36, bins_per_octave=12))
lowpc = np.stack([Cq_low[i::12].sum(0) for i in range(12)])
# pitch salience C1..C8, 3 bins per semitone
Cq_p = np.abs(librosa.cqt(y=yh, sr=sr2, hop_length=HOP, fmin=librosa.note_to_hz('C1'),
                          n_bins=252, bins_per_octave=36))
tC = librosa.frames_to_time(np.arange(Cq_low.shape[1]), sr=sr2, hop_length=HOP)

low_beat = np.zeros((N_BEAT, 12))
sal_beat = np.zeros((N_BEAT, 128))
mid_chroma = np.zeros((N_BEAT, 12))
for b in range(N_BEAT):
    a = BAR0 + b * BEAT
    e = a + BEAT
    idx = (tC >= a) & (tC < e)
    if idx.sum() == 0:
        continue
    lv = lowpc[:, idx].mean(1)
    low_beat[b] = lv / (lv.max() + 1e-9)
    v = Cq_p[:, idx].mean(1)
    for p in range(24, 108):
        i0 = (p - 24) * 3
        sal_beat[b, p] = v[i0:i0 + 3].max()
    sal_beat[b] /= (sal_beat[b].max() + 1e-9)
    cs = np.zeros(12)
    for mi in range(48, 85):
        i0 = (mi - 24) * 3
        cs[mi % 12] += Cq_p[i0:i0 + 3, idx].mean()
    mid_chroma[b] = cs / (cs.max() + 1e-9)

np.savez_compressed(OUT, low_beat=low_beat, sal_beat=sal_beat, mid_chroma=mid_chroma)
print("saved", OUT)
