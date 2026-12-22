# -*- coding: utf-8 -*-
"""Drums, timbre, worst 4-bar windows, extras. Run with D:\Python."""
import json, collections, re, sys
from pathlib import Path
import numpy as np

ROOT = Path(r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral")
OUT = ROOT / "12_挑刺审查/scripts_content/data"
E8 = 0.21506; BAR0 = 0.48332; BAR = 12 * E8; N_BARS = 72; N_SLOT = 864; N_BEAT = 288
MOCK_LAT = 0.046
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43), ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
def sec_of_bar(b):
    for nm, a, z in SECTIONS:
        if a <= b <= z: return nm
def sec_slots(a, z): return slice(a * 12, (z + 1) * 12)
def sec_beats(a, z): return slice(a * 4, (z + 1) * 4)
def band_db(x): return 10 * np.log10(np.maximum(x, 1e-12))
def rms_db(x): return 20 * np.log10(np.maximum(x, 1e-9))
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]

v5 = json.loads((OUT / "v5_notes.json").read_text(encoding="utf-8"))
notes = v5["notes"]
PARTS = ['1 Lead Melody', '2 Strings', '3 Piano', '4 Guitar', '5 Banjo Pluck', '6 Bass', '7 Drums']
nh = collections.defaultdict(list)
for n in notes:
    if "stop" in n["tie"]: continue
    nh[n["part"]].append(n)
az = np.load(OUT / "audio_slot.npz")
cz = np.load(OUT / "cqt.npz")
cqt_o_max = cz["cqt_o_max"]
on = np.load(OUT / "onset_env.npz")
dr_peaks = json.loads((OUT / "audio_summary.json").read_text(encoding="utf-8"))["drum_peaks"]
z = np.load(r"D:\transcribe_work\qianqiu_evidence.npz"); low_beat = z["low_beat"]
R = {}

# ============================================================
print("================ 4. DRUMS ================")
m07 = json.loads((OUT / "midi07_tracks.json").read_text(encoding="utf-8"))
mus = json.loads((OUT / "muscriptor_tracks.json").read_text(encoding="utf-8"))
det = json.loads((OUT / "dettato_tracks.json").read_text(encoding="utf-8"))
def drum_key_class(p):
    if p in (35, 36): return "kick"
    if p in (38, 40): return "snare"
    if p == 39: return "clap"
    if p in (42, 44): return "hat_closed"
    if p == 46: return "hat_open"
    if p in (49, 52, 55, 57): return "crash"
    if p in (51, 59, 53): return "ride"
    if p in (41, 43, 45, 47, 48, 50): return "tom"
    return f"other{p}"
def key_hist(ns, keyidx=2):
    c = collections.Counter()
    for n in ns:
        c[drum_key_class(int(n[keyidx]))] += 1
    return c
d07 = [n for i in m07 if i["drum"] for n in i["notes"]]
dmu = [n for t in mus if t["drum"] for n in t["notes"]]
dde = [n for t in det if t.get("drum", t.get("is_drum")) for n in t["notes"]]
for t in det:
    t.setdefault("drum", bool(t.get("is_drum")))
print("07 MIDI drums n=%d keys=%s" % (len(d07), dict(sorted(collections.Counter(int(n[2]) for n in d07).items()))))
print("   class hist:", dict(key_hist(d07)))
print("MuScriptor drums n=%d keys=%s" % (len(dmu), dict(sorted(collections.Counter(int(n[2]) for n in dmu).items()))))
print("   class hist:", dict(key_hist(dmu)))
print("dettato drums n=%d class hist=%s" % (len(dde), dict(key_hist(dde))))
# v5 XML drums
dx = nh["7 Drums"]
slots = sorted(set(int(round(n["t0"] / E8)) for n in dx))
print("v5 XML drum noteheads=%d unique onset slots=%d (expected union 1580 hits; hits collapsed at same slot/same display pitch)" % (len(dx), len(slots)))
print("  drift: noteheads - unique slots = %d" % (len(dx) - len(slots)))
bar_slots = np.zeros(72, int); bar_nh = np.zeros(72, int)
for n in dx:
    bar_nh[n["bar"]] += 1
