"""Offline experiments for v8 melody reconstruction (S3d). Not used by any score builder yet."""
import json, numpy as np, collections, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_score as A

E8 = 0.21506; BAR0 = 0.48332; N = 864; N_BEAT = 288
cqt = np.load(ROOT / "12_挑刺审查/scripts_content/data/cqt.npz")["cqt_o_max"].astype(np.float64)
parsed = A.parse_score(ROOT / "10_总谱工程/千秋岁_总谱_v7.musicxml")
ns = A.notation_scorecard(parsed)
ad = json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))
beat_chords = ad["beat_chords"]
GMIN = {7, 9, 10, 0, 2, 3, 5}

def qidx(t):
    return int(round((t - BAR0) / E8))

def rel_top(s, midi):
    idx = midi - 24
    if not (0 <= idx < 96) or not (0 <= s < N):
        return None, None, None
    val = cqt[s, idx]
    denom = cqt[s, 0:36].max() if midi < 55 else cqt[s, 36:72].max()
    rel = float(val / (denom + 1e-9))
    if midi >= 55:
        rank = int(1 + np.sum(cqt[s, 36:72] > val)); top1 = rank == 1
    else:
        rank = None; top1 = None
    return rel, top1, rank

def notes_to_slots(notes, min_dur=0.08):
    out = collections.defaultdict(list)
    for on, off, p, v in notes:
        if off - on < min_dur:
            continue
        s = max(0, qidx(on)); e = max(s + 1, qidx(off)); p = int(round(p))
        if s < N:
            out[s].append((p, e - s))
    return out

det = json.loads((ROOT / "12_挑刺审查/scripts_content/data/dettato_tracks.json").read_text(encoding="utf-8"))
mus = json.loads((ROOT / "12_挑刺审查/scripts_content/data/muscriptor_tracks.json").read_text(encoding="utf-8"))
cond = json.loads((ROOT / "12_挑刺审查/scripts_content/data/muscriptor_condA_tracks.json").read_text(encoding="utf-8"))
srcs = {}
for t in det:
    if t["name"] == "synth lead": srcs["dlead"] = notes_to_slots(t["notes"])
    if t["name"] == "string ensemble": srcs["dstr"] = notes_to_slots(t["notes"])
for t in mus:
    if t["name"] == "string ensemble": srcs["mstr"] = notes_to_slots(t["notes"])
for t in cond:
    if t["name"] == "synth lead": srcs["clead"] = notes_to_slots(t["notes"])
    if t["name"] == "string ensemble": srcs["cstr"] = notes_to_slots(t["notes"])
# optional accompaniment top-line sources
for t in det:
    if t["name"] in ("banjo", "electric guitar", "piano"): srcs["det_" + t["name"].split()[0]] = notes_to_slots(t["notes"], min_dur=0.1)
for t in mus:
    if t["name"] in ("distorted electric guitar", "acoustic piano"): srcs["mus_" + t["name"].split()[0]] = notes_to_slots(t["notes"], min_dur=0.1)

def build_pool(weights, octave=True, max_cand=8, top_bonus=0.3, sal_w=0.8, extra_sources=(), add_top1_w=None, top1_radius=None):
    pool = collections.defaultdict(dict)
    for k in list(weights.keys()) + list(extra_sources):
        sp = srcs.get(k)
        if not sp: continue
        w = weights.get(k, 0.35)
        for s, lst in sp.items():
            # if source has many notes at same slot (polyphonic), keep top 3 distinct pitches
            ps = sorted(set(p for p, d in lst))
            if len(ps) > 3:
                ps = sorted(ps)[-3:]
            for p in ps:
                d = max(dd for pp, dd in lst if pp == p)
                for cand in ([p, p - 12, p + 12] if octave else [p]):
                    if not (48 <= cand <= 96): continue
                    rel, top1, rank = rel_top(s, cand)
                    if rel is None: continue
                    em = w + sal_w * rel + (top_bonus if top1 else 0.0) + 0.08 * min(d, 4)
                    if octave and cand != p: em -= 0.05
                    if cand not in pool[s] or em > pool[s][cand]:
                        pool[s][cand] = em
    if add_top1_w is not None:
        for s in list(pool.keys()):
            if not (0 <= s < N): continue
            k = int(np.argmax(cqt[s, 36:72])) + 60  # bins 36..71 -> MIDI 60..95
            if not (55 <= k <= 88): continue
            if top1_radius is not None and pool[s] and min(abs(k - pp) for pp in pool[s]) > top1_radius:
                continue
            rel, top1, _ = rel_top(s, k)
            if rel is None: continue
            em = add_top1_w + sal_w * rel + top_bonus
            if k not in pool[s] or em > pool[s][k]:
                pool[s][k] = em
    for s in pool:
        pool[s] = dict(sorted(pool[s].items(), key=lambda kv: -kv[1])[:max_cand])
    return pool

