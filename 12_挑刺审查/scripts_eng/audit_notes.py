r"""Adversarial engineering audit of 千秋岁 v5 / 07: note-level stats, ghost-note salience,
melody Viterbi forensics, drums union forensics.
Run: D:\MinerU\venv\Scripts\python.exe audit_notes.py  (needs pkgs music21/pretty_midi/numpy)
Writes audit_notes.json next to this script.
"""
import sys, json, collections, math
from pathlib import Path

sys.path.insert(0, r"D:\transcribe_work\pkgs")
import numpy as np
import pretty_midi
from music21 import converter, note as m21note, chord as m21chord, percussion as m21perc

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT10 = ROOT / "10_总谱工程"
E8 = 0.21506
BAR0 = 0.0532 + 2 * E8
GMIN = {7, 9, 10, 0, 2, 3, 5}
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43), ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]

def sec_of_bar(b):
    for nm, a, e in SECTIONS:
        if a <= b <= e:
            return nm
    return "?"

def qidx(t):
    return int(round((t - BAR0) / E8))

ev = np.load(r"D:\transcribe_work\qianqiu_evidence.npz")
sal = ev["sal_beat"]            # (288,128) per-beat CQT salience normalized per beat
mel_max = sal[:, 60:97].max(1) + 1e-9
low = ev["low_beat"]; midch = ev["mid_chroma"]

