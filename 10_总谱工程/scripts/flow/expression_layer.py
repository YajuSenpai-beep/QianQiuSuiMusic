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
    art = nots.find("articulations")
    if art is not None:
        nots.insert(list(nots).index(art), s)
    else:
        nots.append(s)


def add_articulation(note_el, tag):
    nots = _get_notations(note_el)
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
