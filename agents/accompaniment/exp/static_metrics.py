"""Static (no render) scorecard metrics from layer JSONs, mirroring audit_score.py conventions."""
import json, sys, collections
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "10_总谱工程/scripts/flow"))
import evidence_cache as EC
import contracts as C

N_SLOT = 864
SECTIONS = EC.SECTIONS

def load_layers(acc_path, layers_dir=None):
    ld = Path(layers_dir) if layers_dir else ROOT / "layers"
    out = {}
    for role in ["melody", "harmony_bass", "drums", "accompaniment"]:
        p = Path(acc_path) if role == "accompaniment" else ld / f"{role}_v12.json"
        out[role] = json.loads(Path(p).read_text(encoding="utf-8"))["notes"]
    return out

def metrics(layers):
    notes = layers["accompaniment"]
    all_notes = []
    for role in ["melody", "harmony_bass", "accompaniment"]:
        for n in layers[role]:
            all_notes.append(n)
    pitched_parts = set(C.PITCHED_PARTS)
    active = [set() for _ in range(N_SLOT)]
    for n in all_notes:
        if n["part"] == "7 Drums": continue
        s0 = int(n["start_e8"]); s1 = int(n["end_e8"])
        for s in range(max(0, s0), min(N_SLOT, s1)):
            active[s].add((n["part"], n["midi"]))
    sim = np.array([len(a) for a in active])
    sec_mean = {}
    for nm, a, z in SECTIONS:
        sec_mean[nm] = round(float(sim[a*12:(z+1)*12].mean()), 2)
    # unison cross-part
    unison_inst = 0; pair = collections.Counter()
    for s, a in enumerate(active):
        bymidi = collections.defaultdict(set)
        for pn, m in a: bymidi[m].add(pn)
        for m, ps in bymidi.items():
            if len(ps) >= 2:
                unison_inst += len(ps)
                pl = sorted(ps)
                for i in range(len(pl)):
                    for j in range(i+1, len(pl)):
                        pair[(pl[i], pl[j])] += 1
    pg = pair.get(("3 Piano", "4 Guitar"), 0)
    # melody doubling at attack slots
    mel_attacks = [n for n in layers["melody"] if n["part"] == "1 Lead Melody"]
    dbl = 0
    for n in mel_attacks:
        s = n["start_e8"]
        if any(m == n["midi"] and pn != "1 Lead Melody" for pn, m in active[s]):
            dbl += 1
    # weak evidence (attack notes of all pitched parts)
    sup = collections.defaultdict(list)
    allrel = []
    for n in all_notes:
        if n["part"] == "7 Drums": continue
        s = n["start_e8"]; m = n["midi"]
        r = EC.cqt_rel(s, m)
        if r is None: continue
        sup[n["part"]].append(r); allrel.append(r)
    weak_pct = round(100*float(np.mean([x < 0.25 for x in allrel])), 1) if allrel else None
    weak_part = {p: round(100*float(np.mean([x < 0.25 for x in rs])), 1) for p, rs in sup.items()}
    mean_part = {p: round(float(np.mean(rs)), 3) for p, rs in sup.items()}
    # harmony cosine
    order = [n for n in all_notes if n["part"] != "7 Drums"]
    score_ch = np.zeros((288, 12))
    for n in order:
        s0 = float(n["start_e8"]); s1 = float(n["end_e8"])
        b0 = int(np.floor(s0/3.0 + 1e-9)); b1 = int(np.ceil(s1/3.0 - 1e-9))
        for b in range(max(0, b0), min(288, b1)):
            ov = min(s1, (b+1)*3.0) - max(s0, b*3.0)
            if ov > 0: score_ch[b, n["midi"] % 12] += ov
    score_n = score_ch / (np.linalg.norm(score_ch, axis=1, keepdims=True) + 1e-9)
    orig_ch = EC.beat_chroma()
    cos = (score_n * orig_ch).sum(1)
    nonempty = np.where(score_ch.sum(1) > 0)[0]
    cos_ne = cos[nonempty]
    hmean = round(float(cos_ne.mean()), 3)
    hsec = {}
    for nm, a, z in SECTIONS:
        ne = [b for b in nonempty if a*4 <= b < (z+1)*4]
        hsec[nm] = round(float(np.mean(cos[ne])), 3) if ne else None
    # density per section for accompaniment: attacks and sounding slot mean
    dens = {}
    for nm, a, z in SECTIONS:
        sl0, sl1 = a*12, (z+1)*12
        ns = [n for n in notes if sl0 <= n["start_e8"] < sl1]
        bypart = collections.Counter(n["part"] for n in ns)
        # accompaniment sounding notes per slot mean
        cnt = []
        for s in range(sl0, sl1):
            cnt.append(sum(1 for n in ns if n["start_e8"] <= s < n["end_e8"]))
        dens[nm] = {"attacks": len(ns), "by_part": dict(bypart), "sounding_mean": round(float(np.mean(cnt)), 2)}
    return {
        "simultaneous": {"mean": round(float(sim.mean()), 2), "p90": round(float(np.percentile(sim, 90)), 1),
                         "max": int(sim.max()), "section_mean": sec_mean},
        "unison_slot_instances": unison_inst, "P_G": pg,
        "melody_doubled": dbl, "melody_notes": len(mel_attacks),
        "weak_pct": weak_pct, "weak_part": weak_part, "mean_rel_part": mean_part,
        "harmony_mean": hmean, "harmony_section": hsec,
        "accomp_density": dens,
    }

if __name__ == "__main__":
    acc = sys.argv[1]
    lay = load_layers(acc)
    m = metrics(lay)
    print(json.dumps(m, ensure_ascii=False, indent=1))
