"""Agent/toolchain robustness probe: edge-case audio through MuScriptor-small and dettato (CPU).

Not a conventional security audit: the inference stack consumes audio tensors only (no prompts, no
network, no shell), so the attack surface is (1) adversarial/degenerate audio and (2) our own
post-processing scripts. This script covers (1); gate_check.py covers (2).
"""
import sys, os, io, time, json, warnings, traceback, collections
sys.path.insert(0, r"D:\transcribe_work\pkgs")
sys.path.insert(0, r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\08_工具调试")
os.environ["DETTATO_WEIGHTS"] = r"D:\transcribe_work\weights"
import numpy as np
import soundfile as sf
import torch
import pretty_midi
from scipy.signal import resample_poly

FLAC = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\01_Source\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
MUS_W = r"D:\transcribe_work\weights\muscriptor-small.safetensors"
OUT = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\09_鲁棒性测试\robustness_results.json"

y, sr = sf.read(FLAC, dtype="float32")
if y.ndim > 1:
    y = y.mean(1)
# a 5 s clip from the dense section (bar 27 start = 70.18 s)
t0s = 70.18
seg = y[int(t0s * sr): int((t0s + 5.0) * sr)].copy()
rng = np.random.default_rng(0)

def resample(x, s, target):
    return resample_poly(x, target, s).astype(np.float32) if s != target else x.astype(np.float32)

CASES = {}
CASES["silence_5s"] = (np.zeros_like(seg), sr)
CASES["tiny_0.3s"] = (seg[: int(0.3 * sr)], sr)
CASES["dc_offset_0.5"] = (np.full_like(seg, 0.5, dtype=np.float32), sr)
CASES["sine_440_5s"] = ((0.3 * np.sin(2 * np.pi * 440 * np.arange(len(seg)) / sr)).astype(np.float32), sr)
CASES["white_noise_5s"] = ((0.05 * rng.standard_normal(len(seg))).astype(np.float32), sr)
CASES["real_clipped"] = (np.clip(seg * 25.0, -1, 1).astype(np.float32), sr)
CASES["real_quiet_x0.02"] = ((seg * 0.02).astype(np.float32), sr)
CASES["real_8k"] = (resample(seg, sr, 8000), 8000)
CASES["real_reversed"] = (seg[::-1].copy(), sr)

results = {}

# ---------------- MuScriptor
from muscriptor import TranscriptionModel
print("loading muscriptor...", flush=True)
mm = TranscriptionModel.load_model(MUS_W, device="cpu")
for name, (x, s) in CASES.items():
    r = {}
    try:
        t0 = time.time()
        with warnings.catch_warnings(record=True) as wl:
            warnings.simplefilter("always")
            evs = list(mm.transcribe((torch.from_numpy(np.ascontiguousarray(x)), s), cfg_coef=1.0, instruments=None))
        dt = time.time() - t0
        mb = mm.events_to_midi_bytes(iter(evs))
        pm = pretty_midi.PrettyMIDI(io.BytesIO(mb))
        tr = {i.name: len(i.notes) for i in pm.instruments if i.notes}
        r = {"ok": True, "sec": round(dt, 1),
             "eos_warn": sum(1 for w in wl if "did not emit EOS" in str(w.message)),
             "tracks": tr, "n_notes": int(sum(tr.values())),
             "midi_bytes": len(mb)}
    except Exception as e:
        r = {"ok": False, "err": f"{type(e).__name__}: {e}"}
    results.setdefault("muscriptor", {})[name] = r
    print("muscriptor", name, r, flush=True)
del mm

# ---------------- dettato
from dettato import Dettato
print("loading dettato...", flush=True)
dm = Dettato.from_pretrained("cpu")
DC = {k: CASES[k] for k in ["silence_5s", "tiny_0.3s", "real_clipped", "real_8k"]}
for name, (x, s) in DC.items():
    r = {}
    try:
        t0 = time.time()
        res = dm.transcribe(x, rate=int(s))
        dt = time.time() - t0
        tr = {t.name: len(t.notes) for t in res.tracks if len(t.notes)}
        r = {"ok": True, "sec": round(dt, 1), "tracks": tr, "n_notes": int(sum(tr.values())),
             "info": res.info}
    except Exception as e:
        r = {"ok": False, "err": f"{type(e).__name__}: {e}"}
    results.setdefault("dettato", {})[name] = r
    print("dettato", name, r, flush=True)

json.dump(results, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("DONE")
