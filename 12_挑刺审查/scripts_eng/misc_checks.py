r"""Misc adversarial checks: chroma cosine floor, per-bar activity map from v5 XML, v3/v4/v5 content diff,
drum union per-slot density, 07->v5 melody overlap, file/doc consistency.
Run: D:\Python\python.exe misc_checks.py
"""
import sys, json, collections, hashlib, re
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import soundfile as sf
import librosa

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT10 = ROOT / "10_总谱工程"
REND = OUT10 / "renders"
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
SR = 22050
E8, BAR0 = 0.21506, 0.0532 + 2 * 0.21506
dur = 184.0

res = {}
def load_mono(path, offset=0.0):
    y, sr = librosa.load(str(path), sr=SR, mono=True)
    return y[int(offset * SR): int(offset * SR) + int(dur * SR)]

orig_y = load_mono(ORIG, offset=BAR0)
CH_o = librosa.feature.chroma_cqt(y=orig_y, sr=SR, hop_length=2048)

def chroma_cos_vs_orig(y):
    CH = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=2048)
    n = min(CH.shape[1], CH_o.shape[1])
    num = (CH[:, :n] * CH_o[:, :n]).sum(0)
    den = np.linalg.norm(CH[:, :n], axis=0) * np.linalg.norm(CH_o[:, :n], axis=0) + 1e-9
    v = num / den
    return round(float(np.mean(v)), 3), round(float(np.std(v)), 3)

rng = np.random.default_rng(0)
res["chroma_floor"] = {
    "orig_vs_white_noise": chroma_cos_vs_orig(rng.standard_normal(len(orig_y)) * 0.05),
    "orig_vs_orig_shifted_2bars": chroma_cos_vs_orig(np.roll(orig_y, int(5.16144 * SR))),
    "orig_vs_time_reversed": chroma_cos_vs_orig(orig_y[::-1]),
}
for tag in ["v5", "adv_shuffle", "adv_transpose"]:
    p = REND / "千秋岁_总谱_v5.mp3" if tag == "v5" else HERE / "adv" / (f"adv_{tag.split('_')[1]}_v5.mp3")
    res["chroma_floor"][tag] = chroma_cos_vs_orig(load_mono(p))
print("chroma floor:", res["chroma_floor"])

# ---------------- XML per-measure activity (counts attacks; chords expanded)
def parse_parts(xml_path):
    root = ET.parse(str(xml_path)).getroot()
    out = {}
    plist = root.find("part-list")
    names = {}
    for sp in plist.findall("score-part"):
        pn = sp.findtext("part-name"); im = sp.findtext(".//instrument-name")
        names[sp.get("id")] = (pn, im)
    for part in root.findall("part"):
        pid = part.get("id")
        by_measure = []
        for mi, m in enumerate(part.findall("measure")):
            cnt = 0
            for e in m.findall("note"):
                if e.find("rest") is not None:
                    continue
                if e.find("chord") is not None:
                    continue
                tie = e.find("tie")
                if tie is not None and tie.get("type") in ("stop", "continue"):
                    continue
                cnt += 1
            by_measure.append(cnt)
        out[pid] = {"name": names.get(pid, (pid, None)), "by_measure": by_measure}
    return out

v5 = parse_parts(OUT10 / "千秋岁_总谱_v5.musicxml")
v5_list = list(v5.values())
res["v5_part_order"] = [(p["name"][0], p["name"][1]) for p in v5_list]
# per-bar activity table
tbl = {}
for p in v5_list:
    tbl[p["name"][0]] = p["by_measure"]
res["v5_activity_A_5_18"] = {nm: v[5:19] for nm, v in tbl.items()}
res["v5_activity_outro_68_71"] = {nm: v[68:72] for nm, v in tbl.items()}
res["v5_empty_bars_per_part"] = {nm: [i for i, c in enumerate(v) if c == 0] for nm, v in tbl.items()}
mel_bars = set(i for i, c in enumerate(tbl[[k for k in tbl if "Lead" in k][0]]) if c > 0)
res["v5_melody_bars"] = sorted(mel_bars)
res["v5_melody_empty_bars"] = sorted(set(range(72)) - mel_bars)
print("melody empty bars:", res["v5_melody_empty_bars"])
print("A section (5-18) activity:", {k: v for k, v in res["v5_activity_A_5_18"].items()})
print("Outro (68-71) activity:", res["v5_activity_outro_68_71"])

# ---------------- pitched content equality across v3/v4/v5
def pitched_signature(xml_path):
    root = ET.parse(str(xml_path)).getroot()
    sig = {}
    parts = root.findall("part")
    for pi, part in enumerate(parts):
        if pi == 6:
            continue
        notes = []
        for mi, m in enumerate(part.findall("measure")):
            for e in m.findall("note"):
                if e.find("rest") is not None:
                    continue
                pe = e.find("pitch")
                if pe is None:
                    continue
                st = pe.findtext("step"); al = pe.findtext("alter"); oc = pe.findtext("octave")
                d = e.findtext("duration")
                notes.append((mi, st, al, oc, d, e.find("chord") is not None))
        sig[pi] = hashlib.md5(json.dumps(notes).encode()).hexdigest()[:10] + f":{len(notes)}"
    return sig

