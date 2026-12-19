"""P1 follow-up: list the notes where the current 07 score's part family disagrees with the
3-source majority vote (exp1 rows). Output: 11_流程结构实验/投票修正清单.md"""
import json, collections
from pathlib import Path
import pretty_midi

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "11_流程结构实验"
rows = json.loads((OUT / "exp1_family_vote.json").read_text(encoding="utf-8"))["rows"]

TRACK_FAM = {"Lead Melody": "lead", "Strings": "strings", "Piano": "keys", "Guitar": "guitar",
             "Banjo/Pluck": "pluck", "Bass": "bass", "Drums": "drums"}
pm = pretty_midi.PrettyMIDI(str(ROOT / "07_成品" / "千秋岁_总谱.mid"))
cur = []
for i in pm.instruments:
    if i.is_drum: continue
    for n in i.notes:
        cur.append((float(n.start), int(n.pitch), TRACK_FAM.get(i.name, i.name)))
cur_s = sorted(cur, key=lambda x: x[0])
ct = [x[0] for x in cur_s]

def find_cur(t, p, tol=0.06):
    import bisect
    lo = bisect.bisect_left(ct, t - tol); hi = bisect.bisect_right(ct, t + tol)
    for k in range(lo, hi):
        if cur_s[k][1] == p:
            return cur_s[k][2]
    return None

E8 = 0.21506; BAR0 = 0.0532 + 2 * E8
SECTIONS = [("前奏 Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43), ("D", 44, 50), ("E", 51, 67), ("尾奏 Outro", 68, 71)]
NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
def nn(p): return NAMES[p % 12] + str(p // 12 - 1)

mismatch = []
n_voted = n_match07 = n_agree = 0
for r in rows:
    if r["vote"] == "UNKNOWN": continue
    n_voted += 1
    cf = find_cur(r["t"], r["pitch"])
    if cf is None: continue
    n_match07 += 1
    if cf == r["vote"]: n_agree += 1
    else:
        models = [x for x in (r["det"], r["base"], r["condA"]) if x is not None]
        votes = collections.Counter(models)
        kind = "三源一致" if votes[r["vote"]] == 3 else "两票多数"
        slot = int(round((r["t"] - BAR0) / E8))
        mismatch.append(dict(bar=slot // 12, pos=slot % 12, pitch=r["pitch"], cur=cf, vote=r["vote"],
                             det=r["det"], base=r["base"], condA=r["condA"], kind=kind, t=r["t"]))

trans = collections.Counter((m["cur"], m["vote"]) for m in mismatch)
by_sec = collections.Counter()
for m in mismatch:
    for nm, a, b in SECTIONS:
        if a <= m["bar"] <= b:
            by_sec[nm] += 1; break

L = ["# 多源投票修正清单（P1）", ""]
L.append(f"- 表决可定家族（≥2 模型一致）的 dettato 音符：{n_voted} 个；其中在 07 总谱里能找到同槽同音音符的：{n_match07} 个")
L.append(f"- 07 现行轨道家族与多数表决一致：{n_agree}/{n_match07} = {n_agree/max(n_match07,1):.1%}")
L.append(f"- **不一致（候选修正）：{len(mismatch)} 个**")
L.append("")
L.append("## 家族迁移方向（现行 → 表决）")
for (a, b), v in trans.most_common(20):
    L.append(f"- {a} → {b}: {v}")
L.append("")
L.append("## 按段落")
for nm, a, b in SECTIONS:
    if by_sec.get(nm): L.append(f"- {nm}: {by_sec[nm]}")
L.append("")
L.append("## 明细（按小节排序，最多列出全部）")
L.append("")
L.append("| 小节 | 位置 | 音高 | 07 现行 | 投票结果 | 票型 | dettato | mus-base | mus-condA |")
L.append("|---|---|---|---|---|---|---|---|---|")
for m in sorted(mismatch, key=lambda x: (x["bar"], x["pos"])):
    L.append(f"| {m['bar']:02d} | {m['pos']} | {nn(m['pitch'])} | {m['cur']} | {m['vote']} | {m['kind']} | {m['det']} | {m['base']} | {m['condA']} |")
(OUT / "投票修正清单.md").write_text("\n".join(L), encoding="utf-8")
print("voted", n_voted, "match07", n_match07, "agree", n_agree, "mismatch", len(mismatch))
print("top transitions:", trans.most_common(8))
print("by section:", dict(by_sec))
