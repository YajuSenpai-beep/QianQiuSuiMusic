"""
MIDI Transcription - 将 demucs 分离的音频轨转为 MIDI
使用 librosa PYIN (单音) + piptrack (多音) + torchcrepe (高精度)
"""
import numpy as np
import soundfile as sf
import librosa
import pretty_midi
import os
from scipy.ndimage import median_filter
from collections import defaultdict

STEM_DIR = r"C:\Users\didhf\Desktop\MunkresTopology\.github\separated\htdemucs"
TRACK_NAME = "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁"
OUTPUT_MIDI = r"C:\Users\didhf\Desktop\MunkresTopology\.github\千秋岁_transcribed.mid"
SR_TARGET = 22050  # downsample for processing speed
HOP_LENGTH = 512

# ============================================
# Helper: Convert Hz to MIDI note number
# ============================================
def hz_to_midi(freq):
    if freq <= 0 or np.isnan(freq):
        return None
    return int(round(69 + 12 * np.log2(freq / 440.0)))

# ============================================
# Monophonic transcription using PYIN
# ============================================
def transcribe_monophonic(y, sr, name="track", min_duration=0.08):
    """Transcribe a monophonic audio track to MIDI notes using PYIN"""
    print(f"  [{name}] PYIN monophonic transcription...")

    f0, voiced_flag, voiced_prob = librosa.pyin(
        y, sr=sr,
        fmin=librosa.note_to_hz('C1'),   # ~32.7 Hz
        fmax=librosa.note_to_hz('C8'),   # ~4186 Hz
        hop_length=HOP_LENGTH,
        fill_na=0
    )

    times = librosa.frames_to_time(np.arange(len(f0)), sr=sr, hop_length=HOP_LENGTH)

    # Convert to note events
    notes = []
    current_note = None
    current_start = 0

    for i, (t, f, v) in enumerate(zip(times, f0, voiced_flag)):
        midi_note = hz_to_midi(f) if v and f > 0 else None

        if midi_note != current_note:
            if current_note is not None:
                duration = t - current_start
                if duration >= min_duration:
                    notes.append({
                        'pitch': current_note,
                        'start': current_start,
                        'end': t,
                        'velocity': 80
                    })
            if midi_note is not None:
                current_note = midi_note
                current_start = t
            else:
                current_note = None

    print(f"    -> {len(notes)} notes detected")
    return notes

# ============================================
# Polyphonic transcription using piptrack
# ============================================
def transcribe_polyphonic(y, sr, name="track", min_duration=0.08, n_peaks=5):
    """Transcribe polyphonic audio using librosa piptrack"""
    print(f"  [{name}] Piptrack polyphonic transcription (up to {n_peaks} simultaneous notes)...")

    # Compute CQT spectrogram
    C = np.abs(librosa.cqt(y, sr=sr, hop_length=HOP_LENGTH,
                           fmin=librosa.note_to_hz('C1'),
                           n_bins=84, bins_per_octave=12))

    # Multi-pitch detection
    pitches, magnitudes = librosa.piptrack(
        S=C, sr=sr, hop_length=HOP_LENGTH,
        fmin=librosa.note_to_hz('C1'),
        fmax=librosa.note_to_hz('C8'),
        threshold=0.1
    )

    times = librosa.frames_to_time(np.arange(pitches.shape[1]), sr=sr, hop_length=HOP_LENGTH)

    # Extract top-N pitches per frame
    notes_by_pitch = defaultdict(list)

    for t_idx in range(pitches.shape[1]):
        frame_pitches = []
        frame_mags = []
        for p in range(n_peaks):
            idx = np.argmax(magnitudes[:, t_idx])
            if magnitudes[idx, t_idx] > 0.1:
                freq = pitches[idx, t_idx]
                if freq > 0:
                    frame_pitches.append(freq)
                    frame_mags.append(magnitudes[idx, t_idx])
            magnitudes[idx, t_idx] = 0  # zero out this peak

        for freq, mag in zip(frame_pitches, frame_mags):
            midi_note = hz_to_midi(freq)
            if midi_note is not None and 21 <= midi_note <= 108:
                notes_by_pitch[midi_note].append((times[t_idx], mag))

    # Convert to note events by tracking continuous pitch regions
    notes = []
    for pitch, events in notes_by_pitch.items():
        events.sort()
        if not events:
            continue

        # Group consecutive frames (gap < 0.1s)
        current_start = events[0][0]
        current_mags = [events[0][1]]
        prev_time = events[0][0]

        for t, mag in events[1:]:
            if t - prev_time > 0.15:  # gap > 150ms = new note
                duration = prev_time - current_start
                if duration >= min_duration:
                    avg_vel = int(np.clip(np.mean(current_mags) * 100, 40, 100))
                    notes.append({
                        'pitch': pitch,
                        'start': current_start,
                        'end': prev_time + 0.05,  # slight extension
                        'velocity': avg_vel
                    })
                current_start = t
                current_mags = [mag]
            else:
                current_mags.append(mag)
            prev_time = t

        # Last note
        duration = prev_time - current_start
        if duration >= min_duration:
            avg_vel = int(np.clip(np.mean(current_mags) * 100, 40, 100))
            notes.append({
                'pitch': pitch,
                'start': current_start,
                'end': prev_time + 0.05,
                'velocity': avg_vel
            })

    print(f"    -> {len(notes)} notes detected")
    return notes

