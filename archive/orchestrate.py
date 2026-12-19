"""
管弦乐配器改编 - 将转录的 MIDI 分配为完整的管弦乐编制
千秋岁 | D小调 | 141 BPM | 明日方舟 辞岁行OST

编制: 双管编制 + 打击乐
  木管: Flute 1-2, Oboe 1-2, Clarinet in Bb 1-2, Bassoon 1-2
  铜管: Horn in F 1-4, Trumpet in Bb 1-2, Trombone 1-2, Tuba
  弦乐: Violin I, Violin II, Viola, Cello, Contrabass
  打击: Timpani, Cymbals, Snare, Bass Drum
  色彩: Harp, Celesta (可选)
"""
import pretty_midi
import numpy as np
from collections import defaultdict
import copy

INPUT_MIDI = r"C:\Users\didhf\Desktop\MunkresTopology\.github\千秋岁_transcribed.mid"
OUTPUT_MIDI = r"C:\Users\didhf\Desktop\MunkresTopology\.github\千秋岁_orchestral.mid"

TEMPO = 141
KEY = 'D minor'  # 1 flat (Bb)

# ============================================
# Orchestral Instrument Definitions
# ============================================
# (name, program_number, pitch_range_min, pitch_range_max, function)
ORCHESTRA = {
    # Woodwinds
    'Flute 1':        {'program': 73, 'range': (60, 96), 'role': 'melody_high'},
    'Flute 2':        {'program': 73, 'range': (60, 91), 'role': 'melody_high'},
    'Oboe 1':         {'program': 68, 'range': (58, 89), 'role': 'melody_mid'},
    'Oboe 2':         {'program': 68, 'range': (58, 86), 'role': 'counter'},
    'Clarinet Bb 1':  {'program': 71, 'range': (50, 89), 'role': 'harmony_mid'},
    'Clarinet Bb 2':  {'program': 71, 'range': (50, 86), 'role': 'harmony_mid'},
    'Bassoon 1':      {'program': 70, 'range': (34, 72), 'role': 'harmony_low'},
    'Bassoon 2':      {'program': 70, 'range': (34, 69), 'role': 'bass'},

    # Brass
    'Horn in F 1':    {'program': 60, 'range': (36, 77), 'role': 'harmony'},
    'Horn in F 2':    {'program': 60, 'range': (36, 74), 'role': 'harmony'},
    'Horn in F 3':    {'program': 60, 'range': (34, 72), 'role': 'harmony_low'},
    'Horn in F 4':    {'program': 60, 'range': (34, 69), 'role': 'harmony_low'},
    'Trumpet Bb 1':   {'program': 56, 'range': (55, 86), 'role': 'melody_high'},
    'Trumpet Bb 2':   {'program': 56, 'range': (52, 82), 'role': 'melody_high'},
    'Trombone 1':     {'program': 57, 'range': (40, 77), 'role': 'harmony_mid'},
    'Trombone 2':     {'program': 57, 'range': (36, 74), 'role': 'harmony_low'},
    'Tuba':           {'program': 58, 'range': (28, 60), 'role': 'bass'},

    # Strings
    'Violin I':       {'program': 48, 'range': (55, 96), 'role': 'melody'},
    'Violin II':      {'program': 48, 'range': (52, 89), 'role': 'counter'},
    'Viola':          {'program': 41, 'range': (48, 82), 'role': 'harmony'},
    'Cello':          {'program': 42, 'range': (36, 76), 'role': 'harmony_low'},
    'Contrabass':     {'program': 43, 'range': (28, 60), 'role': 'bass'},

    # Percussion (channel 10 convention)
    'Timpani':        {'program': 0,  'range': (36, 57), 'role': 'percussion', 'channel': 9},
    'Cymbals':        {'program': 0,  'range': (49, 57), 'role': 'percussion', 'channel': 9},
    'Harp':           {'program': 46, 'range': (36, 89), 'role': 'color'},
    'Celesta':        {'program': 8,  'range': (60, 96), 'role': 'color'},
}

