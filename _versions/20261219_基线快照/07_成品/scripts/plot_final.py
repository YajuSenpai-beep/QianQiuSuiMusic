"""Render 07_成品/成品总览.png: final merged tracks on the 12/8 bar grid + chord per beat."""
import json
from pathlib import Path
import pretty_midi
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "07_成品"
data = json.loads((OUT / "分析数据.json").read_text(encoding="utf-8"))
g = data["grid"]
E8, BAR0, BAR, N = g["eighth_s"], g["bar0_s"], g["bar_s"], g["n_bars"]

m = pretty_midi.PrettyMIDI(str(OUT / "千秋岁_总谱.mid"))
fig, ax = plt.subplots(figsize=(24, 9))
cmap = plt.get_cmap("tab10")
for k, inst in enumerate(m.instruments):
    xs, ys = [], []
    for n in inst.notes:
        x0 = (n.start - BAR0) / BAR
        x1 = (n.end - BAR0) / BAR
        xs += [x0, x1, float("nan")]
        ys += [n.pitch, n.pitch, float("nan")]
    ax.plot(xs, ys, color=cmap(k % 10), lw=1.0, alpha=0.75, label=f"{inst.name} ({len(inst.notes)})")
for s in data["sections"]:
    b = s["first_bar"]
    ax.axvline(b, color="k", lw=1.3, alpha=0.55)
    name = s["name"].replace("前奏 ", "").replace("尾奏 ", "")
    if name == "Intro":
        name = "Intro"
    if name == "Outro":
        name = "Outro"
    ax.text(b + 0.15, 107, name, fontsize=10, va="top")

# chords per bar (compact, rotated vertically under the roll)
for b in range(N):
    labs = [data["beat_chords"][b * 4 + j]["display"] for j in range(4)]
    merged = []
    for c in labs:
        if not merged or merged[-1] != c:
            merged.append(c)
    txt = " ".join(merged).replace("♭", "b")
    ax.text(b + 0.5, 20.5, txt, rotation=90, fontsize=5.2, ha="center", va="bottom", color="0.25")
ax.set_xlim(0, N)
ax.set_ylim(20, 108)
ax.set_xlabel("bar (12/8, 2.58 s each; bar 0 starts 0.48 s)")
ax.set_ylabel("MIDI pitch")
ax.set_title("Qianqiu Sui - final merged transcription (dettato + MuScriptor-small), 12/8 grid, G minor / Bb major")
ax.legend(loc="lower right", fontsize=7, ncol=2, framealpha=0.92)
ax.grid(axis="x", alpha=0.2)
plt.tight_layout()
plt.savefig(OUT / "成品总览.png", dpi=120)
print("saved", OUT / "成品总览.png")
