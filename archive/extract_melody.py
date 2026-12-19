"""
Targeted melody extraction: lower thresholds + filter for lead lines
"""
import sys, os
sys.path.insert(0, r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\.venv\Lib\site-packages")
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

import pretty_midi
import numpy as np
from pathlib import Path
from basic_pitch import commandline_printing
commandline_printing.OUTPUT_EMOJIS = {"MIDI": "[MIDI]", "MODEL_OUTPUT": "[NPZ]", "NOTE_EVENTS": "[CSV]", "SONIFICATION": "[WAV]"}
from basic_pitch.inference import predict_and_save, Model
from basic_pitch import ICASSP_2022_MODEL_PATH

MIDI_DIR = Path(r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\midi")
STEMS_DIR = Path(r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\stems")
OUT_DIR = Path(r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\midi")

# Strategy: extract from the "other" stem with much lower thresholds
# to catch softer melodic instruments (erhu, dizi)
OTHER_WAV = STEMS_DIR / "千秋岁_other.wav"

print("=" * 50)
print("Targeted melody re-extraction")
print("Lower thresholds to catch erhu/dizi")
print("=" * 50)

bp_model = Model(ICASSP_2022_MODEL_PATH)

predict_and_save(
    [OTHER_WAV], OUT_DIR,
    True, False, False, False,
    bp_model,
    0.25,   # onset_threshold: lower = catch quieter notes (was 0.5)
    0.15,   # frame_threshold: lower = sustain quieter notes (was 0.3)
    100,    # minimum_note_length (ms): longer = less fragmentation
    None, None,  # no freq limit
    False, True,
    None, 44100, 141
)

# Now filter: keep only top-2 loudest notes per time window
# This isolates melody from accompaniment
midi_file = OUT_DIR / "千秋岁_other_basic_pitch.mid"
midi = pretty_midi.PrettyMIDI(str(midi_file))

all_notes = [n for inst in midi.instruments for n in inst.notes]
print(f"\nRaw extraction: {len(all_notes)} notes")

# Group notes into 200ms time windows, keep top-2 per window
WINDOW = 0.2
notes_by_window = {}
for n in all_notes:
    w = int(n.start / WINDOW)
    if w not in notes_by_window:
        notes_by_window[w] = []
    notes_by_window[w].append(n)

melody_notes = []
for w, notes in sorted(notes_by_window.items()):
    # Keep top-2 by velocity, but also prefer higher pitch (melody tends higher)
    notes.sort(key=lambda n: (n.velocity + n.pitch * 0.3), reverse=True)
    melody_notes.extend(notes[:2])

print(f"Melody-filtered (top-2/window): {len(melody_notes)} notes")

# Save melody-only MIDI
out_midi = pretty_midi.PrettyMIDI(initial_tempo=141)
inst = pretty_midi.Instrument(program=48, name='Melody (Erhu/Dizi)')
inst.notes = melody_notes
out_midi.instruments.append(inst)

melody_path = OUT_DIR / "千秋岁_melody_candidates.mid"
out_midi.write(str(melody_path))

pitches = [n.pitch for n in melody_notes]
print(f"Pitch range: {min(pitches)}-{max(pitches)}")
print(f"Saved: {melody_path}")
print(f"\nOpen this in MuseScore and check if erhu/dizi line is here.")
