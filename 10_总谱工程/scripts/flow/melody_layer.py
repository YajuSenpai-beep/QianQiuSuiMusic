"""S3d melody reconstruction for v8 (no octave fold; CQT-audio guided with model candidates).

Inputs:
  - model candidate notes: dettato synth lead / string ensemble, MuScriptor string ensemble,
    MuScriptor-condA synth lead / string ensemble (plus octave variants of each)
  - original audio slot-level CQT salience (cqt_o_max from scripts_content/data/cqt.npz)
  - 07 beat chords for chord-tone prior
Output: monophonic melody notes [(slot_start, slot_end, midi)] in 8th-slot units.
"""
import json, collections
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8  # 0.48332
N_BARS = 72
N_SLOT = N_BARS * 12
N_BEAT = N_BARS * 4
GMIN = {7, 9, 10, 0, 2, 3, 5}

SRC_WEIGHTS = {"dlead": 1.2, "clead": 1.0, "dstr": 0.8, "mstr": 0.9, "cstr": 0.6}


def qidx(t):
    return int(round((t - BAR0) / E8))


def notes_to_slots(notes, min_dur=0.08):
    out = collections.defaultdict(list)
    for on, off, p, v in notes:
        if off - on < min_dur:
            continue
        s = max(0, qidx(on)); e = max(s + 1, qidx(off)); p = int(round(p))
        if s < N_SLOT:
            out[s].append((p, e - s))
    return out


def load_sources(data_dir=None):
    data_dir = Path(data_dir) if data_dir else ROOT / "12_挑刺审查/scripts_content/data"
    det = json.loads((data_dir / "dettato_tracks.json").read_text(encoding="utf-8"))
    mus = json.loads((data_dir / "muscriptor_tracks.json").read_text(encoding="utf-8"))
    cond = json.loads((data_dir / "muscriptor_condA_tracks.json").read_text(encoding="utf-8"))
    srcs = {}
    for t in det:
        if t["name"] == "synth lead": srcs["dlead"] = notes_to_slots(t["notes"])
        if t["name"] == "string ensemble": srcs["dstr"] = notes_to_slots(t["notes"])
    for t in mus:
        if t["name"] == "string ensemble": srcs["mstr"] = notes_to_slots(t["notes"])
    for t in cond:
        if t["name"] == "synth lead": srcs["clead"] = notes_to_slots(t["notes"])
        if t["name"] == "string ensemble": srcs["cstr"] = notes_to_slots(t["notes"])
    return srcs


def rel_top(cqt, s, midi):
    idx = midi - 24
    if not (0 <= idx < 96) or not (0 <= s < N_SLOT):
        return None, None, None
    val = cqt[s, idx]
    denom = cqt[s, 0:36].max() if midi < 55 else cqt[s, 36:72].max()
    rel = float(val / (denom + 1e-9))
    if midi >= 55:
        rank = int(1 + np.sum(cqt[s, 36:72] > val)); top1 = rank == 1
    else:
        rank = None; top1 = None
    return rel, top1, rank


def build_pool(cqt, srcs, weights=None, octave=True, max_cand=10, top_bonus=0.8,
               sal_w=1.2, add_top1_w=0.5, top1_min=60, top1_max=84, top1_radius=None):
    weights = weights or SRC_WEIGHTS
    pool = collections.defaultdict(dict)  # s -> pitch -> {em, dur, src, top1}
    src_only = collections.defaultdict(set)
    for k, sp in srcs.items():
        w = weights.get(k, 0.0)
        for s, lst in sp.items():
            ps = sorted(set(p for p, d in lst))
            if len(ps) > 3:
                ps = sorted(ps)[-3:]
            for p in ps:
                src_only[s].add(p)
                d = max(dd for pp, dd in lst if pp == p)
                for cand in ([p, p - 12, p + 12] if octave else [p]):
                    if not (60 <= cand <= 84):
                        continue
                    rel, top1, rank = rel_top(cqt, s, cand)
                    if rel is None:
                        continue
                    em = w + sal_w * rel + (top_bonus if top1 else 0.0) + 0.08 * min(d, 4)
                    if octave and cand != p:
                        em -= 0.05
                    if cand not in pool[s] or em > pool[s][cand]["em"]:
                        pool[s][cand] = {"em": em, "dur": d, "src": k, "top1": bool(top1)}
    # add CQT top-1 peak of the mid register as audio-only candidate (only in source slots)
    for s in list(pool.keys()):
        if not (0 <= s < N_SLOT):
            continue
        k = int(np.argmax(cqt[s, 36:72])) + 60  # bins 36..71 -> MIDI 60..95
        if not (top1_min <= k <= top1_max):
            continue
        if top1_radius is not None and src_only[s] and min(abs(k - pp) for pp in src_only[s]) > top1_radius:
            continue
        rel, top1, _ = rel_top(cqt, s, k)
        if rel is None:
            continue
        em = add_top1_w + sal_w * rel + top_bonus
        if k not in pool[s] or em > pool[s][k]["em"]:
            pool[s][k] = {"em": em, "dur": 1, "src": "audio_top1", "top1": bool(top1)}
    out = {}
    for s in pool:
        items = sorted(pool[s].items(), key=lambda kv: -kv[1]["em"])[:max_cand]
        out[s] = dict(items)
    return out


