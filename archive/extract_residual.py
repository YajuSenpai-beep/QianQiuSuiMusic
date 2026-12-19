"""
Spectral subtraction: remove known MIDI notes from original audio
Residual = what basic-pitch missed (erhu, dizi, etc.)
"""
import numpy as np
import soundfile as sf
import pretty_midi
import librosa
from pathlib import Path

ORIGINAL = r"C:\Users\didhf\Desktop\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
MIDI_DIR = Path(r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\midi")
OUT_WAV = r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\residual.wav"

SR = 44100
HOP = 512
N_FFT = 2048

print("Loading original audio...")
y, sr_orig = sf.read(ORIGINAL)
if y.ndim > 1:
    y = np.mean(y, axis=1)
y = librosa.resample(y, orig_sr=sr_orig, target_sr=SR)
print(f"  Duration: {len(y)/SR:.1f}s")

print("\nLoading extracted MIDI notes...")
all_notes = []
for midi_file in sorted(MIDI_DIR.glob("*_basic_pitch.mid")):
    m = pretty_midi.PrettyMIDI(str(midi_file))
    notes = [n for inst in m.instruments for n in inst.notes]
    print(f"  {midi_file.name}: {len(notes)} notes")
    all_notes.extend(notes)

print(f"  Total known notes: {len(all_notes)}")

print("\nComputing STFT...")
D = librosa.stft(y, n_fft=N_FFT, hop_length=HOP)
S = np.abs(D)
phase = np.angle(D)

# Build frequency mask from MIDI notes
print("Building frequency mask from MIDI notes...")
freqs = librosa.fft_frequencies(sr=SR, n_fft=N_FFT)
times = librosa.frames_to_time(np.arange(S.shape[1]), sr=SR, hop_length=HOP)

mask = np.ones_like(S)

for i, note in enumerate(all_notes):
    # MIDI note -> frequency range (fundamental + first 3 harmonics)
    f0 = 440.0 * 2**((note.pitch - 69) / 12.0)
    for harmonic in range(1, 5):
        freq = f0 * harmonic
        if freq > SR/2:
            break

        # Find FFT bins for this frequency (with tolerance)
        bandwidth = freq * 0.05  # 5% tolerance
        bin_mask = (freqs >= freq - bandwidth) & (freqs <= freq + bandwidth)

        # Time range
        t_mask = (times >= note.start) & (times <= note.end)

        # Attenuate this note's contribution (80% reduction)
        attenuation = 0.2
        for t_idx in np.where(t_mask)[0]:
            mask[bin_mask, t_idx] *= attenuation

    if i % 500 == 0:
        print(f"  Processing note {i}/{len(all_notes)}...")

# Apply mask
print("\nApplying spectral mask...")
S_residual = S * mask

# Reconstruct
print("Reconstructing residual audio...")
y_residual = librosa.istft(S_residual * np.exp(1j * phase), hop_length=HOP, length=len(y))

# Normalize
y_residual = y_residual / (np.max(np.abs(y_residual)) + 1e-8) * 0.9

sf.write(OUT_WAV, y_residual, SR)
print(f"\nSaved: {OUT_WAV}")
print(f"Listen for: erhu, dizi, and other unextracted elements")
print(f"These are the elements basic-pitch missed.")
