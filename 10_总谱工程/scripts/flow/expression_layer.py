"""S3e expression layer (post-process MusicXML):
  - Lead: phrase slurs, accents on phrase starts, tenuto on long notes
  - Piano: sustain pedal start/stop per bar where Piano has notes
  - Strings: crescendo (bar 51-60) and diminuendo (bar 60-68) wedges
  - Also adds a few phrase-level dynamics marks on Piano/Guitar.
Valid MusicXML 4; verified with MuseScore 4.7.5 render.
"""
import xml.etree.ElementTree as ET
from pathlib import Path

STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def _part_names(root):
    names = {}
    for sp in root.find("part-list").findall("score-part"):
        names[sp.get("id")] = sp.findtext("part-name") or sp.get("id")
    return names


def _collect_notes(part_el):
    out = []
    div = 1
    bar = 0
    for meas in part_el.findall("measure"):
        cur = 0.0; last = 0.0
        for el in list(meas):
            if el.tag == "attributes":
                d = el.findtext("divisions")
                if d: div = int(d)
            elif el.tag == "backup":
                cur -= float(el.findtext("duration") or 0)
            elif el.tag == "forward":
                cur += float(el.findtext("duration") or 0)
            elif el.tag == "note":
                ch = el.find("chord") is not None
                rest = el.find("rest") is not None
                dur = float(el.findtext("duration") or 0)
                onset = last if ch else cur
                if not ch:
                    last = cur; cur += dur
                if rest:
                    continue
                pe = el.find("pitch")
                if pe is None:
                    continue
                midi = 12 * (int(pe.findtext("octave")) + 1) + STEPS[pe.findtext("step")] + int(float(pe.findtext("alter") or 0))
                ties = [t.get("type") for t in el.findall("tie")]
                out.append({"el": el, "bar": bar, "slot": round(onset / div / 0.5, 4),
                            "dur_slots": dur / div / 0.5, "midi": midi,
                            "attack": "stop" not in ties})
        bar += 1
    return out


def _get_notations(note_el):
    n = note_el.find("notations")
    if n is None:
        n = ET.SubElement(note_el, "notations")
    return n


def add_slur(note_el, typ, number=1):
    nots = _get_notations(note_el)
    s = ET.Element("slur", {"type": typ, "number": str(number)})
    # MusicXML notation order: tied, slur, ..., technical, articulations, ...
    for i, c in enumerate(list(nots)):
        if c.tag in ("technical", "articulations", "ornaments", "dynamics"):
            nots.insert(i, s)
            return
    nots.append(s)


# MusicXML puts bowing and similar playing techniques under <technical>, not <articulations>.
TECHNICAL_TAGS = {"up-bow", "down-bow", "harmonic", "open-string", "snap-pizzicato", "stopped",
                  "fingering", "pluck", "fret", "string"}


def add_articulation(note_el, tag):
    nots = _get_notations(note_el)
    if tag in TECHNICAL_TAGS:
        tech = nots.find("technical")
        if tech is None:
            tech = ET.Element("technical")
            art = nots.find("articulations")
            if art is not None:
                nots.insert(list(nots).index(art), tech)
            else:
                nots.append(tech)
        ET.SubElement(tech, tag)
        return
    art = nots.find("articulations")
    if art is None:
        art = ET.SubElement(nots, "articulations")
    ET.SubElement(art, tag)


def _direction(tag, attrs, placement="below"):
    d = ET.Element("direction", {"placement": placement})
    dt = ET.SubElement(d, "direction-type")
    ET.SubElement(dt, tag, attrs)
    return d


def _insert_measure_start(meas, el):
    idx = 0
    children = list(meas)
    first_note = None
    for i, c in enumerate(children):
        if c.tag == "note":
            first_note = i; break
    if first_note is None:
        meas.append(el)
    else:
        meas.insert(first_note, el)


