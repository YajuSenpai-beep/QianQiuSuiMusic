#!/usr/bin/env python3
"""Build SILVER (not ground-truth) annotations for 千秋岁 A bars 9-16 and E bars 52-59.

Silver = deterministic multi-evidence consensus from read-only evidence caches:
  - model tracks: dettato / MuScriptor / MuScriptor-condA / 07 MIDI (via evidence_cache)
  - original-audio slot CQT (cqt_o_max), beat chroma, Demucs stem features
  - legacy 07 beat-chord guesses (07_成品/分析数据.json via evidence_cache)
  - 07 analysis melody notes (analysis_mel_harm_red.json)

It NEVER reads the v11 MusicXML or layers/*.json, so evaluating a score against silver is
not circular. Every label carries: source, confidence, evidence[], provenance[], label="silver",
flags[] and review (true when evidence conflicts / support is weak / audio support is low).
Low-confidence or conflicting items are also listed in golden/review_list.{json,md} for human
listening checks. Human corrections live in golden/human/*.json and override silver per bar
(see golden/README.md).

Run with:  D:\\Python\\python.exe golden/build_silver.py
"""
import collections
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "10_总谱工程" / "scripts" / "flow"))
import evidence_cache as EC  # noqa: E402

E8 = EC.E8
BAR0 = EC.BAR0
N_SLOT = EC.N_SLOTS
PCN = EC.PCN
LABEL = "silver"
RANGES = [("A", 9, 16), ("E", 52, 59)]

# Canonical GM drum map (same families as scripts/flow/drum_layer.py CANON)
CANON = {35: 36, 36: 36, 38: 38, 39: 38, 40: 38,
         42: 42, 44: 42, 46: 46,
         41: 41, 43: 43, 45: 45, 47: 47, 48: 48, 50: 50,
         49: 49, 57: 49, 51: 51, 52: 51, 53: 51, 59: 51,
         54: 54, 55: 54}
FAMILY = {}
for k in (35, 36): FAMILY[k] = "kick"
for k in (38, 39, 40): FAMILY[k] = "snare"
for k in (42, 44, 46): FAMILY[k] = "hat"
for k in (41, 43, 45, 47, 48, 50): FAMILY[k] = "tom"
for k in (49, 57): FAMILY[k] = "crash"
for k in (51, 52, 53, 59): FAMILY[k] = "ride"
for k in (54, 55): FAMILY[k] = "tamb"

CHORD_TEMPLATES = {
    "maj": [0, 4, 7],
    "min": [0, 3, 7],
    "5": [0, 7],
    "dim": [0, 3, 6],
}


# ------------------------------------------------------------------ generic helpers
def qidx(t):
    return int(round((float(t) - BAR0) / E8))


def t_of_slot(slot):
    return round(BAR0 + slot * E8, 3)


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def r3(x):
    return None if x is None else round(float(x), 3)


def find_track(tracks, name, drum=False):
    for tr in tracks:
        if (tr.get("name") or "").lower() == name.lower():
            return tr
    return None


def track_slots(notes, top_voice=False):
    """Convert model [[on_s, off_s, midi, vel], ...] to slot maps.

    Returns (sounding, onsets):
      sounding: slot -> set(midi)  (if top_voice: slot -> {max midi})
      onsets:   slot -> set(midi) of notes whose quantised onset is this slot
    """
    sounding = collections.defaultdict(set)
    onsets = collections.defaultdict(set)
    for n in notes:
        s = qidx(n[0])
        e = max(s + 1, qidx(n[1]))
        p = int(round(float(n[2])))
        if not (0 <= s < N_SLOT):
            continue
        e = min(e, N_SLOT)
        onsets[s].add(p)
        for k in range(s, e):
            sounding[k].add(p)
    if top_voice:
        for k in list(sounding):
            sounding[k] = {max(sounding[k])}
    return sounding, onsets


def analysis_melody_slots():
    """07 analysis melody notes (analysis_mel_harm_red.json -> melody.notes)."""
    d = EC.load_json("analysis_mel_harm_red.json")
    sounding = collections.defaultdict(set)
    onsets = collections.defaultdict(set)
    for n in d["melody"]["notes"]:
        s = int(n["slot"])
        e = max(s + 1, s + int(n.get("dur8", 1)))
        p = int(n["pitch"])
        if not (0 <= s < N_SLOT):
            continue
        onsets[s].add(p)
        for k in range(s, min(e, N_SLOT)):
            sounding[k].add(p)
    return sounding, onsets


# ------------------------------------------------------------------ CQT support (original audio)
_EC_CQT = None