for s in slots:
    bar_slots[s // 12] += 1
print("per-section drums: bars | XML noteheads/bar | unique slots/bar | slot-positions: downbeat(0) vs 8th-sub(1,2)")
print("  %-6s %9s %9s   %s" % ("sec", "nh/bar", "slots/bar", "pos-in-beat 0/1/2 share"))
for nm, a, z_ in SECTIONS:
    ss = [s for s in slots if a <= s // 12 <= z_]
    pos = collections.Counter(s % 3 for s in ss)
    tot = len(ss) + 1e-9
    print("  %-6s %9.2f %9.2f   %s" % (nm, bar_nh[a:z_ + 1].mean(), bar_slots[a:z_ + 1].mean(), [round(pos[i] / tot * 100) for i in (0, 1, 2)]))
print("slots per bar (bars 0..71):", bar_slots.tolist())
# 07 MIDI drum per-bar class counts & compare to XML slot counts
m07_bar = collections.defaultdict(lambda: collections.Counter())
for n in d07:
    b = int((n[0] - BAR0) // BAR)
    if 0 <= b < 72: m07_bar[b][drum_key_class(int(n[2]))] += 1
print("\n07 MIDI drums per-section class counts:")
for nm, a, z_ in SECTIONS:
    c = collections.Counter()
    for b in range(a, z_ + 1): c.update(m07_bar[b])
    print("  %-6s total=%3d %s" % (nm, sum(c.values()), dict(c)))
print("unique 07 drum slots=%d ; unique XML slots=%d ; fill slots=%s" % (
    len(set(int(round((n[0] - BAR0) / E8)) for n in d07)), len(slots),
    json.loads((ROOT / "10_总谱工程/scripts/hat_fill_slots.json").read_text(encoding="utf-8"))))

# original drums stem evidence per section
sd = np.load(OUT / "stem_drums.npz")
print("\nORIG demucs drums stem per section: rms dB | band dB [30-150,150-500,500-2k,2-6k,6-11k] | centroid | flat | flux peaks (orig-time, per bar) low/lowmid/mid/high/air")
for nm, a, z_ in SECTIONS:
    sl = sec_slots(a, z_); nb = z_ - a + 1
    t0 = BAR0 + a * BAR; t1 = BAR0 + (z_ + 1) * BAR
    pc = {k: sum(1 for t in v if t0 <= t < t1) / nb for k, v in dr_peaks.items()}
    print("  %-6s %.1f | %s | %.0f | %.4f | %s" % (nm, rms_db(np.sqrt((sd["rms"][sl] ** 2).mean())), [round(float(x), 1) for x in band_db(sd["band_p"][:, sl].mean(1))], sd["centroid"][sl].mean(), sd["flat"][sl].mean(), {k: round(v, 1) for k, v in pc.items()}))
# rendered drums stem (parts_v4) per section band dB, rms
ps = json.loads((OUT / "parts_v4_summary.json").read_text(encoding="utf-8"))
print("\nRENDERED drums stem (parts_v4/07_Drums.wav):")
dsum = ps["07_Drums"]
print("  whole rms %.1f dB, band dB %s, centroid_med %.0f, flat_med %.4f" % (dsum["rms_db"], [round(x, 1) for x in dsum["band_db"]], dsum["centroid_med"], dsum["flat_med"]))
# whole parts summary
print("\nparts_v4 summary (whole song):")
for k, v in ps.items():
    print("  %-12s rms %6.1f dB | bands %s | centroid_med %5.0f | flat_med %.4f" % (k, v["rms_db"], [round(x, 1) for x in v["band_db"]], v["centroid_med"], v["flat_med"]))
# original demucs stems whole
print("\nORIG demucs stems whole: rms dB | centroid_med | flat_med | bands")
for snm in ["drums", "bass", "other", "vocals"]:
    s = np.load(OUT / f"stem_{snm}.npz")
    print("  %-7s %6.1f | %5.0f | %.4f | %s" % (snm, rms_db(np.sqrt((s["rms"] ** 2).mean())), np.median(s["centroid"]), np.median(s["flat"]), [round(float(x), 1) for x in band_db(s["band_p"].mean(1))]))

# rendered drum sound identity: isolated onsets analysis
drr = np.load(OUT / "drum_render.npz")
cents = drr["cents"]; lor = drr["lowratio"]; hir = drr["hiratio"]; specs = drr["specs"]; freqs = drr["freqs"]
print("\nrendered drum stem onset spectra (n=%d): centroid p10/50/90 = %.0f/%.0f/%.0f ; low(<150Hz) ratio p10/50/90 = %.2f/%.2f/%.2f ; >5k ratio p10/50/90 = %.3f/%.3f/%.3f" % (
    len(cents), *[np.percentile(cents, q) for q in (10, 50, 90)], *[np.percentile(lor, q) for q in (10, 50, 90)], *[np.percentile(hir, q) for q in (10, 50, 90)]))
mean_spec = specs.mean(0)
topbins = np.argsort(mean_spec)[::-1][:8]
print("  mean spectrum top bins (Hz):", [round(float(freqs[i])) for i in topbins])
# spectral peaks in mean spectrum
from scipy.signal import find_peaks
pk, _ = find_peaks(mean_spec, height=mean_spec.max() * 0.25, distance=3)
print("  mean spectrum peaks (Hz, rel amp):", [(round(float(freqs[i])), round(float(mean_spec[i] / mean_spec.max()), 2)) for i in pk[:12]])
# fraction of onsets with centroid within +-20% of median (sameness)
print("  onsets with centroid within +-20%% of median: %.1f%% ; within +-40%%: %.1f%%" % (100 * np.mean(np.abs(cents / np.median(cents) - 1) < 0.2), 100 * np.mean(np.abs(cents / np.median(cents) - 1) < 0.4)))
# per-slot rendered drums vs orig drums stem: correlation of low-band & high-band energy envelopes
pdr = ps["07_Drums"]["bar_rms"]
pr = np.array(pdr)
# orig drums stem per bar rms
sd_bar = np.array([np.sqrt((sd["rms"][b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])
print("corr(rendered drums bar RMS, orig drums stem bar RMS) = %.2f ; corr(render drums bar RMS, orig MIX bar RMS) = %.2f" % (np.corrcoef(pr, sd_bar)[0, 1], np.corrcoef(pr, [np.sqrt((az["o_rms"][b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])[0, 1]))
# rendered drums relative to mix: per-section ratio render drums stem / orig mix? use parts_v4 total vs v5 mix
print("\norig drums stem vs render drums stem band-shape difference (relative to 30-150):")
od_d = band_db(sd["band_p"].mean(1)); rd_d = band_db(sd["band_p"].mean(1))
print("  orig   rel dB:", [round(float(x - od_d[0]), 1) for x in od_d])
print("  render rel dB:", [round(float(x - rd_d[0]), 1) for x in rd_d])

# quantization: original drum stem peak timing vs 8th grid; 16th/triplet evidence
print("\noriginal drum-stem flux peaks vs 8th grid (residual modulo E8):")
for k in ["low", "mid", "high", "air"]:
    ts = np.array(dr_peaks[k]) - BAR0
    ok = (ts >= 0) & (ts < 72 * BAR)
    res = (ts[ok] % E8) / E8
    dist = np.minimum(res, 1 - res) * E8
    on_grid = np.mean(dist < 0.035)
    # fraction near half-slot (16th) center
    res2 = ((ts[ok] + E8 / 2) % E8) / E8
    dist2 = np.minimum(res2, 1 - res2) * E8
    half = np.mean(dist2 < 0.035)
    print("  %-4s n=%4d on-8th-grid(+-35ms)=%.1f%% half-slot(16th)=%.1f%% other=%.1f%% ; modal residual(ms) hist=%s" % (
        k, ok.sum(), 100 * on_grid, 100 * half, 100 * (1 - on_grid - half), [int(round(x)) for x in np.histogram(res, bins=8, range=(0, 1))[0]]))
# orig mix onset_env peaks vs grid
oe = on["o"]; fps = float(on["fps"][0])
from scipy.signal import find_peaks as fp2
pk_o, _ = fp2(oe, height=np.percentile(oe, 90), distance=int(0.09 * fps))
to = pk_o / fps - BAR0
to = to[(to >= 0) & (to < 72 * BAR)]
res = (to % E8) / E8; dist = np.minimum(res, 1 - res) * E8
print("orig mix onset peaks n=%d: on-8th-grid %.1f%% ; half-slot %.1f%% ; other %.1f%%" % (len(to), 100 * np.mean(dist < 0.035), 100 * np.mean(np.minimum(((to + E8 / 2) % E8) / E8, 1 - ((to + E8 / 2) % E8) / E8) * E8 < 0.035), 100 * (1 - np.mean(dist < 0.035) - np.mean(np.minimum(((to + E8 / 2) % E8) / E8, 1 - ((to + E8 / 2) % E8) / E8) * E8 < 0.035))))
# per-beat density: orig drums stem detected peaks vs score unique slots per beat
beats_orig = {k: np.zeros(N_BEAT, int) for k in dr_peaks}
for k, v in dr_peaks.items():
    for t in v:
        b = int((t - BAR0) / (3 * E8))
        if 0 <= b < N_BEAT: beats_orig[k][b] += 1
set_slots = set(slots)
beats_score = np.zeros(N_BEAT, int)
for s in set_slots:
    beats_score[s // 3] += 1
print("\nper-beat unique hit slots: score mean %.2f (p50 %.0f, p90 %.0f, 0-hit beats %d/288) | orig drums stem flux peaks per beat: low %.1f mid %.1f high %.1f" % (
    beats_score.mean(), np.median(beats_score), np.percentile(beats_score, 90), int((beats_score == 0).sum()), beats_orig["low"].mean(), beats_orig["mid"].mean(), beats_orig["high"].mean()))
for nm, a, z_ in SECTIONS:
    sl = sec_beats(a, z_)
    print("  %-6s score slots/beat %.2f ; orig stems peaks/beat low %.2f mid %.2f high %.2f air %.2f" % (nm, beats_score[sl].mean(), beats_orig["low"][sl].mean(), beats_orig["mid"][sl].mean(), beats_orig["high"][sl].mean(), beats_orig["air"][sl].mean()))
R["drums"] = {"bar_slots": bar_slots.tolist(), "xml_nh": int(len(dx)), "unique_slots": len(slots)}

# ============================================================
print("\n================ 5. TIMBRE / INSTRUMENT ================")
print("section | ORIG centroid/flat/rms | MOCK centroid/flat/rms | stem centroids (drums/bass/other/vocals)")
for nm, a, z_ in SECTIONS:
    sl = sec_slots(a, z_)
    oc = az["o_centroid"][sl].mean(); mc = az["m_centroid"][sl].mean()
    of = az["o_flat"][sl].mean(); mf = az["m_flat"][sl].mean()
    orr = rms_db(np.sqrt((az["o_rms"][sl] ** 2).mean())); mr = rms_db(np.sqrt((az["m_rms"][sl] ** 2).mean()))
    sc = []
    for snm in ["drums", "bass", "other", "vocals"]:
        s = np.load(OUT / f"stem_{snm}.npz"); sc.append(round(float(s["centroid"][sl].mean())))
    print("  %-5s | %6.0f / %.4f / %5.1f | %6.0f / %.4f / %5.1f | %s" % (nm, oc, of, orr, mc, mf, mr, sc))
# 07/program info from part-list
xml = (ROOT / "10_总谱工程/千秋岁_总谱_v5.musicxml").read_text(encoding="utf-8")
print("\nXML midi-programs:", re.findall(r"<part-name>([^<]+)</part-name>.*?<midi-program>(\d+)</midi-program>", xml, flags=re.S)[:8])
print("XML articulations tag count:", len(re.findall(r"<articulations>", xml)), "| slur:", len(re.findall(r"<slur ", xml)), "| tied:", len(re.findall(r"<tied ", xml)),
      "| fermata:", len(re.findall(r"<fermata", xml)), "| pedal:", len(re.findall(r"<pedal ", xml)), "| wedge:", len(re.findall(r"<wedge ", xml)), "| dynamics:", len(re.findall(r"<dynamics ", xml)), "| notehead:", len(re.findall(r"<notehead", xml)), "| staccato:", len(re.findall(r"staccato", xml)))
# dynamics list
dy = v5["dyns"]
print("dynamics markings total:", len(dy), "->", [(d["part"].split()[0], d["bar"], d["type"]) for d in dy])
# note duration hist per part
print("\nnotehead duration hist (ql):")
for part in PARTS:
    ns = nh[part]
    if part == "7 Drums":
        print("  7 Drums all 0.5 ql (eighth) noteheads=%d" % len(ns)); continue
    h = collections.Counter(round(n["dur_ql"], 2) for n in ns)
    print("  %-16s %s" % (part, sorted(h.items(), key=lambda x: -x[1])[:8]))

# ============================================================
print("\n================ 7. WORST 4-BAR WINDOWS ================")
o_rms_bar = np.array([np.sqrt((az["o_rms"][b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])
m_rms_bar = np.array([np.sqrt((az["m_rms"][b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])
o_chroma = az["o_chroma"]; m_chroma = az["m_chroma"]
o_chn = o_chroma / (np.linalg.norm(o_chroma, axis=1, keepdims=True) + 1e-9)
m_chn = m_chroma / (np.linalg.norm(m_chroma, axis=1, keepdims=True) + 1e-9)
cos_beat = (o_chn * m_chn).sum(1)
wins = []
for w0 in range(0, 72, 4):
    sl = slice(w0 * 12, (w0 + 4) * 12); bl = slice(w0 * 4, (w0 + 4) * 4)
    ob = band_db(az["o_band_p"][:, sl].mean(1)); mb = band_db(az["m_band_p"][:, sl].mean(1))
    band_mae = float(np.mean(np.abs(mb - ob)))
    band_diff = mb - ob
    rmsd = float(abs(rms_db(m_rms_bar[w0:w0 + 4].mean()) - rms_db(o_rms_bar[w0:w0 + 4].mean())))
    ocent = az["o_centroid"][sl].mean(); mcent = az["m_centroid"][sl].mean()
    cent_d = float(abs(np.log2(mcent / ocent)))
    chroma_d = float(1 - cos_beat[bl].mean())
    of = az["o_flux"][sl]; mf = az["m_flux"][sl]
    flux_corr = float(np.corrcoef(of, mf)[0, 1]) if of.std() > 0 and mf.std() > 0 else 0.0
    oflat = az["o_flat"][sl].mean(); mflat = az["m_flat"][sl].mean()
    flat_d = float(abs(np.log10((mflat + 1e-4) / (oflat + 1e-4))))
    wins.append({"w0": w0, "band_mae": band_mae, "band_diff": band_diff.tolist(), "rmsd": rmsd, "rms_diff": float(rms_db(m_rms_bar[w0:w0 + 4].mean()) - rms_db(o_rms_bar[w0:w0 + 4].mean())),
                 "cent_d": cent_d, "ocent": float(ocent), "mcent": float(mcent), "chroma_d": chroma_d, "flux_corr": flux_corr, "flat_d": flat_d,
                 "per_part": {p.split()[0]: sum(1 for n in nh[p] if w0 <= n["bar"] < w0 + 4) for p in PARTS}})
keys_feat = [("band_mae", 1.3), ("rmsd", 1.0), ("cent_d", 1.0), ("chroma_d", 1.3), ("flux_inv", 0.8), ("flat_d", 0.5)]
def getv(w, k):
    if k == "flux_inv": return 1 - w["flux_corr"]
    return w[k]
Z = {k: (np.array([getv(w, k) for w in wins]) - np.mean([getv(w, k) for w in wins])) / (np.std([getv(w, k) for w in wins]) + 1e-9) for k, _ in keys_feat}
for i, w in enumerate(wins):
    w["score"] = float(sum(wt * Z[k][i] for k, wt in keys_feat))
    w["sec"] = sec_of_bar(w["w0"])
wins_sorted = sorted(wins, key=lambda w: -w["score"])
print("rank: bars | sec | score | bandMAE | rmsDiff(dB) | cent(orig->mock) | chromaDist | fluxCorr | flatD | band diff (mock-orig) [30-150,150-500,500-2k,2-6k,6-11k] | notes per part")
for rk, w in enumerate(wins_sorted[:10], 1):
    print("  %2d. %2d-%2d %-5s score %.2f | bandMAE %.2f | rms %+.1f | cent %4.0f->%4.0f | chromaDist %.2f | fluxCorr %.2f | flatD %.2f | %s | %s" % (
        rk, w["w0"], w["w0"] + 3, w["sec"], w["score"], w["band_mae"], w["rms_diff"], w["ocent"], w["mcent"], w["chroma_d"], w["flux_corr"], w["flat_d"],
        [round(x, 1) for x in w["band_diff"]], w["per_part"]))
print("component weights:", keys_feat)
R["worst_windows"] = wins_sorted

# ============================================================
print("\n================ 8. EXTRAS ================")
# (a) intro bars 0-1 notes & per-slot energy orig vs mock
print("-- Intro bar 0-1 events in score (slot, part, pitch/dur, t_orig_of_slot):")
for n in sorted([n for n in notes if n["bar"] <= 1], key=lambda n: (n["t0"], n["part"])):
    s = int(round(n["t0"] / E8))
    print("   slot %2d (beat %d.%d) %-16s %s dur8=%.0f" % (s, s // 3 + 1, s % 3, n["part"], ("midi %d %s" % (n["midi"], n["midi"])) if n["midi"] is not None else "unpitched", round(n["t1"] / E8) - s))
print("per-slot orig vs mock RMS dB, bars 0-1 (slot: orig / mock; orig time):")
for s in range(0, 24):
    o_ = rms_db(az["o_rms"][s]); m_ = rms_db(az["m_rms"][s])
    print("   s%2d t=%5.2f  orig %6.1f  mock %6.1f" % (s, BAR0 + s * E8, o_, m_))
# first onset times
oe = on["o"]; me = on["m"]; fps_ = float(on["fps"][0])
for nm_, env, t0_ in [("orig", oe, BAR0), ("mock(v5)", me, MOCK_LAT)]:
    thr = 0.25 * env.max()
    idx = np.where(env > thr)[0]
    first = idx[0] / fps_ - t0_ if len(idx) else None
    print("first strong onset %s: t_score=%.3fs (orig abs %.3fs), peak env %.1f" % (nm_, first, first + t0_, env[idx[0]] if len(idx) else 0))
# (b) outro per bar rms
print("\n-- bars 64-71 per-bar RMS dB orig vs mock, and note counts:")
for b in range(64, 72):
    cnt = {p.split()[0]: sum(1 for n in nh[p] if n["bar"] == b) for p in PARTS}
    print("   bar %2d: orig rms %6.1f  mock rms %6.1f | notes %s" % (b, rms_db(o_rms_bar[b]), rms_db(m_rms_bar[b]), cnt))
print("mock tail: RMS dB in 185.5-188.8s = %.1f ; orig 183-184.96s RMS dB = %.1f" % (
    rms_db(np.sqrt((az["m_rms"][864:].mean() if len(az["m_rms"]) > 864 else 0))), rms_db(np.sqrt((az["o_rms"][(183 - BAR0) // E8:].mean())))))
# (c) score bass vs own low chroma & 07 root
cqt_low = cqt_o_max[:, 0:36].reshape(N_SLOT, 36)
low_ch = np.zeros((N_BEAT, 12))
for b in range(N_BEAT):
    v = (cqt_low[3 * b:3 * b + 3] ** 2).mean(0)
    for k in range(36): low_ch[b, k % 12] += v[k]
low_ch_n = low_ch / (low_ch.sum(1, keepdims=True) + 1e-12)
R_ = json.loads((OUT / "analysis_mel_harm_red.json").read_text(encoding="utf-8"))
bass_pc = np.array(R_["harmony"]["bass_pc"])
ad = json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))["beat_chords"]
root07 = np.array([d["root_pc"] for d in ad])
mism = [b for b in range(N_BEAT) if root07[b] != bass_pc[b]]
print("\n-- bass/root checks: 07 root_pc vs score bass part pc mismatches: %d beats; bars: %s" % (len(mism), sorted(set(b // 4 for b in mism))))
print("   at those beats 07 display:", [(int(b // 4), int(b % 4 + 1), ad[b]["display"], PCN[int(root07[b])], PCN[int(bass_pc[b])] if bass_pc[b] >= 0 else None) for b in mism[:15]])
ok = bass_pc >= 0
low_top = low_ch.argmax(1)
print("   score bass pc == own orig low-band CQT chroma top pc: %.1f%% (%d/%d) ; 07 root_pc == own low chroma top: %.1f%% ; low chroma top-2 contains score bass: %.1f%%" % (
    100 * np.mean(bass_pc[ok] == low_top[ok]), int(np.sum(bass_pc[ok] == low_top[ok])), int(ok.sum()), 100 * np.mean(root07[ok] == low_top[ok]), 100 * np.mean([bass_pc[b] in np.argsort(low_ch[b])[::-1][:2] for b in range(N_BEAT) if bass_pc[b] >= 0])))
print("   score bass pc == evidence npz low_beat top pc: %.1f%% ; own vs npz low top agreement: %.1f%%" % (100 * np.mean(bass_pc[ok] == low_beat.argmax(1)[ok]), 100 * np.mean(low_top == low_beat.argmax(1))))
# per-bar worst bass mismatch
bar_mis = []
for b in range(0, 72):
    bs = [x for x in range(b * 4, b * 4 + 4) if bass_pc[x] >= 0]
    if not bs: continue
    hit = sum(1 for x in bs if bass_pc[x] == low_top[x])
    bar_mis.append((hit / len(bs), b, [PCN[int(bass_pc[x])] for x in bs], [PCN[int(low_top[x])] for x in bs]))
bar_mis.sort()
print("   worst bars (score bass vs orig low-chroma top):")
for fr, b, a_, o_ in bar_mis[:12]:
    print("     bar %2d (%s) agree %.0f%% score %s orig-low-top %s" % (b, sec_of_bar(b), 100 * fr, a_, o_))
# (d) source tracks per section
print("\n-- model source track note counts per section (orig time):")
def cnt_tracks(tracks, key="name"):
    out = {}
    for t in tracks:
        if t["drum"]: continue
        row = np.zeros(72, int)
        for n in t["notes"]:
            b = int((n[0] - BAR0) // BAR)
            if 0 <= b < 72: row[b] += 1
        out[f"{t['name']}"] = {nm: int(row[a:z_ + 1].sum()) for nm, a, z_ in SECTIONS}
    return out
for label, tracks in [("dettato", det), ("muscript-small", mus)]:
    print(" ", label)
    for k, v in cnt_tracks(tracks).items():
        print("    %-26s %s" % (k, v))
# melody source match by section
mel = R_["melody"]["notes"]
def pool(name_keys, tracks):
    tmp = collections.defaultdict(list)
    for t in tracks:
        if t["name"] in name_keys:
            for n in t["notes"]:
                s = int(round((n[0] - BAR0) / E8)); tmp[s].append(int(n[2]))
    return {s: max(v) for s, v in tmp.items()}
pools = {"det_synthlead": pool({"synth lead"}, det), "det_str": pool({"string ensemble"}, det), "mus_str": pool({"string ensemble"}, mus)}
print("\n-- melody match by section (+-1 slot; same / octave):")
for nm, a, z_ in SECTIONS:
    sub = [x for x in mel if a <= x["bar"] <= z_]
    if not sub: continue
    s = "%s (n=%d):" % (nm, len(sub))
    for sn, pool_ in pools.items():
        same = octv = miss = 0
        for x in sub:
            hit = None
            for ds in (0, -1, 1):
                if x["slot"] + ds in pool_: hit = pool_[x["slot"] + ds]; break
            if hit is None: miss += 1
            elif hit == x["pitch"]: same += 1
            elif abs(hit - x["pitch"]) % 12 == 0: octv += 1
        s += " %s %d/%d/%d" % (sn, same, octv, miss)
    print("  " + s)
# (e) dynamics/bar-to-bar: stem bar RMS range
print("\n-- dynamics: bar RMS p5..p95 (dB) over 72 bars, parts_v4 stems; orig mix bar RMS p5..p95: %s" % [round(float(x), 1) for x in rms_db(np.percentile(o_rms_bar, [5, 95]))])
for k, v in R_["stem_slot_rms"].items():
    v = np.array(v); bar = np.array([np.sqrt((v[b * 12:(b + 1) * 12] ** 2).mean()) for b in range(72)])
    act = bar[bar > 1e-4]
    print("   %-12s active bars %2d | p5..p95 %s | range %.1f dB" % (k, len(act), [round(float(x), 1) for x in rms_db(np.percentile(act, [5, 95]))], float(rms_db(np.percentile(act, 95)) - rms_db(np.percentile(act, 5)))))
(OUT / "analysis_s05.json").write_text(json.dumps(R, ensure_ascii=False), encoding="utf-8")
print("\nsaved analysis_s05.json")
