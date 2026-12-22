"""Exploration harness for Agent B melody v12.

Metrics use the audit-equivalent CQT (computed from the original FLAC with offset=BAR0,
same recipe as audit_score.py) so top1/mean_rel match the official audit.
"""
import json
import sys
from pathlib import Path

FLOW = Path(__file__).resolve().parents[2] / "10_总谱工程" / "scripts" / "flow"
sys.path.insert(0, str(FLOW))
import numpy as np  # noqa: E402
import melody_layer as M  # noqa: E402
import evidence_cache as EC  # noqa: E402

ROOT = M.ROOT
CACHE_CQT = Path(__file__).resolve().parent / "cqt_audit.npy"


def load_audit_cqt():
    if CACHE_CQT.exists():
        return np.load(CACHE_CQT).astype(np.float64)
    import librosa
    SR = 22050
    y, _ = librosa.load(str(ROOT / "01_Source/塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"),
                        sr=SR, mono=True, offset=EC.BAR0)
    C = np.abs(librosa.cqt(y, sr=SR, hop_length=512, fmin=librosa.note_to_hz("C1"),
                           n_bins=96, bins_per_octave=12))
    fps = SR / 512
    out = np.zeros((EC.N_SLOTS, 96), dtype=np.float32)
    for s in range(EC.N_SLOTS):
        i0 = int(round(s * EC.E8 * fps)); i1 = int(round((s + 1) * EC.E8 * fps))
        i0 = min(max(i0, 0), C.shape[1]); i1 = min(max(i1, 0), C.shape[1])
        if i1 > i0:
            out[s] = C[:, i0:i1].max(1)
    np.save(CACHE_CQT, out)
    return out.astype(np.float64)


audit_cqt = load_audit_cqt()
cached_cqt = np.load(ROOT / "12_挑刺审查/scripts_content/data/cqt.npz")["cqt_o_max"].astype(np.float64)
ad = json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))
beat_chords = ad["beat_chords"]


def load_other_active():
    """Active (part, midi) per slot from non-melody layers (for doubled-same-midi check)."""
    active = [set() for _ in range(864)]
    for role in ("accompaniment", "harmony_bass"):
        p = ROOT / "layers" / f"{role}_v12.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        for n in d["notes"]:
            for k in range(max(0, n["start_e8"]), min(864, n["end_e8"])):
                active[k].add((n["part"], n["midi"]))
    return active


OTHER_ACTIVE = load_other_active()


