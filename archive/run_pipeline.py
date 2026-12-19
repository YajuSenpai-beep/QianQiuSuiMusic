"""
demucs separation -> basic-pitch transcription per stem
Run with: .venv/Scripts/python.exe run_pipeline.py
"""
import sys, os
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

import numpy as np
import soundfile as sf
import torch
import pretty_midi
from pathlib import Path
from demucs import pretrained
from demucs.apply import apply_model
# Patch basic-pitch emoji prints (breaks on Windows GBK terminal)
from basic_pitch import commandline_printing
commandline_printing.OUTPUT_EMOJIS = {
    "MIDI": "[MIDI]",
    "MODEL_OUTPUT": "[NPZ]",
    "NOTE_EVENTS": "[CSV]",
    "SONIFICATION": "[WAV]",
}
from basic_pitch.inference import predict_and_save, Model
from basic_pitch import ICASSP_2022_MODEL_PATH

FLAC = r"C:\Users\didhf\Desktop\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
BASE = Path(r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编")
DEMUCS_OUT = BASE / "stems"
MIDI_OUT = BASE / "midi"
TRACK = "千秋岁"

DEMUCS_OUT.mkdir(parents=True, exist_ok=True)
MIDI_OUT.mkdir(parents=True, exist_ok=True)

# ===== STEP 1: DEMUCS =====
print("=" * 50)
print("STEP 1: Demucs source separation")
print("=" * 50)

model = pretrained.get_model('htdemucs')
wav, sr = sf.read(FLAC)
if wav.ndim == 1:
    wav = np.stack([wav, wav], axis=0)
else:
    wav = wav.T
x = torch.from_numpy(wav.copy()).float().unsqueeze(0)

if sr != 44100:
    from torchaudio.functional import resample
    x = resample(x, sr, 44100)
    sr = 44100

with torch.no_grad():
    sources = apply_model(model, x, device='cpu', shifts=1, split=True, overlap=0.25)

sources = sources[0]
stem_names = ['drums', 'bass', 'other', 'vocals']
stem_paths = {}

for i, name in enumerate(stem_names):
    stem = sources[i].cpu().numpy().T
    path = DEMUCS_OUT / f"{TRACK}_{name}.wav"
    sf.write(str(path), stem, sr)
    stem_paths[name] = str(path)
    rms = float(np.sqrt(np.mean(stem**2)))
    print(f"  {name}: RMS={rms:.4f}")

# ===== STEP 2: BASIC-PITCH =====
print("\n" + "=" * 50)
print("STEP 2: basic-pitch transcription per stem")
print("=" * 50)

bp_model = Model(ICASSP_2022_MODEL_PATH)

for stem_name in stem_names:
    stem_file = stem_paths[stem_name]
    print(f"\n  [{stem_name}] Transcribing...")
    predict_and_save(
        [Path(stem_file)], MIDI_OUT,
        True, False, False, False,   # save_midi, sonify, save_model, save_notes
        bp_model,
        0.5, 0.3,                    # onset_threshold, frame_threshold
        77,                           # minimum_note_length (ms)
        None, None,                   # min/max freq
        False, True,                  # pitch_bends, melodia_trick
        None, 44100, 141             # debug, sample_rate, tempo
    )
    print(f"  [{stem_name}] Done.")

# ===== STEP 3: VERIFY =====
print("\n" + "=" * 50)
print("STEP 3: Verification")
print("=" * 50)

results = {}
for stem_name in stem_names:
    midi_file = MIDI_OUT / f"塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁_{stem_name}_basic_pitch.mid"
    if midi_file.exists():
        m = pretty_midi.PrettyMIDI(str(midi_file))
        notes = [n for inst in m.instruments for n in inst.notes]
        pitches = [n.pitch for n in notes] if notes else []
        results[stem_name] = {
            'notes': len(notes),
            'range': f"{min(pitches)}-{max(pitches)}" if pitches else "N/A",
            'size_kb': midi_file.stat().st_size // 1024,
        }
        print(f"  {stem_name}: {len(notes):4d} notes, range {results[stem_name]['range']}, {results[stem_name]['size_kb']}KB")
    else:
        results[stem_name] = {'notes': 0, 'range': 'N/A', 'size_kb': 0}
        print(f"  {stem_name}: MISSING")

# Summary
print("\n" + "=" * 50)
print("OUTPUT FILES")
print("=" * 50)
print(f"\nStems (WAV): {DEMUCS_OUT}")
for f in sorted(DEMUCS_OUT.glob("*.wav")):
    print(f"  {f.name}")
print(f"\nMIDI files: {MIDI_OUT}")
for f in sorted(MIDI_OUT.glob("*.mid")):
    print(f"  {f.name}")

print("\nDONE. Open the MIDI files in MuseScore to verify.")
