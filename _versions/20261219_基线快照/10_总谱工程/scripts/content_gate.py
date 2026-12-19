"""Step 3 (first half): content checks on v2 score + low-confidence melody review against the 3rd source.

Reads: 10_总谱工程/千秋岁_总谱_v2.musicxml, 07_成品/分析数据.json, 08_工具调试/muscriptor_condA_full.mid
Writes: 10_总谱工程/内容校核报告.md
"""
import sys, json, collections
from pathlib import Path

sys.path.insert(0, r"D:\transcribe_work\pkgs")
import pretty_midi
from music21 import converter, note, chord, stream

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "10_总谱工程"
DATA = json.loads((ROOT / "07_成品" / "分析数据.json").read_text(encoding="utf-8"))
CONDA = ROOT / "08_工具调试" / "muscriptor_condA_full.mid"
E8, BAR0, N_BARS = 0.21506, 0.0532 + 2 * 0.21506, 72
GMIN = {7, 9, 10, 0, 2, 3, 5}

def q(t):
    return int(round((t - BAR0) / E8))

# --- parse v2 score
sc = converter.parse(str(OUT / "千秋岁_总谱_v2.musicxml"))
L = ["# 内容校核报告（步骤 3 前半）", ""]
n_parts = len(sc.parts)
L.append(f"## 1. 结构完整性\n")
L.append(f"- 声部数：{n_parts}")
ok = True
part_pitch_stats = {}
all_events = []
for p in sc.parts:
    ms = p.getElementsByClass('Measure')
    bad = [i + 1 for i, m in enumerate(ms) if abs(float(m.duration.quarterLength) - 6.0) > 1e-6]
    # collect pitches with offsets (quarterLength offsets from part start)
    pitches = []
    for e in p.flatten().notes:
        off8 = int(round(float(e.offset) * 2))
        dur8 = int(round(float(e.quarterLength) * 2))
        if isinstance(e, note.Note):
            ps = [int(e.pitch.midi)]
        elif isinstance(e, chord.Chord):
            ps = [int(x.midi) for x in e.pitches]
        else:
            ps = []
        pitches.extend(ps)
        if ps:
            # tie continuations are not new attacks; exclude them from duplicate check
            is_tie_cont = (e.tie is not None and getattr(e.tie, 'type', None) in ('stop', 'continue'))
            all_events.append((p.partName, off8, dur8, tuple(sorted(ps)), is_tie_cont))
    part_pitch_stats[p.partName] = (len(pitches), min(pitches) if pitches else None,
                                    max(pitches) if pitches else None, len(ms), bad)
    if len(ms) != 72 or bad:
        ok = False
    L.append(f"- {p.partName}: 小节 {len(ms)}，异常小节 {bad[:3] if bad else '无'}，音数 {len(pitches)}，音域 {min(pitches) if pitches else '-'}–{max(pitches) if pitches else '-'}")
L.append(f"- 结论：{'PASS' if ok else 'FAIL'}")

# --- cross-part dup check on v2 pitched notes (after flattening; ignore tie fragments by (part,slot,pitch))
sets = collections.defaultdict(set)
for pname, off8, dur8, ps, is_tie_cont in all_events:
    if pname == "7 Drums" or is_tie_cont:
        continue
    for x in ps:
        sets[pname].add((off8, x))
names = [n for n in sets]
dups = []
for i, a in enumerate(names):
    for b in names[i + 1:]:
        inter = sets[a] & sets[b]
        if inter:
            dups.append((a, b, len(inter)))
L.append("\n## 2. 跨声部同槽同音重复（v2 去重后应只剩八度叠奏）\n")
L.append(f"- 同槽同音重复对：{dups if dups else '无'}")

# --- range check
RANGES = {"1 Lead Melody": (60, 96), "2 Strings": (36, 96), "3 Piano": (21, 108),
          "4 Guitar": (40, 84), "5 Banjo Pluck": (46, 86), "6 Bass": (28, 55)}
bad_range = []
for pname, (lo, hi) in RANGES.items():
    if pname in part_pitch_stats:
        n, mn, mx, _, _ = part_pitch_stats[pname]
        if mn is not None and (mn < lo or mx > hi):
            bad_range.append((pname, mn, mx, lo, hi))
L.append("\n## 3. 音域\n")
L.append(f"- 越界声部：{bad_range if bad_range else '无（全部在可演奏范围内）'}")

