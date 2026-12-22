#!/usr/bin/env python3
"""Unit checks for Agent D's backward-compatible expression_layer extension.

Runs with D:/Python/python.exe (stdlib only).  It copies an existing MusicXML (read-only
source) into a temp dir, applies apply_expression_spec with (a) a v11/v9-style spec and
(b) a v12 spec exercising slot-based directions, bowing (technical), rehearsal marks and
words, then asserts:
  - the set of pitched/unpitched note events (part, bar, onset, duration, midi, ties,
    notehead) is byte-for-byte identical before/after (expression never changes notes)
  - expected directions/notations exist and missing_targets == 0
  - apply_expression_v9 still exists with the same signature (v9 compatibility)
"""
import copy
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FLOW = ROOT / "10_总谱工程" / "scripts" / "flow"
sys.path.insert(0, str(FLOW))
import expression_layer as X  # noqa: E402

SRC = ROOT / "10_总谱工程" / "千秋岁_总谱_v12.musicxml"


def note_signature(root):
    sig = []
    names = X._part_names(root)
    for p in root.findall("part"):
        nm = names.get(p.get("id"), p.get("id"))
        bar = 0
        for meas in p.findall("measure"):
            cur = 0.0
            last = 0.0
            div = 1
            for el in list(meas):
                if el.tag == "attributes":
                    d = el.findtext("divisions")
                    if d:
                        div = int(d)
                elif el.tag == "backup":
                    cur -= float(el.findtext("duration") or 0)
                elif el.tag == "forward":
                    cur += float(el.findtext("duration") or 0)
                elif el.tag == "note":
                    ch = el.find("chord") is not None
                    dur = float(el.findtext("duration") or 0)
                    onset = last if ch else cur
                    if not ch:
                        last = cur
                        cur += dur
                    pitch = el.find("pitch")
                    unp = el.find("unpitched")
                    ties = sorted(t.get("type") for t in el.findall("tie"))
                    if pitch is not None:
                        desc = ("p", pitch.findtext("step"), pitch.findtext("alter") or "0",
                                pitch.findtext("octave"))
                    elif unp is not None:
                        desc = ("u", unp.findtext("display-step"), unp.findtext("display-octave"),
                                (el.find("instrument").get("id") if el.find("instrument") is not None else ""))
                    else:
                        desc = ("rest",)
                    sig.append((nm, bar, round(onset / div, 4), round(dur / div, 4), desc, tuple(ties)))
            bar += 1
    return sig


