"""Test a patch for dettato grouper: recover notes that group_tracklet leaves unassigned (track == -1)."""
import sys, os, time
sys.path.insert(0, r"D:\transcribe_work\pkgs")
os.environ["DETTATO_WEIGHTS"] = r"D:\transcribe_work\weights"
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

FLAC = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\01_Source\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BAR = 12 * E8

import dettato.grouper.decode as gd

_orig_gt = gd.group_tracklet
STATS = {}

def patched_gt(P, on, tau, tau2, lam):
    track = _orig_gt(P, on, tau, tau2, lam)
    un = np.nonzero(track < 0)[0]
    STATS["unassigned"] = int(len(un))
    STATS["total_notes"] = int(len(track))
    if len(un):
        emb = np.asarray(P["emb"], dtype=np.float64)
        ass = np.nonzero(track >= 0)[0]
        if len(ass):
            labs = np.unique(track[ass])
            cen = np.stack([emb[ass][track[ass] == l].mean(0) for l in labs])
            cen /= (np.linalg.norm(cen, axis=1, keepdims=True) + 1e-9)
            e = emb[un]
            e = e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-9)
            track[un] = labs[np.argmax(e @ cen.T, axis=1)]
            STATS["reassigned"] = int(len(un))
    return track

from dettato import Dettato
model = Dettato.from_pretrained("cpu")
y, sr = sf.read(FLAC, dtype="float32")
if y.ndim > 1:
    y = y.mean(1)

for mode in ["original", "patched"]:
    gd.group_tracklet = _orig_gt if mode == "original" else patched_gt
    for ename, b0, nb in [("bars27-34", 27, 8), ("bars44-51", 44, 8)]:
        a = BAR0 + b0 * BAR; e = a + nb * BAR
        seg = y[int(a * sr): int(e * sr)]
        x = resample_poly(seg, 16000, sr).astype(np.float32)
        t0 = time.time()
        rep, res, rinfo, groups, ginfo = model.pitched(x)
        from collections import Counter
        cnt = Counter({g["instrument"]: len(g["notes"]) for g in groups})
        print(f"[{mode}] {ename}: {time.time()-t0:.1f}s notes_in={ginfo['notes_in']} notes_out={ginfo['notes_out']} groups={dict(cnt)} STATS={STATS if mode=='patched' else '-'}", flush=True)
print("DONE")
