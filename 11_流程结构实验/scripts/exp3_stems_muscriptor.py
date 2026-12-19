"""E3: stem-first pipeline structure using the existing demucs 4-stem files (02_Stems).

For two 8-bar excerpts: transcribe each stem separately with MuScriptor-small (no conditioning)
and compare against the full-mix baseline (05_MuScriptor) and dettato.
"""
import sys, os, io, time, json, collections
sys.path.insert(0, r"D:\transcribe_work\pkgs")
import numpy as np
import soundfile as sf
import torch
import pretty_midi
from muscriptor import TranscriptionModel

ROOT = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral"
STEMS = [("drums", "02_Stems/千秋岁_drums.wav"), ("bass", "02_Stems/千秋岁_bass.wav"),
         ("other", "02_Stems/千秋岁_other.wav"), ("vocals", "02_Stems/千秋岁_vocals.wav")]
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BAR = 12 * E8
EXCERPTS = [("bars27-34", 27, 8), ("bars44-51", 44, 8)]
FAM = {"synth bass": "bass", "electric bass": "bass", "electric guitar": "guitar",
       "distorted electric guitar": "guitar", "banjo": "pluck", "piano": "keys",
       "acoustic piano": "keys", "synth lead": "lead", "string ensemble": "strings",
       "voice": "voice", "synth strings": "strings", "synth pad": "pad", "drums": "drums"}

def load_notes(path, a=None, e=None):
    m = pretty_midi.PrettyMIDI(path)
    out = []
    for i in m.instruments:
        for n in i.notes:
            if a is not None and not (a <= n.start < e):
                continue
            out.append((float(n.start), int(n.pitch), FAM.get(i.name, i.name), i.is_drum))
    return out

base_full = load_notes(os.path.join(ROOT, "05_MuScriptor", "千秋岁_muscriptor-small.mid"))
det_full = load_notes(os.path.join(ROOT, "05_Dettato", "千秋岁_dettato.mid"))

model = TranscriptionModel.load_model(r"D:\transcribe_work\weights\muscriptor-small.safetensors", device="cpu")

def agree(A, B, tol=0.06, drums_too=True):
    if not A: return 0.0
    Bs = sorted([x for x in B if drums_too or not x[3]], key=lambda x: x[0])
    bt = np.array([x[0] for x in Bs])
    hit = 0
    for t, p, f, dr in A:
        if not drums_too and dr: continue
        lo = np.searchsorted(bt, t - tol); hi = np.searchsorted(bt, t + tol)
        if any(Bs[k][1] == p for k in range(lo, hi)): hit += 1
    den = sum(1 for x in A if drums_too or not x[3])
    return hit / max(den, 1)

out = {}
for ename, b0, nb in EXCERPTS:
    a = BAR0 + b0 * BAR; e = a + nb * BAR
    base_w = [n for n in base_full if a <= n[0] < e]
    det_w = [n for n in det_full if a <= n[0] < e]
    res = {"full_base": {"n": len(base_w), "tracks": dict(collections.Counter(n[2] for n in base_w)),
                         "agree_det": round(agree(base_w, det_w), 3)}}
    all_stem_notes = []
    for sname, rel in STEMS:
        y, sr = sf.read(os.path.join(ROOT, rel), dtype="float32")
        if y.ndim > 1: y = y.mean(1)
        seg = y[int(a * sr): int(e * sr)]
        t0 = time.time()
        evs = list(model.transcribe((torch.from_numpy(np.ascontiguousarray(seg)), sr), cfg_coef=1.0, instruments=None))
        dt = time.time() - t0
        mb = model.events_to_midi_bytes(iter(evs))
        pm = pretty_midi.PrettyMIDI(io.BytesIO(mb))
        notes = []
        tr = collections.Counter()
        for i in pm.instruments:
            for n in i.notes:
                notes.append((n.start + a, int(n.pitch), FAM.get(i.name, i.name), i.is_drum))
                tr[i.name] += 1
        all_stem_notes.extend(notes)
        res[sname] = {"sec": round(dt, 1), "n": len(notes), "tracks": dict(tr),
                      "agree_base": round(agree(notes, base_w), 3),
                      "agree_det": round(agree(notes, det_w), 3)}
        print(f"[{ename}] stem={sname:6s} {dt:5.1f}s n={len(notes):3d} tracks={dict(tr)} agree_base={res[sname]['agree_base']:.2f} agree_det={res[sname]['agree_det']:.2f}", flush=True)
    res["stems_union"] = {"n": len(all_stem_notes),
                          "tracks": dict(collections.Counter(n[2] for n in all_stem_notes)),
                          "agree_base": round(agree(all_stem_notes, base_w), 3),
                          "agree_det": round(agree(all_stem_notes, det_w), 3)}
    print(f"[{ename}] full_base n={res['full_base']['n']} {res['full_base']['tracks']}  stems_union n={res['stems_union']['n']} {res['stems_union']['tracks']} (agree_base={res['stems_union']['agree_base']}, agree_det={res['stems_union']['agree_det']})", flush=True)
    out[ename] = res

json.dump(out, open(os.path.join(ROOT, "11_流程结构实验", "exp3_stems.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE")