res["content_sig"] = {v: pitched_signature(OUT10 / f"千秋岁_总谱_{v}.musicxml") for v in ["v3", "v4", "v5"]}
print("content sig:", json.dumps(res["content_sig"]))

# ---------------- drums per-slot density in v5 XML (and v3)
def drum_slot_density(xml_path):
    root = ET.parse(str(xml_path)).getroot()
    part = root.findall("part")[-1]
    dens = collections.Counter()
    off_u = 0; div = None
    for m in part.findall("measure"):
        att = m.find("attributes")
        if att is not None and att.find("divisions") is not None:
            div = int(att.find("divisions").text)
        for e in m:
            if e.tag == "note":
                dur = int(e.findtext("duration") or 0)
                if e.find("rest") is not None:
                    if e.find("chord") is None: off_u += dur
                    continue
                if e.find("unpitched") is not None or e.find("pitch") is not None:
                    slot = int(round((off_u / (div / 2.0))))
                    dens[slot] += 1
                if e.find("chord") is None:
                    off_u += dur
            elif e.tag == "backup":
                off_u -= int(e.findtext("duration") or 0)
            elif e.tag == "forward":
                off_u += int(e.findtext("duration") or 0)
    return dens

for v in ["v3", "v5"]:
    d = drum_slot_density(OUT10 / f"千秋岁_总谱_{v}.musicxml")
    hist = collections.Counter(d.values())
    res[f"drum_density_{v}"] = {
        "hits": sum(d.values()), "slots": len(d),
        "hits_per_slot_hist": dict(sorted(hist.items())),
        "slots_ge5_keys": sum(1 for x in d.values() if x >= 5),
        "slots_ge8_keys": sum(1 for x in d.values() if x >= 8),
        "max_keys_slot": max(d.values()) if d else 0,
        "bars_mean": round(sum(cnt for s, cnt in d.items() if s // 12 >= 5) / 67.0, 2),
    }
print("drum density v3:", res["drum_density_v3"])
print("drum density v5:", res["drum_density_v5"])

# ---------------- 07 v2 melody vs v5 melody
m2 = json.loads((HERE / "melody_v2_notes.json").read_text())
m5 = json.loads((HERE / "v5_melody_notes.json").read_text())
s2 = {(s, p): d for s, d, p in m2}
s5 = {(s, p): d for s, d, p in m5}
same_slot_pitch = len(set(s2) & set(s5))
same_slot = len({s for s, d, p in m2} & {s for s, d, p in m5})
res["melody_v2_vs_v5"] = {"v2": len(m2), "v5": len(m5), "same_slot_pitch": same_slot_pitch, "same_slot": same_slot,
                          "v2_only_slots": len({s for s, d, p in m2} - {s for s, d, p in m5}),
                          "v5_only_slots": len({s for s, d, p in m5} - {s for s, d, p in m2}),
                          "same_slot_diff_pitch": same_slot - same_slot_pitch}
print("melody v2 vs v5:", res["melody_v2_vs_v5"])

# ---------------- file/doc consistency: files present, parts dirs, snapshot contents
res["files"] = {}
for d in ["10_总谱工程/renders/parts", "10_总谱工程/renders/parts_v3", "10_总谱工程/renders/parts_v4", "_versions/20261219_基线快照/10_总谱工程"]:
    p = ROOT / d
    res["files"][d] = sorted(x.name for x in p.iterdir())[:20] if p.exists() else None
snap = ROOT / "_versions" / "20261219_基线快照"
all_snap = [str(x.relative_to(snap)) for x in snap.rglob("*") if x.is_file()]
res["snapshot_files"] = len(all_snap)
res["snapshot_has_v4_v5"] = [f for f in all_snap if "v4" in f or "v5" in f or "quant_eval" in f]
man = ROOT / "_versions" / "MANIFEST_20261219.sha256"
if man.exists():
    lines = man.read_text(encoding="utf-8", errors="ignore").splitlines()
    res["manifest_lines"] = len(lines)
    res["manifest_has_v4_v5"] = [l for l in lines if "v4" in l or "v5" in l][:5]
print("snapshot files:", res["snapshot_files"], "has v4/v5:", res["snapshot_has_v4_v5"], "manifest lines:", res.get("manifest_lines"))

# hardcoded paths & v2/v3 hardcoding grep
hard = {}
for p in list(ROOT.glob("*/*.py")) + list(ROOT.glob("*/*/*.py")):
    if "12_挑刺审查" in str(p): continue
    t = p.read_text(encoding="utf-8", errors="ignore")
    hits = []
    for pat in [r"D:\\\\transcribe_work", r"D:\\transcribe_work", r"E:\\musescore4", r"C:\\Users\\lappland", r'"v2","v3"', r"千秋岁_总谱_v2", r"千秋岁_总谱_v3", r"D:\\\\Python", r"D:\\\\Anaconda3", r"D:\\\\MinerU"]:
        n = len(re.findall(pat, t))
        if n: hits.append((pat, n))
    if hits:
        hard[str(p.relative_to(ROOT))] = hits
res["hardcoded_paths"] = hard
for k, v in hard.items():
    print("hard", k, v)

# _versions snapshot vs main tree diff (names only)
res["git_ignored_check"] = (ROOT / ".gitignore").read_text(encoding="utf-8")

(HERE / "misc_checks.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote misc_checks.json")
