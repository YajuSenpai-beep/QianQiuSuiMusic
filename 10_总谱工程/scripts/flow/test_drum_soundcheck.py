"""Soundcheck the v6 drum MusicXML: render each distinct GM drum key in isolation, then test whether
MuseScore actually produces distinct timbres and how they map to spectral families.

Run with D:\\Python\\python.exe. Renders via MuseScore CLI.
"""
import sys, json, argparse, subprocess, tempfile
from pathlib import Path
sys.path.append(r"D:\Anaconda3\Lib\site-packages")
import numpy as np, soundfile as sf, librosa
import xml.etree.ElementTree as ET
from scipy.signal import find_peaks

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
MUSESCORE = r"E:\musescore4\bin\MuseScore4.exe"
MAP = json.loads((OUT / "scripts" / "musescore_drum_map.json").read_text(encoding="utf-8"))
MAP = {int(k): v for k, v in MAP.items()}
SR = 22050
BANDS = [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]


def drum_part_xml(keys):
    DIV = 10080
    pid = "PDRUMS"
    out = [f'  <part id="{pid}">']
    # 4/4 at 60 bpm: quarter = 1 s; 4 hits per measure; pad with rests
    n_meas = (len(keys) + 3) // 4
    for mi in range(n_meas):
        out.append(f'    <measure number="{mi+1}">')
        if mi == 0:
            out.append(f'      <attributes><divisions>{DIV}</divisions><time><beats>4</beats><beat-type>4</beat-type></time>'
                       '<clef><sign>percussion</sign></clef></attributes>')
            out.append('      <direction><direction-type><metronome><beat-unit>quarter</beat-unit>'
                       '<per-minute>60</per-minute></metronome></direction-type><sound tempo="60"/></direction>')
        for bi in range(4):
            idx = mi * 4 + bi
            if idx < len(keys):
                gm = keys[idx]; info = MAP[gm]; iid = f"{pid}-I{info['midi_unpitched']}"
                disp = info["display"]; step, octv = disp[0], int(disp[1:])
                nh = info["notehead"]
                nhx = f'<notehead>{nh}</notehead>' if nh != "normal" else ""
                out.append(f'      <note><unpitched><display-step>{step}</display-step><display-octave>{octv}</display-octave></unpitched>'
                           f'<duration>{DIV}</duration><instrument id="{iid}"/><voice>1</voice><type>quarter</type>{nhx}</note>')
            else:
                out.append(f'      <note><rest/><duration>{DIV}</duration><voice>1</voice><type>quarter</type></note>')
        out.append('    </measure>')
    out.append('  </part>')
    return "\n".join(out)


def build_soundcheck_xml(keys, path):
    pl = [f'    <score-part id="PDRUMS"><part-name>Drum soundcheck</part-name><part-abbreviation>Perc</part-abbreviation>',
          # First score-instrument must be "Drum Kit": MuseScore picks the base playback
          # instrument from the first <score-instrument> name. Verified with MuseScore 4.7.5.
          '      <score-instrument id="PDRUMS-I0"><instrument-name>Drum Kit</instrument-name></score-instrument>']
    for gm in keys:
        info = MAP[gm]; iid = f"PDRUMS-I{info['midi_unpitched']}"
        pl.append(f'      <score-instrument id="{iid}"><instrument-name>{info["name"]}</instrument-name></score-instrument>')
    pl.append('      <midi-instrument id="PDRUMS-I0"><midi-channel>10</midi-channel><midi-program>1</midi-program>'
              '<midi-unpitched>1</midi-unpitched><volume>78.7402</volume><pan>0</pan></midi-instrument>')
    for gm in keys:
        info = MAP[gm]; iid = f"PDRUMS-I{info['midi_unpitched']}"
        pl.append(f'      <midi-instrument id="{iid}"><midi-channel>10</midi-channel><midi-program>1</midi-program>'
                  f'<midi-unpitched>{info["midi_unpitched"]}</midi-unpitched><volume>78.7402</volume><pan>0</pan></midi-instrument>')
    pl.append('    </score-part>')
    head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">\n'
            '<score-partwise version="4.0">\n  <part-list>\n' + "\n".join(pl) + '\n  </part-list>\n')
    path.write_text(head + drum_part_xml(keys) + '\n</score-partwise>\n', encoding="utf-8")


def v6_drum_keys(xml_path):
    root = ET.parse(str(xml_path)).getroot()
    # read keys actually referenced by drum notes (ignore the dummy "Drum Kit" base instrument)
    sp = root.find("part-list").findall("score-part")[-1]
    used_iids = set()
    for part in root.findall("part"):
        if part.get("id") != sp.get("id"):
            continue
        for n in part.iter("note"):
            ie = n.find("instrument")
            if ie is not None and n.find("unpitched") is not None:
                used_iids.add(ie.get("id"))
    keys = []
    for mi in sp.findall("midi-instrument"):
        mu = mi.findtext("midi-unpitched")
        if mu and mi.get("id") in used_iids:
            keys.append(int(mu) - 1)
    return sorted(set(keys))