def apply_expression_v9(xml_path):
    xml_path = Path(xml_path)
    tree = ET.parse(str(xml_path)); root = tree.getroot()
    names = _part_names(root)
    parts = {names.get(p.get("id"), p.get("id")): p for p in root.findall("part")}
    stats = {}
    # collect all pitched notes per part
    all_notes = {nm: _collect_notes(pel) for nm, pel in parts.items()}
    # 1) Piano pedal per bar with any piano note
    pname = next((n for n in parts if "Piano" in n), None)
    if pname:
        meas_list = parts[pname].findall("measure")
        bars_with = sorted({n["bar"] for n in all_notes[pname] if n["attack"]})
        for b in bars_with:
            if b >= len(meas_list): continue
            m = meas_list[b]
            _insert_measure_start(m, _direction("pedal", {"type": "start", "line": "yes"}))
            m.append(_direction("pedal", {"type": "stop", "line": "yes"}))
        stats["piano_pedal_bars"] = len(bars_with)
    # 2) Lead slurs + accents + tenuto
    lname = next((n for n in parts if "Lead" in n), None)
    if lname:
        notes = [n for n in all_notes[lname] if n["attack"]]
        notes.sort(key=lambda n: (n["bar"], n["slot"]))
        # phrase grouping: gap >=3 slots (>=1 beat) or interval >9 or phrase >6 notes
        phrases = []
        cur = []
        for i, n in enumerate(notes):
            if not cur:
                cur = [n]; continue
            prev = cur[-1]
            prev_end = prev["bar"] * 12 + prev["slot"] + max(1.0, prev["dur_slots"])
            g = n["bar"] * 12 + n["slot"]
            gap = g - prev_end
            if gap >= 3 or abs(n["midi"] - prev["midi"]) > 9 or len(cur) >= 6:
                phrases.append(cur); cur = [n]
            else:
                cur.append(n)
        if cur: phrases.append(cur)
        n_slurs = 0; n_acc = 0; n_ten = 0
        for ph in phrases:
            if len(ph) >= 2:
                add_slur(ph[0]["el"], "start", 1); add_slur(ph[-1]["el"], "stop", 1); n_slurs += 1
            add_articulation(ph[0]["el"], "accent"); n_acc += 1
            for n in ph:
                if n["dur_slots"] >= 3:
                    add_articulation(n["el"], "tenuto"); n_ten += 1
        stats["lead_slurs"] = n_slurs; stats["lead_accents"] = n_acc; stats["lead_tenuto"] = n_ten
    # 3) Strings wedges: crescendo bars 51-60, diminuendo 60-68
    sname = next((n for n in parts if "Strings" in n), None)
    if sname:
        meas = parts[sname].findall("measure")
        if len(meas) >= 69:
            _insert_measure_start(meas[51], _direction("wedge", {"type": "crescendo"}))
            _insert_measure_start(meas[60], _direction("wedge", {"type": "stop"}))
            # second wedge
            # direction with two wedge? add start diminuendo at bar60 after stop
            m60 = meas[60]
            idx = 0
            for i, c in enumerate(list(m60)):
                if c.tag == "note": idx = i; break
            m60.insert(idx, _direction("wedge", {"type": "diminuendo"}))
            _insert_measure_start(meas[68], _direction("wedge", {"type": "stop"}))
            stats["strings_wedges"] = 2
    # 4) extra dynamics marks on Piano/Guitar at E section (phrase shaping)
    for nm_key, bar, dyn in [("Piano", 35, "mp"), ("Piano", 51, "mf"), ("Guitar", 19, "mp"), ("Guitar", 51, "mf")]:
        pn = next((n for n in parts if nm_key in n), None)
        if not pn: continue
        meas = parts[pn].findall("measure")
        if bar < len(meas):
            d = ET.Element("direction", {"placement": "below"})
            dt = ET.SubElement(d, "direction-type")
            dy = ET.SubElement(dt, "dynamics")
            ET.SubElement(dy, dyn)
            _insert_measure_start(meas[bar], d)
            stats[f"dyn_{nm_key}_{bar}"] = dyn
    raw = ET.tostring(root, encoding="unicode")
    head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" '
            '"http://www.musicxml.org/dtds/partwise.dtd">\n')
    xml_path.write_text(head + raw, encoding="utf-8")
    return stats


# ================================================================ explicit expression spec (W0 scaffold)
# Expression layers are JSON (layers/expression_<version>.json) holding ALL markings:
#   dynamics:   [{"part","bar","name","sound"|null,"where":"start"|"end", optional placement/default_x/default_y}]
#   directives: [{"kind":"pedal"|"wedge","part","bar", ...attrs..., "where"}]
#   note_marks: [{"part","bar","slot","midi","mark":"slur"|"articulation", ...}]
# Applying a spec never changes pitches/durations; it only inserts <direction>/<notations>.
DEFAULT_EXPR_SOUND = {"ppp": 16, "pp": 33, "p": 44, "mp": 57, "mf": 69, "f": 88, "ff": 107, "fff": 120}