def main():
    checks = []

    def check(name, ok, detail=""):
        checks.append({"test": name, "pass": bool(ok), "detail": str(detail)[:300]})

    check("v9_entrypoint_preserved", callable(getattr(X, "apply_expression_v9", None)))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # ---- (a) v9-style spec: backward compatibility
        p1 = td / "v9style.musicxml"
        shutil.copyfile(SRC, p1)
        spec_v9 = {
            "layer": "expression", "version": "test",
            "dynamics": [{"part": "2 Strings", "bar": 10, "name": "mf", "sound": 69, "where": "start"}],
            "directives": [{"kind": "wedge", "part": "2 Strings", "bar": 10, "type": "crescendo", "where": "start"},
                           {"kind": "wedge", "part": "2 Strings", "bar": 12, "type": "stop", "where": "start"},
                           {"kind": "pedal", "part": "3 Piano", "bar": 5, "type": "start", "where": "start", "line": "yes"},
                           {"kind": "pedal", "part": "3 Piano", "bar": 5, "type": "stop", "where": "end", "line": "yes"}],
            "note_marks": [{"part": "1 Lead Melody", "bar": 0, "slot": 9, "midi": 67, "attack": True,
                            "mark": "articulation", "name": "accent"},
                           {"part": "1 Lead Melody", "bar": 0, "slot": 9, "midi": 67, "attack": True,
                            "mark": "slur", "type": "start", "number": 1}],
        }
        before = note_signature(ET.parse(str(p1)).getroot())
        st1 = X.apply_expression_spec(p1, spec_v9)
        root1 = ET.parse(str(p1)).getroot()
        after = note_signature(root1)
        check("v9spec_notes_identical", before == after, f"{len(before)} vs {len(after)}")
        check("v9spec_missing_targets_zero", st1.get("missing_targets") == 0, st1)
        check("v9spec_stats_legacy_keys", {"dynamics", "directives", "note_marks"} <= set(st1), st1)

        # ---- (b) v12 extension: slot pedal, bowing technical, rehearsal, words
        p2 = td / "v12ext.musicxml"
        shutil.copyfile(SRC, p2)
        spec_v12 = {
            "layer": "expression", "version": "test",
            "dynamics": [{"part": "2 Strings", "bar": 5, "name": "mp", "sound": 57, "where": "start"}],
            "directives": [
                {"kind": "pedal", "part": "3 Piano", "bar": 44, "type": "start", "line": "yes", "placement": "below"},
                {"kind": "pedal", "part": "3 Piano", "bar": 44, "slot": 3, "type": "stop", "line": "yes", "placement": "below"},
                {"kind": "pedal", "part": "3 Piano", "bar": 44, "slot": 3, "type": "start", "line": "yes", "placement": "below"},
                {"kind": "pedal", "part": "3 Piano", "bar": 44, "where": "end", "type": "stop", "line": "yes", "placement": "below"},
            ],
            "note_marks": [
                {"part": "2 Strings", "bar": 0, "slot": 6, "midi": 52, "attack": True,
                 "mark": "articulation", "name": "down-bow"},
                {"part": "1 Lead Melody", "bar": 1, "slot": 11, "midi": 67, "attack": True,
                 "mark": "articulation", "name": "breath-mark"},
            ],
            "metadata": {
                "rehearsals": [{"bar": 5, "label": "A"}],
                "text_directions": [{"part": "7 Drums", "bar": 0, "text": "Drum kit legend", "placement": "above",
                                     "font_size": 7},
                                    {"part": "3 Piano", "bar": 44, "slot": 6, "text": "Pedal change"}],
            },
        }
        st2 = X.apply_expression_spec(p2, spec_v12)
        root2 = ET.parse(str(p2)).getroot()
        after2 = note_signature(root2)
        check("v12ext_notes_identical", before == after2, f"{len(before)} vs {len(after2)}")
        check("v12ext_missing_targets_zero", st2.get("missing_targets") == 0, st2)
        check("v12ext_rehearsals_count", st2.get("rehearsals") == 7, st2.get("rehearsals"))  # all 7 parts
        check("v12ext_text_directions_count", st2.get("text_directions") == 2, st2.get("text_directions"))
        raw2 = p2.read_text(encoding="utf-8")
        check("v12ext_rehearsal_xml", "<rehearsal>A</rehearsal>" in raw2)
        check("v12ext_words_xml", "Drum kit legend" in raw2 and "Pedal change" in raw2)
        check("v12ext_bow_in_technical", "<technical><down-bow" in raw2.replace("\n", "").replace(" ", "")
              or "<technical><down-bow />" in raw2)
        check("v12ext_breath_in_articulations", "<breath-mark" in raw2)
        # slot placed inside bar 44: the mid-bar pedal stop must sit AFTER the notes at slots
        # 0-2 and BEFORE later notes (bar 44 has 3-note chords on slots 0,1,2 -> 9 note elements)
        names = X._part_names(root2)
        piano = next(p for p in root2.findall("part") if names.get(p.get("id")) == "3 Piano")
        m44 = piano.findall("measure")[44]
        children = list(m44)
        stop_idx = [i for i, c in enumerate(children) if c.tag == "direction"
                    and c.find(".//pedal") is not None and c.find(".//pedal").get("type") == "stop"]
        mid_ok = False
        for i in stop_idx:
            notes_before = sum(1 for c in children[:i] if c.tag == "note")
            notes_after = sum(1 for c in children[i + 1:] if c.tag == "note")
            if notes_before >= 9 and notes_after > 0:
                mid_ok = True
                # and a paired pedal start must follow at (almost) the same position
                nxt = children[i + 1] if i + 1 < len(children) else None
                if nxt is None or nxt.tag != "direction" or nxt.find(".//pedal") is None \
                        or nxt.find(".//pedal").get("type") != "start":
                    mid_ok = False
                break
        check("v12ext_slot_pedal_midbar", mid_ok,
              f"stop_idx={stop_idx} n_children={len(children)}")

    n_pass = sum(1 for c in checks if c["pass"])
    for c in checks:
        print(("PASS" if c["pass"] else "FAIL"), c["test"], "|", c["detail"])
    print(f"tests={len(checks)} pass={n_pass} fail={len(checks) - n_pass}")
    return 0 if n_pass == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