def cqt_support(slot, midi):
    """Relative CQT support and 1-based rank in the pitch's own register.

    midi < 60 (C4) uses the low register bins 0..35 (C1..B3); midi >= 60 uses the mid register
    bins 36..71 (C4..B5).  (audit_score uses boundary 55; we use the register boundary 60 so
    midi 55-59 is not compared against a window that does not contain it.)
    """
    global _EC_CQT
    if _EC_CQT is None:
        _EC_CQT = EC.cqt()
    idx = int(midi) - 24
    if not (0 <= idx < 96) or not (0 <= slot < N_SLOT):
        return None, None
    C = _EC_CQT
    val = float(C[slot, idx])
    if midi < 48:
        win = C[slot, 0:24]          # C1..B2 bass register
    elif midi < 60:
        win = C[slot, 24:48]         # C3..B4 pluck/guitar register (excludes sub-bass)
    else:
        win = C[slot, 36:72]         # C4..B5 lead register
    denom = float(win.max()) + 1e-9
    rel = val / denom
    rank = int(1 + np.sum(win > val))
    return round(rel, 3), rank


def mid_cqt_top1(slot):
    C = EC.cqt()
    j = int(np.argmax(C[slot, 36:72]))
    return 60 + j, round(float(C[slot, 36 + j] / (C[slot, 36:72].max() + 1e-9)), 3)


# ------------------------------------------------------------------ melody
LEAD_SOURCES = [
    ("midi07_lead", "midi07", "Lead Melody", 1.0, False),
    ("dettato_synth_lead", "dettato", "synth lead", 0.9, False),
    ("condA_synth_lead", "muscriptor_condA", "synth lead", 0.7, False),
    ("dettato_string_ens", "dettato", "string ensemble", 0.6, True),
    ("muscriptor_string_ens", "muscriptor", "string ensemble", 0.5, True),
    ("condA_string_ens", "muscriptor_condA", "string ensemble", 0.4, True),
]
BRIDGE_TRACKS = [  # ensemble/other tracks (NOT the lead tracks above, NOT bass/drums)
    ("dettato", "electric guitar", True), ("dettato", "piano", True), ("dettato", "banjo", True),
    ("muscriptor", "distorted electric guitar", True), ("muscriptor", "acoustic piano", True),
    ("muscriptor_condA", "distorted electric guitar", True), ("muscriptor_condA", "acoustic piano", True),
    ("midi07", "Strings", True), ("midi07", "Piano", True), ("midi07", "Guitar", True),
    ("midi07", "Banjo/Pluck", True),
]


def build_lead_sources():
    cache = {}
    out = []
    for name, model, track, weight, top in LEAD_SOURCES:
        if model not in cache:
            cache[model] = EC.model_tracks(model)
        tr = find_track(cache[model], track)
        if tr is None:
            continue
        sounding, onsets = track_slots(tr["notes"], top_voice=top)
        out.append({"name": name, "weight": weight, "sounding": sounding, "onsets": onsets})
    # 07 analysis melody
    snd, ons = analysis_melody_slots()
    out.append({"name": "07_analysis_melody", "weight": 0.7, "sounding": snd, "onsets": ons})
    # bridge tracks
    bridge = []
    for model, track, top in BRIDGE_TRACKS:
        if model not in cache:
            cache[model] = EC.model_tracks(model)
        tr = find_track(cache[model], track)
        if tr is None:
            continue
        sounding, onsets = track_slots(tr["notes"], top_voice=top)
        bridge.append({"name": f"{model}:{track}", "sounding": sounding, "onsets": onsets})
    return out, bridge


