#!/usr/bin/env python3
"""Build layers/expression_v12.json (performing edition) from the v12 note layers.

Agent D (expression, W2).  Only writes markings (dynamics / wedges / pedal / slurs /
articulations / bowings / rehearsal marks / words); never touches pitches, durations
or part ownership.  Deterministic, stdlib only (run with D:\\Python\\python.exe).

Usage (from repo root):
  D:/Python/python.exe agents/expression/scripts/build_expression_v12.py \
      --layers layers --out layers/expression_v12.json --summary agents/expression/work/build_summary.json
"""
import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "10_总谱工程" / "scripts" / "flow"))
import contracts as C  # noqa: E402

N_BARS = 72
SLOTS = 12
LEAD = "1 Lead Melody"
STRINGS = "2 Strings"
PIANO = "3 Piano"
GUITAR = "4 Guitar"
BANJO = "5 Banjo Pluck"
BASS = "6 Bass"
DRUMS = "7 Drums"
PITCHED = [LEAD, STRINGS, PIANO, GUITAR, BANJO, BASS, DRUMS]
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43),
            ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
SOUND = C.DEFAULT_EXPRESSION_SOUND


def load_layer(layers_dir, role):
    return json.loads((Path(layers_dir) / f"{role}_v12.json").read_text(encoding="utf-8"))


def bar_slot_of(e):
    return e["start_e8"] // SLOTS, e["start_e8"] % SLOTS


def end_coord(e):
    """XML coordinate of the last note segment of a (possibly tie-split) NoteEvent.

    compose_score splits events at barlines; the final segment is an attack unless the
    event crosses a barline, in which case the final segment is a tie-stop at bar slot 0.
    """
    sb = e["start_e8"] // SLOTS
    eb = (e["end_e8"] - 1) // SLOTS
    if eb == sb:
        return sb, e["start_e8"] % SLOTS, True
    return eb, 0.0, False


def section_of(bar):
    for nm, a, z in SECTIONS:
        if a <= bar <= z:
            return nm
    raise ValueError(bar)


# ------------------------------------------------------------------ dynamics
def build_dynamics(by_part):
    """Section dynamics curve.  Existing v11/v12 anchor dynamics on Lead/Drums are kept;
    gaps are filled with explicit section resets (with explicit `sound` values) so the
    score is readable/rehearsal-ready.  Guitar bar 51 duplicate (mp+mf at the same tick,
    where mf was the effective audible one) is collapsed to a single mf."""
    dyns = []

    def add(part, bar, name, sound=None, placement=None, default_xy=False):
        ev = {"part": part, "bar": int(bar), "name": name,
              "sound": int(SOUND[name] if sound is None else sound), "where": "start"}
        if default_xy:
            ev["default_x"] = -36
            ev["default_y"] = -80
        if placement:
            ev["placement"] = placement
        dyns.append(ev)

    # Lead: keep all six anchors verbatim (mf/f/ff/mf/ff/mf)
    for bar, name in [(0, "mf"), (5, "f"), (19, "ff"), (35, "mf"), (44, "ff"), (68, "mf")]:
        add(LEAD, bar, name, default_xy=True)

    # Strings: anchors p(0) mp(5) mf(51); add readable resets at each section where it plays
    add(STRINGS, 0, "p", default_xy=True)
    add(STRINGS, 5, "mp", default_xy=True)
    add(STRINGS, 19, "mp", placement="below")   # sustained level from bar 5 (playback-neutral)
    add(STRINGS, 35, "p", placement="below")    # C section: only 3 sprinkles, quiet
    add(STRINGS, 44, "mp", placement="below")   # D section sustained level
    add(STRINGS, 51, "mf", default_xy=True)
    # (no Strings reset after the 60-68 diminuendo: keeps the hairpin's trailing level into Outro)

    # Piano: anchors mf(0) mp(35) mf(51); explicit sounds for all
    add(PIANO, 0, "mf", default_xy=True)
    add(PIANO, 19, "mp", placement="below")     # B entrance (Piano rests all of A)
    add(PIANO, 35, "mp", placement="below")
    add(PIANO, 44, "mp", placement="below")
    add(PIANO, 51, "mf", placement="below")
    add(PIANO, 68, "mf", placement="below")

    # Guitar: anchors p(0) mp(19) mf(51, collapsed from duplicate mp+mf); resets at sections
    add(GUITAR, 0, "p", default_xy=True)
    add(GUITAR, 5, "p", placement="below")
    add(GUITAR, 19, "mp", placement="below")
    add(GUITAR, 35, "mp", placement="below")
    add(GUITAR, 44, "mp", placement="below")
    add(GUITAR, 51, "mf", placement="below")

    # Banjo: anchor mp(0); reset at first active bar of each later section
    add(BANJO, 0, "mp", default_xy=True)
    for sec_name, a, z in [("A", 5, 18), ("C", 35, 43), ("E", 51, 67)]:
        bars = sorted({bar_slot_of(e)[0] for e in by_part[BANJO]
                       if a <= bar_slot_of(e)[0] <= z})
        if bars:
            add(BANJO, bars[0], "mp", placement="below")

    # Bass: anchor f(0); explicit resets; Outro stays f (keeps baseline loudness)
    add(BASS, 0, "f", default_xy=True)
    for b in (5, 19, 35, 44, 51, 68):
        add(BASS, b, "f", placement="below")

    # Drums: keep v11 key dynamics ff(0,1) mf(5) f(19) ff(51); neutral C reset + Outro reset ff
    for bar, name, snd in [(0, "ff", 100), (1, "ff", 100), (5, "mf", 69), (19, "f", 88),
                           (35, "f", 88), (51, "ff", 100), (68, "ff", 100)]:
        add(DRUMS, bar, name, sound=snd, default_xy=True)

    order = {p: i for i, p in enumerate(PITCHED)}
    dyns.sort(key=lambda d: (order[d["part"]], d["bar"], d["part"]))
    return dyns