# ============================================
# Musical analysis of MIDI notes
# ============================================
def analyze_notes(notes):
    """Analyze a list of notes"""
    if not notes:
        return None
    pitches = [n.pitch for n in notes]
    return {
        'min_pitch': min(pitches),
        'max_pitch': max(pitches),
        'mean_pitch': np.mean(pitches),
        'count': len(notes),
        'density': len(notes) / (max(1, notes[-1].start - notes[0].start))
    }

def notes_in_timewindow(notes, start, end):
    """Get notes active in a time window"""
    result = []
    for n in notes:
        if n.end > start and n.start < end:
            result.append(copy.deepcopy(n))
    return result

def average_pitch_in_window(notes, start, end):
    """Get average pitch of notes active in time window"""
    active = notes_in_timewindow(notes, start, end)
    if not active:
        return None
    return np.mean([n.pitch for n in active])

# ============================================
# Orchestration Logic
# ============================================
def assign_to_orchestra(source_notes, section_name, instrument_name, instr_info):
    """
    Assign source notes to an orchestral instrument.
    Filters notes to those within the instrument's range.
    Transposes octave if needed for range fit.
    """
    assigned = []
    min_p, max_p = instr_info['range']

    for note in source_notes:
        pitch = note.pitch

        # Skip if far outside range
        if pitch < min_p - 12 or pitch > max_p + 12:
            continue

        # Octave shift to fit range if needed
        new_pitch = pitch
        while new_pitch < min_p and new_pitch + 12 <= max_p:
            new_pitch += 12
        while new_pitch > max_p and new_pitch - 12 >= min_p:
            new_pitch -= 12

        new_note = pretty_midi.Note(
            velocity=min(note.velocity, 110),
            pitch=new_pitch,
            start=note.start,
            end=note.end
        )
        assigned.append(new_note)

    return assigned