def concat_sources(sources, bridge, start_slot, end_slot):
    """Pre-compute per-slot pitch votes and onset counts within [start_slot, end_slot)."""
    slot_info = {}
    onset_counts = collections.defaultdict(lambda: collections.defaultdict(float))
    for s in range(start_slot, end_slot):
        votes = collections.defaultdict(lambda: {"weight": 0.0, "lead": [], "bridge": []})
        # lead sources
        for src in sources:
            for p in src["sounding"].get(s, ()):
                votes[int(p)]["weight"] += src["weight"]
                votes[int(p)]["lead"].append(src["name"])
        # ensemble bridge: >=3 independent "other" tracks agree + audio support
        bridge_hits = collections.defaultdict(list)
        for b in bridge:
            for p in b["sounding"].get(s, ()):
                bridge_hits[int(p)].append(b["name"])
        for p, tracks in bridge_hits.items():
            if len(tracks) >= 3:
                rel, _ = cqt_support(s, p)
                if rel is not None and rel >= 0.25:
                    votes[p]["weight"] += min(1.0, 0.22 * len(tracks))
                    votes[p]["bridge"] = sorted(tracks)
        if not votes:
            continue
        scored = []
        for p, v in votes.items():
            rel, rank = cqt_support(s, p)
            score = v["weight"] + 0.35 * min(rel or 0.0, 1.2) + (0.15 if rank == 1 else 0.0)
            scored.append((score, p, rel, rank, v))
        scored.sort(key=lambda x: (-x[0], -(x[2] or 0), -x[1]))
        score, p, rel, rank, v = scored[0]
        second = scored[1] if len(scored) > 1 else None
        total_w = sum(x[4]["weight"] for x in scored)
        groups = len(v["lead"]) + (1 if v["bridge"] else 0)
        support_frac = v["weight"] / (total_w + 1e-9)
        lead_n = len(v["lead"])
        conf = (0.12
                + 0.22 * min(1.0, v["weight"] / 2.5)
                + 0.16 * support_frac * min(1.0, total_w / 1.5)
                + 0.20 * min(1.0, rel or 0.0)
                + (0.10 if rank == 1 else 0.0)
                + 0.10 * min(1.0, groups / 3.0)
                + (0.05 if len(v["bridge"]) >= 2 else 0.0))
        conf = round(clamp(conf, 0.05, 0.97), 3)
        reasons = []
        if groups < 2 or v["weight"] < 0.9:
            reasons.append("low_support")
        if second is not None:
            s_score, s_p, s_rel, s_rank, s_v = second
            s_groups = len(s_v["lead"]) + (1 if s_v["bridge"] else 0)
            if s_score >= 0.60 * score and (s_groups >= 2 or s_v["weight"] >= 0.8):
                reasons.append("conflict")
        if rel is None or rel < 0.30:
            reasons.append("low_cqt")
        if lead_n == 0 and v["bridge"]:
            reasons.append("ensemble_only")
        flags = []
        if lead_n == 0 and v["bridge"]:
            flags.append("ensemble_consensus")
        if v["bridge"]:
            flags.append("bridge_used")
        mt, _ = mid_cqt_top1(s)
        if p < 60 and mt == p + 12:
            flags.append("cqt_mid_peak_is_octave")
        elif p >= 60 and mt == p - 12:
            flags.append("cqt_mid_peak_is_lower_octave")
            reasons.append("octave_ambiguity")
        ev = [
            f"vote_weight={round(v['weight'], 2)}/{round(total_w, 2)}",
            f"support_frac={round(support_frac, 2)}",
            f"lead_sources={lead_n}",
            f"bridge_tracks={len(v['bridge'])}",
        ]
        if rel is not None:
            ev.append(f"cqt_rel={rel} (rank {rank}, own register)")
        ev.append(f"cqt_mid_top1={mt}")
        if second is not None:
            ev.append(f"runner_up=midi {second[1]} (weight {round(second[4]['weight'], 2)})")
        slot_info[s] = {
            "pitch": p, "confidence": conf, "flags": flags, "review_reasons": reasons,
            "review": bool(reasons), "evidence": ev,
            "provenance": sorted(set(v["lead"])) + [f"bridge:{t}" for t in v["bridge"]],
            "vote_weight": round(v["weight"], 2),
        }
        # onset counts for chosen pitch only from sources that voted for it
        for src in sources:
            if src["name"] in v["lead"] and p in src["onsets"].get(s, ()):
                onset_counts[s][p] += 1.0
        for tname in v["bridge"]:
            for b in bridge:
                if b["name"] == tname and p in b["onsets"].get(s, ()):
                    onset_counts[s][p] += 1.0
    return slot_info, onset_counts


# ------------------------------------------------------------------ bass
BASS_SOURCES = [
    ("dettato_synth_bass", "dettato", "synth bass", 1.0),
    ("midi07_bass", "midi07", "Bass", 1.0),
    ("muscriptor_bass", "muscriptor", "electric bass", 0.8),
    ("condA_bass", "muscriptor_condA", "electric bass", 0.8),
]


def cqt_low_support(slot, midi):
    C = EC.cqt()
    idx = int(midi) - 24
    if not (0 <= idx < 36) or not (0 <= slot < N_SLOT):
        return None, None
    win = C[slot, 0:36]
    val = float(C[slot, idx])
    rel = val / (float(win.max()) + 1e-9)
    rank = int(1 + np.sum(win > val))
    return round(rel, 3), rank


def load_bass_sources():
    cache = {}
    out = []
    for name, model, track, weight in BASS_SOURCES:
        if model not in cache:
            cache[model] = EC.model_tracks(model)
        tr = find_track(cache[model], track)
        if tr is None:
            continue
        sounding, onsets = track_slots(tr["notes"], top_voice=False)
        out.append({"name": name, "weight": weight, "sounding": sounding, "onsets": onsets})
    return out


