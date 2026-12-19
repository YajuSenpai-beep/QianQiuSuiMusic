"""Gate/lint checks on 07_成品 artifacts (our own post-processing layer).

Exit code 0 = all checks pass; 1 = at least one failure.  Run with any Python that has pretty_midi
(Anaconda python is fine).
"""
import json
import re
import sys
from pathlib import Path

import pretty_midi

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "07_成品"
fails, warns = [], []

def check(cond, msg):
    if cond:
        print("  ok  ", msg)
    else:
        fails.append(msg)
        print("  FAIL", msg)

print("== files")
for f in ["千秋岁_总谱.mid", "千秋岁_主旋律.mid", "千秋岁_和弦参考.mid", "lead_sheet.musicxml",
          "千秋岁_简谱和弦谱.html", "千秋岁_简谱和弦谱.md", "分析数据.json", "成品说明.md", "成品总览.png"]:
    check((OUT / f).exists() and (OUT / f).stat().st_size > 0, f"exists: {f}")

print("== 分析数据.json")
data = json.loads((OUT / "分析数据.json").read_text(encoding="utf-8"))
check(len(data["beat_chords"]) == 288, "288 beat_chords")
check(len(data["bass_decision"]) == 288, "288 bass_decision")
mel = data["melody"]
check(all(0 <= m["slot"] < 864 and m["dur8"] >= 1 and 0 <= m["pitch"] <= 127 for m in mel),
      "melody slots/durations/pitches in range")
# strict monophonic check
ov = [i for i in range(len(mel) - 1) if mel[i]["slot"] + mel[i]["dur8"] > mel[i + 1]["slot"]]
check(len(ov) == 0, f"melody strict non-overlap (violations={len(ov)})")
scale = {7, 9, 10, 0, 2, 3, 5}
in_scale = sum(1 for m in mel if m["pitch"] % 12 in scale) / max(len(mel), 1)
check(in_scale > 0.9, f"melody in G-minor scale ratio {in_scale:.2%}")
chars = "".join(m["conf"] for m in mel)
check(set(chars) <= {"H", "M", "L"}, "melody confidence codes")

print("== MIDI")
for fn, tempo in [("千秋岁_总谱.mid", 139.5), ("千秋岁_主旋律.mid", 139.5), ("千秋岁_和弦参考.mid", 139.5)]:
    pm = pretty_midi.PrettyMIDI(str(OUT / fn))
    t = list(pm.get_tempo_changes()[1])
    check(abs(t[0] - tempo) < 0.2, f"{fn} tempo {t[0]:.1f}")
    ts = [(x.numerator, x.denominator) for x in pm.time_signature_changes]
    check((12, 8) in ts, f"{fn} time signature 12/8 {ts}")
    bad = 0
    for i in pm.instruments:
        for n in i.notes:
            if not (0 <= n.pitch <= 127 and n.end > n.start and n.start >= 0 and n.end <= 186.35):
                bad += 1
    check(bad == 0, f"{fn} note validity (bad={bad})")
pm = pretty_midi.PrettyMIDI(str(OUT / "千秋岁_总谱.mid"))
counts = {i.name.replace(" ", "_"): len(i.notes) for i in pm.instruments}
tc = data["track_counts"]
check(counts.get("Lead_Melody") == tc["melody"], f"total score melody count == json ({counts.get('Lead_Melody')} vs {tc['melody']})")
check(counts.get("Bass") == tc["bass"], f"total score bass count == json ({counts.get('Bass')} vs {tc['bass']})")
check(counts.get("Drums") == tc["drums"], f"total score drums count == json")

print("== MusicXML (textual sanity)")
xml = (OUT / "lead_sheet.musicxml").read_text(encoding="utf-8")
check(xml.count("<measure ") >= 144, f"musicxml measure tags >= 144 ({xml.count('<measure ')})")
check("<fifths>-2</fifths>" in xml, "musicxml key signature -2 (G minor)")
check("<beats>12</beats>" in xml and "<beat-type>8</beat-type>" in xml, "musicxml 12/8 signature")

print("== HTML / Markdown")
html = (OUT / "千秋岁_简谱和弦谱.html").read_text(encoding="utf-8")
check("<script" not in html.lower(), "html has no <script> tags")
check(html.count("class='bar'") == 72, f"html has 72 bar boxes ({html.count(chr(39)+'bar'+chr(39))})")
check(html.count("<h2>") == 7, f"html has 7 section headers ({html.count('<h2>')})")
md = (OUT / "千秋岁_简谱和弦谱.md").read_text(encoding="utf-8")
rows = [l for l in md.splitlines() if l.startswith("| ") and re.match(r"\|\s*\d\d\s*\|", l)]
check(len(rows) == 72, f"markdown has 72 bar rows ({len(rows)})")
bad_cols = [r[:30] for r in rows if r.count("|") != 5]
check(len(bad_cols) == 0, f"markdown bar rows have 4 columns (bad={bad_cols[:3]})")

print()
print("RESULT:", "PASS" if not fails else f"FAIL ({len(fails)})")
sys.exit(0 if not fails else 1)
