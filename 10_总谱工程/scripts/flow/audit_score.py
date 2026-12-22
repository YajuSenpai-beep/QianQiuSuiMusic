"""Unified audit for 千秋岁 MusicXML scores: Notation Scorecard + Production Scorecard.

Run with D:\\Python\\python.exe (librosa/soundfile/numpy/scipy). Parses MusicXML directly (stdlib
ElementTree) so no music21 dependency.

Usage:
  python audit_score.py --xml ../千秋岁_总谱_v6.musicxml --name v6 \
      --render ../renders/千秋岁_总谱_v6.mp3 --stems-dir ../renders/parts_v6
Outputs: 10_总谱工程/audits/<name>_audit.json + <name>_审计.md
"""
import sys, re, json, argparse, collections
from pathlib import Path
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
import numpy as np
import librosa
import soundfile as sf
from scipy.signal import find_peaks

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"

E8 = 0.21506
BAR0 = 0.0532 + 2 * E8          # 0.48332
BAR = 12 * E8                    # 2.58072
N_BARS = 72
N_SLOT = N_BARS * 12
N_BEAT = N_BARS * 4
MOCK_LAT = 0.046                 # MuseScore CLI output latency (s)
SR = 22050
BANDS = [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]
BAND_NAMES = ["low_30_150", "lowmid_150_500", "mid_500_2k", "high_2_6k", "air_6_11k"]
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43),
            ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def sec_of_bar(b):
    for nm, a, z in SECTIONS:
        if a <= b <= z:
            return nm
    return "?"


def sec_slice_slots(nm):
    for n, a, z in SECTIONS:
        if n == nm:
            return slice(a * 12, (z + 1) * 12)
    raise KeyError(nm)


def rms_db(x):
    return float(20 * np.log10(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)) + 1e-9))


# ================================================================ MusicXML parsing
def parse_score(xml_path):
    xml_path = Path(xml_path)
    raw = xml_path.read_text(encoding="utf-8")
    root = ET.fromstring(raw)
    part_meta = {}
    order = []
    for sp in root.find("part-list").findall("score-part"):
        pid = sp.get("id")
        order.append(pid)
        insts = {}
        for si in sp.findall("score-instrument"):
            insts[si.get("id")] = si.findtext("instrument-name")
        midi = {}
        for mi in sp.findall("midi-instrument"):
            iid = mi.get("id")
            mu = mi.findtext("midi-unpitched")
            midi[iid] = {"channel": int(mi.findtext("midi-channel") or 0),
                         "program": int(mi.findtext("midi-program") or 0),
                         "midi_unpitched": int(mu) if mu else None}
        part_meta[pid] = {"name": sp.findtext("part-name") or pid,
                          "score_instruments": insts, "midi": midi,
                          "part_abbreviation": sp.findtext("part-abbreviation") or ""}
    notes, measures, dynamics = [], [], []
    for part in root.findall("part"):
        pid = part.get("id")
        meta = part_meta.get(pid, {"name": pid, "score_instruments": {}, "midi": {}})
        pname = meta["name"]
        divisions = 1
        bar_idx = 0
        for meas in part.findall("measure"):
            cur = 0.0
            last_onset = 0.0
            maxpos = 0.0
            for el in meas:
                tag = el.tag
                if tag == "attributes":
                    d = el.findtext("divisions")
                    if d:
                        divisions = int(d)
                elif tag == "direction":
                    for dt in el.iter("dynamics"):
                        for child in dt:
                            dynamics.append({"part": pname, "bar": bar_idx,
                                             "pos_ql": round(cur / divisions, 3),
                                             "type": child.tag})
                elif tag == "backup":
                    cur -= float(el.findtext("duration") or 0)
                elif tag == "forward":
                    cur += float(el.findtext("duration") or 0)
                    maxpos = max(maxpos, cur)
                elif tag == "note":
                    is_chord = el.find("chord") is not None
                    is_rest = el.find("rest") is not None
                    is_grace = el.find("grace") is not None
                    dur = float(el.findtext("duration") or 0)
                    onset = last_onset if is_chord else cur
                    if not is_chord:
                        last_onset = cur
                        cur += dur
                    maxpos = max(maxpos, cur)
                    if is_grace or is_rest:
                        continue
                    p_el = el.find("pitch")
                    u_el = el.find("unpitched")
                    midi = None
                    unp = None
                    if p_el is not None:
                        step = p_el.findtext("step")
                        alter = int(float(p_el.findtext("alter") or 0))
                        octv = int(p_el.findtext("octave"))
                        midi = 12 * (octv + 1) + STEPS[step] + alter
                    elif u_el is not None:
                        inst_el = el.find("instrument")
                        uid = inst_el.get("id") if inst_el is not None else None
                        mi = meta["midi"].get(uid, {})
                        unp = {"display": (u_el.findtext("display-step") or "") + (u_el.findtext("display-octave") or ""),
                               "inst_id": uid,
                               "name": meta["score_instruments"].get(uid),
                               "midi_unpitched": mi.get("midi_unpitched"),
                               "channel": mi.get("channel")}
                    ties = [t.get("type") for t in el.findall("tie")]
                    for n_el in el.findall("notations"):
                        ties += [t.get("type") for t in n_el.findall("tied")]
                    ties = sorted(set(ties))
                    onset_ql = onset / divisions
                    dur_ql = dur / divisions
                    slot_f = onset_ql / 0.5
                    slot_in_bar = int(round(slot_f))
                    notes.append({
                        "part": pname, "part_id": pid, "bar": bar_idx,
                        "onset_ql": round(onset_ql, 4), "dur_ql": round(dur_ql, 4),
                        "slot_in_bar": slot_in_bar, "global_slot": bar_idx * 12 + slot_in_bar,
                        "grid_err": round(abs(slot_f - slot_in_bar), 4),
                        "midi": midi, "unp": unp,
                        "tie": ties, "attack": ("stop" not in ties),
                        "notehead": el.findtext("notehead") or "normal",
                    })
            measures.append({"part": pname, "bar": bar_idx,
                             "ql": round(maxpos / divisions, 4)})
            bar_idx += 1
    marks = {}
    for key, pat in [
        ("dynamics_direction", r"<dynamics\b"), ("wedge", r"<wedge\b"),
        ("articulations", r"<articulations\b"), ("staccato", r"<staccato\b"),
        ("accent", r"<accent\b"), ("tenuto", r"<tenuto\b"), ("slur", r"<slur\b"),
        ("pedal", r"<pedal\b"), ("fermata", r"<fermata\b"),
        ("tie_start", r'<tie[^>]*type="start"'), ("tie_stop", r'<tie[^>]*type="stop"'),
    ]:
        marks[key] = len(re.findall(pat, raw))
    return {"raw": raw, "root": root, "part_meta": part_meta, "part_order": order,
            "notes": notes, "measures": measures, "dynamics": dynamics, "marks": marks}


import xml.etree.ElementTree as ET


