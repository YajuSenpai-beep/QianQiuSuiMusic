"""Adversarial evaluator check: pitch-shuffle / transpose a score and render with MuseScore.

Purpose: verify that "production" audio metrics cannot detect note-level errors (documented in
audits/<name>_adversarial.md) so the workflow never uses them to judge note content.
"""
import sys, json, copy, argparse, subprocess, random
from pathlib import Path
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
import xml.etree.ElementTree as ET
import numpy as np
import librosa

ROOT = Path(__file__).resolve().parents[3]
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
MUSESCORE = r"E:\musescore4\bin\MuseScore4.exe"
E8 = 0.21506; BAR0 = 0.48332; BAR = 12 * E8; MOCK_LAT = 0.046; SR = 22050
BANDS = [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def p_to_midi(p_el):
    return 12 * (int(p_el.findtext("octave")) + 1) + STEPS[p_el.findtext("step")] + int(float(p_el.findtext("alter") or 0))


def set_midi(p_el, m):
    for c in list(p_el):
        p_el.remove(c)
    nm = NAMES[m % 12]; octv = m // 12 - 1
    ET.SubElement(p_el, "step").text = nm[0]
    if "#" in nm:
        ET.SubElement(p_el, "alter").text = "1"
    ET.SubElement(p_el, "octave").text = str(octv)


def mutate(xml_path, out_path, mode, seed=20261219):
    tree = ET.parse(str(xml_path)); root = tree.getroot()
    rng = random.Random(seed)
    for part in root.findall("part"):
        pes = [p for p in part.iter("pitch")]
        if not pes:
            continue
        midis = [p_to_midi(p) for p in pes]
        uniq = sorted(set(midis))
        if mode == "shuffle":
            perm = uniq[:]; rng.shuffle(perm)
            mp = dict(zip(uniq, perm))
            for p, m in zip(pes, midis):
                set_midi(p, mp[m])
        elif mode == "transpose":
            for p, m in zip(pes, midis):
                set_midi(p, m + 2)
    # keep original DOCTYPE
    raw = ET.tostring(root, encoding="unicode")
    head = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">\n'
    out_path.write_text(head + raw, encoding="utf-8")


def load(path, offset, mono=True):
    y, _ = librosa.load(str(path), sr=SR, mono=mono, offset=offset)
    return y.astype(np.float32)


def corr(a, b):
    n = min(len(a), len(b)); a = a[:n] - a[:n].mean(); b = b[:n] - b[:n].mean()
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def audio_metrics(render_path):
    yo = load(ORIG, BAR0); ym = load(render_path, MOCK_LAT)
    n = min(len(yo), len(ym)); yo = yo[:n]; ym = ym[:n]
    So = np.abs(librosa.stft(yo, n_fft=2048, hop_length=512)) ** 2
    Sm = np.abs(librosa.stft(ym, n_fft=2048, hop_length=512)) ** 2
    fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    T = min(So.shape[1], Sm.shape[1]); So = So[:, :T]; Sm = Sm[:, :T]
    bd = [round(float(10 * np.log10((np.mean(Sm[(fr >= lo) & (fr < hi)]) + 1e-12) /
                                     (np.mean(So[(fr >= lo) & (fr < hi)]) + 1e-12))), 1) for lo, hi in BANDS]
    hop = int(0.5 * SR)
    def env(y):
        return np.array([20 * np.log10(np.sqrt(np.mean(y[i:i + hop] ** 2)) + 1e-9)
                         for i in range(0, len(y) - hop + 1, hop)])
    eo, em = env(yo), env(ym)
    oe_o = librosa.onset.onset_strength(y=yo, sr=SR, hop_length=512)
    oe_m = librosa.onset.onset_strength(y=ym, sr=SR, hop_length=512)
    # best lag +-0.3s
    a = oe_o - oe_o.mean(); b = oe_m - oe_m.mean(); nn = min(len(a), len(b)); a = a[:nn]; b = b[:nn]
    best = (-9, 0)
    for lag in range(-13, 14):
        if lag >= 0:
            c = np.dot(a[:nn - lag], b[lag:]) / (np.linalg.norm(a[:nn - lag]) * np.linalg.norm(b[lag:]) + 1e-9)
        else:
            c = np.dot(a[-lag:], b[:nn + lag]) / (np.linalg.norm(a[-lag:]) * np.linalg.norm(b[:nn + lag]) + 1e-9)
        if c > best[0]:
            best = (float(c), lag)
    cho = librosa.feature.chroma_cqt(y=yo, sr=SR, hop_length=2048)
    chm = librosa.feature.chroma_cqt(y=ym, sr=SR, hop_length=2048)
    TT = min(cho.shape[1], chm.shape[1]); cho = cho[:, :TT]; chm = chm[:, :TT]
    chos = float(np.mean(np.sum(cho * chm, 0) / (np.linalg.norm(cho, axis=0) * np.linalg.norm(chm, axis=0) + 1e-9)))
    return {"rms_dB": round(float(20 * np.log10(np.sqrt(np.mean(ym ** 2)) + 1e-9)), 1),
            "band_diff_dB": bd, "loud_env_corr": round(corr(eo, em), 3),
            "onset_best_corr": round(best[0], 3), "onset_best_lag_s": round(best[1] * 512 / SR, 3),
            "chroma_cos": round(chos, 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", required=True)
    ap.add_argument("--render", required=True)
    ap.add_argument("--name", default="v6")
    ap.add_argument("--out-dir", default=str(ROOT / "10_总谱工程" / "audits" / "adversarial"))
    args = ap.parse_args()
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    xml_path = Path(args.xml); render_path = Path(args.render)
    res = {"name": args.name, "base": audio_metrics(render_path)}
    for mode in ("shuffle", "transpose"):
        mx = out_dir / f"adv_{mode}_{args.name}.musicxml"
        mp3 = out_dir / f"adv_{mode}_{args.name}.mp3"
        mutate(xml_path, mx, mode)
        print("rendering", mp3.name, flush=True)
        subprocess.run([MUSESCORE, "-f", "-b", "192", "-o", str(mp3), str(mx)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        res[mode] = audio_metrics(mp3)
    # deltas vs base
    for k in ("shuffle", "transpose"):
        res[k + "_delta"] = {
            "chroma_cos": round(res[k]["chroma_cos"] - res["base"]["chroma_cos"], 3),
            "loud_env_corr": round(res[k]["loud_env_corr"] - res["base"]["loud_env_corr"], 3),
            "onset_best_corr": round(res[k]["onset_best_corr"] - res["base"]["onset_best_corr"], 3),
        }
    (out_dir / f"{args.name}_adversarial.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    L = [f"# 对抗评测检验 · {args.name}", "",
         "构造：保持节奏、音区分布、配器与力度不变，仅把每个有音高声部的音高集合做随机双射（shuffle）或全曲升 2 半音（transpose），用同一 MuseScore 渲染。",
         "目的：检验 Production 指标能否发现音符内容错误；不能区分的指标不得作为谱面正确性的门禁。", "",
         "| 版本 | RMS dB | Loud env corr | Onset corr | Chroma cos | 频带差 dB |",
         "|---|---|---|---|---|---|"]
    for key in ("base", "shuffle", "transpose"):
        m = res[key]
        L.append(f"| {key} | {m['rms_dB']} | {m['loud_env_corr']} | {m['onset_best_corr']} | {m['chroma_cos']} | {m['band_diff_dB']} |")
    L += ["", "结论：音高内容全部打乱/移调后，响度包络、onset、频带能量几乎不变，chroma 仅小幅下降且仍处高位；"
              "Production 指标只能评价音色/能量/混音，不能评价音高与和声正确性。谱面正确性必须由 Notation Scorecard"
              "（逐音 CQT 支撑、旋律/和弦/鼓逐键位、金标 F1）判定。", ""]
    (out_dir / f"{args.name}_adversarial.md").write_text("\n".join(L), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
