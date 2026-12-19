"""
Build orchestral skeleton from verified stems.
Maps pitch ranges to standard orchestra sections.
"""
import pretty_midi
from pathlib import Path
from collections import defaultdict

MIDI_DIR = Path(r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\midi")
OUT = r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\skeleton.mid"

TEMPO = 141
BEAT = 60.0 / TEMPO

# Orchestral instrument assignments
# (name, program, min_pitch, max_pitch)
ORCHESTRA = [
    # Woodwinds (melody carriers)
    ("Flute",       73, 72, 96),
    ("Oboe",        68, 60, 86),
    ("Clarinet Bb", 71, 50, 84),
    ("Bassoon",     70, 34, 67),
    # Brass (power)
    ("Horn in F",   60, 40, 77),
    ("Trumpet Bb",  56, 55, 88),
    ("Trombone",    57, 36, 72),
    # Strings (core)
    ("Violin I",    48, 65, 96),
    ("Violin II",   48, 55, 84),
    ("Viola",       41, 48, 79),
    ("Cello",       42, 36, 67),
    ("Contrabass",  43, 28, 55),
    # Percussion & color
    ("Timpani",     47, 36, 57),
    ("Harp",        46, 48, 89),
]

def snap(note, grid=BEAT/4):
    """Quantize a note to 16th-note grid"""
    note.start = round(note.start / grid) * grid
    note.end = round(note.end / grid) * grid
    return note

def in_range(pitch, lo, hi):
    return lo <= pitch <= hi

print("Loading stems...")
all_notes = []
for name in ['bass', 'vocals', 'other']:
    f = MIDI_DIR / f"千秋岁_{name}_basic_pitch.mid"
    if f.exists():
        m = pretty_midi.PrettyMIDI(str(f))
        notes = [snap(n) for inst in m.instruments for n in inst.notes]
        print(f"  {name}: {len(notes)} notes")
        for n in notes:
            n._source = name  # tag for routing
        all_notes.extend(notes)

print(f"\nTotal: {len(all_notes)} notes")

# Route notes to orchestral instruments by pitch range
print("\nRouting to orchestra...")
routed = defaultdict(list)
unrouted = 0

for n in all_notes:
    placed = False
    # Bass stem -> low instruments only
    candidates = []
    if n._source == 'bass':
        candidates = ["Contrabass", "Cello", "Bassoon", "Tuba"]
    elif n._source == 'vocals':
        candidates = ["Violin I", "Flute", "Oboe", "Violin II", "Horn in F"]
    else:  # other
        candidates = ["Violin I", "Violin II", "Viola", "Cello", "Flute", "Oboe", "Clarinet Bb", "Horn in F", "Trumpet Bb", "Bassoon", "Contrabass", "Harp"]

    for inst_name in candidates:
        for name, prog, lo, hi in ORCHESTRA:
            if name == inst_name and in_range(n.pitch, lo, hi):
                routed[name].append(n)
                placed = True
                break
        if placed:
            break

    if not placed:
        # Fallback: route by pitch to strings (most versatile)
        for name, prog, lo, hi in ORCHESTRA:
            if in_range(n.pitch, lo, hi):
                routed[name].append(n)
                placed = True
                break

    if not placed:
        unrouted += 1

print(f"  Unrouted: {unrouted}")

# Build output MIDI
out = pretty_midi.PrettyMIDI(initial_tempo=TEMPO)
for name, prog, lo, hi in ORCHESTRA:
    if routed[name]:
        inst = pretty_midi.Instrument(program=prog, name=name)
        # Merge overlapping same-pitch notes
        notes = sorted(routed[name], key=lambda n: (n.pitch, n.start))
        merged = []
        for n in notes:
            if merged and merged[-1].pitch == n.pitch and n.start - merged[-1].end < BEAT/4:
                merged[-1].end = max(merged[-1].end, n.end)
            else:
                merged.append(pretty_midi.Note(
                    velocity=n.velocity, pitch=n.pitch,
                    start=n.start, end=n.end
                ))
        inst.notes = merged
        out.instruments.append(inst)

out.write(OUT)

print(f"\nSkeleton score:")
for inst in out.instruments:
    p = [n.pitch for n in inst.notes]
    print(f"  {inst.name:15s}: {len(inst.notes):4d} notes, {min(p)}-{max(p)}")
total = sum(len(i.notes) for i in out.instruments)
print(f"  {'TOTAL':15s}: {total} notes")
print(f"\nSaved: {OUT}")
print(f"Open in MuseScore -> Ctrl+O -> this file.")
print(f"Each track is already assigned to an orchestral instrument.")
