# -*- coding: utf-8 -*-
import json, collections
from pathlib import Path
import numpy as np
import librosa

ROOT = Path(r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral")
OUT = ROOT / "12_挑刺审查/scripts_content/data"
E8 = 0.21506; BAR0 = 0.48332; BAR = 12 * E8; N_SLOT = 864; N_BEAT = 288; MOCK_LAT = 0.046
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43), ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
def sec_of_bar(b):
    for nm, a, z in SECTIONS:
        if a <= b <= z: return nm
def band_db(x): return 10 * np.log10(np.maximum(x, 1e-12))
def rms_db(x): return 20 * np.log10(np.maximum(x, 1e-9))
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
v5 = json.loads((OUT / "v5_notes.json").read_text(encoding="utf-8")); notes = v5["notes"]
PARTS = ['1 Lead Melody', '2 Strings', '3 Piano', '4 Guitar', '5 Banjo Pluck', '6 Bass', '7 Drums']; PITCHED = PARTS[:6]
nh = collections.defaultdict(list)
for n in notes:
    if "stop" in n["tie"]: continue
    nh[n["part"]].append(n)
az = np.load(OUT / "audio_slot.npz"); cz = np.load(OUT / "cqt.npz")
cqt_o_max = cz["cqt_o_max"]; cqt_m_max = cz["cqt_m_max"]
R_ = json.loads((OUT / "analysis_mel_harm_red.json").read_text(encoding="utf-8"))
R5 = json.loads((OUT / "analysis_s05.json").read_text(encoding="utf-8")) if (OUT / "analysis_s05.json").exists() else {}

# 1) melody salience in original vs v5 render; highest-note check
mel = R_["melody"]["notes"]
print("== melody in orig vs v5 render (own CQT rel / rank in C4-C6) ==")
res = []
for x in mel:
    s = x["slot"]; p = x["pitch"]
    ro = cqt_o_max[s]; rm = cqt_m_max[s]
    deno = ro[36:72].max() + 1e-9; denm = rm[36:72].max() + 1e-9
    relo = float(ro[p - 24] / deno); relm = float(rm[p - 24] / denm)
    ranko = int((ro[36:72] > ro[p - 24]).sum()) + 1; rankm = int((rm[36:72] > rm[p - 24]).sum()) + 1
    res.append((x, relo, relm, ranko, rankm))
relo = np.array([r[1] for r in res]); relm = np.array([r[2] for r in res])
ranko = np.array([r[3] for r in res]); rankm = np.array([r[4] for r in res])
print("orig rel mean %.3f (top-1 %d, top-3 %d, <0.25 %d) | render rel mean %.3f (top-1 %d, top-3 %d, <0.25 %d)" % (
    relo.mean(), (ranko == 1).sum(), (ranko <= 3).sum(), (relo < 0.25).sum(), relm.mean(), (rankm == 1).sum(), (rankm <= 3).sum(), (relm < 0.25).sum()))
print("render rel < orig rel in %d/127 notes ; render rank worse than orig in %d/127" % (int((relm < relo).sum()), int((rankm > ranko).sum())))
for nm, a, z in SECTIONS:
    idx = [i for i, x in enumerate(mel) if a <= x["bar"] <= z]
    if idx: print("  %-5s n=%2d orig rel %.2f (top1 %d) | render rel %.2f (top1 %d, <0.25 %d)" % (nm, len(idx), relo[idx].mean(), sum(ranko[i] == 1 for i in idx), relm[idx].mean(), sum(rankm[i] == 1 for i in idx), sum(relm[i] < 0.25 for i in idx)))

# 2) melody notes with no model source support
det = json.loads((OUT / "dettato_tracks.json").read_text(encoding="utf-8")); mus = json.loads((OUT / "muscriptor_tracks.json").read_text(encoding="utf-8"))
def pool(keys, tracks):
    tmp = collections.defaultdict(list)
    for t in tracks:
        if t["name"] in keys:
            for n in t["notes"]:
                s = int(round((n[0] - BAR0) / E8)); tmp[s].append(int(n[2]))
    return {s: max(v) for s, v in tmp.items()}
pools = {"lead": pool({"synth lead"}, det), "dstr": pool({"string ensemble"}, det), "mstr": pool({"string ensemble"}, mus)}
nosup = []
for (x, ro_, rm_, rko, rkm) in res:
    hit_any = False
    for sn, pl in pools.items():
        for ds in (0, -1, 1):
            if x["slot"] + ds in pl: hit_any = True
    if not hit_any:
        nosup.append((x["bar"], x["pos"], x["pitch"], round(ro_, 2), round(rm_, 2)))
print("\nmelody notes with NO dettato lead/string or MuScriptor string note within +-1 slot: %d/127" % len(nosup))
print("  list (bar, pos, midi, orig_rel, render_rel):", nosup)

