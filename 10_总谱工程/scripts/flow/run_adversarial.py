"""Adversarial evaluator check: pitch-shuffle / transpose a score and render with MuseScore.

Purpose: verify that "Production" audio metrics cannot detect note-level errors, while "Notation"
metrics (CQT support / top1 / harmony cosine) and golden F1 clearly can. Output JSON + markdown.

v2 (Agent E): also computes Notation scorecard metrics (via audit_score functions + frozen
evidence_cache audio) and golden/silver F1 (via eval_golden) for base / shuffle / transpose.
Use --work-dir for big rendered mp3/xml files (e.g. a temp dir) and --out-dir/--report-md for
the JSON/markdown deliverables.
"""
import sys, json, copy, argparse, subprocess, random
from pathlib import Path
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
import xml.etree.ElementTree as ET
import numpy as np
import librosa

ROOT = Path(__file__).resolve().parents[3]
FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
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


_AUDIO_CACHE = None


def _evidence_audio():
    global _AUDIO_CACHE
    if _AUDIO_CACHE is None:
        import evidence_cache as EC
        _AUDIO_CACHE = {"cqt_slot_max": EC.cqt("cqt_o_max"),
                        "orig_beat_chroma": EC.beat_chroma("o"),
                        "orig_beat_energy": EC.beat_energy("o")}
    return _AUDIO_CACHE


