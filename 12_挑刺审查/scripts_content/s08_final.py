# -*- coding: utf-8 -*-
import json, collections
from pathlib import Path
import numpy as np
ROOT = Path(r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral")
OUT = ROOT / "12_挑刺审查/scripts_content/data"
E8 = 0.21506; BAR0 = 0.48332; BAR = 12 * E8; N_SLOT = 864
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
def nname(m): return f"{PCN[int(m)%12]}{int(m)//12-1}"
v5 = json.loads((OUT / "v5_notes.json").read_text(encoding="utf-8")); notes = v5["notes"]
PARTS = ['1 Lead Melody', '2 Strings', '3 Piano', '4 Guitar', '5 Banjo Pluck', '6 Bass', '7 Drums']; PITCHED = PARTS[:6]
nh = collections.defaultdict(list)
for n in notes:
    if "stop" in n["tie"]: continue
    nh[n["part"]].append(n)

# 1) expected drum union vs XML noteheads
m07 = json.loads((OUT / "midi07_tracks.json").read_text(encoding="utf-8"))
mus = json.loads((OUT / "muscriptor_tracks.json").read_text(encoding="utf-8"))
fill = json.loads((ROOT / "10_总谱工程/scripts/hat_fill_slots.json").read_text(encoding="utf-8"))["hat_fill_slots"]
def qidx(t): return int(round((t - BAR0) / E8))
det_d = [(max(0, qidx(n[0])), int(n[2])) for i in m07 if i["drum"] for n in i["notes"]]
mus_d = [(qidx(n[0]), int(n[2])) for i in mus if i["drum"] for n in i["notes"]]
HIGH = {38, 40, 39, 37, 42, 44, 46, 49, 51, 52, 53, 54, 55, 56, 57, 59}
ds = set(det_d) | set(mus_d)
for s in fill:
    if int(s) // 12 >= 5: ds.add((int(s), 42))
ds = {(s, p) for (s, p) in ds if not (s // 12 <= 4 and p in HIGH)}
DRUM_MAP = {36: 'F4', 35: 'F4', 38: 'C5', 40: 'C5', 39: 'C5', 37: 'E4', 45: 'D5', 47: 'E5', 48: 'E5', 50: 'D5', 43: 'D5', 41: 'E4', 42: 'G5', 44: 'G5', 46: 'G5', 49: 'A5', 57: 'A5', 51: 'F5', 59: 'F5', 53: 'F5', 52: 'A5', 54: 'B5', 55: 'B5', 56: 'B5'}
by_slot = collections.defaultdict(set)
for s, p in ds: by_slot[s].add(DRUM_MAP.get(p, 'C5'))
collapsed = sum(len(v) for v in by_slot.values())
print("drum union hits=%d ; unique slots=%d ; expanded to distinct display-pitch notes=%d ; XML noteheads=%d" % (len(ds), len(by_slot), collapsed, len(nh["7 Drums"])))
lost = collections.Counter()
for s, ps in collections.defaultdict(set, {k: set() for k in []}).items(): pass
slot_keys = collections.defaultdict(set)
for s, p in ds: slot_keys[s].add(p)
for s, ks in slot_keys.items():
    dm = collections.Counter(DRUM_MAP.get(p, 'C5') for p in ks)
    for d, c in dm.items():
        if c > 1: lost[d] += c - 1
print("  lost by display-pitch collision:", dict(lost), "sum", sum(lost.values()))
print("  keys in 07 dettato drums:", dict(sorted(collections.Counter(p for _, p in det_d).items())))
print("  keys in muscriptor drums:", dict(sorted(collections.Counter(p for _, p in mus_d).items())))

# 2) dettato string ensemble in A vs score Strings
det = json.loads((OUT / "dettato_tracks.json").read_text(encoding="utf-8"))
for t in det:
    if t["name"] == "string ensemble":
        a_notes = [(int(round((n[0] - BAR0) / E8)), int(n[2])) for n in t["notes"] if 5 <= int((n[0] - BAR0) // BAR) <= 18]
        print("\ndettato string ensemble notes in A (slot, pitch):", sorted(a_notes))
print("score Strings in A (bar, pos, pitch):", [(n["bar"], int(round(n["pos_e8"])), n["midi"]) for n in sorted(nh["2 Strings"], key=lambda n: n["t0"]) if 5 <= n["bar"] <= 18])

# 3) melody leaps >=9
mel = sorted(nh["1 Lead Melody"], key=lambda n: n["t0"])
print("\nmelody leaps >=9 semitones:")
for i in range(len(mel)):
    a = mel[i]
    if i + 1 < len(mel):
        b = mel[i + 1]
        d = b["midi"] - a["midi"]
        if abs(d) >= 9:
            print("  bar %2d pos %2d %s -> bar %2d pos %2d %s : %+d" % (a["bar"], int(round(a["pos_e8"])), nname(a["midi"]), b["bar"], int(round(b["pos_e8"])), nname(b["midi"]), d))
# melody phrases (gaps >= 1 beat)
print("melody rest gaps >=3 slots (from earlier): count 17")

# 4) part ranges & extremes
print("\npart range details:")
for part in PITCHED:
    ns = [n for n in nh[part] if n["midi"] is not None]
    ms = np.array([n["midi"] for n in ns])
    print("  %-16s min %s(%d) max %s(%d) | <48: %d | >84: %d | p5-p95 %d-%d" % (part, nname(ms.min()), ms.min(), nname(ms.max()), ms.max(), int((ms < 48).sum()), int((ms > 84).sum()), int(np.percentile(ms, 5)), int(np.percentile(ms, 95))))
# 5) melody doubling by other parts at onset (unison same pitch, any overlap at onset slot)
sounding = {}
for part in PITCHED:
    by_midi = collections.defaultdict(list)
    for n in notes:
        if n["part"] == part: by_midi[n["midi"]].append((n["t0"], n["t1"]))
    iv = []
    for m, segs in by_midi.items():
        segs.sort(); cur = None
        for a, b in segs:
            if cur and a <= cur[1] + 0.02: cur[1] = max(cur[1], b)
            else:
                if cur: iv.append((cur[0], cur[1], m))
                cur = [a, b]
        if cur: iv.append((cur[0], cur[1], m))
    sounding[part] = iv
cnt = collections.Counter()
for n in mel:
    t = n["t0"] + 0.05; p = n["midi"]
    for q in PITCHED[1:]:
        if any(a <= t < b and m == p for a, b, m in sounding[q]): cnt[q + ":unison"] += 1
        elif any(a <= t < b and abs(m - p) in (12, 0) for a, b, m in sounding[q]): cnt[q + ":octave"] += 1
        elif any(a <= t < b and m % 12 == p % 12 for a, b, m in sounding[q]): cnt[q + ":pc"] += 1
print("\nmelody onset doubling counts (of 127):", dict(cnt))
# 6) 07 track counts vs XML
m07c = {i["name"]: len(i["notes"]) for i in m07 if not i["drum"]}; xc = {p: len(nh[p]) for p in PITCHED}
print("\n07 MIDI pitched note counts:", m07c); print("v5 XML noteheads:", xc)