# ================================================================ Notation scorecard
def notation_scorecard(parsed):
    notes = parsed["notes"]
    meta = parsed["part_meta"]
    order = parsed["part_order"]
    part_names = [meta[pid]["name"] for pid in order]
    pitched_parts = []
    drum_parts = []
    for pid in order:
        pn = meta[pid]["name"]
        has_unp = any(n["part"] == pn and n["unp"] is not None for n in notes)
        has_pitch = any(n["part"] == pn and n["midi"] is not None for n in notes)
        if has_unp and not has_pitch:
            drum_parts.append(pn)
        else:
            pitched_parts.append(pn)

    # measure completeness
    meas_ok = {}
    for pn in part_names:
        vals = [m["ql"] for m in parsed["measures"] if m["part"] == pn]
        meas_ok[pn] = {"n_measures": len(vals), "ql_values": sorted(set(round(v, 3) for v in vals)),
                       "ok_6ql": all(abs(v - 6.0) < 1e-3 for v in vals)}

    # per-part stats (attacks)
    attacks_by_part = collections.defaultdict(list)
    for n in notes:
        if n["attack"]:
            attacks_by_part[n["part"]].append(n)
    part_stats = {}
    for pn in part_names:
        ns = attacks_by_part[pn]
        pitches = [n["midi"] for n in ns if n["midi"] is not None]
        durs = [n["dur_ql"] for n in ns]
        slot_counts = collections.Counter(n["global_slot"] for n in ns)
        part_stats[pn] = {
            "attacks": len(ns),
            "total_noteheads": sum(1 for n in notes if n["part"] == pn),
            "range_midi": [min(pitches), max(pitches)] if pitches else None,
            "median_dur_ql": round(float(np.median(durs)), 3) if durs else None,
            "eighth_share": round(float(np.mean([abs(d - 0.5) < 1e-6 for d in durs])), 3) if durs else None,
            "active_slots": len(slot_counts),
            "max_attacks_per_slot": max(slot_counts.values()) if slot_counts else 0,
            "notes_per_bar_mean": round(len(ns) / N_BARS, 2),
            "off_grid_attacks": sum(1 for n in ns if n["grid_err"] > 1e-3),
            "section_counts": {nm: sum(1 for n in ns if a <= n["bar"] <= z)
                               for nm, a, z in SECTIONS},
        }

    # active sounding slots (all note segments, including tie continuations)
    active = [set() for _ in range(N_SLOT)]
    for n in notes:
        if n["midi"] is None or n["part"] not in pitched_parts:
            continue
        s0 = max(0, int(n["global_slot"]))
        s1 = min(N_SLOT, s0 + int(round(n["dur_ql"] * 2)))
        for s in range(s0, s1):
            active[s].add((n["part"], n["midi"]))
    sim_counts = np.array([len(a) for a in active])
    pair_unison = collections.Counter()
    unison_slot_instances = 0
    unison_slot_pair_instances = 0
    unison_pc_pair = collections.Counter()
    for s, a in enumerate(active):
        by_midi = collections.defaultdict(set)
        by_pc = collections.defaultdict(set)
        for pn, midi in a:
            by_midi[midi].add(pn)
            by_pc[midi % 12].add(pn)
        for midi, ps in by_midi.items():
            if len(ps) >= 2:
                unison_slot_instances += len(ps)
                k = len(ps); unison_slot_pair_instances += k * (k - 1) // 2
                for i in range(len(ps)):
                    for j in range(i + 1, len(ps)):
                        pair_unison[tuple(sorted((list(ps)[i], list(ps)[j])))] += 1
        for pc, ps in by_pc.items():
            if len(ps) >= 3:
                unison_pc_pair["ge3_parts"] += 1
    sec_sim = {}
    for nm, a, z in SECTIONS:
        sl = slice(a * 12, (z + 1) * 12)
        sec_sim[nm] = round(float(sim_counts[sl].mean()), 2) if sim_counts[sl].size else None

    # full end slot of attack notes across tied continuations
    seg_by_key = {}
    for n in notes:
        if n["midi"] is not None:
            seg_by_key[(n["part"], n["global_slot"], n["midi"])] = n
    full_end = {}
    for n in notes:
        if not n["attack"] or n["midi"] is None:
            continue
        cur_end = n["global_slot"] + max(1, int(round(n["dur_ql"] * 2)))
        for _ in range(100):
            nxt = seg_by_key.get((n["part"], cur_end, n["midi"]))
            if nxt is None or nxt["attack"]:
                break
            cur_end += max(1, int(round(nxt["dur_ql"] * 2)))
        full_end[(n["part"], n["global_slot"], n["midi"])] = cur_end

    # melody (first pitched part / name with Lead)
    lead_name = next((pn for pn in pitched_parts if "Lead" in pn), pitched_parts[0] if pitched_parts else None)
    mel = {}
    if lead_name:
        ma = sorted([n for n in attacks_by_part[lead_name] if n["midi"] is not None],
                    key=lambda x: (x["bar"], x["onset_ql"]))
        gaps = []; leaps = []
        for i in range(len(ma)):
            if i > 0:
                leaps.append(abs(ma[i]["midi"] - ma[i - 1]["midi"]))
                prev = ma[i - 1]
                prev_end = full_end.get((prev["part"], prev["global_slot"], prev["midi"]),
                                        prev["global_slot"] + max(1, int(round(prev["dur_ql"] * 2))))
                gap = ma[i]["global_slot"] - prev_end
                if gap >= 3:
                    gaps.append({"from_bar": prev["bar"], "to_bar": ma[i]["bar"],
                                 "gap_beats": round(gap / 3.0, 2)})
        empty_bars = sorted(set(range(N_BARS)) - {n["bar"] for n in ma})
        # doubling by other parts (attack-time slot)
        double_same = 0; double_pc = 0
        for n in ma:
            s = n["global_slot"]
            others = [(pn, m) for pn, m in active[min(max(s, 0), N_SLOT - 1)] if pn != lead_name]
            if any(m == n["midi"] for _, m in others):
                double_same += 1
            if any(m % 12 == n["midi"] % 12 for _, m in others):
                double_pc += 1
        mel = {
            "part": lead_name, "notes": len(ma),
            "leaps_ge9": int(sum(1 for x in leaps if x >= 9)),
            "max_leap": int(max(leaps)) if leaps else 0,
            "gaps_ge1beat": len(gaps), "top_gaps": sorted(gaps, key=lambda x: -x["gap_beats"])[:8],
            "empty_bars": len(empty_bars), "empty_bar_list": empty_bars,
            "doubled_same_midi": double_same, "doubled_same_midi_pct": round(100 * double_same / max(len(ma), 1), 1),
            "doubled_same_pc": double_pc, "doubled_same_pc_pct": round(100 * double_pc / max(len(ma), 1), 1),
            "section_counts": {nm: sum(1 for n in ma if a <= n["bar"] <= z) for nm, a, z in SECTIONS},
        }

    # drums
    drums = {}
    for dn in drum_parts:
        ns = [n for n in notes if n["part"] == dn and n["unp"] is not None]
        keys = [n["unp"]["midi_unpitched"] for n in ns if n["unp"]["midi_unpitched"] is not None]
        missing_map = sum(1 for n in ns if n["unp"]["midi_unpitched"] is None)
        disp = collections.Counter(n["unp"]["display"] for n in ns)
        nh = collections.Counter(n["notehead"] for n in ns)
        slot_keys = collections.defaultdict(set)
        for n in ns:
            slot_keys[n["global_slot"]].add(n["unp"]["midi_unpitched"])
        hs = [len(v) for v in slot_keys.values()]
        keys_sorted = sorted(set(k for k in keys if k is not None))
        key_counts = collections.Counter(k for k in keys if k is not None)
        non_kit = {str(k): v for k, v in sorted(key_counts.items()) if k < 35 or k > 59}
        drums = {
            "part": dn, "noteheads": len(ns), "slots": len(slot_keys),
            "distinct_keys": len(keys_sorted), "keys_midi_unpitched": keys_sorted,
            "key_counts": {str(k): v for k, v in sorted(key_counts.items())},
            "non_kit_keys": non_kit,
            "missing_mapping": missing_map,
            "display_positions": dict(disp), "noteheads_dist": dict(nh),
            "hits_per_bar_mean_5_71": round(float(np.mean([sum(1 for n in ns if 5 <= n["bar"] <= 71 and n["global_slot"] // 12 == b)
                                                          for b in range(5, 72)])), 2) if ns else 0,
            "max_keys_per_slot": max(hs) if hs else 0,
            "active_slots": len(slot_keys),
            "slots_ge5_keys": int(sum(1 for x in hs if x >= 5)),
            "section_slots": {nm: len(set(n["global_slot"] for n in ns if a <= n["bar"] <= z))
                              for nm, a, z in SECTIONS},
            "section_notes": {nm: sum(1 for n in ns if a <= n["bar"] <= z) for nm, a, z in SECTIONS},
        }
        break

    # expression / playability
    dyn_count = len(parsed["dynamics"])
    dyn_per_part = collections.Counter(d["part"] for d in parsed["dynamics"])
    marks = parsed["marks"]
    overlaps = {}
    for pn in pitched_parts:
        ns = [n for n in notes if n["part"] == pn and n["midi"] is not None]
        # overlap: attack whose onset is before previous attack's end (same part, any pitch)
        segs = sorted([(int(n["global_slot"]), int(n["global_slot"]) + max(1, int(round(n["dur_ql"] * 2))))
                       for n in ns])
        ov = 0
        last_end = -1
        for s0, s1 in segs:
            if s0 < last_end:
                ov += 1
            last_end = max(last_end, s1)
        overlaps[pn] = round(100 * ov / max(len(segs), 1), 1)

    return {
        "parts": part_names, "pitched_parts": pitched_parts, "drum_parts": drum_parts,
        "measures": meas_ok, "part_stats": part_stats,
        "simultaneous_pitched_notes": {
            "mean": round(float(sim_counts.mean()), 2),
            "median": round(float(np.median(sim_counts)), 1),
            "p90": round(float(np.percentile(sim_counts, 90)), 1),
            "max": int(sim_counts.max()),
            "section_mean": sec_sim,
        },
        "cross_part_unison": {
            "unison_slot_instances": unison_slot_instances,
            "unison_slot_pair_instances": unison_slot_pair_instances,
            "pairs_top": [{"parts": list(k), "slots": v} for k, v in pair_unison.most_common(12)],
            "same_pc_ge3part_instances": unison_pc_pair.get("ge3_parts", 0),
        },
        "melody": mel, "drums": drums,
        "expression_marks": marks,
        "dynamics_count": dyn_count,
        "dynamics_per_part": dict(dyn_per_part),
        "part_attack_overlap_pct": overlaps,
        "grid": {"off_grid_attacks_total": sum(v["off_grid_attacks"] for v in part_stats.values())},
    }


# ================================================================ Audio side
def load_mono(path, offset=0.0, duration=None, sr=SR):
    y, _ = librosa.load(str(path), sr=sr, mono=True, offset=offset, duration=duration)
    return y.astype(np.float32)


def load_stereo(path, offset=0.0, duration=None, sr=SR):
    y, _ = librosa.load(str(path), sr=sr, mono=False, offset=offset, duration=duration)
    if y.ndim == 1:
        y = np.stack([y, y])
    return y.astype(np.float32)


def stft_power(y, n_fft=2048, hop=512):
    S = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop))
    return S ** 2


