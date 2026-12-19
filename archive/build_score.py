"""
Simplest possible MIDI -> MusicXML using music21's built-in converter
"""
from music21 import converter, key, meter, tempo

INPUT_MIDI = r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\千秋岁_orchestral.mid"
OUTPUT_XML = r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\score\千秋岁_score.xml"

print("Loading MIDI via music21 converter...")
score = converter.parse(INPUT_MIDI)

score.metadata.title = '千秋岁'
score.metadata.composer = '塞壬唱片-MSR / Erik Couttolenc / VISION SOUND'

# Add key and time signature to each part
for p in score.parts:
    p.insert(0, key.Key('d'))
    p.insert(0, meter.TimeSignature('4/4'))
    p.insert(0, tempo.MetronomeMark(number=141))

print(f"Parts: {len(score.parts)}")
for p in score.parts:
    print(f"  {p.partName}")

print(f"Writing MusicXML...")
score.write('musicxml', fp=OUTPUT_XML)
print(f"Done: {OUTPUT_XML}")