def relsal(slot, p):
    b = min(287, max(0, int(slot) // 3))
    if p < 0 or p > 127:
        return 0.0
    return float(sal[b, p] / mel_max[b]) if p >= 60 else float(sal[b, p])

def sal_raw(slot, p):
    b = min(287, max(0, int(slot) // 3))
    if p < 24 or p > 107:
        return 0.0
    return float(sal[b, p])

def beat_rank(slot, p):
    """rank percentile of sal[b,p] among 24..107 bins, 0..1"""
    b = min(287, max(0, int(slot) // 3))
    if p < 24 or p > 107:
        return 0.0
    v = sal[b, 24:108]
    return float((v < sal[b, p]).sum()) / len(v)

def ghost_flags(slot, p):
    s = sal_raw(slot, p)
    sr = relsal(slot, p)
    below = max(sal_raw(slot, p - 12), sal_raw(slot, p - 24), sal_raw(slot, p - 19))
    oct_below = sal_raw(slot, p - 12)
    rk = beat_rank(slot, p)
    return {
        "rel": sr, "rank": rk,
        "weak_rel": sr < 0.15,
        "weak_rank": rk < 0.25,
        "subharmonic": (s < 0.75 * below) and (below > 0.02),   # dominated by a lower octave/fifth -> likely overtone/ghost
        "oct_below": (s < 0.9 * oct_below) and (oct_below > 0.02),
    }

res = {}

# ============================================================ 1) 07 MIDI (07_成品/千秋岁_总谱.mid)
pm07 = pretty_midi.PrettyMIDI(str(ROOT / "07_成品" / "千秋岁_总谱.mid"))
tracks07 = {}
for inst in pm07.instruments:
    evs = []
    for n in inst.notes:
        qs = max(0, qidx(n.start)); qe = max(qs + 1, qidx(n.end))
        evs.append((qs, qe, int(n.pitch), float(n.velocity), float(n.start), float(n.end)))
    tracks07[inst.name] = {"is_drum": inst.is_drum, "notes": sorted(evs)}

def part_stats(notes, is_drum=False, slot_den=864, bars=72):
    """notes: [(qs,qe,p,v?)] quantized eighth slots."""
    st = {"n": len(notes)}
    if not notes:
        return st
    by_slot = collections.defaultdict(list)
    for n in notes:
        by_slot[n[0]].append(n)
    poly = [len(v) for v in by_slot.values()]
    st["slots_with_note"] = len(by_slot)
    st["coverage"] = round(len(by_slot) / slot_den, 3)
    st["poly_mean_on_active"] = round(float(np.mean(poly)), 2)
    st["poly_max"] = int(max(poly))
    st["poly_hist"] = dict(collections.Counter(poly))
    # overlap: fraction of notes (attacks) whose start < previous note end in same part (monophonic check) / any overlap
    overlaps = 0; ov_notes = 0
    srt = sorted(notes, key=lambda x: (x[0], x[1]))
    max_end = -1
    for n in srt:
        if n[0] < max_end:
            overlaps += 1
        max_end = max(max_end, n[1])
    st["overlap_at_onset"] = overlaps
    st["overlap_frac"] = round(overlaps / len(notes), 3)
    # simultaneous same pitch same slot (duplicate within part)
    key = collections.Counter((n[0], n[2]) for n in notes)
    st["dup_same_slot_pitch"] = sum(c - 1 for c in key.values() if c > 1)
    # same-slot different-pitch in one part -> polyphony; chords
    st["notes_per_bar_mean"] = round(len(notes) / bars, 2)
    pitches = [n[2] for n in notes]
    st["pitch_min"] = int(min(pitches)); st["pitch_max"] = int(max(pitches))
    if not is_drum:
        st["in_scale_frac"] = round(sum(1 for p in pitches if p % 12 in GMIN) / len(pitches), 3)
        # duration histogram
        durs = [n[1] - n[0] for n in notes]
        st["dur_hist"] = dict(collections.Counter(durs).most_common(12))
        st["dur_mean"] = round(float(np.mean(durs)), 2)
        st["frac_dur1"] = round(float(np.mean([d == 1 for d in durs])), 3)
    # per section
    sec_counts = collections.Counter()
    for n in notes:
        sec_counts[sec_of_bar(n[0] // 12)] += 1
    st["by_section"] = dict(sec_counts)
    return st

res["07_tracks"] = {}
for nm, tr in tracks07.items():
    notes = [(n[0], n[1], n[2]) for n in tr["notes"]]
    res["07_tracks"][nm] = part_stats(notes, tr["is_drum"])

# ghost / salience audit per pitched track in 07
def salience_audit(notes, is_drum=False):
    if is_drum:
        return None
    agg = collections.Counter()
    vals = []
    per_sec = collections.defaultdict(collections.Counter)
    for n in notes:
        s, p = n[0], n[2]
        g = ghost_flags(s, p)
        vals.append(g["rel"])
        agg["n"] += 1
        agg["weak_rel<0.15"] += g["weak_rel"]
        agg["weak_rank<0.25"] += g["weak_rank"]
        agg["subharmonic"] += g["subharmonic"]
        agg["oct_below"] += g["oct_below"]
        sec = sec_of_bar(s // 12)
        per_sec[sec]["n"] += 1
        per_sec[sec]["subharmonic"] += g["subharmonic"]
        per_sec[sec]["weak_rel"] += g["weak_rel"]
    agg["mean_rel"] = round(float(np.mean(vals)), 3) if vals else 0
    agg["median_rel"] = round(float(np.median(vals)), 3) if vals else 0
    agg["frac_rel<0.35"] = round(float(np.mean(np.array(vals) < 0.35)), 3) if vals else 0
    return {"agg": {k: (round(v / agg["n"], 3) if k not in ("n", "mean_rel", "median_rel") else v) for k, v in agg.items()},
            "per_section": {k: {kk: (round(vv / v["n"], 3) if kk != "n" else vv) for kk, vv in v.items()} for k, v in per_sec.items()}}

res["07_salience"] = {}
for nm, tr in tracks07.items():
    notes = [(n[0], n[1], n[2]) for n in tr["notes"]]
    res["07_salience"][nm] = salience_audit(notes, tr["is_drum"])

# cross-part duplicates in 07 (same slot, same pitch) and octave/unison doubling (same slot, same pitch class)
def cross_part_collisions(tracks, ignore_drum=True):
    names = [nm for nm, tr in tracks.items() if not (ignore_drum and tr["is_drum"])]
    sets = {}
    for nm in names:
        sig = collections.defaultdict(set)  # slot -> set of pitches
        for n in tracks[nm]["notes"]:
            sig[n[0]].add(n[2])
        sets[nm] = sig
    pairs_unison = collections.Counter()
    pairs_octave = collections.Counter()
    total_note_unison = collections.Counter()
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            u = o = 0
            for s, pa in sets[a].items():
                pb = sets[b].get(s)
                if not pb:
                    continue
                inter = pa & pb
                if inter:
                    u += len(inter)
                pca = {x % 12 for x in pa}; pcb = {x % 12 for x in pb}
                if (pca & pcb):
                    o += len(pca & pcb)
            pairs_unison[(a, b)] = u
            pairs_octave[(a, b)] = o
    return {"unison_pairs": {f"{a} & {b}": v for (a, b), v in pairs_unison.items() if v},
            "same_pc_pairs": {f"{a} & {b}": v for (a, b), v in pairs_octave.items() if v},
            "total_unison_events": sum(pairs_unison.values()),
            "total_same_pc_events": sum(pairs_octave.values())}

res["07_cross_part"] = cross_part_collisions(tracks07)

# ============================================================ 2) v5 MusicXML parse
sc = converter.parse(str(OUT10 / "千秋岁_总谱_v5.musicxml"))
v5_parts = {}
for part in sc.parts:
    nm = part.partName
    is_drum = "Drums" in nm
    raw = []   # (qs, qe, pitch, tie_type)
    for e in part.flatten().notes:
        off8 = int(round(float(e.offset) * 2))
        dur8 = int(round(float(e.quarterLength) * 2))
        if off8 < 0: under = True
        tie_type = None
        if getattr(e, "tie", None) is not None:
            tie_type = getattr(e.tie, "type", None)
        if isinstance(e, m21perc.PercussionChord):
            for u in e.notes:
                dp = u.displayPitch
                if callable(dp):
                    dp = dp()
                pit = int(dp.midi) if dp is not None and hasattr(dp, "midi") else -1
                raw.append((off8, dur8, pit, tie_type, True))
        elif isinstance(e, m21note.Unpitched):
            dp = e.displayPitch
            if callable(dp):
                dp = dp()
            if dp is not None and hasattr(dp, "midi"):
                pit = int(dp.midi)
            else:
                try:
                    pit = int(e.displayStep) if False else -1
                except Exception:
                    pit = -1
            raw.append((off8, dur8, pit, tie_type, True))
        elif isinstance(e, m21note.Note):
            raw.append((off8, dur8, int(e.pitch.midi), tie_type, False))
        elif isinstance(e, m21chord.Chord):
            for x in e.pitches:
                raw.append((off8, dur8, int(x.midi), tie_type, False))
    v5_parts[nm] = {"is_drum": is_drum, "raw": raw}

# collapse tie continuations: only attacks count as notes; keep segments for duration
def attacks_from_raw(raw, is_drum=False):
    """Return attack notes [(qs, qe, p)] merging tie start/continue/stop into one duration."""
    evs = [(o, d, p, t, u) for (o, d, p, t, u) in raw]
    evs.sort(key=lambda x: (x[0], x[2]))
    out = []
    open_by_p = {}
    for o, d, p, t, u in evs:
        if t == "continue":
            if p in open_by_p and open_by_p[p][1] == o:
                open_by_p[p][1] = o + d
            continue
        if t == "stop":
            if p in open_by_p and open_by_p[p][1] == o:
                st = open_by_p[p][0]
                out.append((st, o + d, p))
                del open_by_p[p]
                continue
            # unmatched stop: treat as plain attack
            out.append((o, o + d, p))
            continue
        if t == "start":
            if p in open_by_p:
                out.append((open_by_p[p][0], open_by_p[p][1], p))
            open_by_p[p] = [o, o + d]
        else:
            out.append((o, o + d, p))
    for p, (a, b) in open_by_p.items():
        out.append((a, b, p))
    out.sort(key=lambda x: (x[0], x[2]))
    return out

res["v5_parts"] = {}
v5_attacks = {}
for nm, d in v5_parts.items():
    att = attacks_from_raw(d["raw"], d["is_drum"])
    v5_attacks[nm] = att
    st = part_stats(att, d["is_drum"])
    st["raw_note_elements"] = len(d["raw"])
    st["attack_events"] = len(att)
    if not d["is_drum"]:
        st["pitched_attack_pitches"] = len(att)
    res["v5_parts"][nm] = st

# v5 cross-part collisions (pitched)
res["v5_cross_part"] = cross_part_collisions({nm: {"is_drum": d["is_drum"], "notes": [(a, b, p) for a, b, p in v5_attacks[nm]]} for nm, d in v5_parts.items()})

# v5 salience audit
res["v5_salience"] = {}
for nm, att in v5_attacks.items():
    if v5_parts[nm]["is_drum"]:
        continue
    res["v5_salience"][nm] = salience_audit(att)

# v5 drums: per-key histogram, per-section, slots
v5_drum_att = v5_attacks["7 Drums"]
res["v5_drums"] = {
    "n_hits_display": len(v5_drum_att),
    "slots": len(set(a for a, b, p in v5_drum_att)),
    "per_key_display_pitch": dict(collections.Counter(p for a, b, p in v5_drum_att)),
    "per_section": dict(collections.Counter(sec_of_bar(a // 12) for a, b, p in v5_drum_att)),
    "hits_per_bar_mean_bars5_71": round(len([1 for a, b, p in v5_drum_att if a // 12 >= 5]) / 67.0, 2),
}

# ============================================================ 3) raw model inputs
raw = json.loads((ROOT / "05_Dettato" / "千秋岁_dettato.json").read_text(encoding="utf-8"))
det = {t["name"]: t["notes"] for t in raw["tracks"]}
pm_m = pretty_midi.PrettyMIDI(str(ROOT / "05_MuScriptor" / "千秋岁_muscriptor-small.mid"))
mus = {i.name: [[float(n.start), float(n.end), int(n.pitch), int(n.velocity)] for n in i.notes] for i in pm_m.instruments}
pm_c = pretty_midi.PrettyMIDI(str(ROOT / "08_工具调试" / "muscriptor_condA_full.mid"))
conda = {i.name: [[float(n.start), float(n.end), int(n.pitch), int(n.velocity)] for n in i.notes] for i in pm_c.instruments}

def raw_stats(notes):
    ps = [int(n[2]) for n in notes]
    durs = [n[1] - n[0] for n in notes]
    return {"n": len(notes), "pmin": int(min(ps)) if ps else None, "pmax": int(max(ps)) if ps else None,
            "dur_median": round(float(np.median(durs)), 3) if durs else None,
            "dur_mean": round(float(np.mean(durs)), 3) if durs else None,
            "frac_dur_lt_1eighth": round(float(np.mean([d < E8 for d in durs])), 3) if durs else None,
            "pitch_hist": dict(collections.Counter(ps).most_common(10))}

res["raw_models"] = {
    "det": {k: raw_stats(v) for k, v in det.items()},
    "mus": {k: raw_stats(v) for k, v in mus.items()},
    "conda": {k: raw_stats(v) for k, v in conda.items()},
}

# ============================================================ 4) melody forensics (v5 part 1)
v5_mel = v5_attacks["1 Lead Melody"]
v5_mel_notes = sorted([(a, b, p) for a, b, p in v5_mel])
res["melody_v5"] = part_stats(v5_mel_notes)

# 07 melody (v2, 163 notes)
mel07 = [(n[0], n[1], n[2]) for n in tracks07["Lead Melody"]["notes"]]
res["melody_07_v2"] = part_stats(mel07)

def mel_profile(notes, label):
    notes = sorted(notes)
    pitches = [p for _, _, p in notes]
    leaps = [abs(pitches[i + 1] - pitches[i]) for i in range(len(pitches) - 1)]
    rests_between = [notes[i + 1][0] - notes[i][1] for i in range(len(notes) - 1)]
    bars_with = collections.Counter(a // 12 for a, b, p in notes)
    pc = collections.Counter(p % 12 for p in pitches)
    # rhythmic histogram
    dur8_hist = collections.Counter(b - a for a, b, p in notes)
    pos_hist = collections.Counter(a % 3 for a, b, p in notes)  # 0 = on beat head
    return {
        "label": label, "n": len(notes),
        "pitch_min": min(pitches), "pitch_max": max(pitches),
        "mean_pitch": round(float(np.mean(pitches)), 2),
        "leap_ge9": sum(1 for x in leaps if x >= 9), "max_leap": max(leaps) if leaps else None,
        "step_le1": round(float(np.mean([x <= 2 for x in leaps])), 3) if leaps else None,
        "same_repeat_adjacent": sum(1 for x in leaps if x == 0),
        "bars_with_any": len(bars_with), "bars_empty": 72 - len(bars_with),
        "dur8_hist": dict(dur8_hist.most_common(10)),
        "frac_dur1": round(dur8_hist.get(1, 0) / max(len(notes), 1), 3),
        "on_beat_head_frac": round(pos_hist.get(0, 0) / max(len(notes), 1), 3),
        "rest_gap_hist": dict(collections.Counter(rests_between).most_common(8)),
        "pc_hist": {str(k): v for k, v in sorted(pc.items())},
        "bars_list": sorted(bars_with),
    }

res["melody_profiles"] = [mel_profile(v5_mel_notes, "v5_viterbi"), mel_profile(mel07, "07_v2")]

# rebuild Viterbi candidate pools exactly as build_full_score_v5.py
def pool_from(raw_notes, min_dur=0.08):
    tmp = collections.defaultdict(list)
    for n in raw_notes:
        on, off, p = n[0], n[1], int(n[2])
        if off - on < min_dur:
            continue
        s = qidx(on)
        if s < 0:
            continue
        tmp[s].append((p, max(s + 1, qidx(off))))
    return {s: max(v) for s, v in tmp.items()}

pools = {
    "lead_det": pool_from(det["synth lead"]),
    "str_det": pool_from(det["string ensemble"]),
    "mstr_mus": pool_from(mus["string ensemble"]),
}
# also the full pitch distributions of raw lead sources (all notes, not per-slot max)
res["melody_sources"] = {
    "lead_det_all": raw_stats(det["synth lead"]),
    "str_det_all": raw_stats(det["string ensemble"]),
    "mstr_mus_all": raw_stats(mus["string ensemble"]),
    "lead_mus_all": raw_stats(mus.get("synth lead", [])),
    "conda_lead": raw_stats(conda.get("synth lead", [])),
}
# per-pool: pitch distribution and out-of-register fraction
for k, pool in pools.items():
    ps = [v[0] for v in pool.values()]
    res["melody_sources"][k + "_pool"] = {
        "slots": len(pool), "pmin": min(ps), "pmax": max(ps),
        "n_below67": sum(p < 67 for p in ps), "n_above82": sum(p > 82 for p in ps),
        "n_in_67_82": sum(67 <= p <= 82 for p in ps),
        "pitch_hist": dict(collections.Counter(ps).most_common(15)),
    }

def fold(p):
    while p < 67: p += 12
    while p > 82: p -= 12
    return p

W = {"lead_det": 1.1, "str_det": 0.5, "mstr_mus": 0.8}
slots = sorted(set().union(*[set(d) for d in pools.values()]))
cand = {}
for s in slots:
    d = collections.defaultdict(lambda: {"w": 0.0, "src": set(), "dur": 1, "orig": set()})
    for k, pool in pools.items():
        if s in pool:
            p, qe = pool[s]
            f = fold(p)
            d[f]["w"] = max(d[f]["w"], W[k])
            d[f]["src"].add(k)
            d[f]["dur"] = max(d[f]["dur"], qe - s)
            d[f]["orig"].add(p)
    cand[s] = d

# how many slots have a candidate that was folded from outside [67,82]; how often the top source was folded
fold_stats = collections.Counter()
folded_examples = []
for s in slots:
    info = {}
    for k, pool in pools.items():
        if s in pool:
            p, qe = pool[s]
            f = fold(p)
            info[k] = (p, f)
    if not info:
        continue
    fold_stats["slots"] += 1
    if any(p != f for p, f in info.values()):
        fold_stats["slots_with_any_fold"] += 1
    hi = [p for p, f in info.values() if p > 82]
    lo = [p for p, f in info.values() if p < 67]
    if hi:
        fold_stats["slots_with_p>82"] += 1
    if lo:
        fold_stats["slots_with_p<67"] += 1
    # collision after folding: two different original pitches map to same folded pitch
    fs = [f for p, f in info.values()]
    if len(set(fs)) < len(fs):
        fold_stats["slots_fold_collision"] += 1
    if hi and len(folded_examples) < 25:
        folded_examples.append({"slot": int(s), "bar": int(s // 12), "pos": int(s % 12), "info": {k: list(v) for k, v in info.items()}})
res["melody_fold"] = {"stats": dict(fold_stats), "examples": folded_examples}

# repeated-note slots: candidate same folded pitch as previous slot, vs output melody
prev_slot = None
rep_slots = 0; rep_slots_lead = 0; gap_le1 = 0; gaps = []
for s in slots:
    if prev_slot is not None:
        if s - prev_slot <= 1:
            gap_le1 += 1
            common = set(cand[s]) & set(cand[prev_slot])
            if common:
                rep_slots += 1
                if any("lead_det" in cand[s][p]["src"] or "lead_det" in cand[prev_slot][p]["src"] for p in common):
                    rep_slots_lead += 1
        gaps.append(s - prev_slot)
    prev_slot = s
# output melody adjacent same pitch
mp = [p for _, _, p in v5_mel_notes]
res["melody_repeat_penalty"] = {
    "pool_slots": len(slots),
    "adjacent_or_gap1_pairs": gap_le1,
    "pairs_with_shared_pitch_candidate": rep_slots,
    "pairs_with_shared_lead_candidate": rep_slots_lead,
    "output_adjacent_same_pitch": sum(1 for i in range(len(mp) - 1) if mp[i] == mp[i + 1]),
    "output_notes": len(mp),
}

# compare v5 melody to dettato raw notes (which raw notes are the origin?)
def match_raw(slot, p, raw_list):
    """any raw note at qidx(on)==slot with pitch p or p+/-12"""
    hit = 0
    for n in raw_list:
        if qidx(n[0]) == slot:
            q = int(n[2])
            if fold(q) == p:
                hit += 1
    return hit

origin = collections.Counter()
for s, e, p in v5_mel_notes:
    d = match_raw(s, p, det["synth lead"])
    st = match_raw(s, p, det["string ensemble"])
    mu = match_raw(s, p, mus["string ensemble"])
    origin[(d > 0, st > 0, mu > 0)] += 1
res["melody_v5_origin_combos"] = {"det_lead/det_str/mus_str": {str(k): v for k, v in origin.items()}}

# Does the v5 melody duplicate some accompaniment note at the same slot (same pitch or pc)?
accomp = {}
for nm in ["2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck", "6 Bass"]:
    for a, b, p in v5_attacks[nm]:
        accomp.setdefault(a, set()).add(p)
mel_dup_same = sum(1 for s, e, p in v5_mel_notes if p in accomp.get(s, set()))
mel_dup_pc = sum(1 for s, e, p in v5_mel_notes if any(q % 12 == p % 12 for q in accomp.get(s, set())))
res["melody_vs_accomp"] = {"n": len(v5_mel_notes), "same_pitch_same_slot": mel_dup_same, "same_pc_same_slot": mel_dup_pc,
                          "frac_same_pc": round(mel_dup_pc / len(v5_mel_notes), 3)}

# melody note salience vs best pitch in same beat / same slot
mel_sals = []
mel_best_rank = []
for s, e, p in v5_mel_notes:
    b = min(287, s // 3)
    v = sal[b, 24:108]
    sals = relsal(s, p)
    mel_sals.append(sals)
    # rank among all 84 bins
    mel_best_rank.append(int((v > sal_raw(s, p)).sum()))
res["melody_v5_salience"] = {
    "mean_rel": round(float(np.mean(mel_sals)), 3),
    "median_rel": round(float(np.median(mel_sals)), 3),
    "frac_rel_ge_0.35": round(float(np.mean(np.array(mel_sals) >= 0.35)), 3),
    "frac_rel_lt_0.15": round(float(np.mean(np.array(mel_sals) < 0.15)), 3),
    "frac_rank_gt_24": round(float(np.mean(np.array(mel_best_rank) > 24)), 3),
    "notes_rel_lt_0.15": [[int(s), int(p), round(float(rs), 2)] for (s, e, p), rs in zip(v5_mel_notes, mel_sals) if rs < 0.15][:40],
}

# ============================================================ 5) drums forensics
det_d = det["Drums"]
mus_d = mus.get("drums", [])
det_d_keys = collections.Counter(int(n[2]) for n in det_d)
mus_d_keys = collections.Counter(int(n[2]) for n in mus_d)
det_slots = set(qidx(n[0]) for n in det_d if qidx(n[0]) >= 0)
mus_slots = set(qidx(n[0]) for n in mus_d if qidx(n[0]) >= 0)
det_set = set((qidx(n[0]), int(n[2])) for n in det_d if qidx(n[0]) >= 0)
mus_set = set((qidx(n[0]), int(n[2])) for n in mus_d if qidx(n[0]) >= 0)
hat_fill = json.loads((OUT10 / "scripts" / "hat_fill_slots.json").read_text(encoding="utf-8"))["hat_fill_slots"]
HIGH_KEYS = {38, 40, 39, 37, 42, 44, 46, 49, 51, 52, 53, 54, 55, 56, 57, 59}

union_pre = det_set | mus_set
union_plus_fill = set(union_pre) | {(int(s), 42) for s in hat_fill if int(s) // 12 >= 5}
after_intro = {(s, p) for (s, p) in union_plus_fill if not (s // 12 <= 4 and p in HIGH_KEYS)}
removed_intro = union_plus_fill - after_intro
fill_bars = collections.Counter(int(s) // 12 for s in hat_fill)
fill_section = collections.Counter(sec_of_bar(int(s) // 12) for s in hat_fill)
fill_already_hit_slot = sum(1 for s in hat_fill if int(s) in det_slots or int(s) in mus_slots)
fill_already_hit_any_same = sum(1 for s in hat_fill if (int(s), 42) in union_pre)
res["drums"] = {
    "det_n": len(det_d), "mus_n": len(mus_d),
    "det_keys": {int(k): int(v) for k, v in det_d_keys.most_common()},
    "mus_keys": {int(k): int(v) for k, v in mus_d_keys.most_common()},
    "det_slots": len(det_slots), "mus_slots": len(mus_slots),
    "slot_overlap": len(det_slots & mus_slots),
    "slot_jaccard": round(len(det_slots & mus_slots) / len(det_slots | mus_slots), 3),
    "set_overlap": len(det_set & mus_set),
    "union_pre": len(union_pre),
    "union_plus_fill": len(union_plus_fill),
    "removed_intro": len(removed_intro),
    "removed_intro_by_key": {int(k): int(v) for k, v in collections.Counter(p for s, p in removed_intro).items()},
    "intro_hits_after": sum(1 for s, p in after_intro if s // 12 <= 4),
    "intro_hits_after_by_key": {int(k): int(v) for k, v in collections.Counter(p for s, p in after_intro if s // 12 <= 4).items()},
    "after_intro_total": len(after_intro),
    "v5_musicxml_pitch_set_check": "display pitches remapped by DRUM_MAP",
    "hat_fill_n": len(hat_fill),
    "hat_fill_bars_max": max(fill_bars) if fill_bars else None,
    "hat_fill_by_section": dict(fill_section),
    "hat_fill_slot_already_had_any_drum_hit": fill_already_hit_slot,
    "hat_fill_slot_already_had_hh42": fill_already_hit_any_same,
    "det_only_keys": sorted(set(det_d_keys) - set(mus_d_keys)),
    "mus_only_keys": sorted(set(mus_d_keys) - set(det_d_keys)),
    "union_by_key": {int(k): int(v) for k, v in collections.Counter(p for s, p in after_intro).most_common()},
    "union_hits_per_bar_bars5_71": round(sum(1 for s, p in after_intro if s // 12 >= 5) / 67.0, 2),
    "det_hits_per_bar_bars5_71": round(sum(1 for s, p in det_set if s // 12 >= 5) / 67.0, 2),
    "mus_hits_per_bar_bars5_71": round(sum(1 for s, p in mus_set if s // 12 >= 5) / 67.0, 2),
    "slots_multi_key_union": sum(1 for s, c in collections.Counter(s for s, p in after_intro).items() if c > 1),
    "max_hits_same_slot": max(collections.Counter(s for s, p in after_intro).values()) if after_intro else 0,
}

# ============================================================ 6) range fix forensics in v5 (from 07 raw_tracks)
# ratio of salience at p vs p+12 for moved notes (Guitar<40 -> +12; Bass<28 -> +12)
RANGES = {"Strings": (36, 96), "Piano": (21, 108), "Guitar": (40, 84), "Banjo/Pluck": (46, 86), "Bass": (28, 55)}
res["range_fix"] = {}
for nm in ["Strings", "Piano", "Guitar", "Banjo/Pluck", "Bass"]:
    notes = [(n[0], n[1], n[2]) for n in tracks07[nm]["notes"]]
    lo, hi = RANGES[nm]
    moved = [(s, p) for s, e, p in notes if p < lo]
    above = [(s, p) for s, e, p in notes if p > hi]
    entries = []
    for s, p in moved:
        b = min(287, s // 3)
        p2 = p
        while p2 < lo: p2 += 12
        s_old = float(sal[b, p]) if 24 <= p <= 107 else 0.0
        s_new = float(sal[b, p2]) if 24 <= p2 <= 107 else 0.0
        entries.append((s_old, s_new))
    if entries:
        a = np.array(entries)
        res["range_fix"][nm] = {
            "n_moved_up12": len(moved), "n_above_hi_dropped": len(above),
            "frac_sal_new_gt_old": round(float(np.mean(a[:, 1] > a[:, 0])), 3),
            "mean_sal_old": round(float(a[:, 0].mean()), 4), "mean_sal_new": round(float(a[:, 1].mean()), 4),
            "moved_examples": [(int(s), int(p)) for s, p in moved[:12]],
        }
    else:
        res["range_fix"][nm] = {"n_moved_up12": 0, "n_above_hi_dropped": len(above)}

# ============================================================ 7) v3 vs v5 vs v2 note parity
res["version_sanity"] = {}
for v in ["v2", "v3", "v4", "v5"]:
    p = OUT10 / f"千秋岁_总谱_{v}.musicxml"
    if p.exists():
        res["version_sanity"][v] = {"size": p.stat().st_size, "mtime": p.stat().st_mtime}

(HERE / "audit_notes.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print("wrote audit_notes.json")

# concise summary to stdout
print("\n=== 07 tracks ===")
for k, v in res["07_tracks"].items():
    print(f"{k:12s} n={v['n']:5d} active_slots={v.get('slots_with_note')} cov={v.get('coverage')} poly_mean={v.get('poly_mean_on_active')} max={v.get('poly_max')} overlap_frac={v.get('overlap_frac')} range={v.get('pitch_min')}-{v.get('pitch_max')} dur1={v.get('frac_dur1')}")
print("\n=== 07 salience (ghost audit) ===")
for k, v in res["07_salience"].items():
    if v:
        print(f"{k:12s}", v["agg"])
print("\n=== 07 cross part ===", json.dumps({k: v for k, v in res["07_cross_part"].items() if k.startswith("total")}, ensure_ascii=False))
print(res["07_cross_part"]["unison_pairs"])
print("\n=== v5 parts ===")
for k, v in res["v5_parts"].items():
    print(f"{k:15s} attacks={v['n']:5d} active_slots={v.get('slots_with_note')} poly_mean={v.get('poly_mean_on_active')} max={v.get('poly_max')} overlap_frac={v.get('overlap_frac')} range={v.get('pitch_min')}-{v.get('pitch_max')} dur1={v.get('frac_dur1')}")
print("\n=== v5 salience ===")
for k, v in res["v5_salience"].items():
    print(f"{k:15s}", v["agg"])
print("\n=== v5 cross part ===")
print(res["v5_cross_part"]["unison_pairs"])
print(res["v5_cross_part"]["same_pc_pairs"])
print("\n=== v5 drums ===", {k: v for k, v in res["v5_drums"].items() if k != "per_key_display_pitch"})
print("\n=== melody profiles ===")
for m in res["melody_profiles"]:
    print(m)
print("\n=== melody fold ===", res["melody_fold"]["stats"])
print("examples", res["melody_fold"]["examples"][:6])
print("\n=== melody repeat penalty ===", res["melody_repeat_penalty"])
print("\n=== melody origin ===", res["melody_v5_origin_combos"])
print("\n=== melody vs accomp ===", res["melody_vs_accomp"])
print("\n=== melody v5 salience ===", {k: v for k, v in res["melody_v5_salience"].items() if k != "notes_rel_lt_0.15"})
print("\n=== melody sources ===")
for k, v in res["melody_sources"].items():
    print(k, {kk: vv for kk, vv in v.items() if kk != "pitch_hist"})
print("\n=== drums ===")
for k, v in res["drums"].items():
    if k not in ("det_keys", "mus_keys", "union_by_key"):
        print(f"  {k}: {v}")
print("  det_keys:", res["drums"]["det_keys"])
print("  mus_keys:", res["drums"]["mus_keys"])
print("  union_by_key:", res["drums"]["union_by_key"])
print("\n=== range fix ===", json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "moved_examples"} for k, v in res["range_fix"].items()}, ensure_ascii=False))