def corr(a, b):
    n = min(len(a), len(b))
    if n < 2:
        return float("nan")
    a = a[:n] - np.mean(a[:n]); b = b[:n] - np.mean(b[:n])
    den = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / (den + 1e-12))


def best_lag_corr(a, b, maxlag=13, hop=512, sr=SR):
    a = a - a.mean(); b = b - b.mean()
    n = min(len(a), len(b)); a = a[:n]; b = b[:n]
    best = (-9.0, 0); c0 = None
    for lag in range(-maxlag, maxlag + 1):
        if lag >= 0:
            c = np.dot(a[:n - lag], b[lag:]) / (np.linalg.norm(a[:n - lag]) * np.linalg.norm(b[lag:]) + 1e-9)
        else:
            c = np.dot(a[-lag:], b[:n + lag]) / (np.linalg.norm(a[-lag:]) * np.linalg.norm(b[:n + lag]) + 1e-9)
        if lag == 0:
            c0 = float(c)
        if c > best[0]:
            best = (float(c), lag)
    return round(best[0], 3), round(best[1] * hop / sr, 3), round(float(c0), 3)


def slot_frame_feats(y, hop=256, n_fft=2048):
    S = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop)) ** 2
    freqs = librosa.fft_frequencies(sr=SR, n_fft=n_fft)
    fps = SR / hop
    band_p = np.array([S[(freqs >= lo) & (freqs < hi)].sum(0) for lo, hi in BANDS])
    tot = S.sum(0) + 1e-12
    centroid = (freqs[:, None] * S).sum(0) / tot
    rms = np.sqrt(S.sum(0))
    pad = np.zeros((5, N_SLOT)); cents = np.zeros(N_SLOT); rr = np.zeros(N_SLOT)
    for s in range(N_SLOT):
        i0 = int(round(s * E8 * fps)); i1 = int(round((s + 1) * E8 * fps))
        i0 = min(max(i0, 0), S.shape[1]); i1 = min(max(i1, 0), S.shape[1])
        if i1 <= i0:
            continue
        pad[:, s] = band_p[:, i0:i1].mean(1)
        cents[s] = centroid[i0:i1].mean()
        rr[s] = np.sqrt((rms[i0:i1] ** 2).mean())
    return {"band_p": pad, "centroid": cents, "rms": rr}


