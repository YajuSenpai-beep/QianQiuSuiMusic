"""MuScriptor dev experiments round 2: conditioning sets + CFG on 3 excerpts vs full-run baseline and dettato."""
import sys, os, io, time, json, warnings, collections
sys.path.insert(0, r"D:\transcribe_work\pkgs")
import numpy as np
import soundfile as sf
import torch
import pretty_midi
from muscriptor import TranscriptionModel

WEIGHTS = r"D:\transcribe_work\weights\muscriptor-small.safetensors"
FLAC = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\01_Source\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
BASE_FULL = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\05_MuScriptor\千秋岁_muscriptor-small.mid"
DET_JSON = r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\05_Dettato\千秋岁_dettato.json"
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
BAR = 12 * E8
EV = np.load("D:/transcribe_work/qianqiu_evidence.npz")
MID_CHROMA = EV["mid_chroma"]

SETS = {
    "A_hybrid8": ["acoustic_piano", "distorted_electric_guitar", "electric_bass", "string_ensemble",
                  "synth_lead", "synth_pad", "synth_strings", "drums"],
    "B_broad": ["acoustic_piano", "electric_piano", "distorted_electric_guitar", "clean_electric_guitar",
                "acoustic_guitar", "electric_bass", "string_ensemble", "synth_strings", "synth_lead",
                "synth_pad", "violin", "cello", "flutes", "orchestral_harp", "drums"],
    "C_minimal": ["acoustic_piano", "distorted_electric_guitar", "electric_bass", "string_ensemble",
                  "synth_lead", "drums"],
}

y, sr = sf.read(FLAC, dtype="float32")
if y.ndim > 1:
    y = y.mean(1)
model = TranscriptionModel.load_model(WEIGHTS, device="cpu")
print("loaded", flush=True)

# reference notes
pm_full = pretty_midi.PrettyMIDI(BASE_FULL)
full_notes = [(n.start, n.end, int(n.pitch), i.name) for i in pm_full.instruments for n in i.notes]
raw = json.loads(open(DET_JSON, encoding="utf-8").read())
det_notes = [(float(n[0]), float(n[1]), int(n[2]), t["name"]) for t in raw["tracks"] for n in t["notes"]]

def in_window(notes, a, e, offset=0.0, drums=False):
    out = [(t - offset, te - offset, p, nm) for t, te, p, nm in notes
           if a <= t < e and ((nm.lower() == "drums") == drums)]
    return out

def chroma_score(notes_win, beats):
    sims = []
    for k, b in enumerate(beats):
        w = np.zeros(12)
        for t, te, p, nm in notes_win:
            if k * 3 * E8 <= t < (k + 1) * 3 * E8:
                w[p % 12] += 1
        if w.sum() == 0:
            sims.append(0.0); continue
        sims.append(float(MID_CHROMA[b] @ w / (np.linalg.norm(MID_CHROMA[b]) * np.linalg.norm(w) + 1e-9)))
    return float(np.mean(sims))

def agree_frac(A, B, tol=0.06):
    """fraction of A notes matched by B (same pitch, onset within tol)."""
    if not A: return 0.0
    Bs = sorted(B, key=lambda x: x[0]); bt = np.array([x[0] for x in Bs])
    hit = 0
    for t, te, p, nm in A:
        lo = np.searchsorted(bt, t - tol); hi = np.searchsorted(bt, t + tol)
        if any(Bs[k][2] == p for k in range(lo, hi)): hit += 1
    return hit / len(A)

EXCERPTS = [("bars10-17", 10, 8), ("bars27-34", 27, 8), ("bars44-51", 44, 8)]
VARIANTS = ([("cond_" + k, dict(cfg_coef=1.0, instruments=v)) for k, v in SETS.items()]
            + [("cfg2_condA", dict(cfg_coef=2.0, instruments=SETS["A_hybrid8"]))])

results = {}
for ename, b0, nb in EXCERPTS:
    a = BAR0 + b0 * BAR; e = a + nb * BAR
    beats = list(range(b0 * 4, (b0 + nb) * 4))
    seg = y[int(a * sr): int(e * sr)]
    seg_t = torch.from_numpy(seg.copy())
    base_full_w = in_window(full_notes, a, e, offset=a)
    det_w = in_window(det_notes, a, e, offset=a)
    res = {"base_full": {
        "notes": len(base_full_w), "drums": len(in_window(full_notes, a, e, offset=a, drums=True)),
        "chroma": round(chroma_score(base_full_w, beats), 3),
        "agree_full": 1.0, "agree_det": round(agree_frac(base_full_w, det_w), 3),
        "tracks": dict(collections.Counter(nm for _, _, _, nm in base_full_w))}}
    print(f"\n== {ename}  base_full: n={res['base_full']['notes']} chroma={res['base_full']['chroma']} agree_det={res['base_full']['agree_det']} {res['base_full']['tracks']}", flush=True)
    for vname, kw in VARIANTS:
        t0 = time.time()
        with warnings.catch_warnings(record=True) as wlog:
            warnings.simplefilter("always")
            events = list(model.transcribe((seg_t, sr), **kw))
        warn_eos = sum(1 for w in wlog if "did not emit EOS" in str(w.message))
        dt = time.time() - t0
        mb = model.events_to_midi_bytes(iter(events))
        pm = pretty_midi.PrettyMIDI(io.BytesIO(mb))
        allnotes = [(n.start, n.end, int(n.pitch), i.name) for i in pm.instruments for n in i.notes]
        pitched = [(t, te, p, nm) for t, te, p, nm in allnotes if nm.lower() != "drums"]
        drums = [(t, te, p, nm) for t, te, p, nm in allnotes if nm.lower() == "drums"]
        res[vname] = {
            "sec": round(dt, 1), "eos_warn": warn_eos, "notes": len(pitched), "drums": len(drums),
            "chroma": round(chroma_score(pitched, beats), 3),
            "agree_full": round(agree_frac(pitched, base_full_w), 3),
            "agree_det": round(agree_frac(pitched, det_w), 3),
            "tracks": dict(collections.Counter(nm for _, _, _, nm in pitched)),
        }
        open(rf"D:\transcribe_work\exp2_{ename}_{vname}.mid", "wb").write(mb)
        r = res[vname]
        print(f"  {vname:12s} {dt:5.1f}s eoswarn={warn_eos} n={r['notes']:4d} drums={r['drums']:3d} chroma={r['chroma']:.3f} agree_base={r['agree_full']:.2f} agree_det={r['agree_det']:.2f} {r['tracks']}", flush=True)
    results[ename] = res

json.dump(results, open(r"D:\transcribe_work\exp2_results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE")