def _collect_notes_with_el(part_el):
    out = []
    div = 1
    bar = 0
    for meas in part_el.findall("measure"):
        cur = 0.0; last = 0.0
        for el in list(meas):
            if el.tag == "attributes":
                d = el.findtext("divisions")
                if d: div = int(d)
            elif el.tag == "backup":
                cur -= float(el.findtext("duration") or 0)
            elif el.tag == "forward":
                cur += float(el.findtext("duration") or 0)
            elif el.tag == "note":
                ch = el.find("chord") is not None
                rest = el.find("rest") is not None
                dur = float(el.findtext("duration") or 0)
                onset = last if ch else cur
                if not ch:
                    last = cur; cur += dur
                if rest:
                    continue
                pe = el.find("pitch")
                if pe is None:
                    continue
                midi = 12 * (int(pe.findtext("octave")) + 1) + STEPS[pe.findtext("step")] + int(float(pe.findtext("alter") or 0))
                ties = [t.get("type") for t in el.findall("tie")]
                out.append({"el": el, "bar": bar, "slot": round(onset / div / 0.5, 4),
                            "dur_slots": dur / div / 0.5, "midi": midi,
                            "attack": "stop" not in ties})
        bar += 1
    return out


def _first_note_index(meas):
    for i, c in enumerate(list(meas)):
        if c.tag == "note":
            return i
    return None


def _insert_direction(meas, el, where):
    if where == "end":
        meas.append(el)
        return
    idx = _first_note_index(meas)
    if idx is None:
        meas.append(el)
    else:
        meas.insert(idx, el)


def _measure_divisions(meas_list):
    """Divisions in effect for each measure of a part (state carries across measures)."""
    div = 1
    out = []
    for m in meas_list:
        attrs = m.find("attributes")
        if attrs is not None:
            d = attrs.findtext("divisions")
            if d:
                div = int(d)
        out.append(div)
    return out


def _insert_direction_at_slot(meas, el, slot, divisions=1):
    """Insert a direction at an eighth-note slot inside a measure (v12 extension).

    Places the <direction> immediately before the first non-chord note at/after the
    target onset (same document-order technique music21/MusicXML uses for mid-bar
    directions).  Callers choose slots that coincide with a note onset so no
    <offset> is needed; if there is no such note the direction is appended at the end.
    """
    div = float(divisions or 1)
    target = float(slot) * div * 0.5
    cur = 0.0
    last = 0.0
    insert_idx = None
    children = list(meas)
    for i, c in enumerate(children):
        if c.tag == "attributes":
            d = c.findtext("divisions")
            if d:
                div = float(d)
                target = float(slot) * div * 0.5
        elif c.tag == "backup":
            cur -= float(c.findtext("duration") or 0)
        elif c.tag == "forward":
            cur += float(c.findtext("duration") or 0)
        elif c.tag == "note":
            if c.find("grace") is not None:
                continue
            is_chord = c.find("chord") is not None
            dur = float(c.findtext("duration") or 0)
            onset = last if is_chord else cur
            if not is_chord:
                last = cur
                cur += dur
            if not is_chord and onset >= target - 1e-6:
                insert_idx = i
                break
    if insert_idx is None:
        meas.append(el)
    else:
        meas.insert(insert_idx, el)


def _insert_spec_direction(meas, el, ev, divs):
    """Insert a dynamics/directive direction; supports optional eighth-note `slot` (v12)."""
    slot = ev.get("slot")
    if slot is not None:
        _insert_direction_at_slot(meas, el, float(slot), divs)
    else:
        _insert_direction(meas, el, ev.get("where", "start"))