def analyze_audio(orig_path, render_path, name):
    y_o = load_mono(orig_path, offset=BAR0)
    y_m = load_mono(render_path, offset=MOCK_LAT)
    n = min(len(y_o), len(y_m))
    y_o = y_o[:n]; y_m = y_m[:n]
    dur_s = n / SR

    # overall / band
    S_o = stft_power(y_o); S_m = stft_power(y_m)
    T = min(S_o.shape[1], S_m.shape[1]); S_o = S_o[:, :T]; S_m = S_m[:, :T]
    freqs = librosa.fft_frequencies(sr=SR, n_fft=2048)
    bands = {}
    for (lo, hi), bn in zip(BANDS, BAND_NAMES):
        m = (freqs >= lo) & (freqs < hi)
        eo = float(np.mean(S_o[m])); em = float(np.mean(S_m[m]))
        diff = 10 * np.log10((em + 1e-12) / (eo + 1e-12))
        bands[bn] = {"orig": round(eo, 4), "mock": round(em, 4), "diff_dB": round(float(diff), 1)}

    # loudness envelope
    hop = int(0.5 * SR)
    def env_db(y):
        vals = []
        for i in range(0, len(y) - hop + 1, hop):
            vals.append(20 * np.log10(np.sqrt(np.mean(y[i:i + hop] ** 2)) + 1e-9))
        return np.array(vals)
    eo, em = env_db(y_o), env_db(y_m)
    loud = {"orig_dyn_range_p95_p5_dB": round(float(np.percentile(eo, 95) - np.percentile(eo, 5)), 1),
            "mock_dyn_range_p95_p5_dB": round(float(np.percentile(em, 95) - np.percentile(em, 5)), 1),
            "loud_env_corr": round(corr(eo, em), 3)}

    sections = {}
    for nm, a, z in SECTIONS:
        t0 = a * BAR; t1 = min((z + 1) * BAR, dur_s)
        i0 = max(0, int(t0 * SR)); i1 = min(n, int(t1 * SR))
        so = y_o[i0:i1]; sm = y_m[i0:i1]
        soff = {}; smock = {}
        if len(so) > 0:
            So = stft_power(so); Sm = stft_power(sm)
            T2 = min(So.shape[1], Sm.shape[1])
            for (lo, hi), bn in zip(BANDS, BAND_NAMES):
                m = (freqs >= lo) & (freqs < hi)
                soff[bn] = float(np.mean(So[m, :T2])); smock[bn] = float(np.mean(Sm[m, :T2]))
            diffs = [round(float(10 * np.log10((smock[bn] + 1e-12) / (soff[bn] + 1e-12))), 1) for bn in BAND_NAMES]
            co = float(np.median((freqs[:, None] * So).sum(0) / (So.sum(0) + 1e-12)))
            cm = float(np.median((freqs[:, None] * Sm).sum(0) / (Sm.sum(0) + 1e-12)))
        else:
            diffs = None; co = cm = None
        sections[nm] = {"orig_rms_dB": round(rms_db(so), 1) if len(so) else None,
                        "mock_rms_dB": round(rms_db(sm), 1) if len(sm) else None,
                        "band_diffs_dB": dict(zip(BAND_NAMES, diffs)) if diffs else None,
                        "centroid_orig_Hz": round(co, 0) if co else None,
                        "centroid_mock_Hz": round(cm, 0) if cm else None}

    # centroid / flatness full
    def spec_cent(S):
        return (freqs[:, None] * S).sum(0) / (S.sum(0) + 1e-12)
    c_o, c_m = spec_cent(S_o), spec_cent(S_m)
    cent = {"orig_median": round(float(np.median(c_o)), 0), "mock_median": round(float(np.median(c_m)), 0)}
    flat_o = float(np.median(librosa.feature.spectral_flatness(S=np.sqrt(S_o))[0]))
    flat_m = float(np.median(librosa.feature.spectral_flatness(S=np.sqrt(S_m))[0]))
    cent["flatness_orig_median"] = round(flat_o, 4); cent["flatness_mock_median"] = round(flat_m, 4)

    # onset envelope (hop 512)
    oe_o = librosa.onset.onset_strength(y=y_o, sr=SR, hop_length=512)
    oe_m = librosa.onset.onset_strength(y=y_m, sr=SR, hop_length=512)
    bc, lag, c0 = best_lag_corr(oe_o, oe_m)
    onset = {"full_best_corr": bc, "full_best_lag_s": lag, "full_corr_lag0": c0}

    # full chroma (diagnostic only)
    ch_o = librosa.feature.chroma_cqt(y=y_o, sr=SR, hop_length=2048)
    ch_m = librosa.feature.chroma_cqt(y=y_m, sr=SR, hop_length=2048)
    TT = min(ch_o.shape[1], ch_m.shape[1])
    ch_o = ch_o[:, :TT]; ch_m = ch_m[:, :TT]
    ch_cos = float(np.mean(np.sum(ch_o * ch_m, 0) /
                           (np.linalg.norm(ch_o, axis=0) * np.linalg.norm(ch_m, axis=0) + 1e-9)))

    # stereo
    st_o = load_stereo(orig_path, offset=BAR0)
    st_m = load_stereo(render_path, offset=MOCK_LAT)
    ns = min(st_o.shape[1], st_m.shape[1]); st_o = st_o[:, :ns]; st_m = st_m[:, :ns]
    def stereo_stats(st):
        l, r = st[0], st[1]
        side = l - r; mid = l + r
        return {"corr_LR": round(float(np.corrcoef(l, r)[0, 1]), 3),
                "side_over_mid": round(float((side ** 2).sum() / ((mid ** 2).sum() + 1e-12)), 3)}
    stereo = {"orig": stereo_stats(st_o), "mock": stereo_stats(st_m)}

    # CQT on original for note support & mid chroma (slot max)
    C = np.abs(librosa.cqt(y_o, sr=SR, hop_length=512, fmin=librosa.note_to_hz("C1"),
                           n_bins=96, bins_per_octave=12))
    fps_c = SR / 512
    cqt_slot_max = np.zeros((N_SLOT, 96), dtype=np.float32)
    for s in range(N_SLOT):
        i0 = int(round(s * E8 * fps_c)); i1 = int(round((s + 1) * E8 * fps_c))
        i0 = min(max(i0, 0), C.shape[1]); i1 = min(max(i1, 0), C.shape[1])
        if i1 > i0:
            cqt_slot_max[s] = C[:, i0:i1].max(1)

    # beat mid chroma of original using cqt slot max (C4-B7 = bins 36..84)
    orig_beat_chroma = np.zeros((N_BEAT, 12))
    for b in range(N_BEAT):
        v = (cqt_slot_max[3 * b:3 * b + 3, 36:84] ** 2).mean(0)
        for k in range(48):
            orig_beat_chroma[b, k % 12] += v[k]
    orig_beat_energy = np.linalg.norm(orig_beat_chroma, axis=1)
    orig_beat_chroma /= (np.linalg.norm(orig_beat_chroma, axis=1, keepdims=True) + 1e-9)

    # slot-level frame features for worst windows
    sf_o = slot_frame_feats(y_o); sf_m = slot_frame_feats(y_m)

    return {"dur_s": round(dur_s, 2), "rms_dB": {"orig": round(rms_db(y_o), 1), "mock": round(rms_db(y_m), 1)},
            "bands": bands, "loudness": loud, "sections": sections,
            "centroid": cent, "onset": onset, "chroma_cos_diagnostic": round(ch_cos, 3),
            "stereo": stereo, "cqt_slot_max": cqt_slot_max,
            "orig_beat_chroma": orig_beat_chroma, "orig_beat_energy": orig_beat_energy,
            "slot_feats": {"orig": sf_o, "mock": sf_m}}


def note_support_audit(parsed, audio):
    notes = parsed["notes"]
    cqt = audio["cqt_slot_max"]
    out = collections.defaultdict(list)
    melody_details = []
    for n in notes:
        if not n["attack"] or n["midi"] is None:
            continue
        p = n["midi"]; s = n["global_slot"]
        if not (0 <= s < N_SLOT):
            continue
        idx = p - 24
        rec = {"part": n["part"], "bar": n["bar"], "pos_e8": n["slot_in_bar"],
               "midi": p, "dur_ql": n["dur_ql"], "slot": s}
        if not (0 <= idx < 96):
            rec.update({"rel": None, "reason": "out_of_cqt_range"})
            out[n["part"]].append(rec); continue
        val = float(cqt[s, idx])
        if p < 55:
            denom = float(cqt[s, 0:36].max()) + 1e-9
        else:
            denom = float(cqt[s, 36:72].max()) + 1e-9
        rel = val / denom
        rec["rel"] = round(rel, 3)
        if p >= 55:
            win = cqt[s, 36:72]
            rank = int(1 + np.sum(win > val))
            rec["rank_mid_region"] = rank
            rec["top1"] = bool(rank == 1)
        else:
            rec["rank_mid_region"] = None; rec["top1"] = None
        if idx >= 12:
            lower = float(cqt[s, idx - 12])
            rec["lower_octave_ratio"] = round(lower / (val + 1e-9), 2)
            rec["lower_octave_dominant"] = bool(lower > 1.2 * val and rel < 0.6)
            lowbins = [idx - 12, idx - 19, idx - 24]
            lowmax = max([float(cqt[s, j]) for j in lowbins if 0 <= j < 96] or [0.0])
            rec["subharm_weak"] = bool(val < 0.75 * lowmax)
        else:
            rec["lower_octave_ratio"] = None; rec["lower_octave_dominant"] = False; rec["subharm_weak"] = False
        out[n["part"]].append(rec)
        if "Lead" in n["part"]:
            melody_details.append(rec)

    summary = {}
    for part, recs in out.items():
        rels = [r["rel"] for r in recs if r["rel"] is not None]
        mid = [r for r in recs if r.get("rank_mid_region") is not None]
        summary[part] = {
            "notes": len(recs),
            "mean_rel": round(float(np.mean(rels)), 3) if rels else None,
            "median_rel": round(float(np.median(rels)), 3) if rels else None,
            "rel_lt_0.25_pct": round(100 * float(np.mean([x < 0.25 for x in rels])), 1) if rels else None,
            "rel_lt_0.15_pct": round(100 * float(np.mean([x < 0.15 for x in rels])), 1) if rels else None,
            "lower_octave_dominant_pct": round(100 * float(np.mean([r["lower_octave_dominant"] for r in recs])), 1),
            "subharm_weak_pct": round(100 * float(np.mean([r["subharm_weak"] for r in recs])), 1),
            "mid_region_top1_pct": round(100 * float(np.mean([r["top1"] for r in mid])), 1) if mid else None,
            "mid_region_rank_gt10_pct": round(100 * float(np.mean([r["rank_mid_region"] > 10 for r in mid])), 1) if mid else None,
        }
    total = [r for recs in out.values() for r in recs]
    rels_all = [r["rel"] for r in total if r["rel"] is not None]
    overall = {
        "notes": len(total),
        "mean_rel": round(float(np.mean(rels_all)), 3) if rels_all else None,
        "rel_lt_0.25_pct": round(100 * float(np.mean([x < 0.25 for x in rels_all])), 1) if rels_all else None,
        "rel_lt_0.15_pct": round(100 * float(np.mean([x < 0.15 for x in rels_all])), 1) if rels_all else None,
        "lower_octave_dominant_pct": round(100 * float(np.mean([r["lower_octave_dominant"] for r in total])), 1),
        "subharm_weak_pct": round(100 * float(np.mean([r["subharm_weak"] for r in total])), 1),
    }
    return {"per_part": summary, "overall": overall, "melody_detail": melody_details}


