"""
Score Generation - 从管弦乐 MIDI 生成 MusicXML 总谱
使用 music21 进行智能记谱、调号处理和转调乐器管理
"""
import pretty_midi
from music21 import *
import os

INPUT_MIDI = r"C:\Users\didhf\Desktop\MunkresTopology\.github\千秋岁_orchestral.mid"
OUTPUT_DIR = r"C:\Users\didhf\Desktop\MunkresTopology\.github\score"

os.makedirs(OUTPUT_DIR, exist_ok=True)

# ============================================
# Instrument definitions for score
# ============================================
# (orchestral_name, music21_instrument, transposition_semitones, clef)
INSTRUMENT_MAP = {
    'Flute 1':        (instrument.Flute(), 0, 'treble'),
    'Flute 2':        (instrument.Flute(), 0, 'treble'),
    'Oboe 1':         (instrument.Oboe(), 0, 'treble'),
    'Oboe 2':         (instrument.Oboe(), 0, 'treble'),
    'Clarinet Bb 1':  (instrument.Clarinet(), -2, 'treble'),   # Bb transposition: sounds 2 semitones lower than written
    'Clarinet Bb 2':  (instrument.Clarinet(), -2, 'treble'),
    'Bassoon 1':      (instrument.Bassoon(), 0, 'bass'),
    'Bassoon 2':      (instrument.Bassoon(), 0, 'bass'),
    'Horn in F 1':    (instrument.Horn(), -7, 'treble'),       # F transposition: sounds 7 semitones lower
    'Horn in F 2':    (instrument.Horn(), -7, 'treble'),
    'Horn in F 3':    (instrument.Horn(), -7, 'treble'),
    'Horn in F 4':    (instrument.Horn(), -7, 'treble'),
    'Trumpet Bb 1':   (instrument.Trumpet(), -2, 'treble'),    # Bb transposition
    'Trumpet Bb 2':   (instrument.Trumpet(), -2, 'treble'),
    'Trombone 1':     (instrument.Trombone(), 0, 'bass'),
    'Trombone 2':     (instrument.Trombone(), 0, 'bass'),
    'Tuba':           (instrument.Tuba(), 0, 'bass_8'),
    'Timpani':        (instrument.Timpani(), 0, 'bass'),
    'Harp':           (instrument.Harp(), 0, 'grand'),
    'Celesta':        (instrument.Celesta(), 0, 'treble_8'),
    'Violin I':       (instrument.Violin(), 0, 'treble'),
    'Violin II':      (instrument.Violin(), 0, 'treble'),
    'Viola':          (instrument.Viola(), 0, 'alto'),
    'Cello':          (instrument.Violoncello(), 0, 'bass'),
    'Contrabass':     (instrument.Contrabass(), 0, 'bass_8'),  # Sounds octave lower
}

CLEF_MAP = {
    'treble': clef.TrebleClef(),
    'bass': clef.BassClef(),
    'alto': clef.AltoClef(),
    'tenor': clef.TenorClef(),
    'grand': clef.TrebleClef(),  # Harp uses grand staff but we'll use treble for simplicity
    'treble_8': clef.TrebleClef(),
    'bass_8': clef.BassClef(),
}

# ============================================
# Load MIDI
# ============================================
print("=" * 60)
print("Generating Orchestral Score: 千秋岁")
print("=" * 60)

midi_data = pretty_midi.PrettyMIDI(INPUT_MIDI)
print(f"Loaded MIDI: {len(midi_data.instruments)} tracks")

# ============================================
# Convert to music21 Score
# ============================================
score = stream.Score()

# Metadata
score.metadata = metadata.Metadata()
score.metadata.title = '千秋岁'
score.metadata.composer = '塞壬唱片-MSR / Erik Couttolenc / VISION SOUND'
score.metadata.arranger = 'Orchestral Adaptation (AI-assisted)'

