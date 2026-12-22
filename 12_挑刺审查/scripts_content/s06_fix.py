# -*- coding: utf-8 -*-
"""Corrections + remaining extras. Run with D:\Python."""
import json, collections, re
from pathlib import Path
import numpy as np
import librosa

ROOT = Path(r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral")
OUT = ROOT / "12_挑刺审查/scripts_content/data"
E8 = 0.21506; BAR0 = 0.48332; BAR = 12 * E8; N_BARS = 72; N_SLOT = 864; N_BEAT = 288; MOCK_LAT = 0.046
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43), ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
def sec_of_bar(b):
    for nm, a, z in SECTIONS:
        if a <= b <= z: return nm
def band_db(x): return 10 * np.log10(np.maximum(x, 1e-12))
def rms_db(x): return 20 * np.log10(np.maximum(x, 1e-9))
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
SR = 22050; HOP = 256; NFFT = 2048; FPS = SR / HOP
v5 = json.loads((OUT / "v5_notes.json").read_text(encoding="utf-8"))
notes = v5["notes"]
PARTS = ['1 Lead Melody', '2 Strings', '3 Piano', '4 Guitar', '5 Banjo Pluck', '6 Bass', '7 Drums']
nh = collections.defaultdict(list)
for n in notes:
    if "stop" in n["tie"]: continue
    nh[n["part"]].append(n)
az = np.load(OUT / "audio_slot.npz")
cz = np.load(OUT / "cqt.npz"); cqt_o_max = cz["cqt_o_max"]

def per_slot_feats(path, t0):
    y, _ = librosa.load(str(path), sr=SR, mono=True)
    M = np.abs(librosa.stft(y, n_fft=NFFT, hop_length=HOP)) ** 2
    freqs = librosa.fft_frequencies(sr=SR, n_fft=NFFT)
    P = M.sum(0) + 1e-12
    cen = (freqs[:, None] * M).sum(0) / P
    flat = librosa.feature.spectral_flatness(S=np.sqrt(M))[0]
    T = M.shape[1]
    cen_s = np.zeros(N_SLOT); flat_s = np.zeros(N_SLOT); rms_s = np.zeros(N_SLOT)
    for s in range(N_SLOT):
        i0 = int(round((t0 + s * E8) * FPS)); i1 = min(T, int(round((t0 + (s + 1) * E8) * FPS)))
        if i1 <= i0: continue
        p = P[i0:i1]
        cen_s[s] = float((p * cen[i0:i1]).sum() / p.sum())
        r = np.sqrt(p)
        act = r > 0.1 * r.max()
        flat_s[s] = float(np.median(flat[i0:i1][act])) if act.any() else 0.0
        rms_s[s] = float(np.sqrt((p / NFFT).mean()))
    return cen_s, flat_s, rms_s

print("recomputing energy-weighted centroid/flatness...", flush=True)
oc, oflat, orms = per_slot_feats(ROOT / "01_Source/塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac", BAR0)
mc, mflat, mrms = per_slot_feats(ROOT / "10_总谱工程/renders/千秋岁_总谱_v5.mp3", MOCK_LAT)
np.savez_compressed(OUT / "cent_fix.npz", oc=oc, mc=mc, oflat=oflat, mflat=mflat, orms=orms, mrms=mrms)

print("\n== corrected section timbre: ORIG vs MOCK (energy-weighted centroid Hz, active-frame median flatness, RMS dB) ==")
for nm, a, z in SECTIONS:
    sl = slice(a * 12, (z + 1) * 12)
    print("  %-5s ORIG c=%5.0f flat=%.4f rms=%5.1f | MOCK c=%5.0f flat=%.4f rms=%5.1f" % (
        nm, oc[sl].mean(), np.median(oflat[sl]), rms_db(np.sqrt((orms[sl] ** 2).mean())), mc[sl].mean(), np.median(mflat[sl]), rms_db(np.sqrt((mrms[sl] ** 2).mean()))))
print("  whole ORIG c=%5.0f flat=%.4f rms=%5.1f | MOCK c=%5.0f flat=%.4f rms=%5.1f" % (oc.mean(), np.median(oflat), rms_db(np.sqrt((orms ** 2).mean())), mc.mean(), np.median(mflat), rms_db(np.sqrt((mrms ** 2).mean()))))

