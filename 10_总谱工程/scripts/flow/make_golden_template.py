"""Generate a beat-level golden-annotation template (A bars 9-16, E bars 52-59) from a score + original CQT."""
import sys, argparse, json, collections
from pathlib import Path
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
import numpy as np, librosa
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
E8 = 0.21506; BAR0 = 0.48332; BAR = 12 * E8; SR = 22050
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

def parse_notes(xml):
    root = ET.parse(str(xml)).getroot()
    meta = {}
    for sp in root.find("part-list").findall("score-part"):
        meta[sp.get("id")] = sp.findtext("part-name")
    out = []
    for part in root.findall("part"):
        pn = meta.get(part.get("id"), "")
        div = 1; bar = 0
        for meas in part.findall("measure"):
            cur = 0.0; last = 0.0
            for el in meas:
                if el.tag == "attributes":
                    d = el.findtext("divisions")
                    if d: div = int(d)
                elif el.tag == "backup": cur -= float(el.findtext("duration") or 0)
                elif el.tag == "forward": cur += float(el.findtext("duration") or 0)
                elif el.tag == "note":
                    ch = el.find("chord") is not None
                    rest = el.find("rest") is not None
                    dur = float(el.findtext("duration") or 0)
                    onset = last if ch else cur
                    if not ch:
                        last = cur; cur += dur
                    if rest: continue
                    pe = el.find("pitch"); ue = el.find("unpitched")
                    midi = None; key = None
                    if pe is not None:
                        midi = 12 * (int(pe.findtext("octave")) + 1) + STEPS[pe.findtext("step")] + int(float(pe.findtext("alter") or 0))
                    elif ue is not None:
                        ie = el.find("instrument")
                        key = ie.get("id") if ie is not None else None
                        # map instrument id to midi-unpitched from part-list
                        for mi in root.find("part-list").iter("midi-instrument"):
                            if mi.get("id") == key:
                                mu = mi.findtext("midi-unpitched")
                                key = int(mu) - 1 if mu else None
                                break
                    ties = [t.get("type") for t in el.findall("tie")]
                    out.append({"part": pn, "bar": bar, "onset_ql": onset / div, "dur_ql": dur / div,
                                "midi": midi, "drum_key": key, "attack": "stop" not in ties})
            bar += 1
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", required=True)
    ap.add_argument("--out", default=str(ROOT / "10_总谱工程" / "audits" / "golden_template_v6.md"))
    args = ap.parse_args()
    notes = parse_notes(args.xml)
    y, _ = librosa.load(str(ORIG), sr=SR, mono=True)
    C = np.abs(librosa.cqt(y, sr=SR, hop_length=512, fmin=librosa.note_to_hz("C1"), n_bins=96, bins_per_octave=12))
    fps = SR / 512
    def orig_chroma(slot0, nslots):
        i0 = int(round((BAR0 + slot0 * E8) * fps)); i1 = int(round((BAR0 + (slot0 + nslots) * E8) * fps))
        v = (C[:, i0:i1] ** 2).mean(1)
        ch = np.zeros(12)
        for k in range(36, 84): ch[k % 12] += v[k]
        return ch
    L = ["# 金标标注模板（试点段 A 9–16 / E 52–59）v6", "",
         "请按拍试听并用修正列填写：旋律音、和弦根音/性质、鼓 kick/snare/hat 槽。空白=同意当前谱面。",
         "时间 = 原曲时间（秒）；`当前谱面` 来自 v6；`原曲 CQT top3` 仅作参考证据。", "",
         "| 小节.拍 | 时间 s | 原曲中频 top3 | 谱面和弦音级 | 当前旋律 | 当前低音 | 当前鼓键 | 用户修正（和弦/旋律/鼓） |",
         "|---|---|---|---|---|---|---|---|"]
    for a, z in [(9, 16), (52, 59)]:
        for bar in range(a, z + 1):
            for bi in range(4):
                slot0 = bar * 12 + bi * 3
                ch = orig_chroma(slot0, 3)
                top3 = [PCN[i] for i in np.argsort(ch)[::-1][:3]]
                # score notes overlapping these 3 slots
                s0, s1 = slot0, slot0 + 3
                pcw = collections.Counter(); mel = []; bass = []; dr = []
                for n in notes:
                    if n["part"].startswith("7 "):
                        if n["bar"] == bar and n["onset_ql"] >= bi * 1.5 - 1e-6 and n["onset_ql"] < (bi + 1) * 1.5 - 1e-6:
                            if n["drum_key"] is not None: dr.append(str(n["drum_key"]))
                        continue
                    if n["midi"] is None: continue
                    g0 = n["bar"] * 12 + int(round(n["onset_ql"] * 2))
                    g1 = g0 + max(1, int(round(n["dur_ql"] * 2)))
                    ov = min(g1, s1) - max(g0, s0)
                    if ov > 0:
                        pcw[n["midi"] % 12] += ov * (0.2 if not n["attack"] else 1)
                        if n["attack"] and "Lead" in n["part"]: mel.append(PCN[n["midi"] % 12] + str(n["midi"] // 12 - 1))
                        if n["attack"] and "Bass" in n["part"]: bass.append(PCN[n["midi"] % 12] + str(n["midi"] // 12 - 1))
                chs = "/".join(f"{PCN[i]}({w:.1f})" for i, w in pcw.most_common(4))
                t = BAR0 + slot0 * E8
                L.append(f"| {bar}.{bi+1} | {t:.2f} | {'/'.join(top3)} | {chs or '—'} | {','.join(mel) or '—'} | {','.join(bass) or '—'} | {','.join(sorted(set(dr), key=int)) or '—'} |  |")
    Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", args.out)

if __name__ == "__main__":
    main()
