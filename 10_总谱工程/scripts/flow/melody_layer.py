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


# ============================================================================ v12 (Agent B)
# v12 keeps the v8 Viterbi path (same pool/emission/transition defaults) and adds:
#   1) provenance for every note (source/confidence/evidence/flags);
#   2) an audio_fallback fix: only uncovered beat slots in bars without model-candidate
#      slots are filled (v11 judged "missing" by note-start bar only, so sustained notes
#      crossing bar lines got overlapped by fallback notes at bars 42 & 69);
#   3) optional leap-aware selection among fallback CQT candidates (chord/G-min-aware);
#   4) optional reconciliation of a sustained, octave-folded Viterbi note that crosses into
#      a bar whose 4 beats all have the same strong CQT top1 (bar 69: 79 -> 67);
#   5) optional pool-based replacement of a note whose adjacent transition exceeds
#      max_leap_target (bar 53: 62->77->79 -> 62->74->79; max leap 15 -> 12);
#   6) optional avoid_active guard against unisons with the accompaniment/bass layers.
# extract_melody_v8() itself is untouched and still reproduces v8/v10/v11 exactly.

V12_DEFAULTS = {
    "octave": True, "max_cand": 10, "top_bonus": 0.8, "sal_w": 1.2, "add_top1_w": 0.5,
    "top1_radius": None, "leap_w": 0.10, "big_leap": 0.5, "chord_w": 0.15,
    "fallback": True,
    "min_amp": 0.8, "fade_amp": 2.0,
    "smooth_fallback": True, "smooth_max_leap": 7, "smooth_min_rel": 0.45,
    "smooth_max_rank": 8, "smooth_leap_threshold": 9, "smooth_chord_w": 0.25,
    "reconcile_strong_bar": True,
    "max_leap_target": 12,
    "split_covered_empty_bars": True,
    "bar_conflict_mode": "truncate_fill",  # truncate_fill | keep_sustain
}