def apply_expression_spec(xml_path, spec):
    """Apply an explicit expression-layer JSON spec to a MusicXML file (post-process).

    Backward compatible with v9-style specs (dynamics/directives/note_marks only).  v12
    extensions (all optional, schema-neutral via existing free fields / metadata):
      - dynamics/directives may carry "slot": eighth-note offset inside the bar (0..12)
      - metadata.rehearsals: [{"bar", "label", "parts"?, "placement"?}] -> <rehearsal>
      - metadata.text_directions: [{"part","bar","text","slot"?, "where"?, "placement"?}] -> <words>
    These never change pitches/durations/tie data.
    """
    xml_path = Path(xml_path)
    tree = ET.parse(str(xml_path)); root = tree.getroot()
    names = _part_names(root)
    parts = {names.get(p.get("id"), p.get("id")): p for p in root.findall("part")}
    measures = {nm: pel.findall("measure") for nm, pel in parts.items()}
    divs = {nm: _measure_divisions(ml) for nm, ml in measures.items()}
    stats = {"dynamics": 0, "directives": 0, "note_marks": 0, "missing_targets": 0,
             "rehearsals": 0, "text_directions": 0}

    # 1) dynamics
    for ev in spec.get("dynamics", []):
        nm, bar = ev["part"], int(ev["bar"])
        if nm not in measures or bar >= len(measures[nm]):
            stats["missing_targets"] += 1; continue
        d = ET.Element("direction")
        if ev.get("placement"):
            d.set("placement", str(ev["placement"]))
        dt = ET.SubElement(d, "direction-type")
        da = {}
        if ev.get("default_x") is not None:
            da["default-x"] = str(ev["default_x"])
        if ev.get("default_y") is not None:
            da["default-y"] = str(ev["default_y"])
        dy = ET.SubElement(dt, "dynamics", da)
        ET.SubElement(dy, ev["name"])
        if "sound" in ev:
            sound = ev["sound"]
        else:
            sound = DEFAULT_EXPR_SOUND.get(ev["name"])
        if sound is not None:
            ET.SubElement(d, "sound", {"dynamics": str(sound)})
        _insert_spec_direction(measures[nm][bar], d, ev, divs[nm][bar])
        stats["dynamics"] += 1

    # 2) bar-level directives (pedal / wedge)
    for ev in spec.get("directives", []):
        nm, bar, kind = ev["part"], int(ev["bar"]), ev["kind"]
        if nm not in measures or bar >= len(measures[nm]):
            stats["missing_targets"] += 1; continue
        d = ET.Element("direction", {"placement": str(ev.get("placement", "below"))})
        dt = ET.SubElement(d, "direction-type")
        if kind == "pedal":
            attrs = {"type": str(ev["type"])}
            if ev.get("line", "yes") is not None:
                attrs["line"] = str(ev.get("line", "yes"))
            ET.SubElement(dt, "pedal", attrs)
        elif kind == "wedge":
            ET.SubElement(dt, "wedge", {"type": str(ev["type"])})
        else:
            stats["missing_targets"] += 1; continue
        _insert_spec_direction(measures[nm][bar], d, ev, divs[nm][bar])
        stats["directives"] += 1

    # 3) note-level marks (slur / articulations)
    by_part = {}
    for ev in spec.get("note_marks", []):
        nm = ev["part"]
        if nm not in parts:
            stats["missing_targets"] += 1; continue
        if nm not in by_part:
            by_part[nm] = _collect_notes_with_el(parts[nm])
        key_bar = int(ev["bar"]); key_slot = round(float(ev["slot"]), 4)
        key_midi = int(round(float(ev["midi"]))); want_attack = ev.get("attack", True)
        target = None
        for n in by_part[nm]:
            if n["bar"] == key_bar and abs(n["slot"] - key_slot) < 1e-3 and n["midi"] == key_midi \
                    and (n["attack"] == want_attack or not want_attack):
                target = n["el"]; break
        if target is None:
            stats["missing_targets"] += 1; continue
        if ev["mark"] == "slur":
            add_slur(target, str(ev["type"]), int(ev.get("number", 1)))
        elif ev["mark"] == "articulation":
            add_articulation(target, str(ev["name"]))
        else:
            stats["missing_targets"] += 1; continue
        stats["note_marks"] += 1

    # 4) v12 optional metadata-driven directions (rehearsal marks / words).
    #    Stored under `metadata` so the frozen expression schema (layer/version/dynamics/
    #    directives/note_marks/metadata) stays unchanged and v9 specs are unaffected.
    meta = spec.get("metadata") if isinstance(spec.get("metadata"), dict) else {}
    for ev in meta.get("rehearsals", []) or []:
        bar = int(ev["bar"]); label = str(ev.get("label", ""))
        targets = ev.get("parts") or list(measures.keys())
        for nm in targets:
            if nm not in measures or not (0 <= bar < len(measures[nm])):
                stats["missing_targets"] += 1; continue
            d = ET.Element("direction", {"placement": str(ev.get("placement", "above"))})
            dt = ET.SubElement(d, "direction-type")
            r = ET.SubElement(dt, "rehearsal")
            r.text = label
            _insert_direction(measures[nm][bar], d, "start")
            stats["rehearsals"] += 1

    for ev in meta.get("text_directions", []) or []:
        nm = ev["part"]; bar = int(ev["bar"])
        if nm not in measures or not (0 <= bar < len(measures[nm])):
            stats["missing_targets"] += 1; continue
        d = ET.Element("direction", {"placement": str(ev.get("placement", "above"))})
        dt = ET.SubElement(d, "direction-type")
        w = ET.SubElement(dt, "words")
        w.text = str(ev.get("text", ""))
        if ev.get("font_size") is not None:
            w.set("font-size", str(ev["font_size"]))
        if ev.get("font_weight") is not None:
            w.set("font-weight", str(ev["font_weight"]))
        if ev.get("default_x") is not None:
            w.set("default-x", str(ev["default_x"]))
        if ev.get("default_y") is not None:
            w.set("default-y", str(ev["default_y"]))
        _insert_spec_direction(measures[nm][bar], d, ev, divs[nm][bar])
        stats["text_directions"] += 1

    raw = ET.tostring(root, encoding="unicode")
    head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" '
            '"http://www.musicxml.org/dtds/partwise.dtd">\n')
    xml_path.write_text(head + raw, encoding="utf-8")
    return stats