def analyze(keys, wav_path):
    y, sr = sf.read(str(wav_path), dtype="float32", always_2d=True)
    y = y.mean(1)
    if sr != SR:
        y = librosa.resample(y, orig_sr=sr, target_sr=SR)
    y = y.astype(np.float32)
    # latency estimate: first onset
    oe = librosa.onset.onset_strength(y=y, sr=SR, hop_length=128)
    pk, _ = find_peaks(oe, height=oe.max() * 0.2, distance=int(0.4 * SR / 128))
    t = pk * 128 / SR
    # expected hits every 1 s; find nearest actual onset for each expected time
    feats = []
    for i, gm in enumerate(keys):
        exp = float(i)  # tempo 60 -> 1 s spacing; render latency ~0
        cand = t[(t > exp - 0.25) & (t < exp + 0.35)]
        if len(cand) == 0:
            # fallback: local energy peak
            a0 = int((exp + 0.046) * SR); i0 = max(0, a0 - int(0.03 * SR)); i1 = min(len(y), a0 + int(0.06 * SR))
            a = i0 + int(np.argmax(np.abs(y[i0:i1]))) if i1 > i0 else a0
            onset_t = a / SR
        else:
            onset_t = float(cand[0])
        a = int(max(0, onset_t * SR))
        seg = y[a:a + int(0.12 * SR)]
        S = np.abs(librosa.stft(seg, n_fft=2048, hop_length=128)) ** 2
        fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
        P = S.mean(1)
        cent = float((fr * P).sum() / (P.sum() + 1e-12))
        bands = [float(10 * np.log10(P[(fr >= lo) & (fr < hi)].sum() + 1e-12)) for lo, hi in BANDS]
        flat = float(librosa.feature.spectral_flatness(S=np.sqrt(S)).mean())
        spec = np.abs(librosa.stft(seg, n_fft=2048, hop_length=128)).mean(1)
        spec = spec / (np.linalg.norm(spec) + 1e-9)
        feats.append({"gm": gm, "name": MAP[gm]["name"], "onset_s": round(onset_t, 3),
                      "rms_dB": round(float(20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)), 1),
                      "centroid_Hz": round(cent, 0), "flatness": round(flat, 4),
                      "band_dB": [round(b, 1) for b in bands], "spec": spec})
    return feats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", default=str(OUT / "千秋岁_总谱_v6.musicxml"))
    ap.add_argument("--out-dir", default=str(OUT / "audits"))
    ap.add_argument("--name", default="v6")
    args = ap.parse_args()
    keys = v6_drum_keys(Path(args.xml))
    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "adversarial" / "drum_soundcheck"
    tmp.mkdir(parents=True, exist_ok=True)
    xml = tmp / "soundcheck.musicxml"; wav = tmp / "soundcheck.wav"
    build_soundcheck_xml(keys, xml)
    subprocess.run([MUSESCORE, "-f", "-o", str(wav), str(xml)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    feats = analyze(keys, wav)
    specs = np.array([f["spec"] for f in feats])
    sim = specs @ specs.T
    off = sim[np.triu_indices(len(keys), 1)]
    # greedy clustering at cosine >= 0.90
    assigned = [-1] * len(keys); clusters = []
    for i in range(len(keys)):
        if assigned[i] >= 0:
            continue
        cid = len(clusters); members = [i]; assigned[i] = cid
        for j in range(i + 1, len(keys)):
            if assigned[j] < 0 and sim[i, j] >= 0.90:
                assigned[j] = cid; members.append(j)
        clusters.append(members)
    # also report pairwise similarity for curated core kit keys
    res = {"keys": keys, "features": [{k: v for k, v in f.items() if k != "spec"} for f in feats],
           "pairwise_cosine": {"min": round(float(off.min()), 3), "median": round(float(np.median(off)), 3),
                               "max": round(float(off.max()), 3)},
           "clusters_cos_ge_0.90": [[MAP[keys[i]]["name"] + f"({keys[i]})" for i in cl] for cl in clusters],
           "n_clusters": len(clusters)}
    L = ["# v6 鼓声部声音检查（逐键单独渲染）", "",
         f"从 v6 XML 读取到的鼓键：{len(keys)} 个 → 每个键单独敲一下（60 BPM，1 秒间隔）由 MuseScore 渲染后分析。",
         f"两两谱形余弦：min {res['pairwise_cosine']['min']}, median {res['pairwise_cosine']['median']}, max {res['pairwise_cosine']['max']}；"
         f"按余弦≥0.90 聚成 {len(clusters)} 个音色簇。", "",
         "| GM 键 | MuseScore 乐器名 | 起音 s | RMS dB | 质心 Hz | flatness | 频带 30–150/150–500/500–2k/2–6k/6–11k (dB) |",
         "|---|---|---|---|---|---|---|"]
    for f in feats:
        L.append(f"| {f['gm']} | {f['name']} | {f['onset_s']} | {f['rms_dB']} | {f['centroid_Hz']:.0f} | {f['flatness']} | {'/'.join(str(x) for x in f['band_dB'])} |")
    L += ["", "## 音色簇（余弦≥0.90）", ""]
    for cl in res["clusters_cos_ge_0.90"]:
        L.append("- " + ", ".join(cl))
    L += ["", "结论：", "- 逐键渲染可作为“鼓键位真的映射到不同鼓音色”的硬验证；若两键完全同音，其余弦=1 且质心/频带完全相同。",
          "- 该检查同时暴露非鼓组/可疑键（如拉丁打击乐键）与音色相近键，供 S3b 鼓型清理。",
          "- 本测试只验证 MusicXML→MuseScore 鼓键→可区分音色这条链路；不验证鼓事件本身是否正确（需金标/原曲鼓 stem 对照）。"]
    (out_dir / f"{args.name}_drum_soundcheck.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / f"{args.name}_drum_soundcheck.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", out_dir / f"{args.name}_drum_soundcheck.md")
    print("pairwise cosine:", res["pairwise_cosine"], "clusters:", len(clusters))
    for f in feats:
        print(f"  GM {f['gm']:2d} {f['name']:20s} cent={f['centroid_Hz']:7.0f} Hz rms={f['rms_dB']:6.1f} bands={f['band_dB']}")

if __name__ == "__main__":
    main()