def _chord_context(beat_chords, slot):
    b = min(N_BEAT - 1, slot // 3)
    root = beat_chords[b]["root_pc"]
    ct = {root, (root + 7) % 12, (root + 4) % 12, (root + 3) % 12}
    return root, ct


def _merge_path_events(path):
    """Merge consecutive identical Viterbi states into events; same rules as extract_melody_v8."""
    merged = []
    for s, p, info in path:
        if merged and merged[-1]["p"] == p and s == merged[-1]["end"]:
            merged[-1]["end"] = s + 1
            merged[-1]["dur"] = max(merged[-1]["dur"], info["dur"])
            merged[-1]["srcs"].add(info["src"])
            merged[-1]["em"] = max(merged[-1]["em"], info["em"])
        else:
            merged.append({"start": s, "end": s + 1, "p": p, "dur": info["dur"],
                           "srcs": {info["src"]}, "em": info["em"]})
    events = []
    for i, m in enumerate(merged):
        nxt = merged[i + 1]["start"] if i + 1 < len(merged) else N_SLOT
        maxdur = max(1, nxt - m["start"])
        dur = max(1, min(int(m["dur"]), maxdur))
        s0 = m["start"]; e0 = min(s0 + dur, N_SLOT)
        events.append({"start": s0, "end": e0, "midi": m["p"], "em": m["em"],
                       "srcs": sorted(m["srcs"]), "origin": "viterbi"})
    return events


def _viterbi_confidence(cqt, slot, midi):
    rel, top1, rank = rel_top(cqt, slot, midi)
    rel = float(rel or 0.0)
    conf = 0.45 + 0.35 * float(bool(top1)) + 0.20 * rel
    return round(min(0.98, max(0.05, conf)), 2), rel, top1, rank


def _viterbi_evidence(cqt, beat_chords, slot, midi, em, srcs, extra=None):
    rel, top1, rank = rel_top(cqt, slot, midi)
    root, ct = _chord_context(beat_chords, slot)
    pc = int(midi) % 12
    ev = [
        f"viterbi_em={em:.2f}",
        f"model_sources={','.join(srcs)}",
        f"cqt_rel={float(rel or 0.0):.2f}",
        f"cqt_rank={rank if rank is not None else 'na'}",
        f"cqt_top1={str(bool(top1)).lower()}",
        f"chord_root_pc={root}",
        f"chord_tone={str(pc in ct).lower()}",
        f"in_g_minor={str(pc in GMIN).lower()}",
    ]
    if extra:
        ev.extend(extra)
    return ev


def _avoid_doubling_viterbi(events, pool, avoid_active, cqt, beat_chords, verbose=False):
    """If a Viterbi note starts on a pitch sounding in another pitched part, try a pool alternative."""
    if not avoid_active:
        return events
    changed = 0
    for ev in events:
        s = ev["start"]
        if ev["midi"] not in avoid_active.get(s, ()):
            continue
        cands = pool.get(s, {})
        best = None
        for q, info in cands.items():
            if q == ev["midi"] or q in avoid_active.get(s, ()):
                continue
            if info["em"] < 0.5 * ev["em"]:
                continue
            rel, _, _ = rel_top(cqt, s, q)
            if float(rel or 0.0) < 0.35:
                continue
            if best is None or info["em"] > best[1]:
                best = (q, info["em"], info["src"], rel)
        if best is not None:
            old = ev["midi"]
            ev["midi"], ev["em"] = int(best[0]), float(best[1])
            ev.setdefault("extra_evidence", []).extend([
                f"doubling_avoided_from={old}",
                f"doubling_alt_em={best[1]:.2f}",
                f"doubling_alt_source={best[2]}",
            ])
            ev.setdefault("flags", []).append("doubling_avoided")
            changed += 1
        else:
            ev.setdefault("flags", []).append("doubling_unresolved")
    if verbose:
        print(f"  v12 avoid_doubling: changed={changed}")
    return events


def _span_gap_cached(cqt, start, end, orig_p, alt_p):
    """Total relative-CQT loss over an event's span when replacing orig_p by alt_p (lower is better)."""
    gap = 0.0
    for s in range(start, min(end, N_SLOT)):
        col = cqt[s, 36:72]
        cmax = float(col.max()) + 1e-9
        gap += (float(cqt[s, 36 + (orig_p - 60)]) - float(cqt[s, 36 + (alt_p - 60)])) / cmax
    return float(gap)


def _leap_smooth_viterbi(events, pool, max_leap_target, cqt, beat_chords, avoid_active=None, verbose=False):
    """Replace Viterbi notes creating >max_leap_target transitions.

    For every problematic note, find the best pool alternative (same start slot, em >= 50% of the
    original, cached rel >= 0.35, no unison with accompaniment across the note's span) that keeps
    BOTH adjacent transitions within max_leap_target. Among all single-note corrections, apply the
    one with the smallest mean CQT loss over the whole span (so a brief high note is adjusted
    instead of a well-supported run).
    """
    if max_leap_target is None:
        return events
    events = sorted(events, key=lambda e: e["start"])
    changed = []
    for _pass in range(4):
        proposals = []
        for i, ev in enumerate(events):
            prev_p = events[i - 1]["midi"] if i > 0 else None
            next_p = events[i + 1]["midi"] if i + 1 < len(events) else None
            bad = ((prev_p is not None and abs(ev["midi"] - prev_p) > max_leap_target) or
                   (next_p is not None and abs(ev["midi"] - next_p) > max_leap_target))
            if not bad:
                continue
            s = ev["start"]
            for q, info in pool.get(s, {}).items():
                if q == ev["midi"]:
                    continue
                if prev_p is not None and abs(q - prev_p) > max_leap_target:
                    continue
                if next_p is not None and abs(q - next_p) > max_leap_target:
                    continue
                if info["em"] < 0.5 * ev["em"]:
                    continue
                rel, _, _ = rel_top(cqt, s, q)
                if float(rel or 0.0) < 0.35:
                    continue
                if avoid_active and any(q in avoid_active.get(k, ()) for k in range(ev["start"], ev["end"])):
                    continue
                gap = _span_gap_cached(cqt, ev["start"], ev["end"], ev["midi"], q)
                proposals.append((gap, -info["em"], i, ev, q, info, prev_p, next_p))
        if not proposals:
            break
        proposals.sort(key=lambda x: (x[0], x[1]))
        gap, _, i, ev, q, info, prev_p, next_p = proposals[0]
        old = ev["midi"]
        ev["midi"], ev["em"] = int(q), float(info["em"])
        ev.setdefault("extra_evidence", []).extend([
            f"leap_smoothed_from={old}",
            f"leap_context=prev:{prev_p},next:{next_p}",
            f"leap_smoothed_alt_em={info['em']:.2f}",
            f"leap_smoothed_alt_source={info['src']}",
            f"leap_smoothed_span_cqt_loss={gap:.2f}",
        ])
        ev.setdefault("flags", []).append("leap_smoothed")
        changed.append({"slot": ev["start"], "bar": ev["start"] // 12, "from": old, "to": int(q),
                        "prev": prev_p, "next": next_p, "span_cqt_loss": round(gap, 2)})
    if verbose:
        print("  v12 leap_smooth:", changed)
    return events


def _split_empty_bars_covered_by_sustain(events, verbose=False):
    """If a bar has no attack but is covered by a note crossing from an earlier bar, split that
    note at the bar line so the downbeat is articulated (keeps empty-bar count and density)."""
    events = sorted(events, key=lambda e: (e["start"], e["end"]))
    splits = []
    for bar in range(N_BARS):
        b0, b1 = bar * 12, (bar + 1) * 12
        if any(b0 <= e["start"] < b1 for e in events):
            continue
        crossing = [e for e in events if e["start"] < b0 < e["end"]]
        if not crossing:
            continue
        e = crossing[0]
        if b0 - e["start"] < 1 or e["end"] - b0 < 1:
            continue
        first = dict(e)
        second = dict(e)
        first["end"] = b0
        second["start"] = b0
        ev_note = f"bar_boundary_split_for_downbeat_attack={bar}"
        first["evidence"] = list(e.get("evidence", [])) + [ev_note]
        second["evidence"] = list(e.get("evidence", [])) + [ev_note]
        first["flags"] = list(dict.fromkeys(list(e.get("flags", [])) + ["bar_boundary_split"]))
        second["flags"] = list(dict.fromkeys(list(e.get("flags", [])) + ["bar_boundary_split"]))
        events.remove(e)
        events.extend([first, second])
        events.sort(key=lambda x: (x["start"], x["end"]))
        splits.append({"bar": bar, "start": e["start"], "end": e["end"], "midi": e["midi"]})
    if verbose and splits:
        print("  v12 bar-boundary splits:", splits)
    return events, splits


def _fallback_confidence(rel, rank, amp, is_alt):
    if is_alt:
        return 0.55 if rel >= 0.60 else 0.50
    if rank == 1:
        return 0.80 if amp >= 1.0 else 0.70
    return 0.60 if rel >= 0.85 else 0.55


def _audio_fallback_v12(cqt, beat_chords, events, pool, params, avoid_active=None, verbose=False):
    """Coverage-aware audio fallback (v12).

    Only bars with NO model-candidate slot are considered. Within such a bar:
      - strong-consistent-bar reconciliation (optional): if all 4 beats share the same CQT top1
        pitch q with amp >= thr and a sustained Viterbi note crossing into the bar has a different
        pitch, that note is replaced by q (split at the bar line so the downbeat attack is kept);
      - otherwise only beat starts NOT already covered by an existing note are candidates
        (this is what removes the v11 bar42/bar69 same-pitch and monophonic overlaps);
      - optional leap-aware selection: when top1 makes a >= smooth_leap_threshold leap from the
        previous chosen pitch, evaluate nearby CQT peaks (rank/rel constrained, chord-tone and
        G-minor aware, no unisons) and keep the best-scoring one.
    Every note carries source/confidence/evidence/flags.
    """
    src_bars = {s // 12 for s in pool}
    events = sorted(events, key=lambda e: e["start"])
    covered = set()
    for e in events:
        for k in range(e["start"], e["end"]):
            covered.add(k)

    smooth_chord_w = params.get("smooth_chord_w", 0.25)
    score_smooth = lambda rel, ct, gmin, dist, rank: (rel + smooth_chord_w * ct + 0.05 * gmin
                                                      - 0.08 * dist - 0.04 * (rank - 1))
    fb_events = []
    reconciled = []
    missing_bars = sorted(set(range(N_BARS)) - src_bars)

    for bar in missing_bars:
        bar0, bar1 = bar * 12, (bar + 1) * 12
        thr = params["fade_amp"] if bar >= 68 else params["min_amp"]
        # --- strong-consistent-bar reconciliation against a crossing sustained Viterbi note
        if params.get("reconcile_strong_bar", False):
            tops = []
            for bi in range(4):
                s = bar0 + bi * 3
                col = cqt[s, 36:72]
                j = int(np.argmax(col))
                tops.append((60 + j, float(col[j])))
            if all(t[0] == tops[0][0] and t[1] >= thr for t in tops) and 60 <= tops[0][0] <= 84:
                q = tops[0][0]
                crossing = [e for e in events if e["start"] < bar0 < e["end"] and e["midi"] != q]
                if crossing:
                    e = crossing[0]
                    # require q to be the top1 at the note's own start slot too (where the fold happened)
                    rel_q, top1_q, rank_q = rel_top(cqt, e["start"], q)
                    if top1_q:
                        old_p, old_start, old_end = e["midi"], e["start"], e["end"]
                        new_end = max(old_end, bar1)
                        pieces = []
                        if old_start < bar0:
                            pieces.append({"start": old_start, "end": bar0, "midi": q})
                            pieces.append({"start": bar0, "end": new_end, "midi": q})
                        else:
                            pieces.append({"start": old_start, "end": new_end, "midi": q})
                        pool_txt = ",".join(f"{pp}:{vv['em']:.2f}"
                                            for pp, vv in sorted(pool.get(old_start, {}).items()))
                        base_ev = [
                            f"reconciled_from_viterbi_midi={old_p}",
                            f"reconcile_rule=4_beats_same_cqt_top1_amp>={thr}",
                            f"pool_candidates_at_start={pool_txt}",
                        ]
                        for piece in pieces:
                            sp = piece["start"]
                            rel, top1, rank = rel_top(cqt, sp, q)
                            root, ct = _chord_context(beat_chords, sp)
                            ev = [
                                f"cqt_rel={float(rel or 0.0):.2f}",
                                f"cqt_rank={rank if rank is not None else 'na'}",
                                f"cqt_top1={str(bool(top1)).lower()}",
                                f"cqt_amp={float(cqt[sp, 36 + (q - 60)]):.2f}",
                                f"threshold={thr}",
                                f"chord_root_pc={root}",
                                f"chord_tone={str(q % 12 in ct).lower()}",
                                f"model_sources={','.join(e['srcs'])}",
                            ] + base_ev
                            fb_events.append({
                                "start": piece["start"], "end": piece["end"], "midi": q,
                                "origin": "fallback_reconcile",
                                "source": "audio_fallback_v12_reconcile",
                                "confidence": 0.85,
                                "evidence": ev,
                                "flags": ["audio_fallback", "v12_reconciled"] + list(e.get("flags") or []),
                            })
                        # remove the crossing Viterbi note; its slots are now served by fb_events
                        events.remove(e)
                        reconciled.append({"bar": bar, "from": old_p, "to": q,
                                           "range": [old_start, new_end], "split_at": bar0})
                        for k in range(old_start, new_end):
                            covered.add(k)
                        continue
        # --- cross-bar conflict: sustained note crossing into this bar vs CQT top1 beats
        if params.get("bar_conflict_mode", "truncate_fill") == "truncate_fill":
            changed_cross = False
            for e in sorted([x for x in events if x["start"] < bar0 < x["end"]], key=lambda x: x["start"]):
                diff_beats = 0
                for bi in range(4):
                    s = bar0 + bi * 3
                    j = int(np.argmax(cqt[s, 36:72]))
                    if 60 + j != e["midi"]:
                        diff_beats += 1
                if diff_beats >= 2:
                    old_end = e["end"]
                    e["end"] = bar0
                    e.setdefault("extra_evidence", []).append(
                        f"cross_bar_truncated_at_bar={bar};old_end={old_end};top1_beats_differ={diff_beats}/4")
                    e.setdefault("flags", []).append("cross_bar_truncated")
                    for k in range(bar0, old_end):
                        covered.discard(k)
                    changed_cross = True
            if changed_cross:
                # recompute coverage from remaining notes to be safe
                covered = set()
                for e in events + fb_events:
                    for k in range(e["start"], e["end"]):
                        covered.add(k)
        # --- beat-level fallback on uncovered beat starts only
        beats = []
        prior = sorted([ev for ev in events if ev["start"] < bar0] +
                       [ev for ev in fb_events if ev["start"] < bar0], key=lambda ev: ev["start"])
        prev_p = prior[-1]["midi"] if prior else None
        for bi in range(4):
            s = bar0 + bi * 3
            if s >= N_SLOT:
                continue
            if any(k in covered for k in range(s, min(s + 3, N_SLOT))):
                continue  # monophonic safety / sustained-note coverage
            col = cqt[s, 36:72]
            j = int(np.argmax(col)); amp = float(col[j]); midi = 60 + j
            if not (60 <= midi <= 84 and amp >= thr):
                continue
            root, ct = _chord_context(beat_chords, s)
            chosen, chosen_info = midi, {"alt": False, "top1": midi, "amp": amp,
                                         "rel": 1.0, "rank": 1, "is_top1": True}
            if params.get("smooth_fallback", False) and prev_p is not None and \
                    abs(midi - prev_p) >= params["smooth_leap_threshold"]:
                # only bridge notes trapped between TWO big leaps are smoothed; a single-sided
                # jump keeps the CQT top1 (preserves faithful fallback evidence, e.g. bar42 513=60)
                if s + 3 < N_SLOT and not any(k in covered for k in range(s + 3, min(s + 6, N_SLOT))):
                    nxt_col = cqt[s + 3, 36:72]
                    next_ref = 60 + int(np.argmax(nxt_col))
                else:
                    nxt_ev = sorted([ev for ev in events if ev["start"] > s], key=lambda ev: ev["start"])
                    next_ref = nxt_ev[0]["midi"] if nxt_ev else None
                do_smooth = (next_ref is not None and
                             abs(midi - next_ref) >= params["smooth_leap_threshold"])
            else:
                do_smooth = False
            if do_smooth:
                cmax = float(col.max()) + 1e-9
                nxt_existing = sorted([ev for ev in events if ev["start"] > s], key=lambda ev: ev["start"])
                next_p = nxt_existing[0]["midi"] if nxt_existing else None
                best = None
                lo = max(60, prev_p - params["smooth_max_leap"])
                hi = min(84, prev_p + params["smooth_max_leap"])
                for q in range(lo, hi + 1):
                    if q == midi:
                        continue
                    if avoid_active and q in avoid_active.get(s, ()):
                        continue
                    val = float(col[q - 60])
                    rel_q = val / cmax
                    rank_q = int(1 + np.sum(col > val))
                    if rel_q < params["smooth_min_rel"] or rank_q > params["smooth_max_rank"]:
                        continue
                    if val < 0.5 * thr:
                        continue
                    sc = score_smooth(rel_q, q % 12 in ct, q % 12 in GMIN, abs(q - prev_p), rank_q)
                    if next_p is not None and abs(q - next_p) >= params["smooth_leap_threshold"]:
                        sc -= 0.5
                    if best is None or sc > best[0]:
                        best = (sc, q, rel_q, rank_q, val)
                if best is not None:
                    chosen, chosen_info = best[1], {"alt": True, "top1": midi, "amp": best[4],
                                                     "rel": best[2], "rank": best[3], "is_top1": False,
                                                     "prev": prev_p, "next_ref": next_ref,
                                                     "score": round(best[0], 3)}
            beats.append((s, chosen, chosen_info))
            prev_p = chosen
        # merge consecutive same-pitch beats into sustained fallback notes
        runs = []
        for s, p_, info in beats:
            if runs and runs[-1]["midi"] == p_ and s == runs[-1]["end"]:
                runs[-1]["end"] = s + 3
                runs[-1]["beats"].append((s, p_, info))
            else:
                runs.append({"start": s, "end": s + 3, "midi": p_, "beats": [(s, p_, info)]})
        for r in runs:
            first_s = r["start"]
            rel, top1, rank = rel_top(cqt, first_s, r["midi"])
            amp = float(cqt[first_s, 36 + (r["midi"] - 60)])
            root, ct = _chord_context(beat_chords, first_s)
            note_infos = [b[2] for b in r["beats"]]
            has_alt = any(inf.get("alt") for inf in note_infos)
            conf = float(np.mean([_fallback_confidence(inf["rel"], inf["rank"], inf["amp"], inf.get("alt", False))
                                  for inf in note_infos]))
            ev = [
                f"bar={bar}",
                "bar_has_no_model_candidates",
                f"cqt_rel={float(rel or 0.0):.2f}",
                f"cqt_rank={rank if rank is not None else 'na'}",
                f"cqt_top1={str(bool(top1)).lower()}",
                f"cqt_amp={amp:.2f}",
                f"threshold={thr}",
                f"chord_root_pc={root}",
                f"chord_tone={str(r['midi'] % 12 in ct).lower()}",
                "uncovered_beat_slots=" + ",".join(str(b[0]) for b in r["beats"]),
            ]
            if has_alt:
                for s_, p_, inf in r["beats"]:
                    if inf.get("alt"):
                        ev.append(f"slot{s_}_top1_was={inf['top1']};chosen={p_}(rel={inf['rel']:.2f},rank={inf['rank']})")
                        ev.append(f"slot{s_}_prev_midi={inf['prev']};next_ref={inf.get('next_ref')};smooth_score={inf['score']}")
            fb_events.append({
                "start": r["start"], "end": r["end"], "midi": r["midi"], "origin": "fallback",
                "source": "audio_fallback_v12",
                "confidence": round(min(0.90, conf), 2),
                "evidence": ev,
                "flags": ["audio_fallback"] + (["fallback_leap_smoothed"] if has_alt else []),
            })
            for k in range(r["start"], r["end"]):
                covered.add(k)
    if verbose:
        print(f"  v12 fallback: bars={missing_bars} notes={[(e['start'], e['end'], e['midi']) for e in fb_events]} "
              f"reconciled={reconciled}")
    return events, fb_events, missing_bars, reconciled


def extract_melody_v12(cqt=None, beat_chords=None, params=None, verbose=False, avoid_active=None):
    """Extract Lead Melody with v12 fixes/provenance.

    Returns a list of dicts:
      {start_e8, end_e8, midi, source, confidence, evidence, flags, origin}
    Caller turns these into contract NoteEvent dicts. `avoid_active` is an optional mapping
    slot -> iterable of MIDI pitches in other pitched parts (used to avoid unisons).
    """
    p = dict(V12_DEFAULTS)
    if params:
        p.update(params)
    if cqt is None:
        cqt = np.load(ROOT / "12_挑刺审查/scripts_content/data/cqt.npz")["cqt_o_max"].astype(np.float64)
    if beat_chords is None:
        ad = json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))
        beat_chords = ad["beat_chords"]
    srcs = load_sources(p.get("data_dir"))
    pool = build_pool(cqt, srcs, octave=p.get("octave", True), max_cand=p.get("max_cand", 10),
                      top_bonus=p.get("top_bonus", 0.8), sal_w=p.get("sal_w", 1.2),
                      add_top1_w=p.get("add_top1_w", 0.5), top1_radius=p.get("top1_radius", None))
    path = viterbi(pool, beat_chords, leap_w=p.get("leap_w", 0.10), big_leap=p.get("big_leap", 0.5),
                   chord_w=p.get("chord_w", 0.15))
    events = _merge_path_events(path)
    events = _avoid_doubling_viterbi(events, pool, avoid_active, cqt, beat_chords, verbose=verbose)
    events = _leap_smooth_viterbi(events, pool, p.get("max_leap_target"), cqt, beat_chords,
                                  avoid_active=avoid_active, verbose=verbose)
    fb_events = []
    missing_bars, reconciled = [], []
    if p.get("fallback", True):
        events, fb_events, missing_bars, reconciled = _audio_fallback_v12(
            cqt, beat_chords, events, pool, p, avoid_active=avoid_active, verbose=verbose)
    # finalize Viterbi provenance (after fallback so cross-bar truncation notes are included)
    for ev in events:
        s = ev["start"]
        conf, rel, top1, rank = _viterbi_confidence(cqt, s, ev["midi"])
        if any(f in ev.get("flags", []) for f in ("leap_smoothed", "doubling_avoided", "cross_bar_truncated")):
            conf = round(min(conf, 0.65), 2)
        ev["source"] = "viterbi_v12:" + "+".join(ev["srcs"])
        ev["confidence"] = conf
        ev["evidence"] = _viterbi_evidence(cqt, beat_chords, s, ev["midi"], ev["em"], ev["srcs"],
                                           ev.get("extra_evidence"))
        ev["flags"] = list(dict.fromkeys(ev.get("flags", [])))
    base_notes = sorted(events + fb_events, key=lambda e: (e["start"], e["end"]))
    if p.get("split_covered_empty_bars", True):
        combined, bar_splits = _split_empty_bars_covered_by_sustain(base_notes, verbose=verbose)
    else:
        combined, bar_splits = base_notes, []
    notes = sorted(combined, key=lambda e: (e["start"], e["end"], e["midi"]))
    # strict monophony / no-overlap assertion (v12 contract requirement)
    last_end = -1
    for n in notes:
        if n["start"] < last_end:
            raise ValueError(f"v12 melody overlap: [{n['start']},{n['end']}) after end {last_end}")
        last_end = max(last_end, n["end"])
    out = []
    for n in notes:
        rel, top1, rank = rel_top(cqt, n["start"], n["midi"])
        out.append({
            "start_e8": int(n["start"]), "end_e8": int(n["end"]), "midi": int(n["midi"]),
            "source": n.get("source", "viterbi_v12"),
            "confidence": float(n.get("confidence", 0.5)),
            "evidence": list(n.get("evidence", [])),
            "flags": list(n.get("flags", [])),
            "origin": n.get("origin", "viterbi"),
            "cqt_rel": None if rel is None else round(float(rel), 3),
            "cqt_cached_rank": rank,
            "cqt_cached_top1": bool(top1) if top1 is not None else None,
        })
    if verbose:
        print(f"melody v12: notes={len(out)} viterbi={len(events)} fallback={len(fb_events)} "
              f"missing_bars={missing_bars} reconciled={reconciled}")
    return out


def v12_notes_to_tuples(notes):
    return [(int(n["start_e8"]), int(n["end_e8"]), int(n["midi"])) for n in notes]


if __name__ == "__main__":
    notes = extract_melody_v8(verbose=True)
    print("first 20:", notes[:20])