# redo worst windows with corrected centroid/flatness
o_chroma = az["o_chroma"]; m_chroma = az["m_chroma"]
o_chn = o_chroma / (np.linalg.norm(o_chroma, axis=1, keepdims=True) + 1e-9)
m_chn = m_chroma / (np.linalg.norm(m_chroma, axis=1, keepdims=True) + 1e-9)
cos_beat = (o_chn * m_chn).sum(1)
o_rms_bar = np.array([np.sqrt((az["o_rms"][b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])
m_rms_bar = np.array([np.sqrt((az["m_rms"][b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])
wins = []
for w0 in range(0, 72, 4):
    sl = slice(w0 * 12, (w0 + 4) * 12); bl = slice(w0 * 4, (w0 + 4) * 4)
    ob = band_db(az["o_band_p"][:, sl].mean(1)); mb = band_db(az["m_band_p"][:, sl].mean(1))
    wins.append({"w0": w0, "band_mae": float(np.mean(np.abs(mb - ob))), "band_diff": (mb - ob).tolist(),
                 "rmsd": float(abs(rms_db(m_rms_bar[w0:w0 + 4].mean()) - rms_db(o_rms_bar[w0:w0 + 4].mean()))),
                 "rms_diff": float(rms_db(m_rms_bar[w0:w0 + 4].mean()) - rms_db(o_rms_bar[w0:w0 + 4].mean())),
                 "cent_d": float(abs(np.log2(mc[sl].mean() / oc[sl].mean()))), "ocent": float(oc[sl].mean()), "mcent": float(mc[sl].mean()),
                 "chroma_d": float(1 - cos_beat[bl].mean()),
                 "flux_corr": float(np.corrcoef(az["o_flux"][sl], az["m_flux"][sl])[0, 1]),
                 "flat_d": float(abs(np.log10((np.median(mflat[sl]) + 1e-4) / (np.median(oflat[sl]) + 1e-4)))),
                 "per_part": {p.split()[0]: sum(1 for n in nh[p] if w0 <= n["bar"] < w0 + 4) for p in PARTS},
                 "sec": sec_of_bar(w0)})
keys_feat = [("band_mae", 1.3), ("rmsd", 1.0), ("cent_d", 1.0), ("chroma_d", 1.3), ("flux_inv", 0.8), ("flat_d", 0.5)]
def getv(w, k): return (1 - w["flux_corr"]) if k == "flux_inv" else w[k]
Z = {k: (np.array([getv(w, k) for w in wins]) - np.mean([getv(w, k) for w in wins])) / (np.std([getv(w, k) for w in wins]) + 1e-9) for k, _ in keys_feat}
for i, w in enumerate(wins): w["score"] = float(sum(wt * Z[k][i] for k, wt in keys_feat))
ws = sorted(wins, key=lambda w: -w["score"])
print("\n== worst 4-bar windows (corrected centroid/flatness) ==")
for rk, w in enumerate(ws[:12], 1):
    print("  %2d. %2d-%2d %-5s score %5.2f | bandMAE %.2f | rms %+.1f | cent %4.0f->%4.0f | chromaDist %.2f | fluxCorr %.2f | flatD %.2f | banddiff %s | parts %s" % (
        rk, w["w0"], w["w0"] + 3, w["sec"], w["score"], w["band_mae"], w["rms_diff"], w["ocent"], w["mcent"], w["chroma_d"], w["flux_corr"], w["flat_d"], [round(x, 1) for x in w["band_diff"]], w["per_part"]))
print("  best 3 windows:", [(w["w0"], w["sec"], round(w["score"], 2)) for w in ws[-3:]])
json.dump(ws, open(OUT / "worst_windows_corrected.json", "w", encoding="utf-8"), ensure_ascii=False)

# ---------- drums corrected ----------
print("\n== drums corrected ==")
sd = np.load(OUT / "stem_drums.npz")
drr = np.load(OUT / "drum_render.npz"); specs = drr["specs"]; freqs = drr["freqs"]; cents = drr["cents"]
# isolated onsets from XML slots
dx = nh["7 Drums"]
slots = sorted(set(int(round(n["t0"] / E8)) for n in dx))
dt = np.array(slots) * E8
isol = [i for i, t in enumerate(dt) if (i == 0 or t - dt[i - 1] > 0.55)]
idx = [i for i in isol if i < len(specs)]
# specs index corresponds to d_onsets sorted unique t0 - should equal slots order
S = specs[idx]
sim = S @ S.T
print("isolated rendered-drum onsets n=%d ; mean pairwise spectral cosine %.3f ; min %.3f" % (len(S), float(sim[np.triu_indices(len(S), 1)].mean()), float(sim[np.triu_indices(len(S), 1)].min())))
# decay time of rendered drum hit from 07_Drums.wav: pick isolated slot, measure rms envelope
import soundfile as sf
yd, fsr = sf.read(str(ROOT / "10_总谱工程/renders/parts_v4/07_Drums.wav"))
if yd.ndim > 1: yd = yd.mean(1)
yd = yd.astype(np.float32)
if fsr != SR: yd = librosa.resample(yd, orig_sr=fsr, target_sr=SR)
t_iso = dt[isol[3]]
i0 = int((t_iso + MOCK_LAT) * SR)
seg = yd[max(0, i0 - 500):i0 + int(1.2 * SR)]
env = np.sqrt(librosa.feature.rms(y=seg, frame_length=512, hop_length=256)[0] + 1e-12)
pk = env.max(); above = np.where(env > pk * 0.1)[0]
print("rendered isolated hit at slot %d: rms env decay to -20dB after ~%.0f ms; energy 0-50ms vs 50-200ms vs 200-600ms: %.1f / %.1f / %.1f dB" % (
    slots[isol[3]], (above[-1] - above[0]) * (256 / SR) * 1000 if len(above) else -1,
    rms_db(np.sqrt((seg[0:int(0.05 * SR)] ** 2).mean())), rms_db(np.sqrt((seg[int(0.05 * SR):int(0.2 * SR)] ** 2).mean())), rms_db(np.sqrt((seg[int(0.2 * SR):int(0.6 * SR)] ** 2).mean()))))
# corrected band shape
dsum = json.loads((OUT / "parts_v4_summary.json").read_text(encoding="utf-8"))["07_Drums"]
rd = dsum["band_db"]; od = band_db(sd["band_p"].mean(1))
print("demucs drums band rel dB:", [round(float(x - od[0]), 1) for x in od])
print("render drums band rel dB:", [round(float(x - rd[0]), 1) for x in rd])
# per-section comparison orig drums stem vs render drums stem? per-section rel band
print("per-section drums stem (demucs) rel band [150-500,500-2k,2-6k,6-11k] minus low:")
for nm, a, z in SECTIONS:
    sl = slice(a * 12, (z + 1) * 12); b = band_db(sd["band_p"][:, sl].mean(1))
    print("  %-5s %s | rms %.1f" % (nm, [round(float(x - b[0]), 1) for x in b], rms_db(np.sqrt((sd["rms"][sl] ** 2).mean()))))

# ---------- intro slots ----------
print("\n== intro bars 0-4: orig vs mock RMS per slot, score events ==")
ev = collections.defaultdict(list)
for n in notes:
    if n["bar"] <= 4:
        ev[int(round(n["t0"] / E8))].append(n["part"].split()[0] + ((":" + str(int(n["midi"]))) if n["midi"] is not None else ""))
diffs = []
for s in range(0, 60):
    o_ = rms_db(orms[s]); m_ = rms_db(mrms[s])
    diffs.append(m_ - o_)
    if s < 24 or abs(m_ - o_) > 5:
        print("  s%2d (bar %d pos %2d, t_orig %5.2f): orig %6.1f mock %6.1f diff %+5.1f | score: %s" % (s, s // 12, s % 12, BAR0 + s * E8, o_, m_, m_ - o_, ",".join(ev.get(s, [])) or "-"))
print("intro slots with orig-mock>+5 dB (mock too loud):", [s for s in range(60) if diffs[s] > 5])
print("intro slots with orig-mock<-5 dB (mock too quiet):", [(s, round(diffs[s], 1)) for s in range(60) if diffs[s] < -5])
print("intro bars 0-4 mean |diff| dB: %.2f ; mean diff %.2f" % (np.mean(np.abs(diffs)), np.mean(diffs)))
# first onset detail mock
m_first = np.where(mrms[:12] > 10 ** (-35 / 20))[0]
o_first = np.where(orms[:12] > 10 ** (-35 / 20))[0]
print("first slot with rms>-35dB: orig slot %s, mock slot %s" % (o_first[:1], m_first[:1]))

# ---------- remaining extras ----------
print("\n== extras ==")
cqt_low = cqt_o_max[:, 0:36].reshape(N_SLOT, 36)
low_ch = np.zeros((N_BEAT, 12))
for b in range(N_BEAT):
    v = (cqt_low[3 * b:3 * b + 3] ** 2).mean(0)
    for k in range(36): low_ch[b, k % 12] += v[k]
R_ = json.loads((OUT / "analysis_mel_harm_red.json").read_text(encoding="utf-8"))
bass_pc = np.array(R_["harmony"]["bass_pc"])
ad = json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))["beat_chords"]
root07 = np.array([d["root_pc"] for d in ad])
mism = [b for b in range(N_BEAT) if root07[b] != bass_pc[b]]
print("07 root_pc vs score bass pc mismatches: %d beats; bars: %s" % (len(mism), sorted(set(b // 4 for b in mism))))
print("  examples (bar, beat, 07 display, 07 root, score bass):", [(int(b // 4), int(b % 4 + 1), ad[b]["display"], PCN[int(root07[b])], PCN[int(bass_pc[b])] if bass_pc[b] >= 0 else None) for b in mism[:15]])
ok = bass_pc >= 0
low_top = low_ch.argmax(1)
print("score bass pc == own orig low-band CQT chroma top pc: %.1f%% (%d/%d)" % (100 * np.mean(bass_pc[ok] == low_top[ok]), int(np.sum(bass_pc[ok] == low_top[ok])), int(ok.sum())))
print("07 root_pc == own low chroma top: %.1f%% ; score bass pc in own low-chroma top-2: %.1f%% ; 07 root in top-2: %.1f%%" % (
    100 * np.mean(root07[ok] == low_top[ok]), 100 * np.mean([bass_pc[b] in np.argsort(low_ch[b])[::-1][:2] for b in range(N_BEAT) if bass_pc[b] >= 0]), 100 * np.mean([root07[b] in np.argsort(low_ch[b])[::-1][:2] for b in range(N_BEAT) if bass_pc[b] >= 0])))
bar_mis = []
for b in range(0, 72):
    bs = [x for x in range(b * 4, b * 4 + 4) if bass_pc[x] >= 0]
    if not bs: continue
    hit = sum(1 for x in bs if bass_pc[x] == low_top[x])
    bar_mis.append((hit / len(bs), b, [PCN[int(bass_pc[x])] for x in bs], [PCN[int(low_top[x])] for x in bs]))
bar_mis.sort()
print("worst bars (score bass vs orig low-chroma top):")
for fr, b, a_, o_ in bar_mis[:12]:
    print("  bar %2d (%s) agree %.0f%% score %s orig-low-top %s" % (b, sec_of_bar(b), 100 * fr, a_, o_))
# low chroma top agreement between own and npz
z = np.load(r"D:\transcribe_work\qianqiu_evidence.npz"); low_beat = z["low_beat"]
print("own low-chroma top pc vs evidence low_beat top pc agreement: %.1f%%" % (100 * np.mean(low_top == low_beat.argmax(1))))

# source tracks per section
det = json.loads((OUT / "dettato_tracks.json").read_text(encoding="utf-8"))
mus = json.loads((OUT / "muscriptor_tracks.json").read_text(encoding="utf-8"))
def cnt_tracks(tracks):
    out = {}
    for t in tracks:
        if t.get("drum", t.get("is_drum")): continue
        row = np.zeros(72, int)
        for n in t["notes"]:
            b = int((n[0] - BAR0) // BAR)
            if 0 <= b < 72: row[b] += 1
        out[t["name"]] = {nm: int(row[a:z_ + 1].sum()) for nm, a, z_ in SECTIONS}
    return out
print("\nmodel source track note counts per section:")
for label, tracks in [("dettato", det), ("muscriptor-small", mus)]:
    print(" ", label)
    for k, v in cnt_tracks(tracks).items():
        print("    %-24s %s" % (k, v))
mel = R_["melody"]["notes"]
def pool(keys, tracks):
    tmp = collections.defaultdict(list)
    for t in tracks:
        if t["name"] in keys:
            for n in t["notes"]:
                s = int(round((n[0] - BAR0) / E8)); tmp[s].append(int(n[2]))
    return {s: max(v) for s, v in tmp.items()}
pools = {"det_synthlead": pool({"synth lead"}, det), "det_str": pool({"string ensemble"}, det), "mus_str": pool({"string ensemble"}, mus)}
print("\nmelody match by section (same/octave/miss within +-1 slot):")
for nm, a, z_ in SECTIONS:
    sub = [x for x in mel if a <= x["bar"] <= z_]
    if not sub: continue
    s = "  %-5s n=%2d:" % (nm, len(sub))
    for sn, p_ in pools.items():
        same = octv = miss = 0
        for x in sub:
            hit = None
            for ds in (0, -1, 1):
                if x["slot"] + ds in p_: hit = p_[x["slot"] + ds]; break
            if hit is None: miss += 1
            elif hit == x["pitch"]: same += 1
            elif abs(hit - x["pitch"]) % 12 == 0: octv += 1
        s += " %s %d/%d/%d" % (sn, same, octv, miss)
    print(s)
# dynamics stem bar range
print("\ndynamics: bar RMS p5..p95 (active bars), orig mix: %s" % [round(float(x), 1) for x in rms_db(np.percentile(o_rms_bar, [5, 95]))])
for k, v in R_["stem_slot_rms"].items():
    v = np.array(v); bar = np.array([np.sqrt((v[b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])
    act = bar[bar > 1e-4]
    print("  %-12s active bars %2d | p5..p95 %s | range %.1f dB" % (k, len(act), [round(float(x), 1) for x in rms_db(np.percentile(act, 5)) ][0:1] + [round(float(x), 1) for x in rms_db(np.percentile(act, 95))], float(rms_db(np.percentile(act, 95)) - rms_db(np.percentile(act, 5)))))
print("done")