# ------------------------------------------------------------------ directives
def build_directives(by_part, chords):
    dirs = []

    def wedge(part, bar, typ, where="start", placement="below"):
        dirs.append({"kind": "wedge", "part": part, "bar": int(bar), "where": where,
                     "type": typ, "placement": placement})

    # --- Strings: phrase-level hairpins (Intro build, D build, existing E cresc/dim)
    wedge(STRINGS, 0, "crescendo")
    wedge(STRINGS, 5, "stop")
    wedge(STRINGS, 44, "crescendo")
    wedge(STRINGS, 51, "stop")
    wedge(STRINGS, 51, "crescendo")
    wedge(STRINGS, 60, "stop")
    wedge(STRINGS, 60, "diminuendo")
    wedge(STRINGS, 68, "stop")

    # --- Guitar: E section swell (matches the string hairpin shape)
    wedge(GUITAR, 51, "crescendo")
    wedge(GUITAR, 60, "stop")
    wedge(GUITAR, 60, "diminuendo")
    wedge(GUITAR, 68, "stop")

    # --- Lead: swell into B (bars 15-19) and relaxing cadence into C (bars 33-35)
    wedge(LEAD, 15, "crescendo")
    wedge(LEAD, 19, "stop")
    wedge(LEAD, 33, "diminuendo")
    wedge(LEAD, 35, "stop")

    # --- Piano: 3-bar build into the E-section arrival
    wedge(PIANO, 48, "crescendo")
    wedge(PIANO, 51, "stop")

    # ------------------------------------------------------------------ pedal
    # Bar-level sustain pedal on every bar with a Piano attack (v9 behaviour = 49 bars).
    # v12: additionally split the pedal at harmony changes inside the bar (root or quality
    # change between beats, from harmony_bass chords) by emitting a stop+start pair at the
    # first piano attack at/after the change beat.  Unchanged bar edges stay byte-identical.
    piano = by_part[PIANO]
    piano_atk_by_bar = collections.defaultdict(set)
    for e in piano:
        b, s = bar_slot_of(e)
        piano_atk_by_bar[b].add(s)
    bars_with = sorted(piano_atk_by_bar)
    chords_by_bar = collections.defaultdict(list)
    for c in chords:
        chords_by_bar[int(c["bar"])].append(c)

    n_changes = 0
    change_bars = set()
    for b in bars_with:
        dirs.append({"kind": "pedal", "part": PIANO, "bar": b, "where": "start",
                     "type": "start", "line": "yes", "placement": "below"})
        cs = sorted(chords_by_bar.get(b, []), key=lambda c: c["beat_in_bar"])
        prev = None
        for c in cs:
            key = (c["root_pc"], c["quality"])
            if prev is not None and key != prev:
                want = (int(c["beat_in_bar"]) - 1) * 3
                # snap to the next piano attack at/after the harmonic change
                later = sorted(s for s in piano_atk_by_bar[b] if s >= want)
                if 0 < want < SLOTS and later:
                    s = later[0]
                    if s < SLOTS:
                        dirs.append({"kind": "pedal", "part": PIANO, "bar": b, "slot": s,
                                     "type": "stop", "line": "yes", "placement": "below"})
                        dirs.append({"kind": "pedal", "part": PIANO, "bar": b, "slot": s,
                                     "type": "start", "line": "yes", "placement": "below"})
                        n_changes += 1
                        change_bars.add(b)
            prev = key
        dirs.append({"kind": "pedal", "part": PIANO, "bar": b, "where": "end",
                     "type": "stop", "line": "yes", "placement": "below"})
    return dirs, {"piano_pedal_bars": len(bars_with), "pedal_changes": n_changes,
                  "pedal_change_bars": len(change_bars)}