def metrics(notes, cqt=None, verbose=False):
    cqt = audit_cqt if cqt is None else cqt
    notes = sorted(notes)
    rels = []; top1 = []; lower = []; sub = []; rel_c = []; top_c = []
    for s, e, p in notes:
        idx = p - 24
        if not (0 <= idx < 96) or not (0 <= s < 864):
            continue
        val = float(cqt[s, idx])
        denom = float(cqt[s, 0:36].max() if p < 55 else cqt[s, 36:72].max()) + 1e-9
        rel = val / denom
        rels.append(rel)
        if p >= 55:
            rank = int(1 + np.sum(cqt[s, 36:72] > val))
            top1.append(rank == 1)
        if idx >= 12:
            lo = float(cqt[s, idx - 12])
            lower.append(bool(lo > 1.2 * val and rel < 0.6))
            lowmax = max(float(cqt[s, j]) for j in (idx - 12, idx - 19, idx - 24) if 0 <= j < 96)
            sub.append(bool(val < 0.75 * lowmax))
        else:
            lower.append(False); sub.append(False)
        # cached cqt comparison
        vc = float(cached_cqt[s, idx])
        dc = float(cached_cqt[s, 0:36].max() if p < 55 else cached_cqt[s, 36:72].max()) + 1e-9
        rel_c.append(vc / dc)
        if p >= 55:
            rankc = int(1 + np.sum(cached_cqt[s, 36:72] > vc))
            top_c.append(rankc == 1)
    leaps = [abs(notes[i][2] - notes[i - 1][2]) for i in range(1, len(notes))]
    empty = sorted(set(range(72)) - {s // 12 for s, _, _ in notes})
    sec = {}
    for nm, a, z in EC.SECTIONS:
        sec[nm] = sum(1 for s, _, _ in notes if a <= s // 12 <= z)
    doubled = sum(1 for s, e, p in notes
                  if any(m == p for _, m in OTHER_ACTIVE[min(s, 863)]))
    res = {
        "notes": len(notes),
        "mean_rel": round(float(np.mean(rels)), 3) if rels else None,
        "top1_pct": round(100 * float(np.mean(top1)), 1) if top1 else None,
        "top1_cached_pct": round(100 * float(np.mean(top_c)), 1) if top_c else None,
        "rel_lt_0.25_pct": round(100 * float(np.mean([r < 0.25 for r in rels])), 1) if rels else None,
        "rel_lt_0.15_pct": round(100 * float(np.mean([r < 0.15 for r in rels])), 1) if rels else None,
        "lower_dom_pct": round(100 * float(np.mean(lower)), 1),
        "subharm_pct": round(100 * float(np.mean(sub)), 1),
        "leaps_ge9": int(sum(1 for x in leaps if x >= 9)),
        "max_leap": int(max(leaps)) if leaps else 0,
        "gaps_ge1beat": None,
        "empty_bars": len(empty), "empty_bar_list": empty,
        "doubled_same_midi": doubled,
        "section_counts": sec,
    }
    # gaps >= 1 beat (3 slots)
    gaps = 0
    for i in range(1, len(notes)):
        if notes[i][0] - notes[i - 1][1] >= 3:
            gaps += 1
    res["gaps_ge1beat"] = gaps
    if verbose:
        res["leap_details"] = [
            {"from": notes[i - 1], "to": notes[i], "leap": leaps[i - 1]}
            for i in range(1, len(notes)) if leaps[i - 1] >= 9]
    return res


def viterbi_notes(leap_w=0.10, big_leap=0.5, chord_w=0.15, top_bonus=0.8, sal_w=1.2,
                  add_top1_w=0.5, max_cand=10, top1_radius=None, octave=True):
    srcs = M.load_sources()
    pool = M.build_pool(cached_cqt, srcs, octave=octave, max_cand=max_cand, top_bonus=top_bonus,
                        sal_w=sal_w, add_top1_w=add_top1_w, top1_radius=top1_radius)
    path = M.viterbi(pool, beat_chords, leap_w=leap_w, big_leap=big_leap, chord_w=chord_w)
    merged = []
    for s, p, info in path:
        if merged and merged[-1]["p"] == p and s == merged[-1]["end"]:
            merged[-1]["end"] = s + 1
            merged[-1]["dur"] = max(merged[-1]["dur"], info["dur"])
            merged[-1]["srcs"].add(info["src"])
        else:
            merged.append({"start": s, "end": s + 1, "p": p, "dur": info["dur"], "srcs": {info["src"]}})
    notes = []
    for i, m in enumerate(merged):
        nxt = merged[i + 1]["start"] if i + 1 < len(merged) else 864
        maxdur = max(1, nxt - m["start"])
        dur = max(1, min(int(m["dur"]), maxdur))
        s0 = m["start"]; e0 = min(s0 + dur, 864)
        notes.append((s0, e0, m["p"]))
    return notes, pool, merged


def fallback_v12(notes, pool, cqt=None, smooth=True, smooth_max_leap=7,
                 smooth_min_rel=0.45, smooth_min_rank=3, min_amp=0.8, fade_amp=2.0):
    """Fixed-coverage missing-bar detection + monophonic safety + optional leap-aware pick."""
    cqt = cached_cqt if cqt is None else cqt
    src_bars = {s // 12 for s in pool}
    covered = set()
    for s, e, p in notes:
        for k in range(max(0, s), min(864, e)):
            covered.add(k)
    mel_bars = {k // 12 for k in covered}
    missing = sorted(set(range(72)) - src_bars - mel_bars)
    # occupied slots from existing notes
    occupied = set(covered)
    all_notes = sorted(notes)
    prev_pitch = None
    for s, e, p in all_notes:
        if s < 12 * 72:
            prev_pitch = p  # last starting note before fallback region; updated below per bar
    # pick fallback notes bar by bar, using last actual note before each bar as context
    fb = []
    for bar in missing:
        # context: last existing/fallback note starting before this bar (or overlapping)
        before = [(s, e, p) for s, e, p in all_notes if s < bar * 12]
        last_p = sorted(before)[-1][2] if before else None
        chosen = []  # (s, p, info)
        for bi in range(4):
            s = bar * 12 + bi * 3
            if s >= 864:
                continue
            thr = fade_amp if bar >= 68 else min_amp
            col = cqt[s, 36:72]
            j = int(np.argmax(col)); amp = float(col[j]); midi = 60 + j
            if not (60 <= midi <= 84 and amp >= thr):
                continue
            # candidate list: top1 + alternatives near prev pitch
            pick = midi; pick_info = {"alt": False}
            if smooth and last_p is not None and abs(midi - last_p) >= 9:
                # look for alternatives within smooth_max_leap of last pitch
                best = None
                for cand in range(max(60, last_p - smooth_max_leap), min(84, last_p + smooth_max_leap) + 1):
                    if abs(cand - last_p) > smooth_max_leap:
                        continue
                    if cand == midi:
                        continue
                    val = float(cqt[s, cand - 24])
                    rel = val / (float(col.max()) + 1e-9)
                    rank = int(1 + np.sum(col > val))
                    # avoid doubling with accompaniment
                    if any(m == cand for _, m in OTHER_ACTIVE[s]):
                        continue
                    if rel >= smooth_min_rel and rank <= smooth_min_rank:
                        score = rel
                        if best is None or score > best[0]:
                            best = (score, cand, rel, rank)
                if best is not None:
                    pick = best[1]
                    pick_info = {"alt": True, "orig_top1": midi, "rel": round(best[2], 3),
                                 "rank": best[3], "prev": last_p}
            # monophony safety: skip if occupies any occupied slot
            if any(k in occupied for k in range(s, s + 3)):
                continue
            chosen.append((s, pick, pick_info, amp))
            last_p = pick
        # merge consecutive same-pitch beats into sustained notes
        runs = []
        for s, p, info, amp in chosen:
            if runs and runs[-1]["p"] == p and s == runs[-1]["end"]:
                runs[-1]["end"] = s + 3
                runs[-1]["amps"].append(amp)
            else:
                runs.append({"start": s, "end": s + 3, "p": p, "info": info, "amps": [amp]})
        for r in runs:
            fb.append((r["start"], r["end"], r["p"]))
            for k in range(r["start"], r["end"]):
                occupied.add(k)
    out = sorted(list(notes) + fb)
    # safety: assert monophony + no overlapping same pitch
    return out, fb, missing


def run(**kw):
    fb_kw = {k: kw.pop(k) for k in list(kw) if k.startswith(("smooth", "min_amp", "fade_amp"))}
    notes, pool, merged = viterbi_notes(**kw)
    if kw.get("no_fallback"):
        return notes, [], []
    out, fb, missing = fallback_v12(notes, pool, **fb_kw)
    return out, fb, missing


if __name__ == "__main__":
    v11 = json.loads((ROOT / "layers/melody_v11.json").read_text(encoding="utf-8"))
    n11 = sorted((n["start_e8"], n["end_e8"], n["midi"]) for n in v11["notes"])
    print("v11 audit-cqt metrics:", json.dumps({k: v for k, v in metrics(n11, verbose=True).items()}, ensure_ascii=False))
    n0, pool0, _ = viterbi_notes()
    print("viterbi-only:", json.dumps(metrics(n0), ensure_ascii=False))
    m_fix = metrics(fallback_v12(n0, pool0, smooth=False)[0], verbose=True)
    print("v12 fixed fallback (no smooth):", json.dumps({k: v for k, v in m_fix.items() if k != "leap_details"}, ensure_ascii=False))
    print(" fixed leaps:", json.dumps(m_fix["leap_details"], ensure_ascii=False))
    for smr in (0.4, 0.45, 0.5, 0.55):
        out, fb, missing = fallback_v12(n0, pool0, smooth=True, smooth_min_rel=smr)
        mt = metrics(out, verbose=True)
        print(f"v12 smooth min_rel={smr}:", json.dumps({k: v for k, v in mt.items() if k != "leap_details"}, ensure_ascii=False))
        print("  fb:", fb)
        print("  leaps:", json.dumps(mt["leap_details"], ensure_ascii=False))
