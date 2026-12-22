#!/usr/bin/env python3
"""Evaluate any 千秋岁 MusicXML score against golden/silver annotations (stdlib only).

Metrics (per section A/E and overall):
  - melody note-level F1   : pitch + onset slot (+ duration tolerance), one-to-one matching
  - bass note-level F1     : same
  - chord root accuracy    : per-beat implied root (MusicXML <harmony> if present, else chord-template
                             fit of score pitch classes with score-bass prior) vs golden root_pc
  - chord quality accuracy : maj/min/5/dim (diagnostic; silver quality is often ambiguous)
  - drum key-slot F1       : (slot, drum_key) exact pair set F1 (drum-slot-tol configurable)

Matching conventions:
  --pitch-match exact|octave  (octave = same pitch class; exact = same MIDI number)
  --onset-tol N               slots (default 0)
  --dur-tol N                 slots (default 2; negative disables duration check)
  --drum-slot-tol N           slots (default 0)
  --label silver|human|all    silver = silver files only; human = human files only;
                              all = silver merged with golden/human/*.json (human overrides per bar)
  --min-confidence X          drop golden labels below X (primary metrics)
  --exclude-review            drop golden labels flagged review (primary metrics)
  Always also reports a "trusted" subset (review=false and confidence>=0.5) for silver sensitivity.

Usage (D:\\Python\\python.exe or any Python 3):
  python 10_总谱工程/scripts/flow/eval_golden.py --xml 10_总谱工程/千秋岁_总谱_v11.musicxml \
      --golden-dir golden --label all --name v11 \
      --out-json agents/eval/v11_baseline_score.json --out-md agents/eval/v11_silver_f1.md
"""
import argparse
import collections
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43),
            ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
CHORD_TEMPLATES = {"maj": [0, 4, 7], "min": [0, 3, 7], "5": [0, 7], "dim": [0, 3, 6]}
E8 = 0.21506
BAR0 = 0.48332


def sec_of_bar(b):
    for nm, a, z in SECTIONS:
        if a <= b <= z:
            return nm
    return "?"


# ================================================================ MusicXML parsing (stdlib)
def parse_musicxml(xml_path):
    root = ET.parse(str(xml_path)).getroot()
    meta = {}
    for sp in root.find("part-list").findall("score-part"):
        pid = sp.get("id")
        insts = {si.get("id"): si.findtext("instrument-name") for si in sp.findall("score-instrument")}
        midi = {}
        for mi in sp.findall("midi-instrument"):
            mu = mi.findtext("midi-unpitched")
            midi[mi.get("id")] = (int(mu) if mu else None)
        meta[pid] = {"name": sp.findtext("part-name") or pid, "insts": insts, "midi": midi}
    notes, harmonies = [], []
    for part in root.findall("part"):
        pid = part.get("id")
        pm = meta.get(pid, {"name": pid, "insts": {}, "midi": {}})
        pname = pm["name"]
        divisions = 1
        bar = 0
        for meas in part.findall("measure"):
            cur = 0.0
            last_onset = 0.0
            for el in meas:
                tag = el.tag
                if tag == "attributes":
                    d = el.findtext("divisions")
                    if d:
                        divisions = int(d)
                elif tag == "backup":
                    cur -= float(el.findtext("duration") or 0)
                elif tag == "forward":
                    cur += float(el.findtext("duration") or 0)
                elif tag == "harmony":
                    r = el.find("root")
                    if r is not None:
                        step = r.findtext("step")
                        alt = int(float(r.findtext("alter") or 0))
                        kind = (el.findtext("kind") or "major").lower()
                        harmonies.append({"part": pname, "bar": bar,
                                          "onset_slot": int(round((bar * 12) + (cur / divisions) * 2.0)),
                                          "root_pc": (STEPS[step] + alt) % 12, "kind": kind})
                elif tag == "note":
                    is_chord = el.find("chord") is not None
                    is_rest = el.find("rest") is not None
                    is_grace = el.find("grace") is not None
                    dur = float(el.findtext("duration") or 0)
                    onset = last_onset if is_chord else cur
                    if not is_chord:
                        last_onset = cur
                        cur += dur
                    if is_rest or is_grace:
                        continue
                    p_el = el.find("pitch")
                    u_el = el.find("unpitched")
                    midi = None
                    drum_key = None
                    if p_el is not None:
                        step = p_el.findtext("step")
                        alter = int(float(p_el.findtext("alter") or 0))
                        octv = int(p_el.findtext("octave"))
                        midi = 12 * (octv + 1) + STEPS[step] + alter
                    elif u_el is not None:
                        ie = el.find("instrument")
                        uid = ie.get("id") if ie is not None else None
                        mu = pm["midi"].get(uid)
                        # MusicXML <midi-unpitched> is 1-based (GM key = midi-unpitched - 1)
                        drum_key = (int(mu) - 1) if mu is not None else None
                    ties = [t.get("type") for t in el.findall("tie")]
                    for ne in el.findall("notations"):
                        ties += [t.get("type") for t in ne.findall("tied")]
                    ties = sorted(set(ties))
                    onset_ql = onset / divisions
                    dur_ql = dur / divisions
                    slot_f = onset_ql * 2.0
                    notes.append({
                        "part": pname, "bar": bar,
                        "onset_slot": bar * 12 + int(round(slot_f)),
                        "onset_exact": bar * 12 + slot_f,
                        "dur_slots": max(1, int(round(dur_ql * 2))),
                        "midi": midi, "drum_key": drum_key,
                        "attack": "stop" not in ties, "ties": ties,
                    })
            bar += 1
    # extend attack durations through tie continuations (same part/slot/pitch)
    seg = {}
    for n in notes:
        k = (n["part"], n["onset_slot"], n["midi"] if n["midi"] is not None else ("drum", n["drum_key"]))
        seg[k] = n
    for n in notes:
        if not n["attack"]:
            continue
        pk = n["midi"] if n["midi"] is not None else ("drum", n["drum_key"])
        end = n["onset_slot"] + n["dur_slots"]
        for _ in range(128):
            nxt = seg.get((n["part"], end, pk))
            if nxt is None or nxt["attack"]:
                break
            end += nxt["dur_slots"]
        n["end_slot"] = end
        n["total_dur"] = max(1, end - n["onset_slot"])
    return {"notes": notes, "harmonies": harmonies}