def viterbi(pool, leap_w=0.07, big_leap=0.35, chord_w=0.12, same_pen=0.0):
    slots = sorted(pool)
    if not slots: return []
    DP = {}; back = {}; prev_s = None
    for s in slots:
        b = min(N_BEAT - 1, s // 3); root = beat_chords[b]["root_pc"]
        ct = {root, (root + 7) % 12, (root + 4) % 12, (root + 3) % 12}
        cur = {}
        for p, em in pool[s].items():
            pc = p % 12
            e = em + (chord_w if pc in ct else 0) + (0.05 if pc in GMIN else -0.5)
            if prev_s is None:
                cur[p] = e; back[(s, p)] = (None, None)
            else:
                bs = -1e9; bp = None
                for pp, sc in DP[prev_s].items():
                    d = abs(p - pp)
                    tr = -leap_w * d - (big_leap if d > 9 else 0.0) - (same_pen if d == 0 else 0.0)
                    if sc + tr > bs:
                        bs = sc + tr; bp = pp
                cur[p] = e + bs; back[(s, p)] = (prev_s, bp)
        DP[s] = cur; prev_s = s
    last = slots[-1]; p = max(DP[last], key=lambda x: DP[last][x])
    path = []; s = last
    while s is not None:
        path.append((s, p)); ps, pp = back[(s, p)]; s, p = ps, pp
    return path[::-1]

# active accompaniment from v7 (excluding lead)
active = [set() for _ in range(N)]
pitched_other = [x for x in ns["pitched_parts"] if x != "1 Lead Melody"]
for n in parsed["notes"]:
    if n["midi"] is None or n["part"] not in pitched_other: continue
    s0 = max(0, int(n["global_slot"])); s1 = min(N, s0 + int(round(n["dur_ql"] * 2)))
    for sl in range(s0, s1):
        active[sl].add((n["part"], n["midi"]))

def evaluate(path, name):
    notes = [(s, p) for s, p in path]
    rels, top1, lower, sub = [], [], [], []
    for s, p in notes:
        rel, t1, rank = rel_top(s, p)
        if rel is None: continue
        rels.append(rel)
        if t1 is not None: top1.append(t1)
        idx = p - 24; val = cqt[s, idx]
        if idx >= 12:
            lo = cqt[s, idx - 12]
            lower.append(bool(lo > 1.2 * val and rel < 0.6))
            lowmax = max(cqt[s, j] for j in (idx - 12, idx - 19, idx - 24) if 0 <= j < 96)
            sub.append(bool(val < 0.75 * lowmax))
        else:
            lower.append(False); sub.append(False)
    same = sum(1 for s, mp in notes if any(m == mp for _, m in active[min(s, N - 1)]))
    samepc = sum(1 for s, mp in notes if any(m % 12 == mp % 12 for _, m in active[min(s, N - 1)]))
    leaps = [abs(notes[i][1] - notes[i - 1][1]) for i in range(1, len(notes))]
    empty = len(set(range(72)) - {s // 12 for s, _ in notes})
    sec = collections.Counter()
    for s, _ in notes:
        bar = s // 12
        for nm, a, z in A.SECTIONS:
            if a <= bar <= z: sec[nm] += 1
    res = {"name": name, "notes": len(notes),
           "mean_rel": round(float(np.mean(rels)), 3) if rels else None,
           "top1_pct": round(100 * float(np.mean(top1)), 1) if top1 else None,
           "rel_lt_0.25_pct": round(100 * float(np.mean([r < 0.25 for r in rels])), 1) if rels else None,
           "lower_dom_pct": round(100 * float(np.mean(lower)), 1),
           "subharm_pct": round(100 * float(np.mean(sub)), 1),
           "doubled_same_midi": same, "doubled_same_midi_pct": round(100 * same / max(len(notes), 1), 1),
           "doubled_same_pc_pct": round(100 * samepc / max(len(notes), 1), 1),
           "leaps_ge9": int(sum(1 for x in leaps if x >= 9)), "max_leap": int(max(leaps)) if leaps else 0,
           "empty_bars": empty, "empty_bar_list": sorted(set(range(72)) - {s // 12 for s, _ in notes}), "section_counts": dict(sec)}
    print(json.dumps(res, ensure_ascii=False))
    return res

BEST = []
# current v7 baseline evaluate from xml lead
base_lead = sorted([(n["global_slot"], n["midi"]) for n in parsed["notes"] if n["part"] == "1 Lead Melody" and n["attack"] and n["midi"] is not None])
# dedupe consecutive same slot? lead is monophonic
BEST.append(evaluate(base_lead, "v7_baseline"))
W0 = {"dlead": 1.2, "clead": 1.0, "dstr": 0.8, "mstr": 0.9, "cstr": 0.6}
for name, kw in [
    ("nofold_default", {}),
    ("nofold_smooth", {"leap_w": 0.05, "big_leap": 0.25}),
    ("nofold_smooth_chord", {"leap_w": 0.05, "big_leap": 0.25, "chord_w": 0.2}),
    ("nofold_loose", {"leap_w": 0.04, "big_leap": 0.2, "chord_w": 0.12}),
]:
    pool = build_pool(W0, octave=True, max_cand=8)
    path = viterbi(pool, **kw)
    BEST.append(evaluate(path, name))
# add accompaniment top-lines for empty sections (low weight)
pool2 = build_pool(W0, octave=True, max_cand=8,
                   extra_sources=("det_banjo", "det_electric", "det_piano", "mus_distorted", "mus_acoustic"))
path2 = viterbi(pool2, leap_w=0.05, big_leap=0.25, chord_w=0.2)
BEST.append(evaluate(path2, "nofold_plus_accomp"))
# sweeps with CQT top1 candidate in source slots
for tag, kw, bp in [
    ("top1w0.25_b0.3", {}, dict(add_top1_w=0.25)),
    ("top1w0.5_b0.3", {}, dict(add_top1_w=0.5)),
    ("top1w0.25_b0.8_sal1.2", {}, dict(add_top1_w=0.25, top_bonus=0.8, sal_w=1.2)),
    ("top1w0.5_b0.8_sal1.2", {}, dict(add_top1_w=0.5, top_bonus=0.8, sal_w=1.2)),
]:
    pool = build_pool(W0, octave=True, max_cand=10, **bp)
    path = viterbi(pool, **kw)
    BEST.append(evaluate(path, tag))
# nofold with increased salience/no top1 candidate
for tag, bp in [("sal1.5_b0.8", dict(top_bonus=0.8, sal_w=1.5)), ("sal2.0_b1.0", dict(top_bonus=1.0, sal_w=2.0))]:
    pool = build_pool(W0, octave=True, max_cand=10, **bp)
    path = viterbi(pool)
    BEST.append(evaluate(path, tag))
# transition / radius sweeps on top1-assisted pool
for tag, bp, vk in [
    ("t1_r5_lw08_bl4", dict(add_top1_w=0.5, top_bonus=0.8, sal_w=1.2, top1_radius=5), dict(leap_w=0.08, big_leap=0.4, chord_w=0.15)),
    ("t1_r7_lw08_bl4", dict(add_top1_w=0.5, top_bonus=0.8, sal_w=1.2, top1_radius=7), dict(leap_w=0.08, big_leap=0.4, chord_w=0.15)),
    ("t1_rNone_lw10_bl5", dict(add_top1_w=0.5, top_bonus=0.8, sal_w=1.2), dict(leap_w=0.10, big_leap=0.5, chord_w=0.15)),
    ("t1_rNone_lw06_bl3", dict(add_top1_w=0.5, top_bonus=0.8, sal_w=1.2), dict(leap_w=0.06, big_leap=0.3, chord_w=0.15)),
    ("t1_w025_rNone_lw08_bl4", dict(add_top1_w=0.25, top_bonus=0.8, sal_w=1.2), dict(leap_w=0.08, big_leap=0.4, chord_w=0.15)),
]:
    pool = build_pool(W0, octave=True, max_cand=10, **bp)
    path = viterbi(pool, **vk)
    BEST.append(evaluate(path, tag))
out = ROOT / "10_总谱工程/audits/melody_v8_experiment.json"
out.write_text(json.dumps(BEST, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", out)