# Key signature: D minor (1 flat = Bb)
# music21: D minor = key.Key('d')  (lowercase = minor)
key_sig = key.Key('d')

# Time signature: 4/4
time_sig = meter.TimeSignature('4/4')

# Tempo: quarter = 141
tempo_mark = tempo.MetronomeMark(number=141)

# ============================================
# Group instruments into families for score layout
# ============================================
families = {
    'Woodwinds': ['Flute 1', 'Flute 2', 'Oboe 1', 'Oboe 2',
                  'Clarinet Bb 1', 'Clarinet Bb 2', 'Bassoon 1', 'Bassoon 2'],
    'Brass': ['Horn in F 1', 'Horn in F 2', 'Horn in F 3', 'Horn in F 4',
              'Trumpet Bb 1', 'Trumpet Bb 2', 'Trombone 1', 'Trombone 2', 'Tuba'],
    'Percussion & Harp': ['Timpani', 'Harp'],
    'Strings': ['Violin I', 'Violin II', 'Viola', 'Cello', 'Contrabass'],
}

# Collect all instruments from MIDI
midi_instruments = {inst.name: inst for inst in midi_data.instruments}

print("\nConverting tracks to music21 parts...")

for family_name, instruments_list in families.items():
    # Add a text expression for the family bracket
    for inst_name in instruments_list:
        if inst_name not in midi_instruments:
            continue
        if inst_name not in INSTRUMENT_MAP:
            continue

        midi_inst = midi_instruments[inst_name]
        m21_instrument, transpose_semitones, clef_name = INSTRUMENT_MAP[inst_name]

        # Create part
        part = stream.Part()
        part.partName = inst_name
        part.partAbbreviation = inst_name[:10]
        part.id = inst_name

        # Insert instrument object
        part.insert(0, m21_instrument)
        part.insert(0, key_sig)
        part.insert(0, time_sig)
        part.insert(0, tempo_mark)

        # Set clef
        m21_clef = CLEF_MAP[clef_name]
        part.insert(0, m21_clef)

        # Add measures and notes
        # Group notes into measures (4 beats per measure at 141 BPM)
        beat_duration = 60.0 / 141  # seconds per beat
        measure_duration = beat_duration * 4  # 4/4 time

        # Sort notes by start time
        sorted_notes = sorted(midi_inst.notes, key=lambda n: n.start)

        if not sorted_notes:
            continue

        # Create measures
        current_measure = stream.Measure()
        current_measure.number = 1
        current_measure_time = 0.0
        measure_start = 0.0

        for note in sorted_notes:
            note_start_in_measure = note.start - measure_start
            note_duration = note.end - note.start

            # If this note starts in the next measure, create new measures
            while note_start_in_measure >= measure_duration:
                # Fill remaining time with rests if needed, then add measure
                part.append(current_measure)
                measure_start += measure_duration
                current_measure = stream.Measure()
                current_measure.number = int(measure_start / measure_duration) + 1
                note_start_in_measure = note.start - measure_start

            # Calculate offset within measure
            offset_in_measure = note_start_in_measure

            # Convert MIDI pitch to music21 note with proper spelling in D minor
            midi_pitch = note.pitch

            # Apply transposition for transposing instruments
            # For transposing instruments, we need to adjust the written pitch
            # so it sounds at the correct pitch when played
            # music21 handles this differently - the note pitch in the score
            # should be the WRITTEN pitch, and the instrument object handles
            # the transposition for playback
            # For Bb instruments: written C = sounding Bb (2 semitones lower)
            # So written pitch = sounding pitch + 2 (up a whole step)
            # For F instruments: written C = sounding F (7 semitones lower)
            # So written pitch = sounding pitch + 7 (up a perfect fifth)
            if transpose_semitones != 0:
                written_pitch = midi_pitch + abs(transpose_semitones)
            else:
                written_pitch = midi_pitch

            # Ensure within reasonable range
            written_pitch = max(21, min(108, written_pitch))

            try:
                # Create note with pitch spelled in context of D minor
                m21_note = note.Note()
                m21_note.pitch.midi = written_pitch
                # Try to spell the note correctly
                m21_note.pitch.spellInKeyContext(['D', 'minor'])

                # Set duration
                dur_seconds = note_duration
                dur_quarters = dur_seconds / beat_duration
                # Quantize to nearest common duration
                common_durs = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0]
                nearest = min(common_durs, key=lambda x: abs(x - dur_quarters))
                if nearest < 0.25:
                    nearest = 0.25
                m21_note.quarterLength = nearest

                # Set velocity as dynamic
                vel = note.velocity
                if vel > 100:
                    m21_note.volume.velocity = 127
                    # Add dynamic marking
                elif vel > 80:
                    m21_note.volume.velocity = 100
                elif vel > 60:
                    m21_note.volume.velocity = 80
                else:
                    m21_note.volume.velocity = 60

                # Add articulation for short notes
                if dur_quarters <= 0.5:
                    m21_note.articulations = [articulations.Staccato()]

                # Place note at correct offset in measure
                # Round offset to nearest 16th note
                quantized_offset = round(offset_in_measure / (beat_duration/4)) * (beat_duration/4)
                m21_note.offset = quantized_offset

                current_measure.insert(m21_note)

            except Exception as e:
                # Skip problematic notes
                pass

        # Add the last measure
        if len(current_measure.notes) > 0:
            # Pad with rests
            total_dur = sum(n.quarterLength for n in current_measure.notes)
            if total_dur < 4.0:
                r = note.Rest()
                r.quarterLength = 4.0 - total_dur
                current_measure.append(r)
            part.append(current_measure)

        score.insert(0, part)
        print(f"  {inst_name}: {len(midi_inst.notes)} notes -> {len(part)} measures")

