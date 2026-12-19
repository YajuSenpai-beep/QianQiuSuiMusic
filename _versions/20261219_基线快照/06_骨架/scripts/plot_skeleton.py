"""Render 06_骨架/骨架总览.png: quantized piano roll on the bar grid + chord label per bar."""
import json
import sys
from pathlib import Path

sys.path.append(r"D:\Anaconda3\Lib\site-packages")  # pretty_midi / six live in the Anaconda env
import numpy as np
import pretty_midi
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "06_骨架"
g = json.loads((OUT / "grid.json").read_text(encoding="utf-8"))
E8, BAR0, BAR = g["eighth_s"], g["bar0_s"], g["bar_s"]
N = g["n_bars"]

# chord label per bar from the report table
chords = {}
for line in (OUT / "千秋岁_骨架报告.md").read_text(encoding="utf-8").splitlines():
    if line.startswith("| ") and line.split("|")[1].strip().isdigit():
        c = [x.strip() for x in line.strip("|").split("|")]
        if len(c) == 7:
            chords[int(c[0])] = c[6]

m = pretty_midi.PrettyMIDI(str(OUT / "千秋岁_量化草稿.mid"))
cmap = plt.get_cmap("tab10")
fig, ax = plt.subplots(figsize=(22, 8))
for k, inst in enumerate(m.instruments):
    xs, ys = [], []
    for n in inst.notes:
        x0 = (n.start - BAR0) / BAR
        x1 = (n.end - BAR0) / BAR
        xs += [x0, x1, np.nan]
        ys += [n.pitch, n.pitch, np.nan]
    lab = f"{inst.name} ({len(inst.notes)})"
    ax.plot(xs, ys, color=cmap(k % 10), lw=1.1, alpha=0.8, label=lab)
for s in g["sections_bars"]:
    b = s["first_bar"]
    ax.axvline(b, color="k", lw=1.2, alpha=0.5)
    ax.text(b + 0.15, 105, s["name"].replace("前奏 ","").replace("尾奏 ",""), fontsize=9, va="top")
for b in range(N):
    ax.text(b + 0.5, 21.5, chords.get(b, ""), rotation=90, fontsize=5.2, ha="center", va="bottom", color="0.25")
ax.set_xlim(0, N)
ax.set_ylim(20, 106)
ax.set_xlabel("bar (12/8, 2.58 s each; bar 0 starts 0.48 s)")
ax.set_ylabel("MIDI pitch")
ax.set_title("Qianqiu Sui - dettato draft quantized to 12/8 grid + detected chords (1=Bb / G minor)")
ax.legend(loc="lower right", fontsize=7, ncol=2, framealpha=0.9)
ax.grid(axis="x", alpha=0.2)
plt.tight_layout()
png = OUT / "骨架总览.png"
plt.savefig(png, dpi=120)
print("saved", png)