# --- melody checks
mel = DATA["melody"]
n_mel = len(mel)
in_key = sum(1 for m in mel if m["pitch"] % 12 in GMIN)
strong = [m for m in mel if m["pos"] % 3 == 0]
beat_ch = DATA["beat_chords"]
def chord_pcs(b):
    lab = beat_ch[b]["detected"].rstrip("?")
    root = lab[:2] if lab[1:2] == "#" else lab[:1]
    r = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"].index(root)
    q = lab[len(root):]
    iv = {"": [0, 4, 7], "m": [0, 3, 7], "5": [0, 7], "7": [0, 4, 7, 10], "m7": [0, 3, 7, 10]}.get(q, [0, 4, 7])
    return {(r + i) % 12 for i in iv}
ct = sum(1 for m in strong if m["pitch"] % 12 in chord_pcs(m["slot"] // 3))
L.append("\n## 4. 旋律\n")
L.append(f"- 音符数 {n_mel}，G 小调音阶内 {in_key}/{n_mel} = {in_key/n_mel:.1%}")
L.append(f"- 强拍起音（拍头 pos 0/3/6/9）{len(strong)} 个，其中和弦音 {ct}/{len(strong)} = {ct/max(len(strong),1):.1%}")
L.append(f"- 置信度：{dict(collections.Counter(m['conf'] for m in mel))}")

# --- chord chart checks
ch = beat_ch["beat_chords"] if isinstance(beat_ch, dict) else beat_ch
n_star = sum(1 for c in ch if "*" in c["display"])
n_q = sum(1 for c in ch if c["display"].endswith("?"))
n_detect5 = sum(1 for c in ch if c["detected"].rstrip("?").endswith("5"))
change_beats = sum(1 for i in range(1, len(ch)) if ch[i]["display"] != ch[i - 1]["display"])
root_match = sum(1 for c, bd in zip(ch, DATA["bass_decision"]) if c["root_pc"] == bd[0])
qual = collections.Counter(c["detected"].rstrip("?").replace("*", "") for c in ch)
L.append("\n## 5. 和弦表\n")
L.append(f"- 288 拍中：检测为五度（缺三音、按调性补全、标 `*`）{n_star} 拍；无低音证据（标 `?`）{n_q} 拍；逐拍换和弦 {change_beats} 次")
L.append(f"- 检测标签分布前 10：{qual.most_common(10)}")
L.append(f"- 根音与贝斯裁决一致率：{root_match}/288")

# --- low-confidence melody vs cond-A third source
pm = pretty_midi.PrettyMIDI(str(CONDA))
cnotes = []
for i in pm.instruments:
    if i.is_drum:
        continue
    for n in i.notes:
        cnotes.append((q(n.start), int(n.pitch)))
cset = set(cnotes)
c_by_slot = collections.defaultdict(set)
for s, p in cset:
    c_by_slot[s].add(p)
low = [m for m in mel if m["conf"] == "L"]
sup_same = sup_pc = 0
rows = []
for m in low:
    s, p = m["slot"], m["pitch"]
    same = any((s + d, p) in cset for d in (-1, 0, 1))
    pcs = any((p % 12) in {x % 12 for x in c_by_slot.get(s + d, set())} for d in (-1, 0, 1))
    sup_same += same; sup_pc += pcs
    alt = c_by_slot.get(s, set())
    rows.append((m["bar"], m["pos"], p, m["src"], same, pcs, sorted(alt)))
L.append("\n## 6. 低置信旋律（37 个）用第三来源复核\n")
L.append(f"- 第三来源 = `08_工具调试/muscriptor_condA_full.mid`（带乐器条件的 MuScriptor 全曲版，独立于 07 用到的基线版）")
L.append(f"- 同槽±1 八分内同音高：{sup_same}/{len(low)}；同音级（任意八度）：{sup_pc}/{len(low)}")
L.append("")
L.append("| 小节 | 位置 | 07 旋律音 | 07 来源 | condA 同槽音 | 判定 |")
L.append("|---|---|---|---|---|---|")
for b, pos, p, src, same, pcs, alt in rows:
    nm = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"][p % 12] + str(p // 12 - 1)
    an = ", ".join(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"][x % 12] + str(x // 12 - 1) for x in alt) or "—"
    verdict = "支持(同音)" if same else ("支持(同音级)" if pcs else "无第三来源支持→保留待定")
    L.append(f"| {b:02d} | {pos} | {nm} | {src} | {an} | {verdict} |")
(OUT / "内容校核报告.md").write_text("\n".join(L), encoding="utf-8")
print("wrote", OUT / "内容校核报告.md")
print("low-conf:", len(low), "supported same:", sup_same, "pc:", sup_pc)
print("structure ok:", ok, "dups:", dups, "bad_range:", bad_range)