def viterbi(pool, beat_chords, leap_w=0.10, big_leap=0.5, chord_w=0.15):
    slots = sorted(pool)
    if not slots:
        return []
    DP, back = {}, {}
    prev_s = None
    for s in slots:
        b = min(N_BEAT - 1, s // 3)
        root = beat_chords[b]["root_pc"]
        ct = {root, (root + 7) % 12, (root + 4) % 12, (root + 3) % 12}
        cur = {}
        for p, info in pool[s].items():
            pc = p % 12
            e = info["em"] + (chord_w if pc in ct else 0.0) + (0.05 if pc in GMIN else -0.5)
            if prev_s is None:
                cur[p] = e; back[(s, p)] = (None, None)
            else:
                bs = -1e9; bp = None
                for pp, sc in DP[prev_s].items():
                    d = abs(p - pp)
                    tr = -leap_w * d - (big_leap if d > 9 else 0.0)
                    if sc + tr > bs:
                        bs = sc + tr; bp = pp
                cur[p] = e + bs; back[(s, p)] = (prev_s, bp)
        DP[s] = cur; prev_s = s
    last = slots[-1]
    p = max(DP[last], key=lambda x: DP[last][x])
    path = []; s = last
    while s is not None:
        path.append((s, p)); ps, pp = back[(s, p)]; s, p = ps, pp
    path = path[::-1]
    return [(s, p, pool[s][p]) for s, p in path]


def extract_melody_v8(cqt=None, beat_chords=None, params=None, verbose=False):
    params = params or {}
    if cqt is None:
        cqt = np.load(ROOT / "12_挑刺审查/scripts_content/data/cqt.npz")["cqt_o_max"].astype(np.float64)
    if beat_chords is None:
        ad = json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))
        beat_chords = ad["beat_chords"]
    srcs = load_sources(params.get("data_dir"))
    pool = build_pool(cqt, srcs,
                      octave=params.get("octave", True),
                      max_cand=params.get("max_cand", 10),
                      top_bonus=params.get("top_bonus", 0.8),
                      sal_w=params.get("sal_w", 1.2),
                      add_top1_w=params.get("add_top1_w", 0.5),
                      top1_radius=params.get("top1_radius", None))
    path = viterbi(pool, beat_chords,
                   leap_w=params.get("leap_w", 0.10),
                   big_leap=params.get("big_leap", 0.5),
                   chord_w=params.get("chord_w", 0.15))
    # Merge consecutive identical-pitch slots into sustained notes unless both are clear
    # source attacks (different source note onsets); keep repeated notes only when source
    # pitch changes back, i.e. keep runs merged.
    merged = []
    for s, p, info in path:
        if merged and merged[-1]["p"] == p and s == merged[-1]["end"]:
            merged[-1]["end"] = s + 1
            merged[-1]["dur"] = max(merged[-1]["dur"], info["dur"])
            merged[-1]["srcs"].add(info["src"])
        else:
            merged.append({"start": s, "end": s + 1, "p": p, "dur": info["dur"],
                           "srcs": {info["src"]}})
    # assign durations: min(source dur, slots until next attack, bar end crossing ok)
    notes = []
    for i, m in enumerate(merged):
        nxt = merged[i + 1]["start"] if i + 1 < len(merged) else N_SLOT
        maxdur = max(1, nxt - m["start"])
        dur = max(1, min(int(m["dur"]), maxdur))
        s0 = m["start"]; e0 = s0 + dur
        # do not span more than N_SLOT
        e0 = min(e0, N_SLOT)
        notes.append((s0, e0, m["p"]))
    # Optional audio-only fallback for bars with no model candidate slots (v10 S3d fill):
    # at each beat start take original CQT mid-register top-1 peak; threshold 0.8 for bars<68,
    # 2.0 for fade (bars 68+). Consecutive same-pitch beats are merged into one sustained note.
    if params.get("audio_fallback", False):
        src_bars = {s // 12 for s in pool}
        mel_bars = {s // 12 for s, e, p in notes}
        missing = sorted(set(range(N_BARS)) - src_bars - mel_bars)
        fb = []
        for bar in missing:
            beats = []
            for bi in range(4):
                s = bar * 12 + bi * 3
                if s >= N_SLOT: continue
                col = cqt[s, 36:72]
                j = int(np.argmax(col)); amp = float(col[j]); midi = 60 + j
                thr = 2.0 if bar >= 68 else 0.8
                if 60 <= midi <= 84 and amp >= thr:
                    beats.append((s, midi))
            if beats:
                cs, cp = beats[0][0], beats[0][1]; pe = cs + 3
                for s, p_ in beats[1:]:
                    if p_ == cp and s == pe:
                        pe = s + 3
                    else:
                        fb.append((cs, pe, cp)); cs, cp, pe = s, p_, s + 3
                fb.append((cs, pe, cp))
        if fb:
            notes.extend(fb); notes.sort()
        if verbose:
            print("  audio_fallback bars:", [(b["start"] // 12, b["p"], b["end"] - b["start"]) for b in [{"start": a, "end": z, "p": p_} for a, z, p_ in fb]])
    if verbose:
        print(f"melody v8: raw_path={len(path)} merged={len(merged)} notes={len(notes)}")
        print("  src mix:", collections.Counter(next(iter(m['srcs'])) for m in merged))
        print("  empty bars:", sorted(set(range(N_BARS)) - {s // 12 for s, _, _ in notes}))
    return notes


if __name__ == "__main__":
    notes = extract_melody_v8(verbose=True)
    print("first 20:", notes[:20])