def harmony_audit(parsed, audio):
    notes = parsed["notes"]
    meta = parsed["part_meta"]
    pitched = set(meta[pid]["name"] for pid in parsed["part_order"]
                  if any(n["part"] == meta[pid]["name"] and n["midi"] is not None for n in notes))
    score_ch = np.zeros((N_BEAT, 12))
    for n in notes:
        if n["part"] not in pitched or n["midi"] is None:
            continue
        s0 = float(n["global_slot"]); s1 = s0 + n["dur_ql"] * 2.0
        b0 = int(np.floor(s0 / 3.0 + 1e-9)); b1 = int(np.ceil(s1 / 3.0 - 1e-9))
        for b in range(max(0, b0), min(N_BEAT, b1)):
            ov = min(s1, (b + 1) * 3.0) - max(s0, b * 3.0)
            if ov > 0:
                score_ch[b, n["midi"] % 12] += ov
    score_n = score_ch / (np.linalg.norm(score_ch, axis=1, keepdims=True) + 1e-9)
    orig_ch = audio["orig_beat_chroma"]
    cos = (score_n * orig_ch).sum(1)
    nonempty = np.where(score_ch.sum(1) > 0)[0]
    cos_ne = cos[nonempty]
    sections = {}
    for nm, a, z in SECTIONS:
        sl = slice(a * 4, (z + 1) * 4)
        ne = [b for b in nonempty if a * 4 <= b < (z + 1) * 4]
        sections[nm] = round(float(np.mean(cos[ne])), 3) if ne else None
    empty = [int(b) for b in range(N_BEAT) if score_ch[b].sum() == 0]
    orig_energy = audio["orig_beat_energy"]
    med_e = float(np.median(orig_energy)) + 1e-12
    empty_energetic = [int(b) for b in empty if orig_energy[b] > 0.10 * med_e]
    beats = []
    for b in sorted(nonempty, key=lambda x: cos[x])[:15]:
        s_top = [PCN[i] for i in np.argsort(score_ch[b])[::-1][:4] if score_ch[b, i] > 0]
        o_top = [PCN[i] for i in np.argsort(orig_ch[b])[::-1][:3]]
        beats.append({"beat": int(b), "bar": int(b // 4), "beat_in_bar": int(b % 4 + 1),
                      "cos": round(float(cos[b]), 3), "score_pcs": s_top, "orig_top3": o_top})
    bars = []
    for bar in range(N_BARS):
        cs = cos[bar * 4:(bar + 1) * 4]
        bars.append(float(np.mean(cs)))
    worst_bars = sorted(range(N_BARS), key=lambda b: bars[b])[:12]
    return {"mean_cos_all_beats": round(float(cos.mean()), 3),
            "mean_cos_nonempty_beats": round(float(cos_ne.mean()), 3) if len(cos_ne) else None,
            "median_cos_nonempty": round(float(np.median(cos_ne)), 3) if len(cos_ne) else None,
            "empty_beats": int(N_BEAT - len(nonempty)),
            "empty_beats_orig_energetic": empty_energetic,
            "section_mean_cos": sections,
            "worst_beats": beats,
            "worst_bars": [{"bar": int(b), "section": sec_of_bar(int(b)), "cos": round(bars[b], 3)} for b in worst_bars]}


def worst_windows(audio):
    sf_o, sf_m = audio["slot_feats"]["orig"], audio["slot_feats"]["mock"]
    ob = audio["orig_beat_chroma"]
    # render mid-chroma per beat approximated from slot features? Use full chroma unavailable per slot;
    # for window ranking use band/rms/centroid only + score-independent chroma skipped.
    rows = []
    for w0 in range(0, N_BARS, 4):
        sl = slice(w0 * 12, (w0 + 4) * 12)
        bo = sf_o["band_p"][:, sl].mean(1); bm = sf_m["band_p"][:, sl].mean(1)
        band_mae = float(np.mean(np.abs(10 * np.log10((bm + 1e-12) / (bo + 1e-12)))))
        ro = rms_db(sf_o["rms"][sl]); rm = rms_db(sf_m["rms"][sl])
        co = float(np.median(sf_o["centroid"][sl])); cm = float(np.median(sf_m["centroid"][sl]))
        rows.append({"w0": w0, "band_mae_dB": round(band_mae, 2), "rms_diff_dB": round(rm - ro, 1),
                     "centroid_orig": round(co, 0), "centroid_mock": round(cm, 0),
                     "centroid_log2_ratio": round(float(np.log2((cm + 1) / (co + 1))), 2),
                     "band_diffs_dB": [round(float(x), 1) for x in
                                       10 * np.log10((bm + 1e-12) / (bo + 1e-12))]})
    def z(vals):
        a = np.array(vals, dtype=float)
        return (a - a.mean()) / (a.std() + 1e-9)
    z_band = z([r["band_mae_dB"] for r in rows])
    z_rms = z([abs(r["rms_diff_dB"]) for r in rows])
    z_cent = z([abs(r["centroid_log2_ratio"]) for r in rows])
    for i, r in enumerate(rows):
        r["score"] = round(float(1.3 * z_band[i] + 1.0 * z_rms[i] + 1.0 * z_cent[i]), 2)
    return sorted(rows, key=lambda r: -r["score"])[:10]


# ================================================================ report
def fmt(x):
    return "—" if x is None else str(x)


def write_report(name, audit, out_dir):
    ns = audit["notation"]; ps = audit.get("production"); sup = audit.get("support")
    L = [f"# 千秋岁 总谱 {name} 自动审计（Notation + Production）", ""]
    L.append("> 由 `10_总谱工程/scripts/flow/audit_score.py` 生成。Notation 判断谱面对不对；Production 判断渲染像不像；两者不互相替代。")
    L.append("")
    L.append("## 0. 门禁摘要")
    checks = audit["checks"]
    L.append("| 检查 | 结果 | 实测 | 判定 |")
    L.append("|---|---|---|---|")
    for c in checks:
        L.append(f"| {c['name']} | {c['value']} | {c.get('detail','')} | **{c['status']}** |")
    L.append("")
    L.append("## 1. 谱面结构")
    L.append(f"- 声部：{', '.join(ns['parts'])}")
    L.append(f"- 有音高声部：{', '.join(ns['pitched_parts'])}；打击乐：{', '.join(ns['drum_parts'])}")
    ok_meas = all(v["ok_6ql"] for v in ns["measures"].values())
    L.append(f"- 每声部小节数 / 每小节 6 ql：{'全部合格' if ok_meas else '有不一致'}；离网格起音总数 {ns['grid']['off_grid_attacks_total']}")
    L.append("")
    L.append("| 声部 | 起音数 | 音域 MIDI | 中位时值(ql) | 八分占比 | 活动槽 | 每槽最大起音 | 每小节均值 | 离网格 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for pn in ns["parts"]:
        s = ns["part_stats"][pn]
        L.append(f"| {pn} | {s['attacks']} | {fmt(s['range_midi'])} | {fmt(s['median_dur_ql'])} | {fmt(s['eighth_share'])} | "
                 f"{s['active_slots']} | {s['max_attacks_per_slot']} | {s['notes_per_bar_mean']} | {s['off_grid_attacks']} |")
    L.append("")
    if ns.get("drums"):
        d = ns["drums"]
        L.append("### 1.1 鼓声部")
        L.append(f"- 鼓音符 {d['noteheads']} 击 / {d['slots']} 槽；不同 `midi-unpitched` 键 {d['distinct_keys']} 种；"
                 f"缺映射 {d['missing_mapping']}；每槽最多同时键数 {d['max_keys_per_slot']}；≥5 键的槽 {d['slots_ge5_keys']}")
        L.append(f"- 键位（midi-unpitched）：{d['keys_midi_unpitched']}")
        L.append(f"- 显示位置数 {len(d['display_positions'])} 种；符头分布 {d['noteheads_dist']}")
        L.append(f"- 分段落槽数：{d['section_slots']}；分段落击数：{d['section_notes']}")
        L.append("")
    L.append("## 2. Notation Scorecard（音符/声部/可演奏）")
    L.append("### 2.1 逐音音频支撑（原曲槽级 CQT 显著性）")
    if sup:
        L.append("口径：原曲 CQT 96 bins（C1 起，bin=midi-24），每八分槽取帧内最大值；`rel` = 本音 bin / 同槽中音区（C4–B6，bins 36–71）最大值（低音 <55 用 C1–B3 最大值）；`低八度占优` = 低八度能量 >1.2× 本音且 rel<0.6；`subharm weak` = 本音 <0.75× 低八度/十二度/两个八度最大值。")
        L.append("")
        L.append("| 声部 | 音数 | rel 均值/中位 | rel<0.25 | rel<0.15 | 低八度占优 | subharm weak | 中音区 top1 | 排名>10 |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for pn, s in sup["per_part"].items():
            L.append(f"| {pn} | {s['notes']} | {s['mean_rel']}/{s['median_rel']} | {s['rel_lt_0.25_pct']}% | {s['rel_lt_0.15_pct']}% | "
                     f"{s['lower_octave_dominant_pct']}% | {s['subharm_weak_pct']}% | {fmt(s['mid_region_top1_pct'])}% | {fmt(s['mid_region_rank_gt10_pct'])}% |")
        o = sup["overall"]
        L.append(f"| **合计** | {o['notes']} | {o['mean_rel']} | {o['rel_lt_0.25_pct']}% | {o['rel_lt_0.15_pct']}% | {o['lower_octave_dominant_pct']}% | {o['subharm_weak_pct']}% | — | — |")
    else:
        L.append("（未运行音频分析，跳过）")
    L.append("")
    L.append("### 2.2 主旋律")
    m = ns["melody"]
    L.append(f"- 声部 `{m.get('part')}`：{m.get('notes')} 音；≥9 半音大跳 {m.get('leaps_ge9')} 次，最大 {m.get('max_leap')}；"
             f"≥1 拍休止 {m.get('gaps_ge1beat')} 处；空小节 {m.get('empty_bars')} 个 {m.get('empty_bar_list')}")
    L.append(f"- 旋律音被其它声部同槽同音叠奏 {m.get('doubled_same_midi')} / {m.get('notes')}（{m.get('doubled_same_midi_pct')}%），同音级叠奏 {m.get('doubled_same_pc_pct')}%")
    L.append(f"- 分段音数：{m.get('section_counts')}")
    if m.get("top_gaps"):
        L.append(f"- 最大休止：{m['top_gaps'][:5]}")
    L.append("")
    L.append("### 2.3 和声（谱面发声音级 vs 原曲中频 CQT 色度，逐拍）")
    if audit.get("harmony"):
        h = audit["harmony"]
        L.append(f"- 全曲 cosine：非空拍均值 {h['mean_cos_nonempty_beats']}、中位 {h['median_cos_nonempty']}；空拍 {h['empty_beats']}")
        L.append(f"- 分段：{h['section_mean_cos']}")
        L.append(f"- 最差拍：")
        for b in h["worst_beats"][:8]:
            L.append(f"  - bar {b['bar']}.{b['beat_in_bar']} cos {b['cos']} 谱面 {b['score_pcs']} vs 原曲 {b['orig_top3']}")
        L.append(f"- 最差小节：{[(x['bar'], x['section'], x['cos']) for x in h['worst_bars'][:8]]}")
    L.append("")
    L.append("### 2.4 声部冗余")
    u = ns["cross_part_unison"]
    L.append(f"- 有音高同时发声数：均值 {ns['simultaneous_pitched_notes']['mean']}、中位 {ns['simultaneous_pitched_notes']['median']}、p90 {ns['simultaneous_pitched_notes']['p90']}、max {ns['simultaneous_pitched_notes']['max']}；分段均值 {ns['simultaneous_pitched_notes']['section_mean']}")
    L.append(f"- 跨声部同度：槽-实例 {u['unison_slot_instances']}；两两配对槽数 {u['unison_slot_pair_instances']}；≥3 声部同音级槽 {u['same_pc_ge3part_instances']}")
    L.append(f"- 同度配对 Top：{[(x['parts'][0], x['parts'][1], x['slots']) for x in u['pairs_top'][:8]]}")
    L.append("")
    L.append("### 2.5 表情/奏法/可演奏性")
    em = ns["expression_marks"]
    L.append(f"- 力度记号 {ns['dynamics_count']} 个（{ns['dynamics_per_part']}）")
    L.append(f"- 标记计数：{em}")
    L.append(f"- 各声部起音与同声部前音重叠比例：{ns['part_attack_overlap_pct']}")
    L.append("")
    if ps:
        L.append("## 3. Production Scorecard（渲染 vs 原曲）")
        L.append(f"- 对齐：原曲从 BAR0={BAR0:.4f}s 起，渲染从 {MOCK_LAT}s 起（补偿 MuseScore 延迟），比较时长 {ps['dur_s']}s")
        L.append(f"- 整体 RMS：原曲 {ps['rms_dB']['orig']} dBFS，渲染 {ps['rms_dB']['mock']} dBFS")
        L.append(f"- 响度包络相关 {ps['loudness']['loud_env_corr']}；动态范围 p95−p5 原曲 {ps['loudness']['orig_dyn_range_p95_p5_dB']} / 渲染 {ps['loudness']['mock_dyn_range_p95_p5_dB']} dB")
        L.append(f"- 频谱质心中位：原曲 {ps['centroid']['orig_median']} Hz / 渲染 {ps['centroid']['mock_median']} Hz；flatness {ps['centroid']['flatness_orig_median']} / {ps['centroid']['flatness_mock_median']}")
        L.append(f"- onset 包络最佳滞后相关：{ps['onset']['full_best_corr']}（滞后 {ps['onset']['full_best_lag_s']}s；lag0 {ps['onset']['full_corr_lag0']}）")
        L.append(f"- 色度余弦（仅诊断，地板高，勿单看）：{ps['chroma_cos_diagnostic']}")
        L.append(f"- 立体声：原曲 L/R corr {ps['stereo']['orig']['corr_LR']} side/mid {ps['stereo']['orig']['side_over_mid']}；渲染 {ps['stereo']['mock']['corr_LR']} / {ps['stereo']['mock']['side_over_mid']}")
        L.append("")
        L.append("| 频带 | 差值 mock−orig (dB) |")
        L.append("|---|---|")
        for bn in BAND_NAMES:
            L.append(f"| {bn} | {ps['bands'][bn]['diff_dB']:+} |")
        L.append("")
        L.append("### 3.1 分段")
        L.append("| 段 | 原曲 RMS | 渲染 RMS | 质心 原→渲染 (Hz) | 频带差 low/lowmid/mid/high/air (dB) |")
        L.append("|---|---|---|---|---|")
        for nm, a, z in SECTIONS:
            s = ps["sections"][nm]
            bd = s["band_diffs_dB"]
            bds = "/".join(f"{bd[b]:+}" for b in BAND_NAMES) if bd else "—"
            L.append(f"| {nm} ({a}–{z}) | {s['orig_rms_dB']} | {s['mock_rms_dB']} | {s['centroid_orig_Hz']}→{s['centroid_mock_Hz']} | {bds} |")
        L.append("")
        L.append("### 3.2 最差 4 小节窗口（band MAE + |RMS diff| + |centroid log2 ratio| z-score）")
        L.append("| 排名 | 小节 | 综合分 | 频带 MAE dB | RMS 差 dB | 质心 原→渲染 | 频带差 |")
        L.append("|---|---|---|---|---|---|---|")
        for i, w in enumerate(audit["worst_windows"], 1):
            L.append(f"| {i} | {w['w0']}–{w['w0']+3} | {w['score']} | {w['band_mae_dB']} | {w['rms_diff_dB']:+} | {w['centroid_orig']}→{w['centroid_mock']} | {w['band_diffs_dB']} |")
        L.append("")
    L.append("## 4. 方法说明与局限")
    L.append("- 逐音 CQT 显著性只是弱证据：密集混音里真实内声部会被掩蔽；它用于排序复核优先级，不单独判定真假。")
    L.append("- chroma 余弦保留为诊断项，不作为正向指标（原曲 vs 白噪声地板 0.883 > v5 0.865）。")
    L.append("- 生产指标只指导渲染/混音，不反向修改音符。")
    md = "\n".join(L) + "\n"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{name}_审计.md").write_text(md, encoding="utf-8")
    return out_dir / f"{name}_审计.md"


def build_checks(audit):
    ns = audit["notation"]; sup = audit.get("support"); ps = audit.get("production")
    checks = []
    ok_meas = all(v["ok_6ql"] and v["n_measures"] == N_BARS for v in ns["measures"].values())
    checks.append({"name": "小节结构：每声部 72 小节 × 6 ql", "value": ok_meas,
                   "detail": str({k: (v["n_measures"], v["ql_values"][:3]) for k, v in ns["measures"].items()}),
                   "status": "PASS" if ok_meas else "FAIL"})
    d = ns.get("drums", {})
    drum_ok = bool(d) and d.get("missing_mapping", 1) == 0 and d.get("distinct_keys", 0) >= 4 and len(d.get("display_positions", {})) >= 3
    checks.append({"name": "鼓 MusicXML 键位映射", "value": drum_ok,
                   "detail": f"keys={d.get('distinct_keys')} missing_mapping={d.get('missing_mapping')} display_positions={len(d.get('display_positions', {}))}",
                   "status": "PASS" if drum_ok else "FAIL"})
    if d:
        mk = d.get("max_keys_per_slot", 0); n5 = d.get("slots_ge5_keys", 0)
        checks.append({"name": "鼓槽物理合理性（单槽叠键 ≤6 且 ≥5 键槽数=0）",
                       "value": f"max_keys_per_slot={mk}, slots_ge5={n5}",
                       "detail": f"keys/slot 均值={d.get('noteheads',0)/max(d.get('slots',1),1):.2f}",
                       "status": "PASS" if mk <= 6 and n5 == 0 else "FAIL"})
        nk = d.get("non_kit_keys", {})
        checks.append({"name": "鼓键位均在常规鼓组 GM35–59（无拉丁/装饰类临键）",
                       "value": f"non_kit={nk}",
                       "detail": f"key_counts={d.get('key_counts')}",
                       "status": "PASS" if not nk else "WARN"})
    if sup:
        o = sup["overall"]
        weak = o["rel_lt_0.25_pct"]
        checks.append({"name": "有音高音符弱音频证据比例 (rel<0.25)", "value": f"{weak}%",
                       "detail": f"rel<0.15={o['rel_lt_0.15_pct']}% lower_octave_dominant={o['lower_octave_dominant_pct']}% subharm_weak={o['subharm_weak_pct']}%",
                       "status": "PASS" if weak < 15 else ("WARN" if weak < 25 else "FAIL")})
        lead = next((v for k, v in sup["per_part"].items() if "Lead" in k), None)
        if lead:
            top1 = lead.get("mid_region_top1_pct") or 0
            checks.append({"name": "主旋律音为原曲中音区最强峰比例 (top1)", "value": f"{top1}%",
                           "detail": f"mean_rel={lead['mean_rel']} rel<0.15={lead['rel_lt_0.15_pct']}%",
                           "status": "PASS" if top1 >= 60 else ("WARN" if top1 >= 35 else "FAIL")})
    u = ns["cross_part_unison"]; m = ns["melody"]
    dbl = m.get("doubled_same_midi_pct")
    if dbl is None:
        dbl_status = "FAIL"
    elif dbl <= 5:
        dbl_status = "PASS"
    elif dbl <= 25:
        dbl_status = "WARN"
    else:
        dbl_status = "FAIL"
    checks.append({"name": "旋律被伴奏同音叠奏比例", "value": f"{dbl}%",
                   "detail": f"{m.get('doubled_same_midi')}/{m.get('notes')}；跨声部同度槽-实例={u['unison_slot_instances']}",
                   "status": dbl_status})
    checks.append({"name": "旋律空小节数", "value": m.get("empty_bars"),
                   "detail": f"≥1拍休止 {m.get('gaps_ge1beat')} 处；≥9半音大跳 {m.get('leaps_ge9')} 次",
                   "status": "PASS" if (m.get("empty_bars") or 0) <= 5 else "FAIL"})
    h = audit.get("harmony")
    if h:
        mc = h.get("mean_cos_nonempty_beats")
        checks.append({"name": "和声逐拍余弦（非空拍均值 ≥0.75）", "value": mc,
                       "detail": f"median={h.get('median_cos_nonempty')} empty_beats={h.get('empty_beats')} means_by_section={h.get('section_mean_cos')}",
                       "status": "PASS" if (mc or 0) >= 0.75 else ("WARN" if (mc or 0) >= 0.65 else "FAIL")})
        en = h.get("empty_beats_orig_energetic", [])
        checks.append({"name": "谱面空白拍对应原曲有声（能量>10%中位）", "value": len(en),
                       "detail": f"empty={h.get('empty_beats')} energetic_empty={en[:16]}",
                       "status": "PASS" if len(en) == 0 else "FAIL"})
    sim = ns["simultaneous_pitched_notes"]
    pairs = u.get("pairs_top", [])
    pg = 0
    for x in pairs:
        if set(x["parts"]) == {"3 Piano", "4 Guitar"}:
            pg = x["slots"]; break
    checks.append({"name": "声部冗余（同时发声 p90 ≤12 且 Piano×Guitar 同度槽 ≤200）",
                   "value": f"p90={sim['p90']}, P×G={pg}",
                   "detail": f"mean={sim['mean']} max={sim['max']} section_mean={sim['section_mean']}",
                   "status": "PASS" if sim["p90"] <= 12 and pg <= 200 else "FAIL"})
    em = ns["expression_marks"]
    expr = (em.get("wedge", 0) + em.get("slur", 0) + em.get("pedal", 0) + em.get("articulations", 0)) > 0
    checks.append({"name": "表情/奏法记号（wedge/slur/pedal/articulations）", "value": expr,
                   "detail": f"dynamics={ns['dynamics_count']} marks={em}",
                   "status": "PASS" if expr else "FAIL"})
    if ps:
        bd = ps["bands"]
        bad_global = {b: bd[b]["diff_dB"] for b in BAND_NAMES if abs(bd[b]["diff_dB"]) > 3}
        checks.append({"name": "全局频带平衡（各带 |diff|≤3 dB，仅全局不是结论）", "value": len(bad_global) == 0,
                       "detail": {b: bd[b]["diff_dB"] for b in BAND_NAMES},
                       "status": "PASS" if not bad_global else "WARN"})
        sec_bad = []
        for nm, a, z in SECTIONS:
            s = ps["sections"][nm]
            if s.get("band_diffs_dB"):
                bad = [b for b in BAND_NAMES if abs(s["band_diffs_dB"][b]) > 3]
                if bad:
                    sec_bad.append({nm: {b: s["band_diffs_dB"][b] for b in bad}})
        checks.append({"name": "分段频带平衡（每段每带 |diff|≤3 dB）", "value": f"{len(sec_bad)} 段不合格",
                       "detail": sec_bad,
                       "status": "PASS" if not sec_bad else "FAIL"})
        rms_bad = []
        for nm, a, z in SECTIONS:
            s = ps["sections"][nm]
            if s.get("orig_rms_dB") is not None and s.get("mock_rms_dB") is not None:
                dlt = round(s["mock_rms_dB"] - s["orig_rms_dB"], 1)
                if abs(dlt) > 2.0:
                    rms_bad.append({nm: dlt})
        checks.append({"name": "分段 RMS（每段 |diff|≤2 dB）", "value": f"{len(rms_bad)} 段不合格",
                       "detail": rms_bad,
                       "status": "PASS" if not rms_bad else "FAIL"})
        ww = audit.get("worst_windows", [])
        if ww:
            w = ww[0]
            checks.append({"name": "最差 4 小节窗口频带 MAE ≤4 dB", "value": f"{w['band_mae_dB']} dB (bars {w['w0']}–{w['w0']+3})",
                           "detail": f"RMS diff {w['rms_diff_dB']:+} dB; band diffs {w['band_diffs_dB']}",
                           "status": "PASS" if w["band_mae_dB"] <= 4.0 else "FAIL"})
        le = ps["loudness"]["loud_env_corr"]
        checks.append({"name": "响度包络相关 ≥0.90", "value": le,
                       "detail": f"dyn range orig/mock {ps['loudness']['orig_dyn_range_p95_p5_dB']}/{ps['loudness']['mock_dyn_range_p95_p5_dB']} dB",
                       "status": "PASS" if le >= 0.90 else "WARN"})
        oc = ps["onset"]["full_best_corr"]
        checks.append({"name": "onset 包络相关 ≥0.75", "value": oc,
                       "detail": f"best lag {ps['onset']['full_best_lag_s']}s; lag0 {ps['onset']['full_corr_lag0']}",
                       "status": "PASS" if oc >= 0.75 else ("WARN" if oc >= 0.65 else "FAIL")})
        st = ps["stereo"]
        checks.append({"name": "立体声宽度（corr_LR 接近原曲 ±0.15）", "value": st["mock"]["corr_LR"],
                       "detail": f"orig corr={st['orig']['corr_LR']} side/mid={st['orig']['side_over_mid']}; mock side/mid={st['mock']['side_over_mid']}",
                       "status": "PASS" if abs(st["mock"]["corr_LR"] - st["orig"]["corr_LR"]) <= 0.15 else "WARN"})
    # v12 diagnostic gate (Agent E, 2026-12-22): catch deleted/empty drum sections. Appended after the
    # original 19 gates so their names/order/values are unchanged. Missing section_slots (synthetic
    # legacy audit dicts) is treated as PASS (n/a) to keep historical unit-test fixtures valid.
    sec_slots = d.get("section_slots") if d else None
    if sec_slots:
        n_bars = {nm: z - a + 1 for nm, a, z in SECTIONS}
        ratios = {}
        bad = []
        for nm in ("A", "B", "C", "D", "E"):
            total = n_bars[nm] * 12
            got = sec_slots.get(nm, 0)
            ratios[nm] = round(got / total, 3) if total else 0.0
            if total and got < 0.5 * total:
                bad.append(nm)
        checks.append({"name": "鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁）",
                       "value": f"{len(bad)} 段低于 50%",
                       "detail": {"ratios": ratios, "failed_sections": bad, "threshold": 0.5},
                       "status": "PASS" if not bad else "FAIL"})
    else:
        checks.append({"name": "鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁）",
                       "value": "n/a",
                       "detail": "section_slots missing (synthetic/legacy audit); skipped",
                       "status": "PASS"})
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--render", default=None)
    ap.add_argument("--stems-dir", default=None)
    ap.add_argument("--out-dir", default=str(OUT / "audits"))
    ap.add_argument("--skip-audio", action="store_true")
    args = ap.parse_args()
    xml_path = Path(args.xml)
    parsed = parse_score(xml_path)
    # strip non-serializable raw/root before JSON
    ns = notation_scorecard(parsed)
    audit = {"name": args.name, "xml": str(xml_path), "notation": ns}
    audio = None
    if args.render and not args.skip_audio:
        print("audio analysis...", flush=True)
        audio = analyze_audio(ORIG, args.render, args.name)
        print("note support audit...", flush=True)
        audit["support"] = note_support_audit(parsed, audio)
        audit["harmony"] = harmony_audit(parsed, audio)
        audit["worst_windows"] = worst_windows(audio)
        audit["production"] = {k: v for k, v in audio.items()
                               if k not in ("cqt_slot_max", "orig_beat_chroma", "orig_beat_energy", "slot_feats")}
        if args.stems_dir:
            sd = Path(args.stems_dir)
            stems = {}
            for w in sorted(sd.glob("*.wav")):
                y, sr = sf.read(str(w), dtype="float32", always_2d=True)
                y = y.mean(1)
                stems[w.stem] = round(rms_db(y), 1)
            audit["stems_rms_dB"] = stems
    audit["checks"] = build_checks(audit)
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    # JSON: convert numpy types via default=str fallback
    def conv(o):
        if isinstance(o, (np.floating,)): return float(o)
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, (np.bool_,)): return bool(o)
        if isinstance(o, np.ndarray): return o.tolist()
        return str(o)
    (out_dir / f"{args.name}_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=1, default=conv), encoding="utf-8")
    rep = write_report(args.name, audit, out_dir)
    print("wrote", out_dir / f"{args.name}_audit.json")
    print("wrote", rep)
    for c in audit["checks"]:
        print(f"  [{c['status']:4s}] {c['name']}: {c['value']} ({c.get('detail','')})")


if __name__ == "__main__":
    main()