def bass_slots(sources, start_slot, end_slot):
    stem_bass = EC.stem("bass")
    bass_rms = stem_bass["rms"]
    rms_p50 = float(np.percentile(bass_rms, 50))
    slot_info = {}
    onset_counts = collections.defaultdict(lambda: collections.defaultdict(float))
    for s in range(start_slot, end_slot):
        votes = collections.defaultdict(lambda: {"weight": 0.0, "src": []})
        for src in sources:
            for p in src["sounding"].get(s, ()):
                votes[int(p)]["weight"] += src["weight"]
                votes[int(p)]["src"].append(src["name"])
        if not votes:
            continue
        scored = []
        for p, v in votes.items():
            rel, rank = cqt_low_support(s, p)
            score = v["weight"] + 0.5 * min(rel or 0.0, 1.2) + (0.20 if rank == 1 else 0.0)
            scored.append((score, p, rel, rank, v))
        scored.sort(key=lambda x: (-x[0], -(x[2] or 0), x[1]))
        score, p, rel, rank, v = scored[0]
        second = scored[1] if len(scored) > 1 else None
        total_w = sum(x[4]["weight"] for x in scored)
        support_frac = v["weight"] / (total_w + 1e-9)
        nsrc = len(set(v["src"]))
        stem_ratio = float(bass_rms[s] / (rms_p50 + 1e-9))
        conf = (0.14
                + 0.22 * min(1.0, v["weight"] / 2.2)
                + 0.16 * support_frac * min(1.0, total_w / 1.5)
                + 0.20 * min(1.0, rel or 0.0)
                + (0.10 if rank == 1 else 0.0)
                + 0.10 * min(1.0, nsrc / 3.0)
                + (0.05 if stem_ratio >= 0.8 else 0.0))
        conf = round(clamp(conf, 0.05, 0.97), 3)
        reasons = []
        if nsrc < 2 or v["weight"] < 0.9:
            reasons.append("low_support")
        if second is not None and second[0] >= 0.60 * score and second[4]["weight"] >= 0.8:
            reasons.append("conflict")
        if rel is None or rel < 0.30:
            reasons.append("low_cqt")
        if stem_ratio < 0.25:
            reasons.append("bass_stem_quiet")
        ev = [
            f"vote_weight={round(v['weight'], 2)}/{round(total_w, 2)}",
            f"sources={nsrc}",
        ]
        if rel is not None:
            ev.append(f"cqt_low_rel={rel} (rank {rank})")
        ev.append(f"bass_stem_rms={round(float(bass_rms[s]), 4)} (x{rms_p50 and round(float(bass_rms[s] / (rms_p50 + 1e-9)), 2)} median)")
        if second is not None:
            ev.append(f"runner_up=midi {second[1]} {PCN[second[1] % 12]} (weight {round(second[4]['weight'], 2)})")
        slot_info[s] = {
            "pitch": p, "confidence": conf, "flags": [], "review_reasons": reasons,
            "review": bool(reasons), "evidence": ev, "provenance": sorted(set(v["src"])),
            "vote_weight": round(v["weight"], 2),
        }
        for src in sources:
            if src["name"] in v["src"] and p in src["onsets"].get(s, ()):
                onset_counts[s][p] += 1.0
    return slot_info, onset_counts