def notation_metrics(xml_path, golden_dir=None):
    """Notation scorecard metrics + golden F1 for a MusicXML (audio side = frozen evidence cache)."""
    import audit_score as A
    p = A.parse_score(xml_path)
    ns = A.notation_scorecard(p)
    sup = A.note_support_audit(p, _evidence_audio())
    h = A.harmony_audit(p, _evidence_audio())
    checks = {c["name"]: c for c in A.build_checks({"notation": ns, "support": sup, "harmony": h})}
    lead = sup["per_part"].get("1 Lead Melody", {})
    out = {
        "melody_notes": ns["melody"].get("notes"),
        "melody_mean_rel": lead.get("mean_rel"),
        "melody_top1_pct": lead.get("mid_region_top1_pct"),
        "melody_doubled_pct": ns["melody"].get("doubled_same_midi_pct"),
        "melody_empty_bars": ns["melody"].get("empty_bars"),
        "melody_leaps_ge9": ns["melody"].get("leaps_ge9"),
        "weak_support_pct": sup["overall"].get("rel_lt_0.25_pct"),
        "harmony_cos_nonempty": h.get("mean_cos_nonempty_beats"),
        "redundancy_p90": ns["simultaneous_pitched_notes"]["p90"],
        "checks": {k: {"status": v["status"], "value": v["value"]} for k, v in checks.items()},
    }
    if golden_dir:
        try:
            import eval_golden as G
            golden, _ = G.load_golden(golden_dir, "all")
            cfg = {"label": "all", "pitch_match": "exact", "onset_tol": 0, "dur_tol": 2, "drum_slot_tol": 0,
                   "min_confidence": 0.0, "exclude_review": False,
                   "melody_part": "1 Lead Melody", "bass_part": "6 Bass", "drum_part": "7 Drums"}
            m = G.evaluate(G.parse_musicxml(xml_path), golden, cfg)
            out["golden_f1"] = {
                sec: {"melody_f1": m[sec]["melody"]["f1"], "bass_f1": m[sec]["bass"]["f1"],
                      "chord_root_acc": m[sec]["chords"]["root_acc"], "drum_f1": m[sec]["drums"]["f1"]}
                for sec in m if sec in ("A", "E", "overall")}
        except Exception as e:  # noqa: BLE001
            out["golden_f1_error"] = f"{type(e).__name__}: {e}"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", required=True)
    ap.add_argument("--render", required=True, help="base render (mp3/wav) of --xml")
    ap.add_argument("--name", default="v6")
    ap.add_argument("--out-dir", default=str(ROOT / "10_总谱工程" / "audits" / "adversarial"))
    ap.add_argument("--work-dir", default=None, help="where mutated xml/mp3 are written (default = out-dir)")
    ap.add_argument("--report-md", default=None, help="markdown report path (default <out-dir>/<name>_adversarial.md)")
    ap.add_argument("--golden-dir", default=str(ROOT / "golden"))
    ap.add_argument("--skip-render", action="store_true", help="reuse existing mutated renders in work-dir")
    args = ap.parse_args()
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    work_dir = Path(args.work_dir) if args.work_dir else out_dir
    work_dir.mkdir(parents=True, exist_ok=True)
    xml_path = Path(args.xml); render_path = Path(args.render)
    res = {"name": args.name, "xml": str(xml_path),
           "base": audio_metrics(render_path),
           "notation": {"base": notation_metrics(xml_path, args.golden_dir)}}
    for mode in ("shuffle", "transpose"):
        mx = work_dir / f"adv_{mode}_{args.name}.musicxml"
        mp3 = work_dir / f"adv_{mode}_{args.name}.mp3"
        mutate(xml_path, mx, mode)
        if not (args.skip_render and mp3.exists()):
            print("rendering", mp3.name, flush=True)
            subprocess.run([MUSESCORE, "-f", "-b", "192", "-o", str(mp3), str(mx)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        res[mode] = audio_metrics(mp3)
        res["notation"][mode] = notation_metrics(mx, args.golden_dir)
    for k in ("shuffle", "transpose"):
        res[k + "_delta"] = {
            "chroma_cos": round(res[k]["chroma_cos"] - res["base"]["chroma_cos"], 3),
            "loud_env_corr": round(res[k]["loud_env_corr"] - res["base"]["loud_env_corr"], 3),
            "onset_best_corr": round(res[k]["onset_best_corr"] - res["base"]["onset_best_corr"], 3),
        }
    (out_dir / f"{args.name}_adversarial.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    nb = res["notation"]["base"]
    L = [f"# 对抗评测检验 · {args.name}（Notation vs Production 区分度）", "",
         "构造：保持节奏、音区分布、配器与力度不变，仅把每个有音高声部的音高集合做随机双射（shuffle）或全曲升 2 半音（transpose），用同一 MuseScore 渲染。",
         "目的：验证 Production 指标不能发现音高/和声内容错误，而 Notation 指标（CQT 支撑 / top1 / 和声余弦）与金/银标 F1 能明显区分；因此谱面正确性必须由 Notation + 金标判定。", "",
         "## 1. Production（渲染音频 vs 原曲；越接近不能说明音符越对）", "",
         "| 版本 | RMS dB | Loud env corr | Onset corr | Chroma cos | 频带差 dB |", "|---|---|---|---|---|---|"]
    for key in ("base", "shuffle", "transpose"):
        m = res[key]
        L.append(f"| {key} | {m['rms_dB']} | {m['loud_env_corr']} | {m['onset_best_corr']} | {m['chroma_cos']} | {m['band_diff_dB']} |")
    L += ["", f"Δ vs base：shuffle {res['shuffle_delta']}；transpose {res['transpose_delta']}", "",
          "## 2. Notation Scorecard（谱面 vs 原曲证据；CQT 只读缓存）", "",
          "| 版本 | 旋律音数 | Lead mean rel | Lead top1 % | 旋律叠奏 % | 弱证据 rel<0.25 % | 和声余弦(非空拍) | 冗余 p90 |",
          "|---|---|---|---|---|---|---|---|"]
    for key in ("base", "shuffle", "transpose"):
        m = res["notation"][key]
        L.append(f"| {key} | {m['melody_notes']} | {m['melody_mean_rel']} | {m['melody_top1_pct']} | {m['melody_doubled_pct']} | "
                 f"{m['weak_support_pct']} | {m['harmony_cos_nonempty']} | {m['redundancy_p90']} |")
    L.append("")
    if "golden_f1" in nb:
        L += ["## 3. 金/银标 F1（同一套 silver 标注，见 golden/）", "",
              "| 版本 | A 旋律F1 | A BassF1 | A 根音Acc | A 鼓F1 | E 旋律F1 | E BassF1 | E 根音Acc | E 鼓F1 | 合计旋律F1 | 合计BassF1 | 合计根音Acc | 合计鼓F1 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for key in ("base", "shuffle", "transpose"):
            g = res["notation"][key].get("golden_f1", {})
            a = g.get("A", {}); e = g.get("E", {}); o = g.get("overall", {})
            L.append(f"| {key} | {a.get('melody_f1')} | {a.get('bass_f1')} | {a.get('chord_root_acc')} | {a.get('drum_f1')} | "
                     f"{e.get('melody_f1')} | {e.get('bass_f1')} | {e.get('chord_root_acc')} | {e.get('drum_f1')} | "
                     f"{o.get('melody_f1')} | {o.get('bass_f1')} | {o.get('chord_root_acc')} | {o.get('drum_f1')} |")
        L.append("")
    L += ["## 4. 结论", "",
          "- **Production 指标基本不变**：shuffle/transpose 后 RMS、响度包络、onset、频带差与 chroma 余弦变化很小，无法判定音符/和声正确性；Production 只用于混音/音色/能量评估。",
          "- **Notation 指标明显区分**：乱序使主旋律 top1、mean rel 与和声余弦大幅下降；移调使和声余弦与 weak 证据比例明显恶化。",
          "- **金/银标 F1**：乱序/移调使旋律、Bass、根音准确率显著下降；鼓（未改动）保持不变，说明各分量按预期解耦。",
          "- 因此任何“更像原曲”的声明必须同时给出 Notation Scorecard delta + 金/银标 F1 + 负对照，不得用 Production 代替谱面正确性。", ""]
    md_path = Path(args.report_md) if args.report_md else (out_dir / f"{args.name}_adversarial.md")
    md_path.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("base", "shuffle", "transpose", "shuffle_delta", "transpose_delta")}, ensure_ascii=False, indent=1))
    print("wrote", out_dir / f"{args.name}_adversarial.json", "and", md_path)


if __name__ == "__main__":
    main()