# ------------------------------------------------------------------ note marks
class MarkBuilder:
    def __init__(self):
        self.marks = []
        self._seen = set()
        self._note_arts = collections.defaultdict(set)

    def _key(self, part, bar, slot, midi, attack):
        return (part, int(bar), round(float(slot), 4), int(midi), bool(attack))

    def slur(self, part, start_ev, stop_ev, number=1):
        sb, ss = bar_slot_of(start_ev)
        self.marks.append({"part": part, "bar": sb, "slot": float(ss), "midi": int(start_ev["midi"]),
                           "attack": True, "mark": "slur", "type": "start", "number": number})
        eb, es, ea = end_coord(stop_ev)
        self.marks.append({"part": part, "bar": eb, "slot": float(es), "midi": int(stop_ev["midi"]),
                           "attack": ea, "mark": "slur", "type": "stop", "number": number})

    def art(self, part, ev_or_coord, tag, force_attack=None):
        if isinstance(ev_or_coord, dict):
            bar, slot = bar_slot_of(ev_or_coord)
            attack = True
            midi = int(ev_or_coord["midi"])
        else:
            bar, slot, midi, attack = ev_or_coord
        if force_attack is not None:
            attack = force_attack
        k = self._key(part, bar, slot, midi, attack)
        if tag in self._note_arts[k]:
            return
        self._note_arts[k].add(tag)
        self.marks.append({"part": part, "bar": int(bar), "slot": float(slot), "midi": midi,
                           "attack": bool(attack), "mark": "articulation", "name": tag})


def distinct_notes(events):
    """Collapse layer events that share (start,midi); returns attacks sorted."""
    seen = set()
    out = []
    for e in sorted(events, key=lambda e: (e["start_e8"], e["midi"])):
        k = (e["start_e8"], e["end_e8"], e["midi"])
        if k in seen:
            continue
        seen.add(k)
        out.append(e)
    return out


def top_voice_chains(events, max_jump=5, max_onset_gap=2, min_len=3):
    """Group the highest attack at each onset into stepwise melodic chains (for slurs)."""
    by_onset = collections.defaultdict(list)
    for e in events:
        by_onset[e["start_e8"]].append(e)
    tops = []
    for on in sorted(by_onset):
        top = max(by_onset[on], key=lambda e: (e["midi"], -e["end_e8"]))
        tops.append(top)
    chains = []
    cur = []
    for e in tops:
        if not cur:
            cur = [e]
            continue
        prev = cur[-1]
        gap = e["start_e8"] - prev["end_e8"]
        onset_gap = e["start_e8"] - prev["start_e8"]
        if gap <= 1 and onset_gap <= max_onset_gap and abs(e["midi"] - prev["midi"]) <= max_jump \
                and e["midi"] != prev["midi"]:
            cur.append(e)
        else:
            chains.append(cur)
            cur = [e]
    if cur:
        chains.append(cur)
    return [c for c in chains if len(c) >= min_len]


