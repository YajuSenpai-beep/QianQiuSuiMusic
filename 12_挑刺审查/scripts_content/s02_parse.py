# -*- coding: utf-8 -*-
import json, sys, os, re
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np

ROOT = Path(r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral")
OUT = ROOT / "12_挑刺审查/scripts_content/data"
OUT.mkdir(parents=True, exist_ok=True)

E8 = 0.21506
BAR0 = 0.48332
BAR = 12 * E8
N_BARS = 72

xmlp = ROOT / "10_总谱工程/千秋岁_总谱_v5.musicxml"
tree = ET.parse(xmlp)
root = tree.getroot()

# part-list mapping
part_names = {}
part_inst = {}
score_inst_to_midiunpitched = {}
for sp in root.find("part-list").findall("score-part"):
    pid = sp.get("id")
    pn = sp.findtext("part-name")
    part_names[pid] = pn
    insts = []
    for si in sp.findall("score-instrument"):
        iid = si.get("id")
        iname = si.findtext("instrument-name")
        insts.append((iid, iname))
    part_inst[pid] = insts
    for mi in sp.findall("midi-instrument"):
        iid = mi.get("midi-instrument") if mi.get("midi-instrument") else mi.get("id")
        # MusicXML: <midi-instrument id="I...">
        iid = mi.get("id")
        mu = mi.findtext("midi-unpitched")
        ch = mi.findtext("midi-channel")
        prog = mi.findtext("midi-program")
        score_inst_to_midiunpitched[iid] = {"midi_unpitched": int(mu) if mu else None, "channel": ch, "program": prog}

notes = []   # dict per note
dyns = []
measures_info = []

for part in root.findall("part"):
    pid = part.get("id")
    pname = part_names.get(pid, pid)
    divisions = 1
    bar_idx = 0
    for meas in part.findall("measure"):
        # number attr; bar index from count
        divisions = divisions
        cur = 0.0
        maxcur = 0.0
        # iterate children in order
        for el in meas:
            tag = el.tag
            if tag == "attributes":
                d = el.findtext("divisions")
                if d:
                    divisions = int(d)
            elif tag == "direction":
                for dt in el.iter("dynamics"):
                    for child in dt:
                        dyns.append({"part": pname, "bar": bar_idx, "pos_ql": cur / divisions, "type": child.tag})
                for snd in el.iter("sound"):
                    pass
            elif tag == "backup":
                dur = float(el.findtext("duration") or 0)
                cur -= dur
            elif tag == "forward":
                dur = float(el.findtext("duration") or 0)
                cur += dur
                maxcur = max(maxcur, cur)
            elif tag == "note":
                is_chord = el.find("chord") is not None
                is_rest = el.find("rest") is not None
                is_grace = el.find("grace") is not None
                dur = float(el.findtext("duration") or 0)
                voice = el.findtext("voice") or "1"
                staff = el.findtext("staff") or "1"
                onset_ql = cur if not is_chord else (cur - last_dur if 'last_dur' in dir() else cur)
                # better: track last non-chord onset
                start = cur - prev_dur if is_chord else cur
                d_ql = dur / divisions
                midi = None; unp = None
                p = el.find("pitch")
                if p is not None:
                    step = p.findtext("step")
                    alter = int(float(p.findtext("alter") or 0))
                    octv = int(p.findtext("octave"))
                    base = {"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}[step]
                    midi = 12 * (octv + 1) + base + alter
                u = el.find("unpitched")
                if u is not None:
                    ds = u.findtext("display-step"); do = u.findtext("display-octave")
                    un = el.find("instrument")
                    uid = un.get("id") if un is not None else None
                    mi = score_inst_to_midiunpitched.get(uid, {})
                    unp = {"display": f"{ds}{do}", "inst_id": uid, "midi_unpitched": mi.get("midi_unpitched"), "midi_channel": mi.get("channel")}
                tie = [t.get("type") for t in el.findall("tie")]
                notat = el.find("notations")
                ties2 = [t.get("type") for t in notat.findall("tied")] if notat is not None else []
                if not is_rest and (midi is not None or unp is not None) and not is_grace:
                    notes.append({
                        "part": pname, "bar": bar_idx,
                        "onset_ql": round(start / divisions, 4), "dur_ql": round(d_ql, 4),
                        "midi": midi, "unp": unp,
                        "voice": voice, "staff": staff,
                        "tie": tie, "tied": ties2,
                        "chord": is_chord,
                    })
                prev_dur = dur
                if not is_chord:
                    cur += dur
                maxcur = max(maxcur, cur)
        measures_info.append({"part": pname, "bar": bar_idx, "ql": round(maxcur / divisions, 4)})
        bar_idx += 1

print("parts:", part_names)
print("total notes:", len(notes))
from collections import Counter
print("per part:", Counter(n["part"] for n in notes))
print("dyns:", dyns)
print("measures count:", len(measures_info), "ql values:", Counter(m["ql"] for m in measures_info))
# drum unpitched mapping
umap = Counter()
for n in notes:
    if n["unp"]:
        umap[(n["part"], n["unp"]["midi_unpitched"], n["unp"]["display"], n["unp"]["midi_channel"])] += 1
for k, v in sorted(umap.items(), key=lambda x: (str(x[0][0]), x[0][1] or 0)):
    print("unp:", k, v)

# extra XML checks: tie stops count per part, drum notehead/instrument elements
print("\n== XML tie/notehead/instrument checks ==")
for pn in part_names.values():
    ns = [n for n in notes if n["part"] == pn]
    print(pn, "total noteheads", len(ns), "tie-stop", sum(1 for n in ns if "stop" in n["tie"]), "tie-start", sum(1 for n in ns if "start" in n["tie"]),
          "non-tie-stop", sum(1 for n in ns if "stop" not in n["tie"]))
raw_xml = xmlp.read_text(encoding="utf-8")
drum_pid = [k for k, v in part_names.items() if "Drums" in v][0]
drum_xml = raw_xml[raw_xml.find('<part id="' + drum_pid + '"'):]
print("drum <notehead> tags:", set(re.findall(r"<notehead[^>]*>([^<]*)</notehead>", drum_xml)))
print("drum <instrument> refs:", set(re.findall(r"<instrument[^>]*/>", drum_xml))[:5] if False else len(re.findall(r"<instrument ", drum_xml)))
print("drum display pitches:", Counter((m.group(1), m.group(2)) for m in re.finditer(r"<display-step>([A-G])</display-step>\s*<display-octave>(\d)</display-octave>", drum_xml)))
print("midi-instruments in part-list:", {v: score_inst_to_midiunpitched for v, score_inst_to_midiunpitched in list(score_inst_to_midiunpitched.items())[:12]})
# parts_v4 drum xml
p4 = ROOT / "10_总谱工程/renders/parts_v4/07_Drums.musicxml"
if p4.exists():
    x4 = p4.read_text(encoding="utf-8")
    print("parts_v4 drums display pitches:", Counter((m.group(1), m.group(2)) for m in re.finditer(r"<display-step>([A-G])</display-step>\s*<display-octave>(\d)</display-octave>", x4)),
          "instrument tags:", len(re.findall(r"<instrument ", x4)), "notehead:", set(re.findall(r"<notehead[^>]*>([^<]*)</notehead>", x4)))

# convert to time
for n in notes:
    t0 = n["bar"] * BAR + n["onset_ql"] / 6.0 * BAR  # 6 ql per bar -> bar seconds
    n["t0"] = round(t0, 5)
    n["t1"] = round(t0 + n["dur_ql"] / 6.0 * BAR, 5)
    n["pos_e8"] = n["onset_ql"] / 0.5  # ql: 1 quarter = 2 eighths; bar=6 ql=12 e8
    n["beat_in_bar"] = int(n["pos_e8"] // 3)
    n["slot_in_beat"] = n["pos_e8"] - 3 * n["beat_in_bar"]

(OUT / "v5_notes.json").write_text(json.dumps({"notes": notes, "dyns": dyns, "part_names": part_names}, ensure_ascii=False), encoding="utf-8")

# ---- 07 MIDI with pretty_midi ----
import pretty_midi
pm = pretty_midi.PrettyMIDI(str(ROOT / "07_成品/千秋岁_总谱.mid"))
print("\n07 MIDI tracks:")
midi_tracks = []
for i, ins in enumerate(pm.instruments):
    print(i, ins.name, "program", ins.program, "drum", ins.is_drum, "notes", len(ins.notes))
    midi_tracks.append({"name": ins.name, "program": int(ins.program), "drum": bool(ins.is_drum),
                        "notes": [[float(n.start), float(n.end), int(n.pitch), int(n.velocity)] for n in ins.notes]})
(OUT / "midi07_tracks.json").write_text(json.dumps(midi_tracks, ensure_ascii=False), encoding="utf-8")

# ---- MuScriptor midi ----
for name, path in [("muscriptor_small", ROOT / "05_MuScriptor/千秋岁_muscriptor-small.mid"),
                   ("muscriptor_condA", ROOT.parent / ".." / "x")]:
    pass
pm2 = pretty_midi.PrettyMIDI(str(ROOT / "05_MuScriptor/千秋岁_muscriptor-small.mid"))
print("\n05 muscriptor-small tracks:")
m2 = []
for i, ins in enumerate(pm2.instruments):
    print(i, ins.name, "program", ins.program, "drum", ins.is_drum, "notes", len(ins.notes))
    m2.append({"name": ins.name, "program": int(ins.program), "drum": bool(ins.is_drum),
               "notes": [[float(n.start), float(n.end), int(n.pitch), int(n.velocity)] for n in ins.notes]})
(OUT / "muscriptor_tracks.json").write_text(json.dumps(m2, ensure_ascii=False), encoding="utf-8")

pcond = Path(r"D:\transcribe_work\muscriptor_condA_full.mid")
if pcond.exists():
    pm3 = pretty_midi.PrettyMIDI(str(pcond))
    print("\ncondA tracks:")
    m3 = []
    for i, ins in enumerate(pm3.instruments):
        print(i, ins.name, "program", ins.program, "drum", ins.is_drum, "notes", len(ins.notes))
        m3.append({"name": ins.name, "program": int(ins.program), "drum": bool(ins.is_drum),
                   "notes": [[float(n.start), float(n.end), int(n.pitch), int(n.velocity)] for n in ins.notes]})
    (OUT / "muscriptor_condA_tracks.json").write_text(json.dumps(m3, ensure_ascii=False), encoding="utf-8")

# ---- dettato tracks summary ----
dj = json.loads((ROOT / "05_Dettato/千秋岁_dettato.json").read_text(encoding="utf-8"))
print("\ndettato tracks:")
for t in dj["tracks"]:
    print(t["name"], "program", t.get("program"), "drum", t.get("is_drum"), "notes", len(t["notes"]), "keys", list(t.keys()))
(OUT / "dettato_tracks.json").write_text(json.dumps(dj["tracks"], ensure_ascii=False), encoding="utf-8")
print("saved to", OUT)
