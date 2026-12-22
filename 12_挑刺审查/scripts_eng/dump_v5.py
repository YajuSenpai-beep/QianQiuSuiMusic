r"""Dump v5 note data needed by audit_eval.py and build adversarial MusicXML variants.
Run: D:\MinerU\venv\Scripts\python.exe dump_v5.py
Outputs in scripts_eng/: v5_drum_slots.json, v5_melody_notes.json, melody_v2_notes.json,
adv/adv_shuffle_v5.musicxml, adv/adv_transpose_v5.musicxml
"""
import sys, json, random, copy
import xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, r"D:\transcribe_work\pkgs")
import pretty_midi

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
XML = ROOT / "10_总谱工程" / "千秋岁_总谱_v5.musicxml"
E8, BAR0 = 0.21506, 0.0532 + 2 * 0.21506
qidx = lambda t: int(round((t - BAR0) / E8))

tree = ET.parse(str(XML))
root = tree.getroot()
parts = root.findall("part")
print("parts", len(parts))

STEP_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

def pitch_to_midi(pe):
    st = pe.findtext("step"); al = pe.findtext("alter"); oc = int(pe.findtext("octave"))
    return (oc + 1) * 12 + STEP_PC[st] + int(float(al)) if al else (oc + 1) * 12 + STEP_PC[st]

def set_pitch(pe, midi):
    # spell with flats for black keys in G minor-ish (use sharps for simplicity; MusicXML alter handles)
    pc = midi % 12
    st = NAMES_SHARP[pc][0]
    al = 1 if len(NAMES_SHARP[pc]) > 1 else 0
    oc = midi // 12 - 1
    pe.find("step").text = st
    alt = pe.find("alter")
    if al:
        if alt is None:
            alt = ET.Element("alter"); pe.insert(1, alt)
        alt.text = str(al)
    else:
        if alt is not None:
            pe.remove(alt)
    pe.find("octave").text = str(oc)

# ---- collect drum slots & melody notes from XML (raw elements on 12/8 grid)
def measure_offsets(part):
    """yield (offset_eighths, dur_eighths, element); handles per-measure divisions"""
    off_u = 0; div = None
    for m in part.findall("measure"):
        att = m.find("attributes")
        if att is not None and att.find("divisions") is not None:
            div = int(att.find("divisions").text)
        for e in m:
            if e.tag == "note":
                dur = e.find("duration")
                d = int(dur.text) if dur is not None else 0
                if e.find("chord") is None:
                    yield off_u, div, d, e
                    off_u += d
            elif e.tag == "backup":
                off_u -= int(e.find("duration").text)
            elif e.tag == "forward":
                off_u += int(e.find("duration").text)

drum_slots = set(); melody = []
for pi, part in enumerate(parts):
    for off_u, div, d, e in measure_offsets(part):
        if e.find("rest") is not None:
            continue
        off8 = off_u / (div / 2.0); dur8 = d / (div / 2.0)
        tie = e.find("tie")
        ttype = tie.get("type") if tie is not None else None
        if pi == 6:
            if ttype in ("stop", "continue"):
                continue
            drum_slots.add(int(round(off8)))
        elif pi == 0:
            if ttype in ("stop", "continue"):
                continue
            pe = e.find("pitch")
            melody.append([int(round(off8)), int(round(dur8)), pitch_to_midi(pe)])
print("drum slots", len(drum_slots), "melody notes", len(melody))
(HERE / "v5_drum_slots.json").write_text(json.dumps(sorted(drum_slots)))
(HERE / "v5_melody_notes.json").write_text(json.dumps(melody))

# ---- 07 v2 melody
pm = pretty_midi.PrettyMIDI(str(ROOT / "07_成品" / "千秋岁_主旋律.mid"))
m2 = sorted([[max(0, qidx(n.start)), max(1, qidx(n.end)), int(n.pitch)] for n in pm.instruments[0].notes])
(HERE / "melody_v2_notes.json").write_text(json.dumps(m2))
print("v2 melody", len(m2))

# ---- build adversarial XMLs
adv = HERE / "adv"; adv.mkdir(exist_ok=True)

# (1) shuffle: random bijection on the set of distinct pitches per pitched part (tie-safe)
rng = random.Random(20261219)
t1 = ET.parse(str(XML)); r1 = t1.getroot()
for pi, part in enumerate(r1.findall("part")):
    if pi == 6:
        continue
    pes = [pe for pe in part.iter("pitch")]
    uniq = sorted(set(pitch_to_midi(pe) for pe in pes))
    perm = uniq[:]
    rng.shuffle(perm)
    mp = dict(zip(uniq, perm))
    # ensure derangement where possible
    for pe in pes:
        set_pitch(pe, mp[pitch_to_midi(pe)])
t1.write(str(adv / "adv_shuffle_v5.musicxml"), encoding="utf-8")
print("wrote shuffle xml; mapping sample", list(mp.items())[:6])

# (2) transpose +2 semitones (all pitched parts) -> A minor, every note wrong key
t2 = ET.parse(str(XML)); r2 = t2.getroot()
for pi, part in enumerate(r2.findall("part")):
    if pi == 6:
        continue
    for pe in part.iter("pitch"):
        set_pitch(pe, pitch_to_midi(pe) + 2)
t2.write(str(adv / "adv_transpose_v5.musicxml"), encoding="utf-8")
print("wrote transpose xml")
