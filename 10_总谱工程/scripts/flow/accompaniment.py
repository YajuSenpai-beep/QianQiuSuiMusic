#!/usr/bin/env python3
"""Agent C — accompaniment layer builder (v11 -> v12).

Rebuilds the four accompaniment parts (2 Strings / 3 Piano / 4 Guitar / 5 Banjo Pluck) from the
frozen v11 snapshot using read-only original-audio evidence (`evidence_cache`) and chord facts
(Agent A `facts/chords_v12.json` if present, otherwise legacy beat_chords + original beat chroma):

  1. resolve same-pitch overlaps / duplicates (strict contracts.py: no allow-overlap)
  2. weak-evidence Guitar cleanup (revoice to supported chord tone within 12 st, else drop)
  3. chord-aware section band balancing:
       Intro : Guitar low-mid 8th arpeggio (fix lowmid) + high-register Guitar accents (fix air)
       E     : Strings sustained low root+fifth pads (fix low) + high Guitar accents (fix air)
       Outro : trim cross-boundary Strings high note + Piano broken-chord arpeggio (lowmid/mid)
     (other sections keep v11 texture; no melody/bass/drums/expression changes)
  4. final overlap resolution + strict contract validation + build log

CLI (run from repo root):
  python 10_总谱工程/scripts/flow/accompaniment.py \
      --base layers/accompaniment_v11.json \
      --out layers/accompaniment_v12.json \
      --chords facts/chords_v12.json \
      --baseline-audit 10_总谱工程/audits/v11_audit.json \
      --log agents/accompaniment/build_report.json
If `--chords` does not exist, falls back to legacy beat_chords + original chroma/bass (documented
in metadata and build log).
"""
import argparse
import collections
import copy
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
import contracts as C  # noqa: E402
import evidence_cache as EC  # noqa: E402

ACC_PARTS = list(C.ACCOMPANIMENT_PARTS)
DEFAULT_BASE = ROOT / "layers" / "accompaniment_v11.json"
DEFAULT_OUT = ROOT / "layers" / "accompaniment_v12.json"
DEFAULT_CHORDS = ROOT / "facts" / "chords_v12.json"
DEFAULT_AUDIT = ROOT / "10_总谱工程" / "audits" / "v11_audit.json"

KEY_TONIC_PC = 7  # g minor
GMIN_SCALE = [7, 9, 10, 0, 2, 3, 5]  # G A Bb C D Eb F

# v11 pipeline instrument ranges; Guitar high accents are allowed up to 96 with an explicit flag
RANGES = {
    "2 Strings": (36, 96),
    "3 Piano": (21, 108),
    "4 Guitar": (40, 84),
    "5 Banjo Pluck": (46, 86),
}
HIGH_GUITAR_MAX = 96

# Section / band balancing policy (triggered only when the baseline audit shows the deficit).
# Numeric knobs are parameterized so the integrator can retune after merging Agent A's chords.
DEFAULT_POLICY = {
    "enabled": True,
    "deficit_trigger_db": 2.0,       # section band diff more negative than this triggers fills
    "excess_trigger_db": 2.5,        # section band diff more positive than this triggers trims
    "weak_rel": 0.25,                # audit weak-evidence threshold
    "guitar_revoice_min_rel": 0.35,
    "guitar_revoice_max_semitones": 16,
    "activity": {"abs_min_rms": 0.06, "rel_section_max": 0.30},
    "intro_lowmid": {
        "enabled": True, "part": "4 Guitar", "range": (40, 52),
        "pattern": ["root", "third", "root", "fifth"], "min_rel": 0.20,
        "notes_per_slot": 3,
    },
    "intro_pad": {
        "enabled": True,
        "parts": {
            "2 Strings": {"roles": [("root", 43, 54), ("fifth", 43, 54), ("third", 50, 59)]},
            "3 Piano": {"roles": [("root", 60, 72), ("fifth", 60, 72), ("third", 60, 72)]},
        },
    },
    "high_guitar": {
        "enabled": True, "part": "4 Guitar", "range": (84, 96), "min_rel": 0.30,
        "weights": {"84": 0.5, "85": 0.6, "86": 0.5, "87": 0.7, "88": 1.2, "89": 1.0,
                    "90": 0.9, "91": 1.6, "92": 0.9, "93": 1.3, "94": 1.5, "95": 0.9, "96": 1.0},
        "sections": {"Intro": {"max_notes": 8, "max_per_bar": 5, "max_per_slot": 1},
                     "E": {"max_notes": 20, "max_per_bar": 2, "max_per_slot": 1},
                     "Outro": {"max_notes": 0, "max_per_bar": 1, "max_per_slot": 1}},
    },
    "E_low_pad": {
        "enabled": True, "part": "2 Strings", "range": (38, 52),
        "min_rel": 0.20, "granularity": "bar",
    },
    "outro_trim_boundary": {"enabled": False, "section_start_bar": 68, "zone": [68, 71],
                            "parts": ["2 Strings"], "min_midi": 67},
    "outro_piano_arp": {
        "enabled": True, "part": "3 Piano", "range": (53, 84), "min_rel": 0.20,
        "bars": (68, 71), "chroma_ratio": 0.20, "max_pcs": 3, "min_energy": 0.12,
        "notes_per_slot": 4,
    },
    # v12 integration (post-W1 merge with Agent B melody + Agent A bass): melody in Outro moved
    # G5->G4 (bar 68-69) and a playable sustained Strings D4 pad restores Outro mid energy without
    # the unplayable high-Guitar G6 extension; D4 has strong original CQT support in bars 68-69.
    "outro_mid_pad": {
        "enabled": True,
        "specs": [
            {"part": "2 Strings", "midi": 62, "spans": [[816, 828], [828, 840]],
             "min_mean_rel": 0.15, "source": "strings_outro_mid_pad_v12"},
            {"part": "2 Strings", "midi": 79, "spans": [[816, 823], [825, 828], [828, 834]],
             "min_mean_rel": 0.15, "source": "strings_outro_mid_pad_v12"},
        ],
    },
    "redundancy": {
        "enabled": True, "max_p90": 12.0, "max_slots_gt": 80,
        "protect_sources": ["strings_low_pad_v12", "guitar_intro_lowmid_arp_v12",
                            "piano_outro_arpeggio_v12", "guitar_high_air_accent_v12",
                            "strings_intro_lowmid_pad_v12", "piano_intro_lowmid_pad_v12"],
    },
}


def log(msg):
    print(msg, file=sys.stderr)


# ----------------------------------------------------------------------------- chord helpers
def quality_intervals(quality):
    q = (quality or "").strip().lower().replace(" ", "")
    table = [
        ("m7", [0, 3, 7, 10]), ("min7", [0, 3, 7, 10]), ("maj7", [0, 4, 7, 11]),
        ("dim", [0, 3, 6]), ("aug", [0, 4, 8]), ("sus2", [0, 2, 7]), ("sus4", [0, 5, 7]),
        ("m", [0, 3, 7]), ("min", [0, 3, 7]), ("major", [0, 4, 7]), ("maj", [0, 4, 7]),
        ("5", [0, 7]), ("7", [0, 4, 7, 10]),
    ]
    for key, ivs in table:
        if q == key or q.startswith(key):
            return ivs
    return None


def diatonic_triad(root_pc):
    if root_pc in GMIN_SCALE:
        i = GMIN_SCALE.index(root_pc)
        return [root_pc, GMIN_SCALE[(i + 2) % 7], GMIN_SCALE[(i + 4) % 7]]
    return [root_pc, (root_pc + 3) % 12, (root_pc + 7) % 12]


def _chord_tones(root_pc, quality):
    ivs = quality_intervals(quality)
    if ivs is None:
        return diatonic_triad(root_pc)
    tones = []
    for iv in ivs:
        pc = (root_pc + iv) % 12
        if pc not in tones:
            tones.append(pc)
    return tones