# ============================================
# Export MusicXML
# ============================================
musicxml_path = os.path.join(OUTPUT_DIR, '千秋岁_orchestral_score.musicxml')
print(f"\nExporting MusicXML...")

# Write MusicXML
score.write('musicxml', fp=musicxml_path)
print(f"MusicXML saved: {musicxml_path}")

# ============================================
# Also try to export MIDI from music21
# ============================================
midi_path = os.path.join(OUTPUT_DIR, '千秋岁_orchestral_score.mid')
score.write('midi', fp=midi_path)
print(f"MIDI saved: {midi_path}")

# ============================================
# Generate individual parts
# ============================================
parts_dir = os.path.join(OUTPUT_DIR, 'parts')
os.makedirs(parts_dir, exist_ok=True)

print(f"\nExporting individual parts...")
for part in score.parts:
    part_name = part.partName
    # Sanitize filename
    safe_name = part_name.replace(' ', '_').replace('/', '-')
    part_path = os.path.join(parts_dir, f'{safe_name}.musicxml')
    try:
        part.write('musicxml', fp=part_path)
        print(f"  {part_name} -> {part_path}")
    except Exception as e:
        print(f"  {part_name}: ERROR - {e}")

# ============================================
# Summary
# ============================================
print(f"\n{'='*60}")
print(f"Score generation complete!")
print(f"Directory: {OUTPUT_DIR}")
print(f"\nFiles:")
for f in os.listdir(OUTPUT_DIR):
    fpath = os.path.join(OUTPUT_DIR, f)
    if os.path.isfile(fpath):
        size_kb = os.path.getsize(fpath) / 1024
        print(f"  {f} ({size_kb:.1f} KB)")
print(f"\nParts: {parts_dir}")
part_count = len([f for f in os.listdir(parts_dir) if f.endswith('.musicxml')])
print(f"  {part_count} individual parts")

print(f"\nTo open in MuseScore:")
print(f"  1. Open MuseScore")
print(f"  2. File > Open > {musicxml_path}")
print(f"  3. Adjust layout, transpositions, and articulations as needed")