def orchestrate(midi_data):
    """Main orchestration function"""
    # Collect all notes from source MIDI
    source_tracks = {}
    for inst in midi_data.instruments:
        source_tracks[inst.name] = inst.notes

    print(" Source track analysis:")
    for name, notes in source_tracks.items():
        info = analyze_notes(notes)
        if info:
            print(f"   {name}: {info['count']} notes, range {info['min_pitch']}-{info['max_pitch']} "
                  f"(mean {info['mean_pitch']:.0f}), density {info['density']:.1f} notes/s")

    all_other_notes = source_tracks.get('other', [])
    bass_notes = source_tracks.get('bass', [])
    vocals_notes = source_tracks.get('vocals', [])
    drum_notes = source_tracks.get('drums', [])

    # Combine vocals into "other" if vocals are instrumental (this track likely is)
    melodic_material = list(all_other_notes) + list(vocals_notes)
    print(f"\n Combined melodic material: {len(melodic_material)} notes")

    if not melodic_material and not bass_notes:
        print("ERROR: No notes to orchestrate!")
        return None

    # ========================================
    # Orchestration Strategy:
    # 1. Distribute melodic/harmonic notes by pitch range to sections
    # 2. Bass line goes to low instruments
    # 3. Percussion mapped to timpani/cymbals
    # ========================================

    # Step 1: Sort melodic notes by pitch to determine priority
    melodic_material.sort(key=lambda n: (n.start, -n.pitch))

    # Step 2: Assign notes to instruments based on pitch range
    orchestral_notes = defaultdict(list)

    # --- Melody layer (highest pitches) ---
    melody_notes = [n for n in melodic_material if n.pitch >= 67]  # G4 and above
    print(f"\n Melody notes (G4+): {len(melody_notes)}")
    orchestral_notes['Violin I'] = assign_to_orchestra(melody_notes, 'Violin I', 'Violin I', ORCHESTRA['Violin I'])
    orchestral_notes['Flute 1'] = assign_to_orchestra(melody_notes, 'Flute 1', 'Flute 1', ORCHESTRA['Flute 1'])
    print(f"   -> Violin I: {len(orchestral_notes['Violin I'])} notes")
    print(f"   -> Flute 1: {len(orchestral_notes['Flute 1'])} notes")

    # --- Counter-melody (mid-high) ---
    counter_notes = [n for n in melodic_material if 60 <= n.pitch < 72]  # C4-B4
    orchestral_notes['Violin II'] = assign_to_orchestra(counter_notes, 'Violin II', 'Violin II', ORCHESTRA['Violin II'])
    orchestral_notes['Oboe 1'] = assign_to_orchestra(counter_notes, 'Oboe 1', 'Oboe 1', ORCHESTRA['Oboe 1'])
    print(f"\n Counter-melody (C4-B4): {len(counter_notes)} notes")
    print(f"   -> Violin II: {len(orchestral_notes['Violin II'])} notes")
    print(f"   -> Oboe 1: {len(orchestral_notes['Oboe 1'])} notes")

    # --- Harmony (mid) ---
    harmony_notes = [n for n in melodic_material if 48 <= n.pitch < 67]  # C3-G4
    orchestral_notes['Viola'] = assign_to_orchestra(harmony_notes, 'Viola', 'Viola', ORCHESTRA['Viola'])
    orchestral_notes['Horn in F 1'] = assign_to_orchestra(harmony_notes, 'Horn 1', 'Horn in F 1', ORCHESTRA['Horn in F 1'])
    orchestral_notes['Clarinet Bb 1'] = assign_to_orchestra(harmony_notes, 'Clarinet 1', 'Clarinet Bb 1', ORCHESTRA['Clarinet Bb 1'])
    print(f"\n Harmony (C3-G4): {len(harmony_notes)} notes")
    print(f"   -> Viola: {len(orchestral_notes['Viola'])} notes")
    print(f"   -> Horn 1: {len(orchestral_notes['Horn in F 1'])} notes")
    print(f"   -> Clarinet 1: {len(orchestral_notes['Clarinet Bb 1'])} notes")

    # --- Low harmony ---
    low_harmony = [n for n in melodic_material if 36 <= n.pitch < 55]  # C2-G3
    orchestral_notes['Cello'] = assign_to_orchestra(low_harmony, 'Cello', 'Cello', ORCHESTRA['Cello'])
    orchestral_notes['Bassoon 1'] = assign_to_orchestra(low_harmony, 'Bassoon 1', 'Bassoon 1', ORCHESTRA['Bassoon 1'])
    print(f"\n Low harmony (C2-G3): {len(low_harmony)} notes")
    print(f"   -> Cello: {len(orchestral_notes['Cello'])} notes")
    print(f"   -> Bassoon 1: {len(orchestral_notes['Bassoon 1'])} notes")

    # --- Bass line ---
    print(f"\n Bass line: {len(bass_notes)} notes")
    orchestral_notes['Contrabass'] = assign_to_orchestra(bass_notes, 'Contrabass', 'Contrabass', ORCHESTRA['Contrabass'])
    orchestral_notes['Cello'] += assign_to_orchestra(bass_notes, 'Cello_bass', 'Cello', ORCHESTRA['Cello'])
    orchestral_notes['Bassoon 2'] = assign_to_orchestra(bass_notes, 'Bassoon 2', 'Bassoon 2', ORCHESTRA['Bassoon 2'])
    print(f"   -> Contrabass: {len(orchestral_notes['Contrabass'])} notes")

    # --- Climax reinforcement (full brass for high-energy sections) ---
    # Detect climax section from analysis: 131-176s, C major
    climax_notes = [n for n in melodic_material if 131.0 <= n.start <= 176.0]
    if climax_notes:
        orchestral_notes['Trumpet Bb 1'] = assign_to_orchestra(climax_notes, 'Trumpet 1', 'Trumpet Bb 1', ORCHESTRA['Trumpet Bb 1'])
        orchestral_notes['Trombone 1'] = assign_to_orchestra(climax_notes, 'Trombone 1', 'Trombone 1', ORCHESTRA['Trombone 1'])
        orchestral_notes['Trombone 2'] = assign_to_orchestra(climax_notes, 'Trombone 2', 'Trombone 2', ORCHESTRA['Trombone 2'])
        orchestral_notes['Tuba'] = assign_to_orchestra([n for n in bass_notes if 131.0 <= n.start <= 176.0], 'Tuba', 'Tuba', ORCHESTRA['Tuba'])
        print(f"\n Climax brass (131-176s): {len(climax_notes)} melodic notes")
        print(f"   -> Trumpet 1: {len(orchestral_notes['Trumpet Bb 1'])} notes")
        print(f"   -> Trombone 1: {len(orchestral_notes['Trombone 1'])} notes")

    # --- Percussion ---
    timpani_notes = []
    for d in drum_notes:
        # Map drum onsets to timpani pitches based on intensity
        intensity = d.velocity / 127.0
        if intensity > 0.5:
            timp_pitch = 43 + int(intensity * 10)  # G2-D3 range
        else:
            timp_pitch = 38  # D2 soft hit
        timpani_notes.append(pretty_midi.Note(
            velocity=min(d.velocity, 100),
            pitch=timp_pitch,
            start=d.start,
            end=min(d.end, d.start + 0.5)  # timpani rolls max 0.5s
        ))
    orchestral_notes['Timpani'] = timpani_notes
    print(f"\n Percussion: {len(timpani_notes)} timpani hits")

    # --- Harp for color (pentatonic arpeggios) ---
    # Add harp flourishes at section boundaries
    section_times = [0, 13, 48, 91, 113, 131, 176, 185]
    d_minor_pentatonic = [62, 64, 65, 67, 69, 71, 74, 76]  # D, E, F, G, A, B, D, E
    harp_notes = []
    for st in section_times:
        for i, p in enumerate(d_minor_pentatonic):
            harp_notes.append(pretty_midi.Note(
                velocity=50, pitch=p, start=st + i * 0.08, end=st + i * 0.08 + 0.5
            ))
    orchestral_notes['Harp'] = harp_notes
    print(f" Harp: {len(harp_notes)} color notes at section boundaries")

    # ========================================
    # Create orchestral MIDI
    # ========================================
    orch_midi = pretty_midi.PrettyMIDI(initial_tempo=TEMPO)

    # Order matters for score display
    score_order = [
        'Flute 1', 'Flute 2', 'Oboe 1', 'Oboe 2',
        'Clarinet Bb 1', 'Clarinet Bb 2',
        'Bassoon 1', 'Bassoon 2',
        'Horn in F 1', 'Horn in F 2', 'Horn in F 3', 'Horn in F 4',
        'Trumpet Bb 1', 'Trumpet Bb 2',
        'Trombone 1', 'Trombone 2', 'Tuba',
        'Timpani', 'Cymbals',
        'Harp', 'Celesta',
        'Violin I', 'Violin II', 'Viola', 'Cello', 'Contrabass',
    ]

    for name in score_order:
        notes = orchestral_notes.get(name, [])
        if notes:
            info = ORCHESTRA[name]
            program = info['program']
            channel = info.get('channel', None)

            instrument = pretty_midi.Instrument(
                program=program,
                name=name,
                is_drum=(channel == 9)
            )
            instrument.notes = notes
            orch_midi.instruments.append(instrument)

    orch_midi.write(OUTPUT_MIDI)
    print(f"\n{'='*60}")
    print(f"Orchestral MIDI saved: {OUTPUT_MIDI}")
    print(f"Instruments: {len(orch_midi.instruments)}")
    total = sum(len(inst.notes) for inst in orch_midi.instruments)
    print(f"Total notes: {total}")
    print(f"Tempo: {TEMPO} BPM")
    print(f"Key: {KEY}")

    return orch_midi

# ============================================
# Main
# ============================================
def main():
    print("=" * 60)
    print("Orchestral Arrangement: 千秋岁")
    print(f"Key: D minor | Tempo: {TEMPO} BPM")
    print("=" * 60)

    midi_data = pretty_midi.PrettyMIDI(INPUT_MIDI)
    print(f"\nLoaded MIDI with {len(midi_data.instruments)} tracks")

    orch_midi = orchestrate(midi_data)

    if orch_midi:
        print(f"\nDone! Orchestral MIDI ready at:")
        print(f"  {OUTPUT_MIDI}")

if __name__ == '__main__':
    main()
