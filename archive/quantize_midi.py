"""
MIDI quantization - snap notes to grid, merge fragments, remove noise
"""
import pretty_midi
import numpy as np

INPUT = r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁_basic_pitch.mid"
OUTPUT = r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\千秋岁_quantized.mid"

TEMPO = 141
BEAT_DUR = 60.0 / TEMPO           # seconds per quarter note
GRID = BEAT_DUR / 4               # 16th note grid
MIN_NOTE = BEAT_DUR / 2           # min note = 8th note (remove shorter)
MERGE_GAP = BEAT_DUR / 8          # gap smaller than this = merge notes

print(f"Tempo: {TEMPO} BPM")
print(f"Grid: 1/16 note = {GRID*1000:.1f}ms")
print(f"Min note: 1/8 = {MIN_NOTE*1000:.1f}ms")

# Load
midi = pretty_midi.PrettyMIDI(INPUT)
print(f"\nLoaded: {sum(len(i.notes) for i in midi.instruments)} notes")

# Collect all notes
all_notes = []
for inst in midi.instruments:
    all_notes.extend(inst.notes)

# Step 1: Snap to 16th-note grid
print("\nStep 1: Snapping to grid...")
for n in all_notes:
    n.start = round(n.start / GRID) * GRID
    n.end = round(n.end / GRID) * GRID

# Step 2: Sort by pitch, then time
all_notes.sort(key=lambda n: (n.pitch, n.start))

# Step 3: Merge adjacent notes of same pitch (gap < MERGE_GAP)
print("Step 2: Merging adjacent same-pitch notes...")
merged = []
for n in all_notes:
    if merged and merged[-1].pitch == n.pitch:
        prev = merged[-1]
        if n.start - prev.end <= MERGE_GAP:
            # Merge: extend previous note
            prev.end = max(prev.end, n.end)
            prev.velocity = max(prev.velocity, n.velocity)
            continue
    merged.append(n)

print(f"  After merge: {len(merged)} notes (was {len(all_notes)})")

# Step 4: Remove very short notes
print("Step 3: Removing short notes...")
filtered = [n for n in merged if n.end - n.start >= MIN_NOTE]
print(f"  After filtering: {len(filtered)} notes (removed {len(merged) - len(filtered)})")

# Step 5: Remove overlapping notes of same pitch (keep louder)
print("Step 4: Resolving overlaps...")
filtered.sort(key=lambda n: (n.pitch, n.start))
cleaned = []
for n in filtered:
    # Check overlap with previous same-pitch note
    if cleaned and cleaned[-1].pitch == n.pitch:
        prev = cleaned[-1]
        if n.start < prev.end:
            # Overlap: trim previous or skip current
            if n.velocity > prev.velocity:
                prev.end = n.start  # trim previous, keep current
            else:
                n.start = prev.end  # trim current start
                if n.end - n.start < MIN_NOTE:
                    continue  # too short after trim, drop it
    cleaned.append(n)

print(f"  After overlap resolution: {len(cleaned)} notes")

# Step 6: Quantize velocities to dynamic levels
for n in cleaned:
    v = n.velocity
    if v < 40: n.velocity = 40
    elif v < 65: n.velocity = 55
    elif v < 85: n.velocity = 75
    elif v < 105: n.velocity = 95
    else: n.velocity = 110

# Build output MIDI
out_midi = pretty_midi.PrettyMIDI(initial_tempo=TEMPO)
inst = pretty_midi.Instrument(program=0, name='Qianqiu Sui')
inst.notes = cleaned
out_midi.instruments.append(inst)
out_midi.write(OUTPUT)

# Stats
pitches = [n.pitch for n in cleaned]
print(f"\n{'='*50}")
print(f"Quantized MIDI: {OUTPUT}")
print(f"Notes: {len(cleaned)}")
print(f"Pitch range: {min(pitches)}-{max(pitches)}")
print(f"Duration: {max(n.end for n in cleaned):.1f}s")

# Duration distribution
durs = [n.end - n.start for n in cleaned]
dur_bins = {'16th': 0, '8th': 0, 'dotted 8th': 0, 'quarter': 0, 'half': 0, 'longer': 0}
for d in durs:
    q = d / BEAT_DUR
    if q < 0.35: dur_bins['16th'] += 1
    elif q < 0.7: dur_bins['8th'] += 1
    elif q < 0.9: dur_bins['dotted 8th'] += 1
    elif q < 1.6: dur_bins['quarter'] += 1
    elif q < 3.0: dur_bins['half'] += 1
    else: dur_bins['longer'] += 1

print("\nRhythm distribution:")
for k, v in dur_bins.items():
    pct = v / len(cleaned) * 100
    bar = '█' * int(pct / 2)
    print(f"  {k:>12s}: {v:4d} ({pct:5.1f}%) {bar}")
