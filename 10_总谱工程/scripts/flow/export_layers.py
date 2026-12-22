#!/usr/bin/env python3
"""Export an existing MusicXML score into contract layer JSONs (W0 scaffold, stdlib only).

Used to snapshot the v11 baseline into layers/*_v11.json, and as a general lossless exporter for
future scores. Note events are reconstructed from MusicXML (ties merged); every event keeps
provenance fields required by contracts.py.

Run with D:\\Python\\python.exe (or any Python 3):
  python export_layers.py --xml 10_总谱工程/千秋岁_总谱_v11.musicxml --version v11 \
      --layers-dir layers --config configs/config_v11.json
Outputs: layers/{melody,harmony_bass,accompaniment,drums,expression}_<version>.json
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
import contracts as C

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "10_总谱工程"
DRUM_MAP_JSON = OUT_DIR / "scripts" / "musescore_drum_map.json"
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def _part_names(root):
    names = {}
    for sp in root.find("part-list").findall("score-part"):
        names[sp.get("id")] = sp.findtext("part-name") or sp.get("id")
    return names


def _int_or_str(v):
    if v is None:
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return v


def _pitch_midi(pe):
    return 12 * (int(pe.findtext("octave")) + 1) + STEPS[pe.findtext("step")] + int(float(pe.findtext("alter") or 0))


def export_pitched_notes(part_el):
    """Return merged pitched events [(start_e8, end_e8, midi)] from one MusicXML part."""
    div = 1
    events = []           # [start, end, midi, voice]
    open_by_midi = {}     # midi -> list of indices into events for open tied chains
    raw_count = 0
    for b, meas in enumerate(part_el.findall("measure")):
        cur = 0.0; last = 0.0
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
                rest = el.find("rest") is not None
                dur = float(el.findtext("duration") or 0)
                onset = last if ch else cur
                if not ch:
                    last = cur
                    cur += dur
                if rest:
                    continue
                pe = el.find("pitch")
                if pe is None:
                    continue
                raw_count += 1
                midi = _pitch_midi(pe)
                voice = el.findtext("voice") or "1"
                s_slots = (b * 12) + onset / div * 2.0
                d_slots = dur / div * 2.0
                e_slots = s_slots + d_slots
                if abs(s_slots - round(s_slots)) > 1e-3 or abs(e_slots - round(e_slots)) > 1e-3:
                    raise ValueError(f"non-eighth-grid note at bar {b}: start {s_slots}, end {e_slots}")
                s = int(round(s_slots)); e = int(round(e_slots))
                ties = [t.get("type") for t in el.findall("tie")]
                has_stop = ("stop" in ties) or ("continue" in ties)
                has_start = ("start" in ties) or ("continue" in ties)
                extended = False
                if has_stop:
                    cands = [oi for oi in open_by_midi.get(midi, []) if abs(events[oi][1] - s) <= 1e-6]
                    if cands:
                        # prefer same MusicXML voice, otherwise the most recent candidate
                        same_v = [oi for oi in cands if events[oi][3] == voice]
                        oi = (same_v or cands)[-1]
                        events[oi][1] = e
                        extended = True
                        if not has_start:
                            open_by_midi[midi].remove(oi)
                        if not open_by_midi[midi]:
                            del open_by_midi[midi]
                if not extended:
                    events.append([s, e, midi, voice])
                    if has_start:
                        open_by_midi.setdefault(midi, []).append(len(events) - 1)
    # Music21 sometimes writes a dangling <tie type="start"> on the final chord member of a
    # duration that it split internally (e.g. v11 Strings bar 69); the note still ends at this
    # segment's end, so close any open chain rather than failing the export.
    dangling = sorted(open_by_midi)
    return sorted((int(a), int(b), int(p)) for a, b, p, _v in events), raw_count, dangling


def export_drums(part_el, unpitched_to_gm):
    """Return sorted unique [(slot, gm_key)] from the drum MusicXML part."""
    div = 1
    hits = set()
    raw = 0
    for b, meas in enumerate(part_el.findall("measure")):
        cur = 0.0; last = 0.0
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
                rest = el.find("rest") is not None
                dur = float(el.findtext("duration") or 0)
                onset = last if ch else cur
                if not ch:
                    last = cur
                    cur += dur
                if rest:
                    continue
                inst = el.find("instrument")
                if inst is None:
                    continue
                iid = inst.get("id", "")
                if "-I" not in iid:
                    raise ValueError(f"bad drum instrument id {iid!r}")
                mu = int(iid.rsplit("-I", 1)[1])
                if mu == 0:      # dummy "Drum Kit" score-instrument carries no notes
                    continue
                if mu not in unpitched_to_gm:
                    raise ValueError(f"drum midi-unpitched {mu} not in musescore_drum_map.json")
                s_slots = b * 12 + onset / div * 2.0
                d_slots = dur / div * 2.0
                if abs(s_slots - round(s_slots)) > 1e-3 or abs(d_slots - 1.0) > 1e-3:
                    raise ValueError(f"drum note not one eighth slot at bar {b}: {s_slots}+{d_slots}")
                hits.add((int(round(s_slots)), int(unpitched_to_gm[mu])))
                raw += 1
    return sorted(hits), raw


def export_expression(root, names):
    """Extract all dynamics / bar directives / note marks from MusicXML into expression spec."""
    spec = {"layer": "expression", "version": "", "dynamics": [], "directives": [], "note_marks": [], "metadata": {}}
    parts = {names.get(p.get("id"), p.get("id")): p for p in root.findall("part")}
    skipped = {"other_directions": 0, "other_notations": 0}
    for nm, part_el in parts.items():
        for b, meas in enumerate(part_el.findall("measure")):
            children = list(meas)
            first_note = next((i for i, c in enumerate(children) if c.tag == "note"), None)
            for ci, el in enumerate(children):
                if el.tag == "direction":
                    where = "end" if (first_note is not None and ci > first_note) else "start"
                    dt = el.find("direction-type")
                    if dt is None:
                        continue
                    dy = dt.find("dynamics")
                    if dy is not None and len(dy) > 0:
                        sound_el = el.find("sound")
                        sound = sound_el.get("dynamics") if sound_el is not None else None
                        ev = {"part": nm, "bar": b, "name": dy[0].tag,
                              "sound": _int_or_str(sound), "where": where}
                        if el.get("placement"):
                            ev["placement"] = el.get("placement")
                        if dy.get("default-x") is not None:
                            ev["default_x"] = _int_or_str(dy.get("default-x"))
                        if dy.get("default-y") is not None:
                            ev["default_y"] = _int_or_str(dy.get("default-y"))
                        spec["dynamics"].append(ev)
                        continue
                    handled = False
                    for tag in ("pedal", "wedge"):
                        de = dt.find(tag)
                        if de is not None:
                            ev = {"kind": tag, "part": nm, "bar": b, "where": where}
                            ev.update(dict(de.attrib))
                            if el.get("placement"):
                                ev["placement"] = el.get("placement")
                            spec["directives"].append(ev)
                            handled = True
                            break
                    if not handled:
                        skipped["other_directions"] += 1
        # note-level marks
        div = 1
        for b, meas in enumerate(part_el.findall("measure")):
            cur = 0.0; last = 0.0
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
                    rest = el.find("rest") is not None
                    dur = float(el.findtext("duration") or 0)
                    onset = last if ch else cur
                    if not ch:
                        last = cur
                        cur += dur
                    if rest:
                        continue
                    pe = el.find("pitch")
                    nots = el.find("notations")
                    if pe is None or nots is None:
                        continue
                    midi = _pitch_midi(pe)
                    ties = [t.get("type") for t in el.findall("tie")]
                    attack = "stop" not in ties
                    slot = round(onset / div / 0.5, 4)
                    for ne in list(nots):
                        if ne.tag == "slur":
                            spec["note_marks"].append({
                                "part": nm, "bar": b, "slot": slot, "midi": midi, "attack": attack,
                                "mark": "slur", "type": ne.get("type"),
                                "number": int(ne.get("number", "1"))})
                        elif ne.tag == "articulations":
                            for art in list(ne):
                                spec["note_marks"].append({
                                    "part": nm, "bar": b, "slot": slot, "midi": midi, "attack": attack,
                                    "mark": "articulation", "name": art.tag})
                        elif ne.tag == "tied":   # tie notation mirror, not an expression mark
                            pass
                        else:
                            skipped["other_notations"] += 1
    spec["metadata"]["skipped"] = skipped
    return spec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--layers-dir", default=str(ROOT / "layers"))
    args = ap.parse_args()
    xml_path = Path(args.xml)
    out_dir = Path(args.layers_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    root = ET.parse(str(xml_path)).getroot()
    names = _part_names(root)
    parts = {names.get(p.get("id"), p.get("id")): p for p in root.findall("part")}
    missing = [p for p in C.PART_LAYER if p not in parts]
    if missing:
        raise SystemExit(f"score missing expected parts: {missing}; found {sorted(parts)}")

    drum_map = json.loads(DRUM_MAP_JSON.read_text(encoding="utf-8"))
    unpitched_to_gm = {int(v["midi_unpitched"]): int(k) for k, v in drum_map.items()}

    by_layer = {r: [] for r in C.NOTE_LAYERS}
    raw_stats = {}
    for pname in C.PITCHED_PARTS:
        evs, raw, dangling = export_pitched_notes(parts[pname])
        layer = C.PART_LAYER[pname]
        by_layer[layer].extend(
            C.NoteEvent(part=pname, start_e8=s, end_e8=e, midi=p, layer=layer,
                        source=f"export_{args.version}_musicxml", confidence=1.0,
                        evidence=[f"musicxml_part={pname}", "ties_merged=true"], flags=[]).to_dict()
            for s, e, p in evs)
        raw_stats[pname] = {"notes": len(evs), "raw_note_elements": raw, "dangling_tie_midis": dangling}
    hits, raw_d = export_drums(parts[C.DRUM_PART], unpitched_to_gm)
    by_layer["drums"] = [
        C.NoteEvent(part=C.DRUM_PART, start_e8=s, end_e8=s + 1, midi=gm, layer="drums",
                    source=f"export_{args.version}_musicxml", confidence=1.0,
                    evidence=["musicxml_drum_instrument_id"], flags=[]).to_dict()
        for s, gm in hits]
    raw_stats[C.DRUM_PART] = {"hits": len(hits), "raw_note_elements": raw_d}

    metas = {
        "melody": {"owner": "Agent B (melody)", "exported_from": str(xml_path.name)},
        "harmony_bass": {"owner": "Agent A (facts/harmony_bass)", "exported_from": str(xml_path.name),
                         "note": "legacy beat_chords not exported as ChordFacts; Agent A writes chords_v12"},
        "accompaniment": {"owner": "Agent C (accompaniment)", "exported_from": str(xml_path.name)},
        "drums": {"owner": "frozen baseline (drum layer)", "exported_from": str(xml_path.name)},
    }
    for layer in C.NOTE_LAYERS:
        lo = C.LayerOutput(layer=layer, version=args.version,
                           notes=[C.NoteEvent.from_dict(d) for d in by_layer[layer]],
                           metadata=metas[layer])
        # record same-pitch overlaps as known exceptions (v11 melody has 2 fallback overlaps);
        # v12 layers must validate with allow_overlap=False.
        by_pm = {}
        overlaps = []
        for ev in lo.notes:
            by_pm.setdefault((ev.part, ev.midi), []).append((ev.start_e8, ev.end_e8))
        for (part, midi), ivs in sorted(by_pm.items()):
            ivs.sort()
            for (s1, e1), (s2, e2) in zip(ivs, ivs[1:]):
                if s2 < e1:
                    overlaps.append({"part": part, "midi": midi, "a": [s1, e1], "b": [s2, e2]})
        if overlaps:
            lo.metadata["known_contract_exceptions"] = {"same_pitch_overlaps": overlaps}
            print(f"  WARN {layer}: {len(overlaps)} same-pitch overlap(s); e.g. {overlaps[:4]}")
        lo.validate(allow_overlap=True)
        C.save_json(out_dir / C.layer_filename(layer, args.version), lo.to_dict())

    expr = export_expression(root, names)
    expr["version"] = args.version
    C.validate_expression_dict(expr)
    C.save_json(out_dir / C.layer_filename("expression", args.version), expr)

    from collections import Counter
    print("exported", xml_path, "->", out_dir)
    for p, st in raw_stats.items():
        print(f"  {p}: {st}")
    print("  expression: dynamics=%d directives=%d note_marks=%d %s" % (
        len(expr["dynamics"]), len(expr["directives"]), len(expr["note_marks"]),
        dict(Counter(m["mark"] for m in expr["note_marks"]))))
    print("  mark names:", dict(Counter(m.get("name", m.get("type")) for m in expr["note_marks"])))
    print("  dynamics per part:", dict(Counter(d["part"] for d in expr["dynamics"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