# ================================================================ golden loading / merging
def norm_note(e, default_label):
    d = dict(e)
    d.setdefault("label", default_label)
    d.setdefault("confidence", 1.0 if d["label"] == "human" else 0.5)
    d.setdefault("review", False)
    d.setdefault("review_reasons", [])
    d.setdefault("evidence", [])
    d.setdefault("provenance", [])
    d["slot"] = int(d.get("slot", d.get("start_slot", d.get("bar", 0) * 12)))
    d.setdefault("start_slot", d["slot"])
    if "end_slot" not in d and "end_slots" in d:
        d["end_slot"] = d["start_slot"] + int(d["end_slots"])
    d.setdefault("end_slot", d["start_slot"] + 1)
    d["end_slots"] = d["end_slot"] - d["start_slot"]
    d["bar"] = int(d.get("bar", d["slot"] // 12))
    return d


def norm_chord(e, default_label):
    d = dict(e)
    d.setdefault("label", default_label)
    d.setdefault("confidence", 1.0 if d["label"] == "human" else 0.5)
    d.setdefault("review", False)
    d.setdefault("review_reasons", [])
    d.setdefault("evidence", [])
    d.setdefault("provenance", [])
    if "bar" not in d and "beat" in d:
        d["bar"] = int(d["beat"]) // 4
    if "beat_in_bar" not in d:
        d["beat_in_bar"] = int(d.get("beat", 0)) % 4 + 1
    d.setdefault("beat", d["bar"] * 4 + d["beat_in_bar"] - 1)
    d["beat"] = int(d["beat"])
    d.setdefault("slot", d["beat"] * 3)
    d["bar"] = int(d["bar"])
    d["root_pc"] = int(d["root_pc"])
    return d


def norm_drum_hit(e, default_label):
    d = dict(e)
    d.setdefault("label", default_label)
    d.setdefault("confidence", 1.0 if d["label"] == "human" else 0.5)
    d.setdefault("review", False)
    d.setdefault("review_reasons", [])
    d.setdefault("evidence", [])
    d.setdefault("provenance", [])
    d["slot"] = int(d.get("slot", d.get("start_slot", 0)))
    d["drum_key"] = int(d["drum_key"])
    d["bar"] = int(d.get("bar", d["slot"] // 12))
    return d


def extract_entries(doc, default_label):
    """Return dict component -> list of normalised entries from one golden/human file."""
    t = doc.get("targets") or {}
    out = {"melody": [], "bass": [], "chords": [], "drums": []}
    mel = t.get("melody") or {}
    for e in mel.get("notes", []) or []:
        out["melody"].append(norm_note(e, default_label))
    bass = t.get("bass") or {}
    for e in bass.get("notes", []) or []:
        out["bass"].append(norm_note(e, default_label))
    ch = t.get("chords") or {}
    for e in ch.get("chords", []) or []:
        out["chords"].append(norm_chord(e, default_label))
    dr = t.get("drums") or {}
    hits = dr.get("hits") or []
    if hits:
        for e in hits:
            out["drums"].append(norm_drum_hit(e, default_label))
    else:
        for sl in dr.get("slots") or []:
            for k in sl.get("keys", []) or []:
                h = dict(sl)
                h["drum_key"] = int(k)
                out["drums"].append(norm_drum_hit(h, default_label))
    return out


def load_golden(golden_dir, label):
    gdir = Path(golden_dir)
    silver_files = sorted((gdir / "silver").glob("*.json")) if (gdir / "silver").exists() else []
    human_files = []
    if (gdir / "human").exists():
        for p in sorted((gdir / "human").glob("*.json")):
            if p.name.lower() in ("template.json", "_template.json") or p.name.startswith("_"):
                continue
            human_files.append(p)
    merged = collections.defaultdict(lambda: collections.defaultdict(dict))  # sec -> comp -> bar -> list

    def add_entries(entries, source_file):
        for comp, lst in entries.items():
            for e in lst:
                sec = sec_of_bar(int(e["bar"]))
                merged[sec][comp].setdefault(int(e["bar"]), []).append(e)

    if label in ("silver", "all"):
        for p in silver_files:
            doc = json.loads(p.read_text(encoding="utf-8"))
            add_entries(extract_entries(doc, "silver"), p.name)
    if label in ("human", "all"):
        for p in human_files:
            doc = json.loads(p.read_text(encoding="utf-8"))
            entries = extract_entries(doc, "human")
            t = doc.get("targets") or {}
            for comp, lst in entries.items():
                comp_doc = t.get(comp) or {}
                replace_bars = set(int(b) for b in (comp_doc.get("replace_bars") or []))
                bars_in = {int(e["bar"]) for e in lst} | replace_bars
                for b in bars_in:
                    sec = sec_of_bar(b)
                    if label == "all":
                        merged[sec][comp].pop(b, None)
                for e in lst:
                    sec = sec_of_bar(int(e["bar"]))
                    merged[sec][comp].setdefault(int(e["bar"]), []).append(e)
    # flatten + collect metadata
    out = {}
    for sec in merged:
        out[sec] = {}
        for comp in ("melody", "bass", "chords", "drums"):
            items = []
            for b in sorted(merged[sec].get(comp, {})):
                items.extend(merged[sec][comp][b])
            out[sec][comp] = items
    meta = {"silver_files": [p.name for p in silver_files], "human_files": [p.name for p in human_files],
            "label": label}
    return out, meta


def filter_entries(entries, min_confidence=0.0, exclude_review=False):
    out = {}
    for sec, comps in entries.items():
        out[sec] = {}
        for comp, lst in comps.items():
            keep = []
            for e in lst:
                if float(e.get("confidence", 0.0)) < min_confidence:
                    continue
                if exclude_review and e.get("review"):
                    continue
                keep.append(e)
            out[sec][comp] = keep
    return out


def trusted_entries(entries):
    return filter_entries(entries, min_confidence=0.5, exclude_review=True)


# ================================================================ metrics
def max_matching(adj, n_left, n_right):
    """Kuhn's algorithm; adj: list (left -> iterable right). Returns number matched."""
    match_r = [-1] * n_right
    match_l = [-1] * n_left

    def try_k(u, seen):
        for v in adj[u]:
            if seen[v]:
                continue
            seen[v] = True
            if match_r[v] == -1 or try_k(match_r[v], seen):
                match_r[v] = u
                match_l[u] = v
                return True
        return False

    cnt = 0
    for u in range(n_left):
        if try_k(u, [False] * n_right):
            cnt += 1
    return cnt


def pitch_eq(a, b, mode):
    if mode == "exact":
        return a == b
    return (a % 12) == (b % 12)  # octave / pc


def eval_notes(cand, gold, pitch_mode="exact", onset_tol=0, dur_tol=2):
    """cand: list of dicts with slot,midi,total_dur; gold: golden notes."""
    n_g, n_c = len(gold), len(cand)

    def run(check_dur):
        adj = []
        for c in cand:
            row = []
            for j, g in enumerate(gold):
                if not pitch_eq(c["midi"], g["midi"], pitch_mode):
                    continue
                if abs(c["slot"] - g["slot"]) > onset_tol:
                    continue
                if check_dur and dur_tol >= 0 and abs(c["total_dur"] - g["end_slots"]) > dur_tol:
                    continue
                row.append(j)
            adj.append(row)
        tp = max_matching(adj, n_c, n_g) if n_c and n_g else 0
        prec = tp / n_c if n_c else (1.0 if n_g == 0 else 0.0)
        rec = tp / n_g if n_g else (1.0 if n_c == 0 else 0.0)
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
        return {"candidate": n_c, "golden": n_g, "tp": tp, "fp": n_c - tp, "fn": n_g - tp,
                "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}

    res = run(check_dur=True)
    res["no_dur"] = run(check_dur=False)
    if pitch_mode == "exact":
        res["octave_equiv"] = eval_notes(cand, gold, pitch_mode="octave", onset_tol=onset_tol, dur_tol=dur_tol)
    return res


def _norm_template(q, r):
    v = [0.0] * 12
    for i in CHORD_TEMPLATES[q]:
        v[(r + i) % 12] = 1.0
    n = sum(x * x for x in v) ** 0.5
    return [x / n for x in v]


def _cos(a, b):
    na = sum(x * x for x in a) ** 0.5
    nb = sum(x * x for x in b) ** 0.5
    if na == 0 or nb == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def score_beats(parsed, melody_part, bass_part, drum_part):
    """Best-effort per-beat implied harmony/root/quality from score pitch classes + score bass."""
    notes = [n for n in parsed["notes"] if n["midi"] is not None and n["part"] != drum_part]
    n_beats = 288
    chroma = [[0.0] * 12 for _ in range(n_beats)]
    bass_w = [[0.0] * 12 for _ in range(n_beats)]
    for n in notes:
        s0 = n["onset_slot"]
        s1 = n.get("end_slot", s0 + n["dur_slots"])
        pc = n["midi"] % 12
        for b in range(max(0, s0 // 3), min(n_beats, (s1 + 2) // 3)):
            ov = min(s1, (b + 1) * 3) - max(s0, b * 3)
            if ov > 0:
                chroma[b][pc] += ov
                if n["part"] == bass_part:
                    bass_w[b][pc] += ov
    harm_at = {}
    for h in parsed.get("harmonies", []):
        b = h["onset_slot"] // 3
        harm_at[b] = h
    out = {}
    for b in range(n_beats):
        ch = chroma[b]
        if sum(ch) <= 0:
            out[b] = {"root_pc": None, "quality": None, "source": "empty"}
            continue
        bass_pc = max(range(12), key=lambda p: (bass_w[b][p], -p)) if sum(bass_w[b]) > 0 else None
        if b in harm_at:
            h = harm_at[b]
            kind = h["kind"]
            q = "min" if kind.startswith("min") else ("dim" if kind.startswith("dim") else ("5" if kind.startswith("power") else "maj"))
            out[b] = {"root_pc": h["root_pc"], "quality": q, "bass_pc": bass_pc, "source": "musicxml_harmony"}
            continue
        best = None
        for r in range(12):
            for q in CHORD_TEMPLATES:
                sc = _cos(ch, _norm_template(q, r)) + (0.20 if bass_pc == r else 0.0)
                if best is None or sc > best[0]:
                    best = (sc, r, q)
        out[b] = {"root_pc": best[1], "quality": best[2], "bass_pc": bass_pc, "source": "template_fit"}
    return out


def eval_chords(score_chords, gold_chords):
    n = 0
    root_ok = qual_ok = both_ok = missing = 0
    for g in gold_chords:
        b = int(g["beat"])
        n += 1
        c = score_chords.get(b)
        if c is None or c.get("root_pc") is None:
            missing += 1
            continue
        if int(c["root_pc"]) == int(g["root_pc"]):
            root_ok += 1
            if c.get("quality") == g.get("quality"):
                qual_ok += 1
                both_ok += 1
    return {"golden": n, "root_ok": root_ok, "root_acc": round(root_ok / n, 4) if n else 0.0,
            "quality_ok": qual_ok, "quality_acc": round(qual_ok / n, 4) if n else 0.0,
            "root_quality_ok": both_ok,
            "root_quality_acc": round(both_ok / n, 4) if n else 0.0,
            "missing_beats": missing}


def eval_drums(cand_hits, gold_hits, slot_tol=0):
    """cand_hits: list of (slot, key); gold_hits: golden drum hit dicts."""
    n_c, n_g = len(cand_hits), len(gold_hits)
    adj = []
    for (cs, ck) in cand_hits:
        row = []
        for j, g in enumerate(gold_hits):
            if int(g["drum_key"]) == int(ck) and abs(int(g["slot"]) - cs) <= slot_tol:
                row.append(j)
        adj.append(row)
    tp = max_matching(adj, n_c, n_g) if n_c and n_g else 0
    prec = tp / n_c if n_c else (1.0 if n_g == 0 else 0.0)
    rec = tp / n_g if n_g else (1.0 if n_c == 0 else 0.0)
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
    return {"candidate": n_c, "golden": n_g, "tp": tp, "fp": n_c - tp, "fn": n_g - tp,
            "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4)}


def section_slot_ranges(golden):
    """Inclusive bar ranges covered by golden entries per section (from all components)."""
    ranges = {}
    for sec, comps in golden.items():
        bars = [int(e["bar"]) for lst in comps.values() for e in lst]
        if bars:
            ranges[sec] = (min(bars), max(bars))
    return ranges


def _in_ranges(slot, ranges):
    return any(a * 12 <= slot < (z + 1) * 12 for (a, z) in ranges)


def evaluate(parsed, golden, cfg):
    melody_part = cfg["melody_part"]
    bass_part = cfg["bass_part"]
    drum_part = cfg["drum_part"]
    attacks = [n for n in parsed["notes"] if n["attack"]]
    sc_chords = score_beats(parsed, melody_part, bass_part, drum_part)
    sec_ranges = section_slot_ranges(golden)
    all_ranges = list(sec_ranges.values())

    sections = sorted(set(golden.keys()) | {"overall"})
    results = {}
    for sec in sections:
        if sec == "overall":
            comps = {c: [e for s in golden for e in golden[s].get(c, [])] for c in ("melody", "bass", "chords", "drums")}
            ranges = all_ranges
            slot_range = (min(a for a, _ in all_ranges) * 12, (max(z for _, z in all_ranges) + 1) * 12) if all_ranges else (0, 0)
        else:
            comps = golden.get(sec, {})
            ranges = [sec_ranges[sec]] if sec in sec_ranges else []
            slot_range = (ranges[0][0] * 12, (ranges[0][1] + 1) * 12) if ranges else (0, 0)
        if not ranges:
            results[sec] = {"melody": eval_notes([], [], cfg["pitch_match"], cfg["onset_tol"], cfg["dur_tol"]),
                            "bass": eval_notes([], [], cfg["pitch_match"], cfg["onset_tol"], cfg["dur_tol"]),
                            "chords": eval_chords(sc_chords, comps.get("chords", [])),
                            "drums": eval_drums([], comps.get("drums", []), cfg["drum_slot_tol"]),
                            "slot_range": slot_range,
                            "golden_counts": {c: len(comps.get(c, [])) for c in ("melody", "bass", "chords", "drums")},
                            "review_counts": {c: sum(1 for e in comps.get(c, []) if e.get("review"))
                                              for c in ("melody", "bass", "chords", "drums")}}
            continue
        cand_attacks = [n for n in attacks if _in_ranges(n["onset_slot"], ranges)]
        mel_cand = [{"slot": n["onset_slot"], "midi": n["midi"], "total_dur": n["total_dur"]}
                    for n in cand_attacks if n["part"] == melody_part and n["midi"] is not None]
        bass_cand = [{"slot": n["onset_slot"], "midi": n["midi"], "total_dur": n["total_dur"]}
                     for n in cand_attacks if n["part"] == bass_part and n["midi"] is not None]
        drum_cand = [(n["onset_slot"], n["drum_key"]) for n in cand_attacks
                     if n["part"] == drum_part and n["drum_key"] is not None]
        mel = eval_notes(mel_cand, comps.get("melody", []), cfg["pitch_match"], cfg["onset_tol"], cfg["dur_tol"])
        bass = eval_notes(bass_cand, comps.get("bass", []), cfg["pitch_match"], cfg["onset_tol"], cfg["dur_tol"])
        chords = eval_chords(sc_chords, comps.get("chords", []))
        drums = eval_drums(drum_cand, comps.get("drums", []), cfg["drum_slot_tol"])
        results[sec] = {"melody": mel, "bass": bass, "chords": chords, "drums": drums,
                        "slot_range": slot_range,
                        "golden_counts": {c: len(comps.get(c, [])) for c in ("melody", "bass", "chords", "drums")},
                        "review_counts": {c: sum(1 for e in comps.get(c, []) if e.get("review"))
                                          for c in ("melody", "bass", "chords", "drums")}}
    return results


def evaluate_trusted(parsed, golden, cfg):
    trusted = trusted_entries(golden)
    if not trusted or all(len(v) == 0 for sec in trusted.values() for v in sec.values()):
        return None
    return evaluate(parsed, trusted, cfg)


def summarize_scores(results):
    """Flatten to comparable scalar metrics {A.melody.f1, ...}."""
    flat = {}
    for sec, r in results.items():
        flat[f"{sec}.melody.f1"] = r["melody"]["f1"]
        flat[f"{sec}.bass.f1"] = r["bass"]["f1"]
        flat[f"{sec}.chords.root_acc"] = r["chords"]["root_acc"]
        flat[f"{sec}.chords.quality_acc"] = r["chords"]["quality_acc"]
        flat[f"{sec}.drums.f1"] = r["drums"]["f1"]
    return flat


# ================================================================ reporting
def fmt(x, nd=3):
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def write_markdown(res_doc, out_md, baseline_cmp=None):
    L = [f"# 金/银标评测：{res_doc['name']}", "",
         "> 由 `10_总谱工程/scripts/flow/eval_golden.py` 生成。银标（silver）= 多证据共识，**不是人工真值**；",
         "> 低置信/冲突条目在 `golden/review_list.md`，人工覆盖在 `golden/human/*.json`。", "",
         f"- XML：`{res_doc['xml']}`",
         f"- 金标目录：`{res_doc['golden_dir']}`，label 选择：**{res_doc['config']['label']}**",
         f"- 配置：pitch_match={res_doc['config']['pitch_match']}，onset_tol={res_doc['config']['onset_tol']} slot，"
         f"dur_tol={res_doc['config']['dur_tol']} slot，drum_slot_tol={res_doc['config']['drum_slot_tol']} slot，"
         f"min_confidence={res_doc['config']['min_confidence']}，exclude_review={res_doc['config']['exclude_review']}",
         f"- 加载文件：silver={res_doc['golden_meta']['silver_files']}，human={res_doc['golden_meta']['human_files']}",
         ""]
    L += ["## 1. 主指标（按段落）", "",
          "| 段 | 主旋律 F1 | Bass F1 | 和弦根音准确率 | 和弦性质准确率 | 鼓 key-slot F1 |",
          "|---|---|---|---|---|---|"]
    for sec in ["A", "E", "overall"]:
        if sec not in res_doc["metrics"]:
            continue
        r = res_doc["metrics"][sec]
        L.append(f"| {sec} | {fmt(r['melody']['f1'])} | {fmt(r['bass']['f1'])} | "
                 f"{fmt(r['chords']['root_acc'])} | {fmt(r['chords']['quality_acc'])} | {fmt(r['drums']['f1'])} |")
    L.append("")
    L += ["### 1.1 明细（P / R / TP / FP / FN 与候选/金标数量）", "",
          "| 段 | 分量 | 金标数 | 候选数 | TP | FP | FN | P | R | F1/Acc |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for sec in ["A", "E", "overall"]:
        if sec not in res_doc["metrics"]:
            continue
        r = res_doc["metrics"][sec]
        for comp, label in [("melody", "melody"), ("bass", "bass")]:
            m = r[comp]
            L.append(f"| {sec} | {label} | {m['golden']} | {m['candidate']} | {m['tp']} | {m['fp']} | {m['fn']} | "
                     f"{fmt(m['precision'])} | {fmt(m['recall'])} | {fmt(m['f1'])} |")
        ch = r["chords"]
        L.append(f"| {sec} | chords | {ch['golden']} beats | — | {ch['root_ok']} | {ch['quality_ok']} (q) | {ch['missing_beats']} | — | — | root {fmt(ch['root_acc'])} / q {fmt(ch['quality_acc'])} |")
        dr = r["drums"]
        L.append(f"| {sec} | drums | {dr['golden']} | {dr['candidate']} | {dr['tp']} | {dr['fp']} | {dr['fn']} | "
                 f"{fmt(dr['precision'])} | {fmt(dr['recall'])} | {fmt(dr['f1'])} |")
    L.append("")
    # octave diagnostics
    L += ["### 1.2 音高匹配诊断（同音级/八度等价）", "",
          "| 段 | 主旋律 exact F1 | 主旋律 同音级 F1 | 主旋律 不计时值 F1 | Bass exact F1 | Bass 同音级 F1 |",
          "|---|---|---|---|---|---|"]
    for sec in ["A", "E", "overall"]:
        if sec not in res_doc["metrics"]:
            continue
        r = res_doc["metrics"][sec]
        me, ba = r["melody"], r["bass"]
        L.append(f"| {sec} | {fmt(me['f1'])} | {fmt((me.get('octave_equiv') or {}).get('f1'))} | "
                 f"{fmt((me.get('no_dur') or {}).get('f1'))} | {fmt(ba['f1'])} | "
                 f"{fmt((ba.get('octave_equiv') or {}).get('f1'))} |")
    L.append("")
    if res_doc.get("trusted"):
        L += ["## 2. 可信子集（review=false 且 confidence≥0.5）", "",
              "| 段 | 主旋律 F1 | Bass F1 | 和弦根音准确率 | 鼓 key-slot F1 | 金标数 m/b/c/d |",
              "|---|---|---|---|---|---|"]
        for sec in ["A", "E", "overall"]:
            if sec not in res_doc["trusted"]:
                continue
            r = res_doc["trusted"][sec]
            gc = r["golden_counts"]
            L.append(f"| {sec} | {fmt(r['melody']['f1'])} | {fmt(r['bass']['f1'])} | "
                     f"{fmt(r['chords']['root_acc'])} | {fmt(r['drums']['f1'])} | "
                     f"{gc['melody']}/{gc['bass']}/{gc['chords']}/{gc['drums']} |")
        L.append("")
    if baseline_cmp:
        L += ["## 3. 与基线对比（同口径）", "",
              "| 指标 | 基线 | 候选 | Δ |", "|---|---|---|---|"]
        for k, v in baseline_cmp.items():
            flag = " ⚠" if (isinstance(v["delta"], float) and v["delta"] < -0.02) else ""
            L.append(f"| {k} | {fmt(v['baseline'])} | {fmt(v['candidate'])} | {v['delta']:+.4f}{flag} |")
        L.append("")
    L += ["## 局限与口径说明", "",
          "- **银标不是真值**：由 dettato / MuScriptor / condA / 07 MIDI 模型轨、原曲 CQT/beat chroma、Demucs stem 特征与 07 旧和弦/旋律分析共识生成；未读 v11 谱面。",
          "- 银标低置信与冲突（单源、CQT 弱、模型争议）已标 `review`，见 `golden/review_list.md`；看 `trusted` 子集可判断结论是否依赖争议标签。",
          "- 和弦根音/性质评估的是**谱面隐含和声**（MusicXML `<harmony>` 优先，否则对谱面音级做 maj/min/5/dim 模板拟合并加 Bass 先验），不是已记谱的和弦符号。",
          "- 鼓 key-slot F1 使用 canonical GM 键（drum_layer 家族映射）与八分槽；单槽多键按集合计。",
          "- `exact` 音高按 MIDI 号精确匹配；`octave_equiv` 为同音级诊断（八度写法差异不计错，但另列）。",
          ""]
    if res_doc.get("mismatch_examples"):
        L += ["## 4. 典型差异样例（最多 8 条/分量/段）", ""]
        for key, ex in res_doc["mismatch_examples"].items():
            if not ex:
                continue
            L.append(f"### {key}")
            for e in ex:
                L.append(f"- {e}")
            L.append("")
    Path(out_md).write_text("\n".join(L) + "\n", encoding="utf-8")


def collect_examples(parsed, golden, cfg, limit=8):
    attacks = [n for n in parsed["notes"] if n["attack"]]
    out = {}
    sec_ranges = section_slot_ranges(golden)

    def note_examples(part, gold_notes, child, sec):
        ranges = [sec_ranges[sec]] if sec in sec_ranges else []
        cands = [{"slot": n["onset_slot"], "midi": n["midi"], "total_dur": n["total_dur"]}
                 for n in attacks if n["part"] == part and n["midi"] is not None
                 and _in_ranges(n["onset_slot"], ranges)]
        gs = {(g["slot"], g["midi"]) for g in gold_notes}
        cs = {(c["slot"], c["midi"]) for c in cands}
        fn = [f"FN gold slot {g['slot']} ({g['bar']}.{g['slot_in_bar']}) midi {g['midi']} conf {g.get('confidence')} rev {g.get('review')}"
              for g in gold_notes if (g["slot"], g["midi"]) not in cs][:limit]
        fp = [f"FP cand slot {c['slot']} (bar {c['slot']//12}.{c['slot']%12}) midi {c['midi']}"
              for c in cands if (c["slot"], c["midi"]) not in gs][:limit]
        return fn + fp

    for sec in golden:
        out[f"{sec}.melody"] = note_examples(cfg["melody_part"], golden[sec].get("melody", []), "melody", sec)
        out[f"{sec}.bass"] = note_examples(cfg["bass_part"], golden[sec].get("bass", []), "bass", sec)
        sc = score_beats(parsed, cfg["melody_part"], cfg["bass_part"], cfg["drum_part"])
        ch_ex = []
        for g in golden[sec].get("chords", []):
            c = sc.get(int(g["beat"]))
            if not c or c.get("root_pc") != int(g["root_pc"]):
                ch_ex.append(f"beat {g['beat']} (bar {g['bar']}.{g['beat_in_bar']}) gold {PCN[g['root_pc']]} {g['quality']} "
                             f"vs score {PCN[c['root_pc']] if c and c.get('root_pc') is not None else None} {c.get('quality') if c else None} "
                             f"conf {g.get('confidence')} rev {g.get('review')}")
        out[f"{sec}.chords"] = ch_ex[:limit]
        ranges = [sec_ranges[sec]] if sec in sec_ranges else []
        drum_cand = {(n["onset_slot"], n["drum_key"]) for n in attacks
                     if n["part"] == cfg["drum_part"] and n["drum_key"] is not None
                     and _in_ranges(n["onset_slot"], ranges)}
        gold_d = {(int(g["slot"]), int(g["drum_key"])) for g in golden[sec].get("drums", [])}
        dr_ex = [f"FN gold slot {s} key {k}" for (s, k) in sorted(gold_d - drum_cand)][:limit]
        dr_ex += [f"FP cand slot {s} key {k}" for (s, k) in sorted(drum_cand - gold_d)][:limit]
        out[f"{sec}.drums"] = dr_ex[:limit]
    return out


def compare_baseline(cur, base):
    cur_f = summarize_scores(cur["metrics"])
    base_f = summarize_scores(base["metrics"]) if "metrics" in base else {}
    out = {}
    for k in sorted(set(cur_f) & set(base_f)):
        out[k] = {"baseline": base_f[k], "candidate": cur_f[k],
                  "delta": round(float(cur_f[k]) - float(base_f[k]), 4)}
    return out


def main():
    ap = argparse.ArgumentParser(description="Evaluate a 千秋岁 MusicXML against golden/silver annotations")
    ap.add_argument("--xml", required=True)
    ap.add_argument("--golden-dir", default=str(Path(__file__).resolve().parents[3] / "golden"))
    ap.add_argument("--label", choices=["silver", "human", "all"], default="all")
    ap.add_argument("--name", default=None)
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--out-md", default=None)
    ap.add_argument("--baseline", default=None, help="previous eval_golden JSON to compare against")
    ap.add_argument("--pitch-match", choices=["exact", "octave"], default="exact")
    ap.add_argument("--onset-tol", type=int, default=0)
    ap.add_argument("--dur-tol", type=int, default=2)
    ap.add_argument("--drum-slot-tol", type=int, default=0)
    ap.add_argument("--min-confidence", type=float, default=0.0)
    ap.add_argument("--exclude-review", action="store_true")
    ap.add_argument("--melody-part", default="1 Lead Melody")
    ap.add_argument("--bass-part", default="6 Bass")
    ap.add_argument("--drum-part", default="7 Drums")
    args = ap.parse_args()
    xml_path = Path(args.xml)
    name = args.name or xml_path.stem
    cfg = {"label": args.label, "pitch_match": args.pitch_match, "onset_tol": args.onset_tol,
           "dur_tol": args.dur_tol, "drum_slot_tol": args.drum_slot_tol,
           "min_confidence": args.min_confidence, "exclude_review": args.exclude_review,
           "melody_part": args.melody_part, "bass_part": args.bass_part, "drum_part": args.drum_part}
    parsed = parse_musicxml(xml_path)
    golden_all, gmeta = load_golden(args.golden_dir, args.label)
    golden = filter_entries(golden_all, args.min_confidence, args.exclude_review)
    metrics = evaluate(parsed, golden, cfg)
    trusted = evaluate_trusted(parsed, golden_all, cfg)
    examples = collect_examples(parsed, golden, cfg)
    doc = {"schema": "qianqijudge/v1", "name": name, "xml": str(xml_path),
           "golden_dir": str(args.golden_dir), "config": cfg, "golden_meta": gmeta,
           "metrics": metrics, "trusted": trusted, "mismatch_examples": examples}
    if args.baseline:
        base = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        doc["baseline"] = str(args.baseline)
        doc["baseline_compare"] = compare_baseline(doc, base)
    if args.out_json:
        Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_json).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.out_md:
        Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
        write_markdown(doc, args.out_md, doc.get("baseline_compare"))
    # console summary
    print(f"eval_golden: {name} label={args.label} pitch_match={args.pitch_match}")
    for sec in sorted(metrics):
        r = metrics[sec]
        print(f"  {sec}: melodyF1={r['melody']['f1']} bassF1={r['bass']['f1']} "
              f"chordRootAcc={r['chords']['root_acc']} chordQAcc={r['chords']['quality_acc']} drumF1={r['drums']['f1']}")
    if args.out_json:
        print("wrote", args.out_json)
    if args.out_md:
        print("wrote", args.out_md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
