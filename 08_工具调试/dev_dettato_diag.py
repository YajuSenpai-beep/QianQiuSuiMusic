"""Dettato dev/debug diagnostics: per-stage info on excerpts (CPU)."""
import sys, os, time, json, collections
sys.path.insert(0, r"D:\transcribe_work\pkgs")
os.environ["DETTATO_WEIGHTS"] = r"D:\transcribe_work\weights"
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

FLAC = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\01_Source\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BAR = 12 * E8

from dettato import Dettato
model = Dettato.from_pretrained("cpu")
print("dettato loaded", flush=True)

y, sr = sf.read(FLAC, dtype="float32")
if y.ndim > 1:
    y = y.mean(1)

for ename, b0, nb in [("bars27-34", 27, 8), ("bars44-51", 44, 8)]:
    a = BAR0 + b0 * BAR
    e = a + nb * BAR
    seg = y[int(a * sr): int(e * sr)]
    x = resample_poly(seg, 16000, sr).astype(np.float32)
    t0 = time.time()
    rep, res, rinfo, groups, ginfo = model.pitched(x)
    dt = time.time() - t0
    print(f"\n== {ename}: pitched() {dt:.1f}s", flush=True)
    print("  rinfo:", rinfo)
    print("  rep keys:", list(rep.keys()), "n(rep)=", len(rep["onset"]), " inserted=", int(np.sum(rep.get("inserted", []))))
    if isinstance(res, dict):
        print("  raw transcriber res keys:", list(res.keys()), "n=", {k: len(v) for k, v in res.items() if hasattr(v, '__len__')})
    print("  ginfo:", {k: (v if not isinstance(v, (list, np.ndarray)) or len(v) < 8 else f"len={len(v)}") for k, v in ginfo.items()})
    print("  groups:", [(g.get("instrument"), len(g.get("notes", []))) for g in groups], flush=True)
    # drums
    t0 = time.time()
    d = model.drums.transcribe(seg[::1] if sr == 44100 else resample_poly(seg, 44100, sr).astype(np.float32))
    print(f"  drums: {len(d)} hits in {time.time()-t0:.1f}s; last_info:", getattr(model.drums, "last_info", None), flush=True)
print("DONE")