# ------------------------------------------------------------------ merge slots -> notes
def merge_slot_notes(slot_info, onset_counts, start_slot, end_slot, component):
    notes = []
    cur = None

    def flush():
        nonlocal cur
        if cur is None:
            return
        infos = cur.pop("infos")
        confs = [x["confidence"] for x in infos]
        flags = sorted({f for x in infos for f in x["flags"]})
        reasons = sorted({r for x in infos for r in x["review_reasons"]})
        prov = sorted({p for x in infos for p in x["provenance"]})
        ev = []
        for x in infos:
            for e in x["evidence"]:
                if e not in ev:
                    ev.append(e)
        start = cur["start_slot"]
        review_slots = sum(1 for x in infos if x["review"])
        review = (review_slots >= max(1, len(infos) // 2)
                  or any("conflict" in x["review_reasons"] for x in infos)
                  or float(np.mean(confs)) < 0.50)
        if review and not reasons:
            reasons = ["low_confidence"]
        notes.append({
            "bar": start // 12,
            "beat": (start % 12) // 3,
            "beat_in_bar": (start % 12) // 3 + 1,
            "slot": start,
            "slot_in_bar": start % 12,
            "start_slot": start,
            "end_slot": cur["end_slot"],
            "end_slots": cur["end_slot"] - start,
            "midi": cur["midi"],
            "pitch": PCN[cur["midi"] % 12] + str(cur["midi"] // 12 - 1),
            "t_orig_s": t_of_slot(start),
            "source": f"silver_{component}_consensus",
            "confidence": round(float(np.mean(confs)), 3),
            "min_confidence": round(float(min(confs)), 3),
            "evidence": ev[:12],
            "provenance": prov,
            "label": LABEL,
            "flags": flags,
            "review": bool(review),
            "review_reasons": reasons if review else [],
        })
        cur = None

    for s in range(start_slot, end_slot):
        info = slot_info.get(s)
        if info is None:
            flush()
            continue
        p = info["pitch"]
        if cur is not None and cur["midi"] == p and cur["end_slot"] == s:
            # split repeated attack only when >=2 supporting sources have an onset here
            on = onset_counts.get(s, {}).get(p, 0.0)
            if on >= 2.0:
                flush()
            else:
                cur["end_slot"] = s + 1
                cur["infos"].append(info)
                continue
        if cur is not None:
            flush()
        cur = {"start_slot": s, "end_slot": s + 1, "midi": p, "infos": [info]}
    flush()
    return notes


# ------------------------------------------------------------------ chords
def parse_legacy_quality(entry):
    disp = entry.get("display") or entry.get("detected") or ""
    det = entry.get("detected") or ""
    uncertain = ("*" in disp) or ("?" in disp) or str(entry.get("bass_src", "")).startswith("guess")
    core = det.replace("♭", "b").replace("♯", "#").strip()
    # strip root letter + accidentals
    i = 1 if core and core[0] in "ABCDEFG" else 0
    while i < len(core) and core[i] in "b#":
        i += 1
    suf = core[i:].lower()
    if suf.startswith("dim"):
        q = "dim"
    elif suf.startswith("m") and not suf.startswith("maj"):
        q = "min"
    elif suf.startswith("5") or "5" in suf:
        q = "5"
    else:
        q = "maj"
    return q, uncertain


def norm_template(quality, root):
    v = np.zeros(12)
    for i in CHORD_TEMPLATES[quality]:
        v[(root + i) % 12] = 1.0
    return v / np.linalg.norm(v)


def build_chords(silver_bass_notes, start_bar, end_bar):
    chroma = EC.beat_chroma("o")
    legacy = EC.beat_chords_legacy()["beat_chords"]
    # bass pc per beat from silver bass notes
    bass_pc_by_beat = collections.defaultdict(collections.Counter)
    for n in silver_bass_notes:
        for s in range(n["start_slot"], n["end_slot"]):
            bass_pc_by_beat[s // 3][n["midi"] % 12] += 1
    chords = []
    for bar in range(start_bar, end_bar + 1):
        for bi in range(4):
            b = bar * 4 + bi
            ch = chroma[b]
            leg = legacy[b] if b < len(legacy) else {}
            leg_root = leg.get("root_pc")
            leg_q, leg_uncertain = parse_legacy_quality(leg)
            bpc = None
            if bass_pc_by_beat.get(b):
                bpc = bass_pc_by_beat[b].most_common(1)[0][0]
            # template scores
            tmpl_scores = {}
            for q in CHORD_TEMPLATES:
                for r in range(12):
                    cos = float(np.dot(ch, norm_template(q, r)))
                    tmpl_scores[(r, q)] = cos
            best_by_root = {}
            for r in range(12):
                qbest = max(CHORD_TEMPLATES, key=lambda q: tmpl_scores[(r, q)])
                best_by_root[r] = (tmpl_scores[(r, qbest)], qbest)
            # combined root score: chroma + bass/legacy priors
            root_scores = {}
            for r in range(12):
                sc = best_by_root[r][0]
                if bpc is not None and r == bpc:
                    sc += 0.18
                if leg_root is not None and r == leg_root:
                    sc += 0.10
                root_scores[r] = sc
            ranked_roots = sorted(range(12), key=lambda r: (-root_scores[r], r))
            root = ranked_roots[0]
            chroma_root = max(range(12), key=lambda r: (best_by_root[r][0], -r))
            # quality for chosen root
            qcos = {q: tmpl_scores[(root, q)] for q in CHORD_TEMPLATES}
            qrank = sorted(CHORD_TEMPLATES, key=lambda q: (-qcos[q], q))
            tmpl_q = qrank[0]
            quality = tmpl_q
            quality_source = "chroma_template"
            if leg_root == root and not leg_uncertain and leg_q in qcos:
                # prefer legacy quality when template does not strongly contradict it
                if qcos[leg_q] >= qcos[tmpl_q] - 0.06:
                    quality = leg_q
                    quality_source = "legacy_07+template"
            q_margin = qcos[qrank[0]] - qcos[qrank[1]]
            root_margin = root_scores[ranked_roots[0]] - root_scores[ranked_roots[1]]
            agree = []
            if bpc is not None and bpc == root:
                agree.append("bass")
            if leg_root is not None and leg_root == root:
                agree.append("legacy")
            if chroma_root == root:
                agree.append("chroma")
            conf = (0.18
                    + 0.20 * min(1.0, max(0.0, root_scores[root]))
                    + 0.12 * min(1.0, root_margin / 0.12)
                    + 0.22 * len(agree) / 3.0
                    + 0.10 * min(1.0, q_margin / 0.08)
                    + (0.10 if quality_source.startswith("legacy") and not leg_uncertain else 0.0))
            conf = round(clamp(conf, 0.05, 0.97), 3)
            reasons = []
            mismatch_flags = []
            if bpc is not None and bpc != root:
                mismatch_flags.append("bass_root_differs")
            if leg_root is not None and leg_root != root:
                mismatch_flags.append("legacy_root_differs")
            if chroma_root != root:
                mismatch_flags.append("chroma_root_differs")
            if len(agree) < 2:
                reasons.append("root_disagreement")
                reasons.extend(mismatch_flags)
            if q_margin < 0.05 and not (quality_source.startswith("legacy") and leg_root == root and not leg_uncertain):
                reasons.append("quality_ambiguous")
            if leg_root == root and not leg_uncertain and leg_q != quality:
                reasons.append("quality_legacy_conflict")
            if leg_uncertain and (leg_root != root or len(agree) < 2):
                reasons.append("legacy_uncertain")
            if conf < 0.55:
                reasons.append("low_confidence")
            evidence = [
                f"chroma_top={[PCN[i] for i in np.argsort(ch)[::-1][:4]]}",
                f"root_scores_top3={[(PCN[r], round(root_scores[r], 2)) for r in ranked_roots[:3]]}",
                f"quality_cos={ {q: round(qcos[q], 2) for q in qrank} }",
                f"bass_pc={PCN[bpc] if bpc is not None else None}",
                f"legacy_07={leg.get('display')} (root {PCN[leg_root] if leg_root is not None else None}, {leg.get('bass_src')})",
            ]
            prov = ["cqt_beat_chroma@36:84", "chord_template(maj/min/5/dim)", "07_beat_chords_legacy"]
            if bpc is not None:
                prov.append("silver_bass_consensus")
            chords.append({
                "bar": bar,
                "beat": b,
                "beat_in_bar": bi + 1,
                "slot": b * 3,
                "t_orig_s": t_of_slot(b * 3),
                "root_pc": int(root),
                "root_name": PCN[root],
                "quality": quality,
                "chord": PCN[root] + ("" if quality == "maj" else ("m" if quality == "min" else quality)),
                "bass_pc": bpc,
                "bass_name": PCN[bpc] if bpc is not None else None,
                "confidence": conf,
                "evidence": evidence,
                "provenance": prov,
                "source": "silver_chord_consensus",
                "label": LABEL,
                "flags": (["quality_from_legacy"] if quality_source.startswith("legacy") else []) + (["legacy_uncertain"] if leg_uncertain else []) + mismatch_flags,
                "review": bool(reasons),
                "review_reasons": reasons,
            })
    return chords


# ------------------------------------------------------------------ drums
def load_drum_sources():
    out = []
    for model in ["dettato", "midi07", "muscriptor", "muscriptor_condA"]:
        tr = None
        for t in EC.model_tracks(model):
            if t.get("is_drum") or t.get("drum") or (t.get("name") or "").lower() == "drums":
                tr = t
                break
        if tr is None:
            continue
        by = collections.defaultdict(set)
        for n in tr["notes"]:
            s = qidx(n[0])
            k = CANON.get(int(round(float(n[2]))))
            if k is not None and 0 <= s < N_SLOT:
                by[s].add(k)
        out.append({"name": model, "by_slot": by})
    return out


def build_drums(start_slot, end_slot):
    sources = load_drum_sources()
    sd = EC.stem("drums")
    flux = sd["flux"]
    rms = sd["rms"]
    flux_sorted = np.sort(flux)
    flux_p90 = float(np.percentile(flux, 90))
    flux_p75 = float(np.percentile(flux, 75))
    rms_med = float(np.percentile(rms, 50))

    def pct(arr_sorted, v):
        return int(round(100.0 * np.searchsorted(arr_sorted, v) / len(arr_sorted)))

    slots = []
    hits = []
    extras = []
    for s in range(start_slot, end_slot):
        key_votes = collections.defaultdict(list)
        for src in sources:
            for k in sorted(src["by_slot"].get(s, ())):
                key_votes[k].append(src["name"])
        f = float(flux[s])
        r = float(rms[s])
        f_ratio = f / (flux_p90 + 1e-9)
        f_pct = pct(flux_sorted, f)
        stem_ev = [f"drum_stem_flux={round(f, 1)} (p{f_pct}, vs p90={round(flux_p90, 1)})",
                   f"drum_stem_rms={round(r, 4)} (x{round(r / (rms_med + 1e-9), 2)} median)"]
        slot_hits = []
        for k in sorted(key_votes, key=lambda x: (FAMILY.get(x, "zz"), x)):
            srcs = sorted(set(key_votes[k]))
            n = len(srcs)
            conf = 0.28 + 0.16 * min(n, 4) + 0.12 * min(1.0, f_ratio) + (0.06 if r > rms_med else 0.0)
            if n >= 3:
                conf += 0.05
            conf = round(clamp(conf, 0.05, 0.96), 3)
            reasons = []
            if n == 1:
                reasons.append("single_source")
            if f_pct < 20 and r <= rms_med:
                reasons.append("quiet_stem_slot")
            flags = []
            if n == 1:
                flags.append("single_model")
            ev = [f"models={srcs}"] + stem_ev
            hit = {
                "bar": s // 12,
                "beat": (s % 12) // 3,
                "beat_in_bar": (s % 12) // 3 + 1,
                "slot": s,
                "slot_in_bar": s % 12,
                "t_orig_s": t_of_slot(s),
                "drum_key": int(k),
                "family": FAMILY.get(k, "?"),
                "confidence": conf,
                "evidence": ev,
                "provenance": srcs + ["drum_stem_features"],
                "source": "silver_drum_consensus",
                "label": LABEL,
                "flags": flags,
                "review": bool(reasons),
                "review_reasons": reasons,
            }
            slot_hits.append(hit)
            hits.append(hit)
        if slot_hits:
            keys = sorted(h["drum_key"] for h in slot_hits)
            slot_conf = round(float(np.mean([h["confidence"] for h in slot_hits])), 3)
            slot_review = any(h["review"] for h in slot_hits)
            slot_reasons = sorted({rr for h in slot_hits for rr in h["review_reasons"]})
            prov = sorted({p for h in slot_hits for p in h["provenance"]})
            ev = [f"keys={keys}"] + stem_ev
            slots.append({
                "bar": s // 12, "beat": (s % 12) // 3, "beat_in_bar": (s % 12) // 3 + 1,
                "slot": s, "slot_in_bar": s % 12, "t_orig_s": t_of_slot(s),
                "keys": keys, "confidence": slot_conf, "evidence": ev, "provenance": prov,
                "source": "silver_drum_consensus", "label": LABEL, "flags": [],
                "review": slot_review, "review_reasons": slot_reasons,
            })
        elif f >= flux_p75:
            extras.append({
                "component": "drums", "bar": s // 12, "beat": (s % 12) // 3, "beat_in_bar": (s % 12) // 3 + 1,
                "slot": s, "slot_in_bar": s % 12, "t_orig_s": t_of_slot(s),
                "issue": "stem_transient_no_model_keys", "confidence": 0.2,
                "evidence": stem_ev, "label": LABEL, "review": True,
            })
    return slots, hits, extras


# ------------------------------------------------------------------ main
def build_range(sec, bar0, bar1):
    start_slot = bar0 * 12
    end_slot = (bar1 + 1) * 12
    # melody
    lead_srcs, bridge = build_lead_sources()
    mel_info, mel_on = concat_sources(lead_srcs, bridge, start_slot, end_slot)
    melody = merge_slot_notes(mel_info, mel_on, start_slot, end_slot, "melody")
    # bass
    bass_srcs = load_bass_sources()
    bass_info, bass_on = bass_slots(bass_srcs, start_slot, end_slot)
    bass = merge_slot_notes(bass_info, bass_on, start_slot, end_slot, "bass")
    # chords
    chords = build_chords(bass, bar0, bar1)
    # drums
    drum_slots, drum_hits, drum_extras = build_drums(start_slot, end_slot)
    doc = {
        "schema": "qianqiugolden/v1",
        "label": LABEL,
        "label_note": "SILVER = deterministic multi-evidence consensus; NOT human ground truth. "
                      "Listen-check flagged review items and override in golden/human/*.json.",
        "section": sec,
        "bars": [bar0, bar1],
        "slots": [start_slot, end_slot],
        "generator": "golden/build_silver.py",
        "inputs": [
            "12_挑刺审查/scripts_content/data/cqt.npz (cqt_o_max)",
            "12_挑刺审查/scripts_content/data/audio_slot.npz (beat chroma)",
            "12_挑刺审查/scripts_content/data/stem_bass.npz, stem_drums.npz",
            "05 Dettato / 05 MuScriptor / condA / 07 MIDI model tracks via evidence_cache",
            "07_成品/分析数据.json beat_chords; analysis_mel_harm_red.json melody",
        ],
        "targets": {
            "melody": {"part": "1 Lead Melody", "notes": melody},
            "bass": {"part": "6 Bass", "notes": bass},
            "chords": {"chords": chords},
            "drums": {"slots": drum_slots, "hits": drum_hits},
        },
        "counts": {
            "melody_notes": len(melody),
            "bass_notes": len(bass),
            "chords": len(chords),
            "drum_slots": len(drum_slots),
            "drum_hits": len(drum_hits),
            "review_items": (sum(1 for n in melody if n["review"]) + sum(1 for n in bass if n["review"])
                             + sum(1 for c in chords if c["review"])
                             + sum(1 for h in drum_hits if h["review"]) + len(drum_extras)),
        },
    }
    return doc


def collect_review(sec, doc, extras):
    items = []
    for n in doc["targets"]["melody"]["notes"]:
        if n["review"]:
            items.append({"section": sec, "component": "melody", "bar": n["bar"], "beat_in_bar": n["beat_in_bar"],
                          "slot": n["slot"], "slot_in_bar": n["slot_in_bar"], "t_orig_s": n["t_orig_s"],
                          "midi": n["midi"], "pitch": n["pitch"], "confidence": n["confidence"],
                          "issue": ",".join(n["review_reasons"]), "evidence": n["evidence"],
                          "provenance": n["provenance"], "label": n["label"]})
    for n in doc["targets"]["bass"]["notes"]:
        if n["review"]:
            items.append({"section": sec, "component": "bass", "bar": n["bar"], "beat_in_bar": n["beat_in_bar"],
                          "slot": n["slot"], "slot_in_bar": n["slot_in_bar"], "t_orig_s": n["t_orig_s"],
                          "midi": n["midi"], "pitch": n["pitch"], "confidence": n["confidence"],
                          "issue": ",".join(n["review_reasons"]), "evidence": n["evidence"],
                          "provenance": n["provenance"], "label": n["label"]})
    for c in doc["targets"]["chords"]["chords"]:
        if c["review"]:
            items.append({"section": sec, "component": "chords", "bar": c["bar"], "beat_in_bar": c["beat_in_bar"],
                          "slot": c["slot"], "slot_in_bar": 0, "t_orig_s": c["t_orig_s"],
                          "chord": c["chord"], "root_pc": c["root_pc"], "quality": c["quality"],
                          "confidence": c["confidence"], "issue": ",".join(c["review_reasons"]),
                          "evidence": c["evidence"], "provenance": c["provenance"], "label": c["label"]})
    for h in doc["targets"]["drums"]["hits"]:
        if h["review"]:
            items.append({"section": sec, "component": "drums", "bar": h["bar"], "beat_in_bar": h["beat_in_bar"],
                          "slot": h["slot"], "slot_in_bar": h["slot_in_bar"], "t_orig_s": h["t_orig_s"],
                          "drum_key": h["drum_key"], "confidence": h["confidence"], "issue": ",".join(h["review_reasons"]),
                          "evidence": h["evidence"], "provenance": h["provenance"], "label": h["label"]})
    for e in extras:
        items.append({"section": sec, "component": "drums", "bar": e["bar"], "beat_in_bar": e["beat_in_bar"],
                      "slot": e["slot"], "slot_in_bar": e["slot_in_bar"], "t_orig_s": e["t_orig_s"],
                      "drum_key": None, "confidence": e["confidence"], "issue": e["issue"],
                      "evidence": e["evidence"], "provenance": ["stem_drums"], "label": e["label"]})
    return items


def main():
    out_dir = Path(__file__).resolve().parent
    silver_dir = out_dir / "silver"
    silver_dir.mkdir(parents=True, exist_ok=True)
    all_review = []
    summary = []
    for sec, bar0, bar1 in RANGES:
        doc = build_range(sec, bar0, bar1)
        path = silver_dir / f"{sec}_bars{bar0:02d}-{bar1:02d}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        extras = []
        # extras were produced inside build_range via build_drums; re-derive review list for them
        # (simpler: build_drums extras appended separately in collect below)
        review = collect_review(sec, doc, extras)
        # stem transient extras are not stored in doc; recompute only the review-by-slot condition
        sd = EC.stem("drums")
        flux_p75 = float(np.percentile(sd["flux"], 75))
        have_slots = {x["slot"] for x in doc["targets"]["drums"]["slots"]}
        for s in range(bar0 * 12, (bar1 + 1) * 12):
            if s not in have_slots and float(sd["flux"][s]) >= flux_p75:
                review.append({
                    "section": sec, "component": "drums", "bar": s // 12, "beat_in_bar": (s % 12) // 3 + 1,
                    "slot": s, "slot_in_bar": s % 12, "t_orig_s": t_of_slot(s), "drum_key": None,
                    "confidence": 0.2, "issue": "stem_transient_no_model_keys",
                    "evidence": [f"drum_stem_flux={round(float(sd['flux'][s]), 1)} >= p75={round(flux_p75, 1)}",
                                 "no drum-model key at this slot"],
                    "provenance": ["stem_drums"], "label": LABEL,
                })
        all_review.extend(review)
        summary.append({"section": sec, "bars": [bar0, bar1], **doc["counts"], "total_review": len(review)})
        print(f"{sec} bars {bar0}-{bar1}: {doc['counts']} review={len(review)}")

    # review list files
    rj = {"schema": "qianqiugolden_review/v1", "label": LABEL,
          "note": "Silver review queue: low-confidence / conflicting / single-source labels for human listening checks.",
          "n_items": len(all_review), "items": all_review}
    (out_dir / "review_list.json").write_text(json.dumps(rj, ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["# 银标复核清单（review queue，供人工听校）", "",
         "> 由 `golden/build_silver.py` 生成。银标≠真值；以下条目为证据冲突、支持弱、CQT 支持低或单模型来源，",
         "> 请按原曲时间试听后用 `golden/human/*.json` 覆盖（见 `golden/README.md`）。", "",
         f"- 条目总数：{len(all_review)}", ""]
    for sec, bar0, bar1 in RANGES:
        items = [x for x in all_review if x["section"] == sec]
        L += [f"## {sec} 段 bars {bar0}–{bar1}（{len(items)} 条）", ""]
        by_comp = collections.Counter(x["component"] for x in items)
        L.append(f"- 分量分布：{dict(by_comp)}")
        L.append("")
        L.append("| 时间 s | 小节.拍 | 分量 | 标签 | 置信 | 问题 | 证据摘要 |")
        L.append("|---|---|---|---|---|---|---|")
        for x in sorted(items, key=lambda y: (y["slot"], y["component"])):
            lab = x.get("pitch") or x.get("chord") or (f"key {x['drum_key']}" if x.get("drum_key") is not None else "—")
            ev = "; ".join(str(e) for e in x.get("evidence", [])[:3])
            if len(ev) > 110:
                ev = ev[:107] + "..."
            L.append(f"| {x['t_orig_s']:.2f} | {x['bar']}.{x['beat_in_bar']} | {x['component']} | {lab} | {x['confidence']} | {x['issue']} | {ev} |")
        L.append("")
    (out_dir / "review_list.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (out_dir / "silver_summary.json").write_text(json.dumps({"ranges": summary, "review_items": len(all_review)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", out_dir / "review_list.md", "items", len(all_review))


if __name__ == "__main__":
    main()