def build_marks(by_part):
    mb = MarkBuilder()
    stats = {}

    # ---------------------------------------------------------------- Lead (Flute)
    lead = distinct_notes(by_part[LEAD])
    phrases = []
    cur = []
    for e in lead:
        if not cur:
            cur = [e]
            continue
        prev = cur[-1]
        gap = e["start_e8"] - prev["end_e8"]
        if gap >= 3 or abs(e["midi"] - prev["midi"]) > 9 or len(cur) >= 6:
            phrases.append(cur)
            cur = [e]
        else:
            cur.append(e)
    if cur:
        phrases.append(cur)
    lead_stacc = 0
    lead_breath = 0
    for pi, ph in enumerate(phrases):
        if len(ph) >= 2:
            mb.slur(LEAD, ph[0], ph[-1], 1)
        mb.art(LEAD, ph[0], "accent")
        for e in ph:
            if (e["end_e8"] - e["start_e8"]) >= 3:
                mb.art(LEAD, e, "tenuto")
        last = ph[-1]
        nxt = phrases[pi + 1][0]["start_e8"] if pi + 1 < len(phrases) else N_BARS * SLOTS
        gap = nxt - last["end_e8"]
        if gap >= 2:
            eb, es, ea = end_coord(last)
            mb.art(LEAD, (eb, es, last["midi"], ea), "breath-mark")
            lead_breath += 1
        if (last["end_e8"] - last["start_e8"]) == 1 and gap >= 1:
            eb, es, ea = end_coord(last)
            mb.art(LEAD, (eb, es, last["midi"], ea), "staccato")
            lead_stacc += 1
    stats["lead_phrases"] = len(phrases)
    stats["lead_slurs"] = sum(1 for p in phrases if len(p) >= 2)
    stats["lead_breath_marks"] = lead_breath
    stats["lead_staccato"] = lead_stacc

    # ---------------------------------------------------------------- Strings
    st = distinct_notes(by_part[STRINGS])
    # melodic upper line (midi >= 70) in E/D sections: stepwise legato chains -> slurs
    st_hi = [e for e in st if e["midi"] >= 70]
    st_chains = top_voice_chains(st_hi, max_jump=5, max_onset_gap=3, min_len=3)
    st_slurs = 0
    for ch in st_chains:
        mb.slur(STRINGS, ch[0], ch[-1], 1)
        st_slurs += 1
    # down-bow on the first top-voice attack of each section where strings play; up-bow at
    # phrase chain starts after a rest >= 6 slots (alternation cues for rehearsal)
    st_bow_dn = st_bow_up = 0
    st_bars = sorted({bar_slot_of(e)[0] for e in st})
    for sec_name, a, z in SECTIONS:
        bars = [b for b in st_bars if a <= b <= z]
        if not bars:
            continue
        first_bar = bars[0]
        first_attacks = sorted([e for e in st if bar_slot_of(e)[0] == first_bar],
                               key=lambda e: (e["start_e8"], -e["midi"]))
        top = max([e for e in first_attacks if e["start_e8"] == first_attacks[0]["start_e8"]],
                  key=lambda e: e["midi"])
        mb.art(STRINGS, top, "down-bow")
        st_bow_dn += 1
    # alternate up-bows at chain starts that follow a long rest (>= 6 slots)
    for ch in st_chains:
        start = ch[0]["start_e8"]
        prev = [e for e in st if e["end_e8"] <= start]
        if prev:
            prev_end = max(e["end_e8"] for e in prev)
            if start - prev_end >= 6:
                mb.art(STRINGS, ch[0], "up-bow")
                st_bow_up += 1
    # accents on downbeat chord attacks at section starts (D, E; Intro/Outro left clean to
    # keep the opening/closing textures identical in playback — Outro high band is sensitive)
    st_acc = 0
    for b in (44, 51):
        grp = [e for e in st if bar_slot_of(e)[0] == b]
        if not grp:
            continue
        first_on = min(e["start_e8"] for e in grp)
        top = max([e for e in grp if e["start_e8"] == first_on], key=lambda e: e["midi"])
        if not any(m["part"] == STRINGS and m.get("name") == "accent" and m["bar"] == b
                   and m["slot"] == first_on % SLOTS for m in mb.marks):
            mb.art(STRINGS, top, "accent")
            st_acc += 1
    # tenuto on the top note of long sustained chords (>= 9 slots) once per chord group
    st_ten = 0
    seen_groups = set()
    by_on = collections.defaultdict(list)
    for e in st:
        by_on[e["start_e8"]].append(e)
    for on in sorted(by_on):
        long_evs = [e for e in by_on[on] if (e["end_e8"] - e["start_e8"]) >= 9]
        if not long_evs:
            continue
        top = max(by_on[on], key=lambda e: e["midi"])
        k = (bar_slot_of(top), top["midi"])
        if k in seen_groups:
            continue
        seen_groups.add(k)
        mb.art(STRINGS, top, "tenuto")
        st_ten += 1
    # staccato on isolated 1-slot top-voice notes followed by a rest >= 1 slot
    st_stacc = 0
    chain_note_keys = set()
    for ch in st_chains:
        for e in ch:
            chain_note_keys.add((e["start_e8"], e["midi"]))
    for on in sorted(by_on):
        top = max(by_on[on], key=lambda e: e["midi"])
        if (top["end_e8"] - top["start_e8"]) != 1:
            continue
        if (top["start_e8"], top["midi"]) in chain_note_keys:
            continue
        nxt = [e["start_e8"] for e in st if e["start_e8"] >= top["end_e8"]]
        gap = (min(nxt) if nxt else N_BARS * SLOTS) - top["end_e8"]
        if gap >= 2 and top["midi"] >= 70:
            mb.art(STRINGS, top, "staccato")
            st_stacc += 1
    stats.update({"strings_slurs": st_slurs, "strings_down_bow": st_bow_dn,
                  "strings_up_bow": st_bow_up, "strings_accents": st_acc,
                  "strings_tenuto": st_ten, "strings_staccato": st_stacc})

    # ---------------------------------------------------------------- Piano
    pn = distinct_notes(by_part[PIANO])
    pn_chains = top_voice_chains(pn, max_jump=4, max_onset_gap=2, min_len=3)
    pn_slurs = 0
    for ch in pn_chains:
        # keep slurs inside a bar to avoid clutter across busy texture
        if bar_slot_of(ch[0])[0] == bar_slot_of(ch[-1])[0] and ch[0]["end_e8"] - ch[0]["start_e8"] <= 3:
            mb.slur(PIANO, ch[0], ch[-1], 1)
            pn_slurs += 1
    pn_acc = 0
    by_on = collections.defaultdict(list)
    for e in pn:
        by_on[e["start_e8"]].append(e)
    for b in (35, 44, 51):
        ons = [on for on in sorted(by_on) if on // SLOTS == b]
        if not ons:
            continue
        top = max(by_on[ons[0]], key=lambda e: e["midi"])
        mb.art(PIANO, top, "accent")
        pn_acc += 1
    pn_ten = 0
    for on in sorted(by_on):
        long_evs = [e for e in by_on[on] if (e["end_e8"] - e["start_e8"]) >= 9]
        if not long_evs:
            continue
        top = max(by_on[on], key=lambda e: e["midi"])
        mb.art(PIANO, top, "tenuto")
        pn_ten += 1
    stats.update({"piano_slurs": pn_slurs, "piano_accents": pn_acc, "piano_tenuto": pn_ten})

    # ---------------------------------------------------------------- Guitar
    gt = distinct_notes(by_part[GUITAR])
    gt_by_on = collections.defaultdict(list)
    for e in gt:
        gt_by_on[e["start_e8"]].append(e)
    gt_acc = 0
    # sparse chord accents; B keeps 5 downbeat chord accents (playback/loudness balance vs baseline)
    acc_bars = (19, 21, 24, 25, 28)
    for b in acc_bars:
        ons = [on for on in sorted(gt_by_on) if on // SLOTS == b
               and len(gt_by_on[on]) >= 2]
        if not ons:
            continue
        top = max(gt_by_on[ons[0]], key=lambda e: e["midi"])
        mb.art(GUITAR, top, "accent")
        gt_acc += 1
    gt_stacc = 0
    for on in sorted(gt_by_on):
        grp = gt_by_on[on]
        if len(grp) != 1:
            continue
        e = grp[0]
        if (e["end_e8"] - e["start_e8"]) != 1:
            continue
        nxt = [x["start_e8"] for x in gt if x["start_e8"] >= e["end_e8"]]
        gap = (min(nxt) if nxt else N_BARS * SLOTS) - e["end_e8"]
        if gap >= 2:
            mb.art(GUITAR, e, "staccato")
            gt_stacc += 1
    gt_ten = 0
    for on in sorted(gt_by_on):
        long_evs = [e for e in gt_by_on[on] if (e["end_e8"] - e["start_e8"]) >= 9]
        if not long_evs:
            continue
        top = max(gt_by_on[on], key=lambda e: e["midi"])
        mb.art(GUITAR, top, "tenuto")
        gt_ten += 1
    stats.update({"guitar_accents": gt_acc, "guitar_staccato": gt_stacc, "guitar_tenuto": gt_ten})

    # ---------------------------------------------------------------- Banjo
    bn = distinct_notes(by_part[BANJO])
    bn_by_on = collections.defaultdict(list)
    for e in bn:
        bn_by_on[e["start_e8"]].append(e)
    # no accents on Banjo: its bright plucks already carry the high band; playback ablation
    # showed accents here shifted high-band energy >0.3 dB. Staccato/tenuto/dynamics only.
    bn_acc = 0
    bn_stacc = 0
    for on in sorted(bn_by_on):
        grp = bn_by_on[on]
        if len(grp) != 1:
            continue
        e = grp[0]
        if (e["end_e8"] - e["start_e8"]) != 1:
            continue
        nxt = [x["start_e8"] for x in bn if x["start_e8"] >= e["end_e8"]]
        gap = (min(nxt) if nxt else N_BARS * SLOTS) - e["end_e8"]
        if gap >= 2:
            mb.art(BANJO, e, "staccato")
            bn_stacc += 1
    stats.update({"banjo_accents": bn_acc, "banjo_staccato": bn_stacc})

    # ---------------------------------------------------------------- Bass
    bs = distinct_notes(by_part[BASS])
    bs_acc = 0
    bs_by_bar = collections.defaultdict(list)
    for e in bs:
        bs_by_bar[bar_slot_of(e)[0]].append(e)
    accent_bars = {5, 19, 24, 29, 35, 40, 44, 51, 56, 60, 62, 65}
    for b in sorted(bs_by_bar):
        es = sorted(bs_by_bar[b], key=lambda e: e["start_e8"])
        first = es[0]
        prev = [e for e in bs if e["end_e8"] <= first["start_e8"]]
        prev_end = max((e["end_e8"] for e in prev), default=-99)
        phrase_start = (first["start_e8"] - prev_end) >= 3
        if b < 68 and (b in accent_bars or phrase_start):
            mb.art(BASS, first, "accent")
            bs_acc += 1
    bs_ten = sum(1 for e in bs if (e["end_e8"] - e["start_e8"]) >= 6)
    for e in bs:
        if (e["end_e8"] - e["start_e8"]) >= 6:
            mb.art(BASS, e, "tenuto")
    stats.update({"bass_accents": bs_acc, "bass_tenuto": bs_ten})

    # deterministic ordering: part order, bar, slot, midi, slur before articulation
    order = {p: i for i, p in enumerate(PITCHED)}
    marks = sorted(mb.marks, key=lambda m: (order[m["part"]], m["bar"], m["slot"], m["midi"],
                                            m["mark"] != "slur", m.get("type", ""),
                                            m.get("name", ""), not m.get("attack", True)))
    stats["note_marks_total"] = len(marks)
    return marks, stats


def build_meta(by_part, summary_stats):
    # Rehearsal marks at every section start on the top staff (standard conductor-score
    # placement; keeps the full-score system clean — metadata supports a `parts` override).
    rehearsals = [{"bar": 0, "label": "Intro", "parts": [LEAD]},
                  {"bar": 5, "label": "A", "parts": [LEAD]},
                  {"bar": 19, "label": "B", "parts": [LEAD]},
                  {"bar": 35, "label": "C", "parts": [LEAD]},
                  {"bar": 44, "label": "D", "parts": [LEAD]},
                  {"bar": 51, "label": "E", "parts": [LEAD]},
                  {"bar": 68, "label": "Outro", "parts": [LEAD]}]

    # Drum kit legend from the GM keys actually used by the drums layer (two lines under the
    # bottom staff so it never runs off the page)
    drum_map = json.loads((ROOT / "10_总谱工程" / "scripts" / "musescore_drum_map.json")
                          .read_text(encoding="utf-8"))
    used = sorted({int(e["midi"]) for e in by_part[DRUMS]})
    legend_items = []
    for gm in used:
        info = drum_map.get(str(gm), {})
        nm = info.get("name") or f"GM{gm}"
        legend_items.append(f"{gm} {nm}")
    mid = (len(legend_items) + 1) // 2

    # text directions: drum legend (2 lines, below drums staff), Divisi hints where the
    # Strings part has >= 4 simultaneous attacks, and a Piano pedal-change reminder.
    text_dirs = [
        {"part": DRUMS, "bar": 0, "text": "Drum kit: " + " | ".join(legend_items[:mid]),
         "placement": "below", "font_size": 7, "default_y": -45},
        {"part": DRUMS, "bar": 0, "text": "Drum kit: " + " | ".join(legend_items[mid:]),
         "placement": "below", "font_size": 7, "default_y": -62},
    ]
    st = by_part[STRINGS]
    by_onset = collections.defaultdict(list)
    for e in st:
        by_onset[e["start_e8"]].append(e["midi"])
    div_bars = sorted({on // SLOTS for on, ms in by_onset.items() if len(ms) >= 4})
    # emit divisi at the start of each contiguous cluster of 3+ bars (avoid clutter)
    clusters = []
    for b in div_bars:
        if clusters and b <= clusters[-1][-1] + 2:
            clusters[-1].append(b)
        else:
            clusters.append([b])
    for cl in clusters:
        if len(cl) >= 2:
            text_dirs.append({"part": STRINGS, "bar": cl[0],
                              "text": "divisi (a2/a3: chords of 3-7 notes)", "placement": "above",
                              "font_size": 8})
    # Piano pedal guidance at first pedal bar
    text_dirs.append({"part": PIANO, "bar": 0, "text": "Pedal: change at harmony",
                      "placement": "below", "font_size": 8})
    # Guitar high-register air accents above 24th-fret E6 (MIDI 88): integration note — these are
    # playable as octave artificial harmonics (+12) with base notes at frets 13-18 (MIDI 77-82).
    for gb in (2, 51):
        text_dirs.append({"part": GUITAR, "bar": gb,
                          "text": "High accents (MIDI 89-94): octave artificial harmonics (+12), base frets 13-18",
                          "placement": "above", "font_size": 7})

    return {
        "generator": "agents/expression/scripts/build_expression_v12.py",
        "profile": "v12 performing edition (Agent D, W2)",
        "rehearsals": rehearsals,
        "text_directions": text_dirs,
        "summary": summary_stats,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers", default=str(ROOT / "layers"))
    ap.add_argument("--out", default=str(ROOT / "layers" / "expression_v12.json"))
    ap.add_argument("--summary", default=None)
    args = ap.parse_args()

    by_part = collections.defaultdict(list)
    for role in C.NOTE_LAYERS:
        d = load_layer(args.layers, role)
        for e in d["notes"]:
            by_part[e["part"]].append(e)
    chords = load_layer(args.layers, "harmony_bass").get("chords", [])

    dynamics = build_dynamics(by_part)
    directives, pedal_stats = build_directives(by_part, chords)
    note_marks, mark_stats = build_marks(by_part)

    stats = {
        "dynamics_total": len(dynamics),
        "dynamics_by_part": dict(collections.Counter(d["part"] for d in dynamics)),
        "directives_total": len(directives),
        "directives_by_kind": dict(collections.Counter(d["kind"] for d in directives)),
        "wedges": sum(1 for d in directives if d["kind"] == "wedge" and d.get("type") in ("crescendo", "diminuendo")),
        "pedal_marks": sum(1 for d in directives if d["kind"] == "pedal"),
        **pedal_stats,
        "note_marks_total": len(note_marks),
        "note_marks_by_part": dict(collections.Counter(m["part"] for m in note_marks)),
        "note_marks_by_kind": dict(collections.Counter(
            (m["mark"] if m["mark"] != "articulation" else m["name"]) for m in note_marks)),
        **mark_stats,
    }
    meta = build_meta(by_part, stats)
    spec = {"layer": "expression", "version": "v12", "dynamics": dynamics,
            "directives": directives, "note_marks": note_marks, "metadata": meta}
    C.validate_expression_dict(spec)
    C.save_json(args.out, spec)
    if args.summary:
        Path(args.summary).parent.mkdir(parents=True, exist_ok=True)
        Path(args.summary).write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
