"""P5 experiment: single-instrument conditioned MuScriptor probes on two excerpts.

For each candidate instrument group, run MuScriptor-small with instruments=[that group] only
(hard mask -> output can only use that group).  Compare hypotheses by:
  n notes, recall of full-mix baseline notes, agreement with dettato, chroma consistency with audio.
"""
import sys, os, io, time, json, collections
sys.path.insert(0, r"D:\transcribe_work\pkgs")
import numpy as np
import soundfile as sf
import torch
import pretty_midi
from muscriptor import TranscriptionModel

ROOT = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral"
FLAC = os.path.join(ROOT, "01_Source", "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac")
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BAR = 12 * E8
EV = np.load(r"D:\transcribe_work\qianqiu_evidence.npz")
MID_CHROMA = EV["mid_chroma"]
FAM = {"synth bass": "bass", "electric bass": "bass", "electric guitar": "guitar",
       "distorted electric guitar": "guitar", "banjo": "pluck", "piano": "keys",
       "acoustic piano": "keys", "synth lead": "lead", "string ensemble": "strings",
       "voice": "voice", "synth strings": "strings", "synth pad": "pad", "drums": "drums"}
PROBES = ["acoustic_piano", "distorted_electric_guitar", "clean_electric_guitar",
          "string_ensemble", "synth_strings", "synth_lead", "synth_pad",
          "electric_bass", "orchestral_harp", "flutes", "french_horn"]
EXCERPTS = [("bars27-34", 27, 8), ("bars44-51", 44, 8)]

def load(path):
    m = pretty_midi.PrettyMIDI(path)
    return [(float(n.start), int(n.pitch), FAM.get(i.name, i.name), i.is_drum) for i in m.instruments for n in i.notes]

base_full = load(os.path.join(ROOT, "05_MuScriptor", "千秋岁_muscriptor-small.mid"))
det_full = load(os.path.join(ROOT, "05_Dettato", "千秋岁_dettato.mid"))
y, sr = sf.read(FLAC, dtype="float32")
if y.ndim > 1: y = y.mean(1)
model = TranscriptionModel.load_model(r"D:\transcribe_work\weights\muscriptor-small.safetensors", device="cpu")

def agree(A, B, tol=0.06):
    if not A: return 0.0
    Bs = sorted([x for x in B if not x[3]], key=lambda x: x[0]); bt = np.array([x[0] for x in Bs])
    hit = 0
    for t, p, *_ in A:
        lo = np.searchsorted(bt, t - tol); hi = np.searchsorted(bt, t + tol)
        if any(Bs[k][1] == p for k in range(lo, hi)): hit += 1
    return hit / len(A)

def chroma_score(notes, beats, a):
    sims = []
    for k, b in enumerate(beats):
        w = np.zeros(12)
        for n in notes:
            t = n[0] - a
            if k * 3 * E8 <= t < (k + 1) * 3 * E8:
                w[n[1] % 12] += 1
        if w.sum() == 0: sims.append(0.0); continue
        sims.append(float(MID_CHROMA[b] @ w / (np.linalg.norm(MID_CHROMA[b]) * np.linalg.norm(w) + 1e-9)))
    return float(np.mean(sims))

results = {}
for ename, b0, nb in EXCERPTS:
    a = BAR0 + b0 * BAR; e = a + nb * BAR
    seg = y[int(a * sr): int(e * sr)]
    beats = list(range(b0 * 4, (b0 + nb) * 4))
    base_w = [n for n in base_full if a <= n[0] < e]
    det_w = [n for n in det_full if a <= n[0] < e]
    res = {"base": {"n_pitched": sum(1 for n in base_w if not n[3]),
                    "chroma": round(chroma_score([n for n in base_w if not n[3]], beats, a), 3),
                    "agree_det": round(agree([n for n in base_w if not n[3]], det_w), 3)}}
    print(f"\n== {ename}: base full-mix pitched={res['base']['n_pitched']} chroma={res['base']['chroma']} agree_det={res['base']['agree_det']}", flush=True)
    for probe in PROBES:
        t0 = time.time()
        try:
            evs = list(model.transcribe((torch.from_numpy(np.ascontiguousarray(seg)), sr), cfg_coef=1.0, instruments=[probe]))
            mb = model.events_to_midi_bytes(iter(evs))
            pm = pretty_midi.PrettyMIDI(io.BytesIO(mb))
            notes = [(float(n.start) + a, int(n.pitch), probe, i.is_drum) for i in pm.instruments for n in i.notes]
            pitched = [n for n in notes if not n[3]]
            r = {"sec": round(time.time() - t0, 1), "n_all": len(notes), "n_pitched": len(pitched),
                 "recall_base": round(agree(base_w, pitched, 0.06), 3) if pitched else 0.0,
                 "agree_det": round(agree(pitched, det_w), 3) if pitched else 0.0,
                 "chroma": round(chroma_score(pitched, beats, a), 3),
                 "tracks": dict(collections.Counter(i.name for i in pm.instruments if i.notes))}
        except Exception as ex:
            r = {"error": f"{type(ex).__name__}: {ex}"}
        res[probe] = r
        print(f"  {probe:26s} {r.get('sec','-'):5} s  pitched={r.get('n_pitched','-')}  recall_base={r.get('recall_base','-')}  agree_det={r.get('agree_det','-')}  chroma={r.get('chroma','-')}  {r.get('tracks', r.get('error',''))}", flush=True)
    results[ename] = res

json.dump(results, open(os.path.join(ROOT, "11_流程结构实验", "exp4_single_instrument_probe.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE")