def _normalize_chord_dict(d, source, default_conf=0.55):
    root_pc = int(d["root_pc"]) % 12
    quality = str(d.get("quality") or d.get("detected") or "diatonic")
    conf = float(d.get("confidence", d.get("conf", default_conf)))
    evidence = list(d.get("evidence", [])) or [source]
    return {
        "beat": int(d.get("beat", 0)), "bar": int(d.get("bar", int(d.get("beat", 0)) // 4)),
        "beat_in_bar": int(d.get("beat_in_bar", int(d.get("beat", 0)) % 4 + 1)),
        "root_pc": root_pc, "quality": quality, "tones": _chord_tones(root_pc, quality),
        "confidence": max(0.0, min(1.0, conf)), "source": source, "evidence": evidence,
        "flags": list(d.get("flags", [])),
    }


def load_chords(chords_path=None, bass_notes=None):
    """Load per-beat chords (288). Prefer Agent A's facts/chords_v12.json if present; else legacy."""
    chords_path = Path(chords_path) if chords_path else None
    out = [None] * EC.N_BEATS
    if chords_path and chords_path.exists():
        raw = json.loads(chords_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            items = raw.get("chords") or raw.get("beat_chords") or []
        else:
            items = raw
        for d in items:
            beat = int(d.get("beat", int(d.get("bar", 0)) * 4 + int(d.get("beat_in_bar", 1)) - 1))
            if not (0 <= beat < EC.N_BEATS):
                continue
            cd = _normalize_chord_dict(d, "facts/chords_v12.json")
            cd["beat"] = beat; cd["bar"] = beat // 4; cd["beat_in_bar"] = beat % 4 + 1
            out[beat] = cd
        missing = [b for b, c in enumerate(out) if c is None]
        if not missing:
            return out, {"source": str(chords_path), "kind": "external_chord_facts", "n": len(items)}
        log(f"[chords] {chords_path} missing {len(missing)} beats; filling from legacy fallback")
    # legacy fallback from 07_分析数据.json beat_chords + original beat chroma + bass layer
    legacy = EC.beat_chords_legacy()["beat_chords"]
    chroma = EC.beat_chroma()
    bass_by_beat = collections.defaultdict(list)
    for n in (bass_notes or []):
        if n.get("part") != "6 Bass":
            continue
        for b in range(EC.N_BEATS):
            mid = b * 3 + 1.5
            if n["start_e8"] <= mid < n["end_e8"]:
                bass_by_beat[b].append(n["midi"] % 12)
    prev_root = KEY_TONIC_PC
    n_fallback_guess = 0
    for b in range(EC.N_BEATS):
        if out[b] is not None:
            prev_root = out[b]["root_pc"]
            continue
        c = legacy[b] if b < len(legacy) else {}
        root = int(c.get("root_pc", prev_root)) % 12
        src = c.get("bass_src", "guess")
        det = str(c.get("detected", "")).replace("?", "")
        maj3 = float(c.get("maj3", 0.0)); min3 = float(c.get("min3", 0.0))
        guess = (src == "guess")
        if guess:
            n_fallback_guess += 1
            if bass_by_beat.get(b):
                root = bass_by_beat[b][0]
            else:
                root = prev_root if prev_root is not None else KEY_TONIC_PC
            quality = "diatonic"
            conf = 0.35
        else:
            if "m7" in det.lower():
                quality = "m7"
            elif det.endswith("m") or det.endswith("min"):
                quality = "m"
            elif maj3 > 0.08:
                quality = "maj"
            elif min3 > 0.08:
                quality = "m"
            elif det.endswith("5"):
                quality = "diatonic"
            else:
                quality = "maj" if root in (3, 5, 10) else "diatonic"
            conf = 0.65 if src in ("both", "mus", "det") else 0.55
        top3 = [EC.PCN[i] for i in sorted(range(12), key=lambda i: -float(chroma[b, i]))[:3]]
        cd = _normalize_chord_dict({
            "beat": b, "bar": b // 4, "beat_in_bar": b % 4 + 1, "root_pc": root,
            "quality": quality, "confidence": conf,
            "evidence": [f"legacy_root={EC.PCN[int(c.get('root_pc', root))]}",
                         f"legacy_src={src}", f"beat_chroma_top3={','.join(top3)}"],
            "flags": (["guess"] if guess else []),
        }, "legacy_beat_chords+orig_chroma+bass_fallback", conf)
        out[b] = cd
        prev_root = root
    meta = {"source": str(DEFAULT_CHORDS) + " (absent -> fallback)", "kind": "legacy_beat_chords+orig_chroma",
            "n": EC.N_BEATS, "guess_beats_filled": n_fallback_guess,
            "note": "facts/chords_v12.json not present; legacy chords are read-only assumptions"}
    return out, meta


def build_support_chords(legacy_chords):
    """Fallback chord estimate from original beat chroma + g-minor diatonic triads.

    Used only when Agent A's facts/chords_v12.json is absent. Every added/revoiced note still
    carries its own cqt_rel + chord + chroma evidence so the integrator can re-run with A's chords.
    """
    import numpy as np
    chroma = EC.beat_chroma()
    names = {7: "Gm", 9: "Adim", 10: "Bb", 0: "Cm", 2: "Dm", 3: "Eb", 5: "F"}
    out = []
    for b in range(EC.N_BEATS):
        ch = chroma[b]
        best = None
        for i, r in enumerate(GMIN_SCALE):
            pcs = [r, GMIN_SCALE[(i + 2) % 7], GMIN_SCALE[(i + 4) % 7]]
            vec = np.zeros(12)
            vec[pcs] = 1.0
            score = float(np.dot(vec, ch))
            if best is None or score > best[0]:
                best = (score, r, pcs)
        score, r, pcs = best
        top3 = [EC.PCN[i] for i in sorted(range(12), key=lambda i: -float(ch[i]))[:3]]
        out.append({
            "beat": b, "bar": b // 4, "beat_in_bar": b % 4 + 1,
            "root_pc": r, "quality": names[r], "tones": pcs,
            "confidence": round(max(0.35, min(0.85, 0.35 + 0.35 * score)), 3),
            "source": "chroma_diatonic_fallback",
            "evidence": [f"orig_beat_chroma_fit={round(score, 3)}",
                         f"beat_chroma_top3={','.join(top3)}",
                         f"legacy_root={EC.PCN[legacy_chords[b]['root_pc']]}"],
            "flags": ["fallback_chroma_chord"],
        })
    return out


def chord_at(chords, slot):
    return chords[min(max(int(slot) // 3, 0), EC.N_BEATS - 1)]


def chord_runs_in_bar(chords, bar):
    """[(start_slot, end_slot, chord)] runs of constant (root_pc, tones) inside one bar."""
    runs = []
    for bi in range(4):
        c = chords[bar * 4 + bi]
        key = (c["root_pc"], tuple(sorted(c["tones"])))
        s = bar * 12 + bi * 3; e = s + 3
        if runs and runs[-1][2] == key and runs[-1][1] == s:
            runs[-1] = (runs[-1][0], e, key)
        else:
            runs.append((s, e, key))
    out = []
    for s, e, (root, tones) in runs:
        out.append((s, e, {"root_pc": root, "tones": list(tones)}))
    return out


def pcs_in_range(pcs, lo, hi):
    return sorted(m for m in range(lo, hi + 1) if m % 12 in set(pcs))


def role_pitch_from_chord(tone_name, root_pc, tones, lo, hi):
    """Map a chord-tone role (root/third/fifth) into MIDI range [lo, hi]."""
    r = root_pc
    if tone_name == "root":
        pcs = [r]
    elif tone_name == "fifth":
        pcs = [(r + 7) % 12]
    elif tone_name == "third":
        others = [t for t in tones if t not in (r, (r + 7) % 12)]
        if not others:
            return None
        pcs = [others[0]]
    else:
        return None
    cands = pcs_in_range(pcs, lo, hi)
    if not cands:
        return None
    mid = (lo + hi) / 2.0
    return min(cands, key=lambda m: abs(m - mid))


# ----------------------------------------------------------------------------- evidence helpers
def rel_at(slot, midi):
    return EC.cqt_rel(int(slot), int(midi))


_ACT_RMS = None


def slot_activity():
    global _ACT_RMS
    if _ACT_RMS is None:
        _ACT_RMS = EC.slot_audio()["o_rms"]
    return _ACT_RMS


def section_max_rms(sec):
    a, z = next((a, z) for nm, a, z in EC.SECTIONS if nm == sec)
    rms = slot_activity()
    return float(rms[a * 12:(z + 1) * 12].max())


def slot_active(slot, policy, sec_max=None):
    cfg = policy.get("activity", {})
    abs_min = float(cfg.get("abs_min_rms", 0.06))
    rel = float(cfg.get("rel_section_max", 0.30))
    r = float(slot_activity()[int(slot)])
    if r < abs_min:
        return False
    if sec_max is not None and r < rel * sec_max:
        return False
    return True


def note_confidence(rel, chord_conf, base=0.45, maxc=0.92):
    r = rel if rel is not None else 0.0
    return round(max(0.1, min(maxc, base + 0.35 * min(r, 1.0) + 0.2 * math.sqrt(max(chord_conf, 0.0)))), 3)


def chord_evidence(chord):
    return [f"chord_root={EC.PCN[chord['root_pc']]}", f"chord_quality={chord['quality']}",
            f"chord_conf={round(chord['confidence'], 2)}"]


# ----------------------------------------------------------------------------- stage 1/4: overlaps
def resolve_overlaps(notes, stage="initial"):
    """Resolve duplicate events and same-part same-pitch overlaps.

    Rules (deterministic):
      * same part+pitch+start: keep the event with stronger evidence (higher attack rel, then
        longer, then earlier original order); other dropped (reason duplicate_or_same_start).
      * later same-pitch onset inside an earlier note: trim the earlier note's end to the later
        onset (keeps both attacks; reason trim_earlier_to_next_onset).
    Returns (new_notes, log_entries, summary).
    """
    entries = []
    by_key = collections.OrderedDict()
    for i, n in enumerate(notes):
        by_key.setdefault((n["part"], n["midi"]), []).append((i, n))
    out = []
    n_exact = n_samestart = n_trim = 0
    for (part, midi), items in by_key.items():
        ordered = sorted(items, key=lambda x: (x[1]["start_e8"], -(x[1]["end_e8"] - x[1]["start_e8"]), x[0]))
        kept = []
        for idx, n in ordered:
            n = copy.deepcopy(n)
            rel = rel_at(n["start_e8"], midi)
            n["_rel"] = rel
            if not kept:
                kept.append(n); continue
            last = kept[-1]
            if n["start_e8"] == last["start_e8"]:
                same_same = (n["end_e8"] == last["end_e8"])
                def strength(x):
                    r = x.get("_rel")
                    return (round(r, 4) if r is not None else -1.0, x["end_e8"] - x["start_e8"],
                            -x.get("_orig_idx", 0))
                if "_orig_idx" not in last:
                    last["_orig_idx"] = 0
                n["_orig_idx"] = idx
                if strength(n) > strength(last):
                    dropped = last; kept[-1] = n
                else:
                    dropped = n
                if same_same:
                    n_exact += 1
                    reason = "duplicate_event_keep_stronger_evidence"
                else:
                    n_samestart += 1
                    reason = "same_start_same_pitch_conflict_keep_stronger_evidence"
                entries.append({
                    "stage": stage, "action": "dropped", "reason": reason, "part": part, "midi": midi,
                    "kept": {"start": kept[-1]["start_e8"], "end": kept[-1]["end_e8"],
                             "rel": round(kept[-1].get("_rel"), 3) if kept[-1].get("_rel") is not None else None},
                    "dropped": {"start": dropped["start_e8"], "end": dropped["end_e8"],
                                "rel": round(dropped.get("_rel"), 3) if dropped.get("_rel") is not None else None},
                })
                continue
            if n["start_e8"] < last["end_e8"]:
                old_end = last["end_e8"]
                last["end_e8"] = n["start_e8"]
                last.setdefault("evidence", []).append("overlap_trimmed_to_next_same_pitch_onset")
                if "overlap_trimmed" not in last.setdefault("flags", []):
                    last["flags"].append("overlap_trimmed")
                n_trim += 1
                entries.append({
                    "stage": stage, "action": "trimmed", "reason": "trim_earlier_to_next_same_pitch_onset",
                    "part": part, "midi": midi, "old": [last["start_e8"], old_end],
                    "new": [last["start_e8"], last["end_e8"]],
                    "trimmed_by": [n["start_e8"], n["end_e8"]],
                })
            kept.append(n)
        out.extend(kept)
    for n in out:
        n.pop("_rel", None); n.pop("_orig_idx", None)
    out.sort(key=lambda x: (x["part"], x["start_e8"], x["midi"]))
    summary = {"stage": stage, "dropped": n_exact + n_samestart, "exact_duplicates": n_exact,
               "same_start_conflicts": n_samestart, "trimmed": n_trim}
    return out, entries, summary


# ----------------------------------------------------------------------------- melody guard
def build_melody_guard(melody_notes):
    """Per-slot set of MIDI pitches sounding in Lead Melody + attack-slot set."""
    active = [set() for _ in range(EC.N_SLOTS)]
    attacks = [set() for _ in range(EC.N_SLOTS)]
    for n in melody_notes:
        if n.get("part") != "1 Lead Melody":
            continue
        s0, s1, m = int(n["start_e8"]), int(n["end_e8"]), int(n["midi"])
        attacks[s0].add(m)
        for s in range(max(0, s0), min(EC.N_SLOTS, s1)):
            active[s].add(m)
    return active, attacks


def melody_conflict(guard, start, end, midi):
    active, attacks = guard
    for s in range(max(0, start), min(EC.N_SLOTS, end)):
        if midi in active[s] or midi in attacks[s]:
            return True
    return False


def interval_overlaps(intervals, s, e):
    return any(not (e <= a or b <= s) for a, b in intervals)


# ----------------------------------------------------------------------------- stage 2: weak guitar
def cleanup_guitar_weak(notes, chords, guard, policy):
    """Revoice weak-evidence Guitar notes to supported chord tones within max semitones, else drop."""
    weak_rel = policy["weak_rel"]
    min_rel = policy["guitar_revoice_min_rel"]
    maxd = policy["guitar_revoice_max_semitones"]
    lo, hi = RANGES["4 Guitar"]
    log_entries = []
    stats = collections.Counter()
    weak_idx = []
    for i, n in enumerate(notes):
        if n["part"] != "4 Guitar":
            continue
        r = rel_at(n["start_e8"], n["midi"])
        if r is not None and r < weak_rel:
            weak_idx.append(i)
    weak_set = set(weak_idx)
    occupied = collections.defaultdict(list)
    for i, n in enumerate(notes):
        if n["part"] == "4 Guitar" and i not in weak_set:
            occupied[n["midi"]].append((n["start_e8"], n["end_e8"]))
    piano_by_midi = collections.defaultdict(list)
    for n in notes:
        if n["part"] == "3 Piano":
            piano_by_midi[n["midi"]].append((n["start_e8"], n["end_e8"]))
    out = []
    for i, n in enumerate(notes):
        if i not in weak_set:
            out.append(n); continue
        s, e, m = n["start_e8"], n["end_e8"], n["midi"]
        old_rel = rel_at(s, m)
        chord = chord_at(chords, s)
        pcs = set(chord["tones"])
        best = None
        for mm in range(max(lo, m - maxd), min(hi, m + maxd) + 1):
            if mm == m or mm % 12 not in pcs:
                continue
            rr = rel_at(s, mm)
            if rr is None or rr < min_rel:
                continue
            if melody_conflict(guard, s, e, mm):
                continue
            if interval_overlaps(occupied[mm], s, e):
                continue
            if interval_overlaps(piano_by_midi[mm], s, e):
                continue
            same_pc = 1 if (mm % 12 == m % 12) else 0
            cand = (round(rr, 3), same_pc, -abs(mm - m), mm)
            if best is None or cand > best:
                best = cand
        if best is not None:
            rr, same_pc, negd, mm = best
            new_n = copy.deepcopy(n)
            new_n["midi"] = mm
            new_n["source"] = "guitar_weak_revoice_v12"
            new_n["confidence"] = round(min(0.9, 0.45 + 0.45 * rr), 3)
            new_n["evidence"] = [
                f"old_midi={m}", f"old_rel={round(old_rel, 3) if old_rel is not None else None}",
                f"cqt_rel={rr}", f"revoice_shift={mm - m}", *chord_evidence(chord),
                f"rule=weak_revoice_within_{maxd}st",
            ]
            new_n["flags"] = list(dict.fromkeys(list(n.get("flags", [])) + ["revoiced"]))
            occupied[mm].append((s, e))
            out.append(new_n)
            stats["revoiced"] += 1
            log_entries.append({
                "action": "revoiced", "part": "4 Guitar", "start": s, "end": e,
                "old_midi": m, "old_rel": round(old_rel, 3) if old_rel is not None else None,
                "new_midi": mm, "new_rel": rr, "shift": mm - m,
                "chord_root": EC.PCN[chord["root_pc"]], "chord_quality": chord["quality"],
                "reason": "rel<0.25 -> supported chord tone",
            })
        else:
            stats["dropped"] += 1
            log_entries.append({
                "action": "dropped", "part": "4 Guitar", "start": s, "end": e, "old_midi": m,
                "old_rel": round(old_rel, 3) if old_rel is not None else None,
                "chord_root": EC.PCN[chord["root_pc"]], "chord_quality": chord["quality"],
                "reason": "rel<0.25 and no supported chord tone within %dst" % maxd,
            })
    return out, log_entries, dict(stats)


# ----------------------------------------------------------------------------- stage 3: band fills
def band_diffs_from_audit(audit_path):
    p = Path(audit_path)
    if not p.exists():
        return {}
    a = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for nm, s in (a.get("production", {}).get("sections") or {}).items():
        out[nm] = dict(s.get("band_diffs_dB") or {})
    return out


def trim_section_bleeds(notes, diffs, policy):
    """Trim high-register Strings notes from the previous section bleeding into Outro.

    Only pitches that contribute to the high band excess (Strings midi>=67) are trimmed; low/mid
    Piano/Strings crossings from bar 67 are kept (they support Outro lowmid/mid)."""
    entries = []
    if not policy.get("enabled", True):
        return notes, entries
    trig = policy["excess_trigger_db"]
    cfg = policy["outro_trim_boundary"]
    if not cfg.get("enabled", True):
        return notes, entries
    parts = set(cfg.get("parts", ["2 Strings"]))
    min_midi = int(cfg.get("min_midi", 67))
    out = []
    for n in notes:
        if (diffs.get("Outro", {}).get("high_2_6k", 0) or 0) > trig:
            b = cfg["section_start_bar"]
            boundary = b * 12
            if (n["start_e8"] < boundary < n["end_e8"] and n["end_e8"] <= (b + 4) * 12
                    and n["part"] in parts and n["midi"] >= min_midi):
                old_end = n["end_e8"]
                nn = copy.deepcopy(n)
                nn["end_e8"] = boundary
                nn.setdefault("evidence", []).append("trimmed_at_outro_boundary_for_high_band_excess")
                nn.setdefault("flags", []).append("section_boundary_trim")
                entries.append({
                    "action": "trimmed", "reason": "cross_section_bleed_into_Outro_high_excess",
                    "part": n["part"], "midi": n["midi"], "old": [n["start_e8"], old_end],
                    "new": [n["start_e8"], boundary],
                })
                out.append(nn)
                continue
        out.append(n)
    return out, entries


def make_note(part, start, end, midi, source, confidence, evidence, flags=None):
    return {"part": part, "start_e8": int(start), "end_e8": int(end), "midi": int(midi),
            "layer": "accompaniment", "source": source, "confidence": float(round(confidence, 3)),
            "evidence": [str(x) for x in evidence], "flags": list(flags or [])}


def add_intro_lowmid(notes, chords, guard, diffs, policy, log_entries):
    """Guitar low-mid eighth arpeggio in Intro (role: rhythmic broken chord)."""
    cfg = policy["intro_lowmid"]
    d = diffs.get("Intro", {}).get("lowmid_150_500", 0.0)
    if not cfg.get("enabled", True) or not policy.get("enabled", True) or d > -policy["deficit_trigger_db"]:
        return notes, {"added": 0, "skipped": 0}
    part = cfg["part"]; lo, hi = cfg["range"]; pattern = cfg["pattern"]; min_rel = cfg["min_rel"]
    n_per_slot = int(cfg.get("notes_per_slot", 1))
    sec_max = section_max_rms("Intro")
    added = 0; skipped = 0
    new_notes = []
    for bar in range(0, 5):
        for slot in range(bar * 12, (bar + 1) * 12):
            if not slot_active(slot, policy, sec_max):
                skipped += 1
                continue
            chord = chord_at(chords, slot)
            role = pattern[(slot - bar * 12) % len(pattern)]
            preferred = role_pitch_from_chord(role, chord["root_pc"], chord["tones"], lo, hi)
            cands = []
            for m in pcs_in_range(chord["tones"], lo, hi):
                rr = rel_at(slot, m)
                if rr is None or rr < min_rel:
                    continue
                if melody_conflict(guard, slot, slot + 1, m):
                    continue
                score = rr + (0.25 if m == preferred else 0.0) + (0.10 if m <= 47 else 0.0)
                cands.append((score, rr, m))
            if not cands:
                skipped += 1
                continue
            cands.sort(reverse=True)
            used = []
            for k in range(min(n_per_slot, len(cands))):
                score, rr, m = cands[k]
                if m in used:
                    continue
                used.append(m)
                ev = [f"cqt_rel={round(rr, 3)}", *chord_evidence(chord),
                      f"role_pattern={role if k == 0 else 'harmony_fill'}",
                      "section=Intro", "target_band=lowmid_150_500",
                      f"deficit_db={d}"]
                conf = note_confidence(rr, chord["confidence"])
                flags = ["section_balance"]
                if conf < 0.4:
                    flags.append("guessed")
                new_notes.append(make_note(part, slot, slot + 1, m, "guitar_intro_lowmid_arp_v12",
                                           conf, ev, flags))
                added += 1
    log_entries.append({"action": "added", "kind": "intro_lowmid", "part": part, "count": added,
                        "skipped_slots": skipped, "deficit_db": d})
    return notes + new_notes, {"added": added, "skipped": skipped}


def add_intro_pads(notes, chords, guard, diffs, policy, log_entries):
    """Sustained Strings / Piano low-mid pads in Intro active chord runs (target lowmid band)."""
    cfg = policy.get("intro_pad", {})
    d = diffs.get("Intro", {}).get("lowmid_150_500", 0.0)
    if not cfg.get("enabled", True) or not policy.get("enabled", True) or d > -policy["deficit_trigger_db"]:
        return notes, {}
    sec_max = section_max_rms("Intro")
    guitar_iv = collections.defaultdict(list)
    for n in notes:
        if n["part"] == "4 Guitar":
            guitar_iv[n["midi"]].append((n["start_e8"], n["end_e8"]))
    out_stats = {}
    for part, pcfg in cfg.get("parts", {}).items():
        source = ("strings_intro_lowmid_pad_v12" if part == "2 Strings"
                  else "piano_intro_lowmid_pad_v12" if part == "3 Piano" else "intro_lowmid_pad_v12")
        new_notes = []
        weak = 0
        for bar in range(0, 5):
            for s, e, cr in chord_runs_in_bar(chords, bar):
                active = [x for x in range(s, e) if slot_active(x, policy, sec_max)]
                if not active:
                    continue
                rs, re_ = min(active), max(active) + 1
                chord = chord_at(chords, s)
                for role, lo, hi in pcfg.get("roles", []):
                    m = role_pitch_from_chord(role, chord["root_pc"], chord["tones"], lo, hi)
                    if m is None:
                        continue
                    # avoid new Piano/Guitar unison (P x G gate): shift octave or skip
                    if part == "3 Piano" and interval_overlaps(guitar_iv[m], rs, re_):
                        alt = None
                        for cand in (m + 12, m - 12):
                            if lo <= cand <= hi and not interval_overlaps(guitar_iv[cand], rs, re_) \
                                    and not melody_conflict(guard, rs, re_, cand):
                                alt = cand
                                break
                        if alt is None:
                            continue
                        m = alt
                    if melody_conflict(guard, rs, re_, m):
                        continue
                    rr = rel_at(rs, m)
                    if rr is not None and rr < 0.25:
                        weak += 1
                    ev = [f"cqt_rel={round(rr, 3) if rr is not None else None}", *chord_evidence(chord),
                          f"role={role}", "section=Intro", "target_band=lowmid_150_500",
                          f"deficit_db={d}"]
                    conf = note_confidence(rr if rr is not None else 0.0, chord["confidence"])
                    flags = ["section_balance", "low_pad"]
                    if rr is None or rr < 0.25:
                        flags.append("guessed")
                    new_notes.append(make_note(part, rs, re_, m, source, conf, ev, flags))
        out_stats[part] = {"added": len(new_notes), "weak_rel_notes": weak}
        log_entries.append({"action": "added", "kind": "intro_pad", "part": part,
                            "count": len(new_notes), "weak_rel_notes": weak, "deficit_db": d})
        notes = notes + new_notes
    return notes, out_stats


def add_high_guitar_air(notes, chords, guard, diffs, policy, log_entries):
    """High-register Guitar chord-tone accents in sections with air deficit (fix air band)."""
    cfg = policy["high_guitar"]
    if not cfg.get("enabled", True) or not policy.get("enabled", True):
        return notes, {}
    part = cfg["part"]; lo, hi = cfg["range"]; min_rel = cfg["min_rel"]
    weights = {int(k): v for k, v in cfg["weights"].items()}
    stats = {}
    for sec, scfg in cfg["sections"].items():
        d = diffs.get(sec, {}).get("air_6_11k", 0.0)
        if d > -policy["deficit_trigger_db"]:
            stats[sec] = {"added": 0, "reason": "not_deficient", "deficit_db": d}
            continue
        sec_bounds = next((a, z) for nm, a, z in EC.SECTIONS if nm == sec)
        max_notes = int(scfg.get("max_notes", 6)); max_per_bar = int(scfg.get("max_per_bar", 2))
        max_per_slot = int(scfg.get("max_per_slot", 1))
        occupied = collections.defaultdict(list)
        for n in notes:
            if n["part"] == part:
                occupied[n["midi"]].append((n["start_e8"], n["end_e8"]))
        sec_max = section_max_rms(sec)
        bar_cands = {}
        for bar in range(sec_bounds[0], sec_bounds[1] + 1):
            cands = []
            for slot in range(bar * 12, (bar + 1) * 12):
                if not slot_active(slot, policy, sec_max):
                    continue
                chord = chord_at(chords, slot)
                for m in pcs_in_range(chord["tones"], lo, hi):
                    rr = rel_at(slot, m)
                    if rr is None or rr < min_rel:
                        continue
                    if melody_conflict(guard, slot, slot + 1, m):
                        continue
                    score = rr * weights.get(m, 0.8)
                    cands.append((score, rr, slot, m))
            cands.sort(reverse=True)
            bar_cands[bar] = cands
        chosen = []
        used_slots = collections.Counter()
        added_per_bar = collections.Counter()
        bars = list(bar_cands.keys())
        while len(chosen) < max_notes:
            progressed = False
            for bar in bars:
                if len(chosen) >= max_notes:
                    break
                if added_per_bar[bar] >= max_per_bar:
                    continue
                for cand in bar_cands[bar]:
                    score, rr, slot, m = cand
                    if used_slots[slot] >= max_per_slot:
                        continue
                    if interval_overlaps(occupied[m], slot, slot + 1):
                        continue
                    if melody_conflict(guard, slot, slot + 1, m):
                        continue
                    chord = chord_at(chords, slot)
                    ev = [f"cqt_rel={round(rr, 3)}", f"air_weight={weights.get(m, 0.8)}",
                          *chord_evidence(chord), f"section={sec}", "target_band=air_6_11k",
                          f"deficit_db={d}"]
                    conf = note_confidence(rr, chord["confidence"], base=0.40, maxc=0.88)
                    flags = ["section_balance", "high_register_accent"]
                    if m > RANGES["4 Guitar"][1]:
                        flags.append("high_register_extension")
                    if conf < 0.4:
                        flags.append("guessed")
                    chosen.append(make_note(part, slot, slot + 1, m, "guitar_high_air_accent_v12",
                                            conf, ev, flags))
                    occupied[m].append((slot, slot + 1))
                    used_slots[slot] += 1
                    added_per_bar[bar] += 1
                    progressed = True
                    break
            if not progressed:
                break
        stats[sec] = {"added": len(chosen), "max_notes": max_notes, "deficit_db": d,
                      "pitches": dict(collections.Counter(n["midi"] for n in chosen)),
                      "bars": dict(collections.Counter(n["start_e8"] // 12 for n in chosen))}
        notes = notes + chosen
        log_entries.append({"action": "added", "kind": "high_guitar_air", "section": sec,
                            "part": part, "count": len(chosen), "deficit_db": d,
                            "pitches": stats[sec]["pitches"], "bars": stats[sec]["bars"]})
    return notes, stats


def add_E_low_pad(notes, chords, guard, diffs, policy, log_entries):
    """Strings sustained low root+fifth pad in E bars (fix low band)."""
    cfg = policy["E_low_pad"]
    d = diffs.get("E", {}).get("low_30_150", 0.0)
    if not cfg.get("enabled", True) or not policy.get("enabled", True) or d > -policy["deficit_trigger_db"]:
        return notes, {"added": 0}
    part = cfg["part"]; lo, hi = cfg["range"]; min_rel = cfg["min_rel"]
    sec_max = section_max_rms("E")
    new_notes = []
    weak = 0
    removed_existing = 0
    trimmed_existing = 0
    kept = list(notes)
    for bar in range(51, 68):
        s, e = bar * 12, (bar + 1) * 12
        bar_rms = [float(slot_activity()[x]) for x in range(s, e)]
        if not slot_active(s, policy, sec_max) or max(bar_rms) < float(policy.get("activity", {}).get("abs_min_rms", 0.06)):
            continue
        chord = chord_at(chords, s)
        root = role_pitch_from_chord("root", chord["root_pc"], chord["tones"], lo, hi)
        fifth = role_pitch_from_chord("fifth", chord["root_pc"], chord["tones"], lo, hi)
        third = role_pitch_from_chord("third", chord["root_pc"], chord["tones"], lo, hi)
        for role, m in (("root", root), ("fifth", fifth), ("third", third)):
            if m is None:
                continue
            if melody_conflict(guard, s, e, m):
                continue
            rr = rel_at(s, m)
            rr2 = rel_at(s, m + 12) if m + 12 <= 56 else None
            if (rr is None or rr < min_rel) and rr2 is not None and rr2 >= min_rel and m + 12 <= 56:
                m = m + 12; rr = rr2; role += "_octave_up"
            if rr is None or rr < min_rel:
                weak += 1
            ps, pe = s, e
            # the sustained low pad replaces same-part same-pitch notes inside its span
            conflict_drop = []
            skip_pad = False
            for i, n in enumerate(kept):
                if n["part"] != part or n["midi"] != m:
                    continue
                if n["start_e8"] >= pe or n["end_e8"] <= ps:
                    continue
                if n["start_e8"] < ps:
                    if n["end_e8"] > ps:
                        old_end = n["end_e8"]
                        n["end_e8"] = ps
                        n.setdefault("evidence", []).append("trimmed_before_sustained_low_pad")
                        if "low_pad_trimmed" not in n.setdefault("flags", []):
                            n["flags"].append("low_pad_trimmed")
                        trimmed_existing += 1
                        log_entries.append({"action": "trimmed", "reason": "trimmed_before_sustained_low_pad",
                                            "part": part, "midi": m, "old": [n["start_e8"], old_end],
                                            "new": [n["start_e8"], ps], "source": n.get("source")})
                elif n["start_e8"] >= ps and n["end_e8"] <= pe:
                    conflict_drop.append(i)
                else:  # starts inside pad, extends beyond it -> let existing continue, shorten pad
                    pe = min(pe, n["start_e8"])
                    if pe <= ps:
                        skip_pad = True
                    break
            for i in sorted(conflict_drop, reverse=True):
                n = kept.pop(i)
                removed_existing += 1
                log_entries.append({"action": "dropped", "reason": "replaced_by_sustained_low_pad",
                                    "part": part, "midi": m, "start": n["start_e8"], "end": n["end_e8"],
                                    "source": n.get("source")})
            if skip_pad:
                continue
            ev = [f"cqt_rel={round(rr, 3) if rr is not None else None}", *chord_evidence(chord),
                  f"role={role}", "section=E", "target_band=low_30_150", f"deficit_db={d}",
                  "wins_over_same_pitch_v11_sustain"]
            conf = note_confidence(rr if rr is not None else 0.0, chord["confidence"])
            flags = ["section_balance", "low_pad"]
            if rr is None or rr < 0.25:
                flags.append("guessed")
            new_notes.append(make_note(part, ps, pe, m, "strings_low_pad_v12", conf, ev, flags))
    log_entries.append({"action": "added", "kind": "E_low_pad", "part": part,
                        "count": len(new_notes), "weak_rel_notes": weak, "deficit_db": d,
                        "removed_existing_same_pitch": removed_existing,
                        "trimmed_existing_before_pad": trimmed_existing})
    return kept + new_notes, {"added": len(new_notes), "weak_rel_notes": weak,
                              "removed_existing_same_pitch": removed_existing,
                              "trimmed_existing_before_pad": trimmed_existing}


def add_outro_piano_arp(notes, chords, guard, diffs, policy, log_entries):
    """Piano broken-chord arpeggio in Outro (fix lowmid + mid), tones filtered by orig chroma."""
    import numpy as np
    cfg = policy["outro_piano_arp"]
    dl = diffs.get("Outro", {}).get("lowmid_150_500", 0.0)
    dm = diffs.get("Outro", {}).get("mid_500_2k", 0.0)
    if not cfg.get("enabled", True) or not policy.get("enabled", True):
        return notes, {"added": 0}
    if dl > -policy["deficit_trigger_db"] and dm > -policy["deficit_trigger_db"]:
        return notes, {"added": 0}
    part = cfg["part"]; lo, hi = cfg["range"]; min_rel = cfg["min_rel"]
    b0, b1 = cfg["bars"]
    ratio = float(cfg.get("chroma_ratio", 0.20)); max_pcs = int(cfg.get("max_pcs", 3))
    min_energy = float(cfg.get("min_energy", 0.12))
    n_per_slot = int(cfg.get("notes_per_slot", 1))
    beat_chroma = EC.beat_chroma()
    sec_max = section_max_rms("Outro")
    new_notes = []
    weak = 0
    skipped_silent = 0
    for bar in range(b0, b1 + 1):
        for slot in range(bar * 12, (bar + 1) * 12):
            beat = slot // 3
            chord = chord_at(chords, slot)
            ch = beat_chroma[beat]
            mx = float(ch.max())
            if mx < min_energy or not slot_active(slot, policy, sec_max):
                skipped_silent += 1
                continue
            ranked = sorted(GMIN_SCALE, key=lambda pc: -float(ch[pc]))
            pcs = [pc for pc in ranked[:max_pcs] if float(ch[pc]) >= ratio * mx and float(ch[pc]) > 0.02]
            if not pcs:
                pcs = [max(GMIN_SCALE, key=lambda pc: float(ch[pc]))]
            order = pcs_in_range(pcs, lo, hi)
            if not order:
                continue
            seq = order + order[-2:0:-1]
            m0 = seq[(slot - bar * 12) % len(seq)]
            cands = []
            for mm in order:
                rr = rel_at(slot, mm)
                if rr is None or rr < min_rel:
                    continue
                if melody_conflict(guard, slot, slot + 1, mm):
                    continue
                cands.append((rr + (0.2 if mm == m0 else 0.0) + 0.3 * float(ch[mm % 12]), rr, mm))
            if not cands:
                alt = [(rel_at(slot, mm) or 0.0, rel_at(slot, mm) or 0.0, mm) for mm in order
                       if not melody_conflict(guard, slot, slot + 1, mm)]
                if not alt:
                    continue
                cands = [max(alt)]
            cands.sort(reverse=True)
            used = []
            for k in range(min(n_per_slot, len(cands))):
                score, rr, mm = cands[k]
                if mm in used:
                    continue
                used.append(mm)
                if rr < 0.25:
                    weak += 1
                ev = [f"cqt_rel={round(rr, 3)}",
                      f"orig_chroma_pc={EC.PCN[mm % 12]}:{round(float(ch[mm % 12]), 2)}",
                      f"chroma_tones={','.join(EC.PCN[p] for p in pcs)}",
                      *chord_evidence(chord), f"role=broken_chord_{'a' if k == 0 else 'b'}",
                      "section=Outro", "target_bands=lowmid_150_500,mid_500_2k",
                      f"deficits_db=lowmid:{dl},mid:{dm}"]
                conf = note_confidence(rr, chord["confidence"])
                flags = ["section_balance", "chroma_filtered_chord_tones"]
                if rr < 0.25:
                    flags.append("guessed")
                new_notes.append(make_note(part, slot, slot + 1, mm, "piano_outro_arpeggio_v12",
                                           conf, ev, flags))
    log_entries.append({"action": "added", "kind": "outro_piano_arp", "part": part,
                        "count": len(new_notes), "weak_rel_notes": weak, "skipped_silent_beats": skipped_silent,
                        "deficits_db": {"lowmid": dl, "mid": dm}})
    return notes + new_notes, {"added": len(new_notes), "weak_rel_notes": weak,
                               "skipped_silent_beats": skipped_silent}


def add_outro_mid_pad(notes, chords, guard, diffs, policy, log_entries):
    """Sustained, playable mid-register pad in Outro (integration fix for merged melody/bass).

    Adds long notes with original CQT support (mean rel over the span >= min_mean_rel); skips
    melody-conflicting pitches; never exceeds instrument range (Strings 36-96).
    """
    cfg = policy.get("outro_mid_pad", {})
    if not cfg.get("enabled", True) or not policy.get("enabled", True):
        return notes, {"added": 0}
    added = []
    for spec in cfg.get("specs", []):
        part = spec["part"]; midi = int(spec["midi"]); source = spec.get("source", "outro_mid_pad_v12")
        min_mean = float(spec.get("min_mean_rel", 0.15))
        for s, e in spec.get("spans", []):
            if melody_conflict(guard, s, e, midi):
                continue
            rels = [rel_at(k, midi) for k in range(s, e)]
            if any(r is None for r in rels):
                continue
            mean_rel = sum(rels) / max(len(rels), 1)
            if mean_rel < min_mean:
                continue
            conf = round(min(0.9, 0.4 + mean_rel), 2)
            ev = [f"mean_cqt_rel={mean_rel:.2f}", f"min_cqt_rel={min(rels):.2f}",
                  "section=Outro", "target_band=mid_500_2k", "outro_mid_pad"]
            flags = ["section_balance", "outro_mid_pad"]
            added.append(make_note(part, s, e, midi, source, conf, ev, flags))
    log_entries.append({"action": "added", "kind": "outro_mid_pad", "count": len(added),
                        "notes": [[n["part"], n["midi"], n["start_e8"], n["end_e8"]] for n in added]})
    return notes + added, {"added": len(added),
                           "notes": [[n["part"], n["midi"], n["start_e8"], n["end_e8"]] for n in added]}


def enforce_redundancy_budget(notes, melody, bass, policy, baseline_section_attacks=None):
    """Keep simultaneous pitched-note p90 <= policy max (v11 sits exactly at 12.0) while additions
    are made in dense sections: trim sustained accompaniment notes (attack preserved) or, if no
    sustain exists, drop a redundant unison / weakest accompaniment attack in the densest slots.
    Melody / bass / drums are never modified."""
    cfg = policy.get("redundancy", {})
    if not cfg.get("enabled", True):
        return notes, [], {"enabled": False}
    max_slots_gt = int(cfg.get("max_slots_gt", 84))
    protect = set(cfg.get("protect_sources", []))

    def counts():
        active = [set() for _ in range(EC.N_SLOTS)]
        for n in melody:
            if n["part"] == "7 Drums": continue
            for s in range(max(0, n["start_e8"]), min(EC.N_SLOTS, n["end_e8"])):
                active[s].add((n["part"], n["midi"]))
        for n in bass:
            if n["part"] == "7 Drums": continue
            for s in range(max(0, n["start_e8"]), min(EC.N_SLOTS, n["end_e8"])):
                active[s].add((n["part"], n["midi"]))
        for n in notes:
            if n["part"] == "7 Drums": continue
            for s in range(max(0, n["start_e8"]), min(EC.N_SLOTS, n["end_e8"])):
                active[s].add((n["part"], n["midi"]))
        return active

    def active_other_parts(active, slot, part, midi):
        # melody/bass or another accompaniment part sounding same midi at slot
        if any(p != part and m == midi for p, m in active[slot]):
            return True
        return False

    active = counts()
    sim_before = [len(a) for a in active]
    slots_gt_before = sum(1 for x in sim_before if x > 12)
    log_entries = []
    sec_attacks = collections.Counter()
    for n in notes:
        sec_attacks[EC.section_of_bar(n["start_e8"] // 12)] += 1
    floor_attacks = {}
    if baseline_section_attacks:
        for sec, k in baseline_section_attacks.items():
            floor_attacks[sec] = int(math.floor(0.85 * k))
    else:
        floor_attacks = {sec: 0 for sec, _, _ in EC.SECTIONS}
    trimmed = 0; dropped = 0
    guard_iter = 0
    while True:
        guard_iter += 1
        if guard_iter > 6000:
            break
        gt = [s for s in range(EC.N_SLOTS) if len(active[s]) > 12]
        if len(gt) <= max_slots_gt:
            break
        slot_order = sorted(gt, key=lambda s: (-len(active[s]), s))
        acted = False
        for slot in slot_order:
            tris = []
            for i, n in enumerate(notes):
                if n["start_e8"] <= slot < n["end_e8"]:
                    rel = rel_at(n["start_e8"], n["midi"])
                    prot = 1 if n.get("source") in protect else 0
                    unison = 1 if active_other_parts(active, slot, n["part"], n["midi"]) else 0
                    sustain = n["start_e8"] < slot
                    tris.append((sustain, prot, unison, rel if rel is not None else 1.0,
                                 -(n["end_e8"] - n["start_e8"]), i))
            if not tris:
                continue

            def key_sustain(t):
                sustain, prot, unison, rel, negdur, i = t
                return (0 if sustain else 1, 0 if unison else 1, prot, rel, negdur)

            tris.sort(key=key_sustain)
            for sustain, prot, unison, rel, negdur, i in tris:
                n = notes[i]
                if sustain:
                    old = n["end_e8"]
                    n["end_e8"] = slot
                    n.setdefault("evidence", []).append("sustain_trimmed_for_simultaneous_p90_budget")
                    if "redundancy_trimmed" not in n.setdefault("flags", []):
                        n["flags"].append("redundancy_trimmed")
                    log_entries.append({"action": "trimmed", "reason": "simultaneous_p90_budget",
                                        "part": n["part"], "midi": n["midi"], "slot": slot,
                                        "old": [n["start_e8"], old], "new": [n["start_e8"], n["end_e8"]],
                                        "source": n.get("source"), "unison": bool(unison)})
                    trimmed += 1
                    acted = True
                    break
                else:
                    if n.get("source") in protect:
                        continue
                    sec = EC.section_of_bar(n["start_e8"] // 12)
                    if sec_attacks[sec] - 1 < floor_attacks.get(sec, 0):
                        continue
                    if not (rel < 0.25 or unison):
                        continue
                    log_entries.append({"action": "dropped",
                                        "reason": "simultaneous_p90_budget_weak_or_unison",
                                        "part": n["part"], "midi": n["midi"], "start": n["start_e8"],
                                        "end": n["end_e8"], "rel": round(rel, 3),
                                        "source": n.get("source"), "unison": bool(unison)})
                    notes.pop(i)
                    sec_attacks[sec] -= 1
                    dropped += 1
                    acted = True
                    break
            if acted:
                break
        if not acted:
            break
        active = counts()
    sim_after = [len(a) for a in active]
    import numpy as np
    p90_before = float(np.percentile(sim_before, 90))
    p90_after = float(np.percentile(sim_after, 90))
    stats = {"trimmed": trimmed, "dropped": dropped,
             "p90_before": round(p90_before, 1), "p90_after": round(p90_after, 1),
             "slots_gt_12_before": slots_gt_before,
             "slots_gt_12_after": sum(1 for x in sim_after if x > 12),
             "mean_before": round(float(np.mean(sim_before)), 2),
             "mean_after": round(float(np.mean(sim_after)), 2)}
    return notes, log_entries, stats


# ----------------------------------------------------------------------------- stats / main build
def section_density(notes, melody, bass, drums):
    out = {}
    allb = {"accompaniment": notes, "melody": melody, "harmony_bass": bass, "drums": drums}
    for nm, a, z in EC.SECTIONS:
        sl0, sl1 = a * 12, (z + 1) * 12
        acc_n = [n for n in notes if sl0 <= n["start_e8"] < sl1]
        cnt = []
        for s in range(sl0, sl1):
            k = 0
            for role in ("accompaniment", "melody", "harmony_bass"):
                for n in allb[role]:
                    if n["start_e8"] <= s < n["end_e8"]:
                        k += 1
            cnt.append(k)
        out[nm] = {"accompaniment_attacks": len(acc_n),
                   "accompaniment_by_part": dict(collections.Counter(n["part"] for n in acc_n)),
                   "simultaneous_pitched_mean": round(sum(cnt) / max(len(cnt), 1), 2)}
    return out


def build(base_path, out_path, chords_path, audit_path, log_path=None, policy=None):
    policy = copy.deepcopy(DEFAULT_POLICY if policy is None else policy)
    base = json.loads(Path(base_path).read_text(encoding="utf-8"))
    notes = copy.deepcopy(base["notes"])
    for n in notes:
        n.setdefault("source", "v11_build_pipeline")
        n.setdefault("confidence", 1.0)
        n.setdefault("evidence", [])
        n.setdefault("flags", [])

    layers_dir = ROOT / "layers"
    melody = json.loads((layers_dir / "melody_v12.json").read_text(encoding="utf-8"))["notes"]
    bass_layer = json.loads((layers_dir / "harmony_bass_v12.json").read_text(encoding="utf-8"))["notes"]
    drums = json.loads((layers_dir / "drums_v12.json").read_text(encoding="utf-8"))["notes"]
    before_density = section_density(notes, melody, bass_layer, drums)

    chords, chords_meta = load_chords(chords_path, bass_layer)
    if chords_meta["kind"].startswith("legacy"):
        legacy_chords = chords
        chords = build_support_chords(legacy_chords)
        chords_meta["support_chords_for_additions"] = "chroma_diatonic_fallback"
        chords_meta["note"] = ("facts/chords_v12.json not present; legacy beat_chords are the base, "
                               "added/reviced notes use g-minor diatonic triads chosen by original beat chroma")
    else:
        chords_meta["support_chords_for_additions"] = "external_chord_facts"
    guard = build_melody_guard(melody)
    diffs = band_diffs_from_audit(audit_path)
    log_entries = []
    base_sec_attacks = {nm: sum(1 for n in base["notes"]
                                if a * 12 <= n["start_e8"] <= z * 12 + 11)
                        for nm, a, z in EC.SECTIONS}

    notes, entries, ov1 = resolve_overlaps(notes, stage="initial_v11_cleanup")
    log_entries += entries

    notes, entries, guitar_weak = cleanup_guitar_weak(notes, chords, guard, policy)
    log_entries += entries

    notes, entries = trim_section_bleeds(notes, diffs, policy)
    log_entries += entries
    notes, intro_low_stats = add_intro_lowmid(notes, chords, guard, diffs, policy, log_entries)
    notes, intro_pad_stats = add_intro_pads(notes, chords, guard, diffs, policy, log_entries)
    notes, high_air_stats = add_high_guitar_air(notes, chords, guard, diffs, policy, log_entries)
    notes, e_low_stats = add_E_low_pad(notes, chords, guard, diffs, policy, log_entries)
    notes, outro_arp_stats = add_outro_piano_arp(notes, chords, guard, diffs, policy, log_entries)
    notes, outro_pad_stats = add_outro_mid_pad(notes, chords, guard, diffs, policy, log_entries)

    notes, entries, ov2 = resolve_overlaps(notes, stage="post_additions")
    log_entries += entries

    notes, entries, red_stats = enforce_redundancy_budget(notes, melody, bass_layer, policy,
                                                          baseline_section_attacks=base_sec_attacks)
    log_entries += entries

    # contract convention: guessed notes must be low confidence (<0.4)
    guessed = [n for n in notes if "guessed" in n.get("flags", [])
               and n.get("source") not in ("v11_build_pipeline", "")]
    for n in guessed:
        if float(n.get("confidence", 0.0)) >= 0.4:
            n["confidence"] = 0.39
    guessed_summary = [{"part": n["part"], "start_e8": n["start_e8"], "end_e8": n["end_e8"],
                        "midi": n["midi"], "source": n["source"], "confidence": n["confidence"],
                        "evidence": n.get("evidence", [])[:4]} for n in guessed]
    added_ev = collections.defaultdict(list)
    for n in notes:
        if n.get("source") not in ("v11_build_pipeline", ""):
            added_ev[n["source"]].append(n)

    layer = {"layer": "accompaniment", "version": "v12", "notes": notes, "metadata": {}}
    C.LayerOutput.from_dict(layer, allow_overlap=False)

    after_density = section_density(notes, melody, bass_layer, drums)
    meta = {
        "owner": "Agent C (accompaniment)",
        "base": str(base_path),
        "generator": "10_总谱工程/scripts/flow/accompaniment.py",
        "chords_source": chords_meta,
        "baseline_audit": str(audit_path),
        "sections_band_diff_baseline_db": diffs,
        "overlap_resolution": {"initial": ov1, "post_additions": ov2,
                               "total_dropped": ov1["dropped"] + ov2["dropped"],
                               "total_trimmed": ov1["trimmed"] + ov2["trimmed"]},
        "guitar_weak_cleanup": guitar_weak,
        "band_balancing": {"intro_lowmid": intro_low_stats, "intro_pad": intro_pad_stats,
                           "high_guitar_air": high_air_stats,
                           "E_low_pad": e_low_stats, "outro_piano_arp": outro_arp_stats,
                           "outro_mid_pad": outro_pad_stats},
        "redundancy_budget": red_stats,
        "baseline_section_accompaniment_attacks": base_sec_attacks,
        "source_counts": dict(collections.Counter(n["source"] for n in notes)),
        "density_before": before_density, "density_after": after_density,
        "policy": policy,
        "instrument_types_unchanged": True,
        "guessed_low_confidence": {"count": len(guessed_summary),
                                   "by_source": dict(collections.Counter(g["source"] for g in guessed_summary))},
    }
    layer = {"layer": "accompaniment", "version": "v12", "notes": notes, "metadata": meta}
    C.LayerOutput.from_dict(layer, allow_overlap=False)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(layer, ensure_ascii=False, indent=1), encoding="utf-8")
    report = {"out": str(out_path), "n_notes": len(notes), "metadata": meta, "log_entries": log_entries,
              "source_counts": meta["source_counts"],
              "guessed_low_confidence": guessed_summary,
              "added_evidence_summary": {
                  src: {"count": len(lst),
                        "rel_lt_0.25": sum(1 for n in lst if (rel_at(n["start_e8"], n["midi"]) or 0) < 0.25),
                        "mean_conf": round(sum(float(n["confidence"]) for n in lst) / len(lst), 3),
                        "guessed": sum(1 for n in lst if "guessed" in n.get("flags", []))}
                  for src, lst in added_ev.items()
              }}
    if log_path:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        Path(log_path).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"out": str(out_path), "n_notes": len(notes),
                      "overlap_initial": ov1, "overlap_final": ov2,
                      "guitar_weak_cleanup": guitar_weak,
                      "band_balancing": meta["band_balancing"],
                      "redundancy_budget": red_stats,
                      "source_counts": meta["source_counts"]},
                     ensure_ascii=False, indent=1))
    return layer, report


def main():
    ap = argparse.ArgumentParser(description="Build v12 accompaniment layer (Agent C).")
    ap.add_argument("--base", default=str(DEFAULT_BASE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--chords", default=str(DEFAULT_CHORDS),
                    help="facts/chords_v12.json (ChordFact list/dict); fallback legacy if missing")
    ap.add_argument("--baseline-audit", default=str(DEFAULT_AUDIT))
    ap.add_argument("--log", default=None)
    ap.add_argument("--policy", default=None, help="optional JSON file overriding DEFAULT_POLICY")
    args = ap.parse_args()
    policy = None
    if args.policy:
        policy = json.loads(Path(args.policy).read_text(encoding="utf-8"))
    chords_path = args.chords
    if str(chords_path).strip().lower() == "legacy":
        # explicit fallback mode (legacy beat_chords + original chroma); recorded in metadata
        chords_path = str(ROOT / "facts" / "__use_legacy_beat_chords_fallback__.json")
    build(args.base, args.out, chords_path, args.baseline_audit, args.log, policy)
    return 0


if __name__ == "__main__":
    sys.exit(main())