# ============================================
# Build MIDI file from notes
# ============================================
def create_midi(all_stem_notes, output_path, tempo=141):
    """Create a multi-track MIDI file"""
    pm = pretty_midi.PrettyMIDI(initial_tempo=tempo)

    program_map = {
        'bass': 34,       # Electric Bass (finger) - use for low end
        'vocals': 53,     # Choir Aahs - use for sustained vocal parts
        'other': 49,      # String Ensemble 1 - main harmonic/melodic content
        'drums': 0,       # Piano (for pitch detection output from drums)
    }

    for stem_name, notes in all_stem_notes.items():
        if not notes:
            continue

        program = program_map.get(stem_name, 0)
        instrument = pretty_midi.Instrument(program=program, name=stem_name)

        for n in notes:
            note = pretty_midi.Note(
                velocity=min(n['velocity'], 127),
                pitch=min(n['pitch'], 127),
                start=n['start'],
                end=n['end']
            )
            instrument.notes.append(note)

        pm.instruments.append(instrument)

    pm.write(output_path)
    print(f"\nMIDI file saved: {output_path}")
    return pm

# ============================================
# Main pipeline
# ============================================
def main():
    print("=" * 60)
    print("MIDI Transcription Pipeline")
    print("=" * 60)

    # Detect if vocals exist (check if the stem has meaningful content)
    all_notes = {}

    # Process each stem
    stems = {
        'bass': '_bass.wav',
        'other': '_other.wav',
        'vocals': '_vocals.wav',
        'drums': '_drums.wav',
    }

    for stem_name, suffix in stems.items():
        filepath = os.path.join(STEM_DIR, TRACK_NAME + suffix)
        if not os.path.exists(filepath):
            print(f"\n[{stem_name}] File not found, skipping: {filepath}")
            continue

        print(f"\nProcessing: {stem_name}")
        y, sr_orig = sf.read(filepath, dtype='float32')

        # Convert to mono
        if y.ndim > 1:
            y = np.mean(y, axis=1)

        # Resample for processing
        if sr_orig != SR_TARGET:
            y = librosa.resample(y, orig_sr=sr_orig, target_sr=SR_TARGET)

        duration = len(y) / SR_TARGET

        # Check if this is a "silent" stem
        rms = np.sqrt(np.mean(y**2))
        print(f"  Duration: {duration:.1f}s, RMS: {rms:.4f}")

        if rms < 0.001:
            print(f"  [{stem_name}] Nearly silent, skipping")
            continue

        # Choose transcription method based on stem type
        if stem_name == 'bass':
            # Bass is typically monophonic
            notes = transcribe_monophonic(y, SR_TARGET, name=stem_name, min_duration=0.1)
        elif stem_name == 'vocals':
            # Vocals typically monophonic
            notes = transcribe_monophonic(y, SR_TARGET, name=stem_name, min_duration=0.08)
        elif stem_name == 'drums':
            # Drums: use onset detection for rhythm, ignore pitch
            print(f"  [{stem_name}] Using onset detection for rhythm...")
            onset_frames = librosa.onset.onset_detect(
                y=y, sr=SR_TARGET, hop_length=HOP_LENGTH,
                backtrack=True, units='frames'
            )
            onset_times = librosa.frames_to_time(onset_frames, sr=SR_TARGET, hop_length=HOP_LENGTH)
            notes = []
            for t in onset_times:
                # Map drum hits to different MIDI notes for different percussion sounds
                notes.append({
                    'pitch': 36,  # Kick drum
                    'start': t,
                    'end': t + 0.08,
                    'velocity': 70
                })
            print(f"    -> {len(notes)} onsets detected")
        else:
            # 'other' stem: polyphonic content
            notes = transcribe_polyphonic(y, SR_TARGET, name=stem_name, min_duration=0.1, n_peaks=6)

        all_notes[stem_name] = notes

    # Create MIDI
    print("\n" + "=" * 60)
    print("Creating MIDI file...")
    midi = create_midi(all_notes, OUTPUT_MIDI, tempo=141)

    # Print summary
    total_notes = sum(len(v) for v in all_notes.values())
    print(f"\nSummary:")
    for name, notes in all_notes.items():
        print(f"  {name}: {len(notes)} notes")
    print(f"  Total: {total_notes} notes")
    print(f"  Tempo: 141 BPM")
    print(f"  Key: D minor (suggested)")

if __name__ == '__main__':
    main()
