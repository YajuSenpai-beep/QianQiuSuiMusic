"""E1: instrument-family voting across dettato / MuScriptor-base / MuScriptor-condA (full piece)."""
import sys, json, collections
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
import pretty_midi, numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILES = {
    "det": ROOT / "05_Dettato" / "千秋岁_dettato.mid",
    "base": ROOT / "05_MuScriptor" / "千秋岁_muscriptor-small.mid",
    "condA": ROOT / "08_工具调试" / "muscriptor_condA_full.mid",
}
FAM = {"synth bass": "bass", "electric bass": "bass", "acoustic bass": "bass",
       "electric guitar": "guitar", "distorted electric guitar": "guitar", "banjo": "pluck", "guitar": "guitar",
       "piano": "keys", "acoustic piano": "keys", "synth lead": "lead",
       "string ensemble": "strings", "voice": "voice", "synth strings": "strings", "synth pad": "pad"}

def load(path):
    m = pretty_midi.PrettyMIDI(str(path))
    out = []
    for i in m.instruments:
        if i.is_drum:
            continue
        f = FAM.get(i.name, i.name)
        for n in i.notes:
            out.append((float(n.start), int(n.pitch), f))
    return out

N = {k: load(p) for k, p in FILES.items()}
print("note counts:", {k: len(v) for k, v in N.items()})

def match(a, b, tol=0.06):
    """for each note in a -> index in b (same pitch, onset within tol) or None"""
    b = sorted(b, key=lambda x: x[0])
    bt = np.array([x[0] for x in b])
    res = []
    for t, p, f in a:
        lo = np.searchsorted(bt, t - tol); hi = np.searchsorted(bt, t + tol)
        hit = None
        for k in range(lo, hi):
            if b[k][1] == p:
                hit = k; break
        res.append(hit)
    return res, b

# For every dettato note, find mus-base & condA matches
m_base, b_sorted = match(N["det"], N["base"])
m_cond, c_sorted = match(N["det"], N["condA"])

stats = collections.Counter()
families = ["bass", "keys", "guitar", "pluck", "strings", "lead", "pad", "voice"]
conf_votes = collections.Counter()   # (det_fam, base_fam, cond_fam)
rows = []
for i, (t, p, f) in enumerate(N["det"]):
    fb = b_sorted[m_base[i]][2] if m_base[i] is not None else None
    fc = c_sorted[m_cond[i]][2] if m_cond[i] is not None else None
    models = [x for x in (f, fb, fc) if x is not None]
    n_avail = len(models)
    c = collections.Counter(models)
    top, cnt = c.most_common(1)[0]
    if n_avail == 3:
        stats["triple"] += 1
        if cnt == 3: stats["triple_unanimous"] += 1
        elif cnt == 2: stats["triple_majority"] += 1
        else: stats["triple_all_differ"] += 1
    else:
        stats[f"n_models={n_avail}"] += 1
        if n_avail == 2:
            stats["pair_agree" if cnt == 2 else "pair_differ"] += 1
    rows.append((t, p, f, fb, fc, top if cnt >= 2 else "UNKNOWN"))

tot = len(N["det"])
known = sum(1 for r in rows if r[5] != "UNKNOWN")
print("\nper dettato note (n=%d):" % tot)
for k, v in sorted(stats.items()):
    print(f"  {k}: {v} ({v/tot:.1%})")
print(f"family assigned by >=2-model agreement: {known}/{tot} = {known/tot:.1%}; UNKNOWN {tot-known} ({1-known/tot:.1%})")
print("agreement distribution over 3 models:", {k: stats[k] for k in ("triple_unanimous","triple_majority","triple_all_differ") if stats[k]})

# compare with current 07 assignment (which used dettato labels + muscriptor-base union)
try:
    m07 = pretty_midi.PrettyMIDI(str(ROOT / "07_成品" / "千秋岁_总谱.mid"))
    cur = []
    for i in m07.instruments:
        if i.is_drum: continue
        for n in i.notes:
            cur.append((float(n.start), int(n.pitch), i.name))
    # for matched dettato notes, does the current 07 track family agree with 3-model majority?
    cur_pairs = match(N["det"], [(t, p, {"Lead Melody": "lead", "Strings": "strings", "Piano": "keys", "Guitar": "guitar", "Banjo/Pluck": "pluck", "Bass": "bass"}.get(nm, nm)) for t, p, nm in cur])
    cur_sorted = cur_pairs[1]
    agree = 0; totc = 0
    for i, r in enumerate(rows):
        if r[5] == "UNKNOWN": continue
        if cur_pairs[0][i] is None: continue
        totc += 1
        cf = cur_sorted[cur_pairs[0][i]][2]
        if cf == r[5]: agree += 1
    print(f"current 07 track family vs majority vote: {agree}/{totc} = {agree/max(totc,1):.1%}")
except Exception as e:
    print("07 compare skipped:", e)

# save rows json for follow-up
json.dump({"summary": dict(stats), "known": known, "total": tot,
           "rows": [dict(t=round(r[0],2), pitch=r[1], det=r[2], base=r[3], condA=r[4], vote=r[5]) for r in rows]},
          open(ROOT / "11_流程结构实验" / "exp1_family_vote.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved exp1_family_vote.json")