# 3) outro note listing + harmony
print("\n== outro bars 68-71 score events ==")
for n in sorted([n for n in notes if n["bar"] >= 68], key=lambda n: (n["t0"], n["part"])):
    if "stop" in n["tie"]: continue
    print("  bar %d pos %2d %-16s %s dur8=%.0f" % (n["bar"], int(round(n["pos_e8"])), n["part"], n["midi"] if n["midi"] is not None else "unp", round((n["t1"] - n["t0"]) / E8)))

# 4) dynamics bar RMS p5..p95 fix
print("\n== dynamics: bar RMS p5..p95 active bars (parts_v4 stems) ==")
o_rms_bar = np.array([np.sqrt((az["o_rms"][b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])
print("orig mix: %s range %.1f dB" % ([round(float(x), 1) for x in rms_db(np.percentile(o_rms_bar, [5, 95]))], float(rms_db(np.percentile(o_rms_bar, 95)) - rms_db(np.percentile(o_rms_bar, 5)))))
for k, v in R_["stem_slot_rms"].items():
    v = np.array(v); bar = np.array([np.sqrt((v[b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])
    act = bar[bar > 1e-4]
    p5, p95 = rms_db(np.percentile(act, 5)), rms_db(np.percentile(act, 95))
    print("  %-12s active bars %2d | p5 %.1f p95 %.1f | range %.1f dB | corr(bar rms, orig mix bar rms)=%.2f" % (k, len(act), p5, p95, p95 - p5, np.corrcoef(bar, o_rms_bar)[0, 1]))

# 5) rendered drums stem per-section bands & bflux (v4 stem; same builder as v5)
yd, _ = librosa.load(str(ROOT / "10_总谱工程/renders/parts_v4/07_Drums.wav"), sr=22050, mono=True)
M = np.abs(librosa.stft(yd, n_fft=2048, hop_length=256)) ** 2
freqs = librosa.fft_frequencies(sr=22050, n_fft=2048)
BANDS = [(30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 11000)]
FPS = 22050 / 256
print("\n== rendered drums stem per section: band dB, centroid, rel shape ==")
sd = np.load(OUT / "stem_drums.npz")
for nm, a, z in SECTIONS:
    i0 = int((MOCK_LAT + a * BAR) * FPS); i1 = int((MOCK_LAT + (z + 1) * BAR) * FPS)
    bp = np.array([M[(freqs >= lo) & (freqs < hi), i0:i1].mean() for lo, hi in BANDS])
    db = band_db(bp)
    sl = slice(a * 12, (z + 1) * 12)
    odb = band_db(sd["band_p"][:, sl].mean(1))
    print("  %-5s render %s rel %s | orig-stem %s rel %s" % (nm, [round(float(x), 1) for x in db], [round(float(x - db[0]), 1) for x in db], [round(float(x), 1) for x in odb], [round(float(x - odb[0]), 1) for x in odb]))

# 6) bass mismatch with bass present + 07 flag share by section
bass_pc = np.array(R_["harmony"]["bass_pc"])
ad = json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))["beat_chords"]
root07 = np.array([d["root_pc"] for d in ad])
mism_present = [b for b in range(N_BEAT) if root07[b] != bass_pc[b] and bass_pc[b] >= 0]
print("\n07 root vs score bass mismatches with bass sounding: %d beats: %s" % (len(mism_present), [(int(b // 4), int(b % 4 + 1), ad[b]["display"], PCN[int(root07[b])], PCN[int(bass_pc[b])]) for b in mism_present]))
print("07 flagged beats share by section:")
for nm, a, z in SECTIONS:
    bs = ad[a * 4:(z + 1) * 4]
    st = sum(1 for d in bs if "*" in d["display"]); qq = sum(1 for d in bs if "?" in d["display"])
    print("  %-5s beats %2d | '*' %2d (%.0f%%) | '?' %2d (%.0f%%)" % (nm, len(bs), st, 100 * st / len(bs), qq, 100 * qq / len(bs)))

# 7) rendered drum isolated onsets: cleaner template test
drr = np.load(OUT / "drum_render.npz"); specs = drr["specs"]
dx = nh["7 Drums"]; slots = sorted(set(int(round(n["t0"] / E8)) for n in dx)); dt = np.array(slots) * E8
isol = [i for i, t in enumerate(dt) if (i == 0 or t - dt[i - 1] > 0.6) and (i == len(dt) - 1 or dt[i + 1] - t > 0.1)]
S = specs[[i for i in isol if i < len(specs)]]
med = np.median(S, axis=0); med = med / np.linalg.norm(med)
c = S @ med
print("\nrendered drums: isolated onsets n=%d ; cosine to median spectrum: mean %.3f min %.3f p10 %.3f ; frac>0.9: %.2f" % (len(S), c.mean(), c.min(), np.percentile(c, 10), np.mean(c > 0.9)))
