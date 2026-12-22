# -*- coding: utf-8 -*-
"""Content critique analysis: arrangement, melody, harmony, redundancy.
Run with D:\Python."""
import json, collections, sys
from pathlib import Path
import numpy as np

ROOT = Path(r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral")
OUT = ROOT / "12_挑刺审查/scripts_content/data"
ROOT_ = ROOT
E8 = 0.21506
BAR0 = 0.48332
BAR = 12 * E8
N_BARS = 72
N_SLOT = 864
N_BEAT = 288
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43), ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
def sec_of_bar(b):
    for nm, a, z in SECTIONS:
        if a <= b <= z: return nm
    return "?"
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
def nname(m): return f"{PCN[int(m)%12]}{int(m)//12-1}"
SCALE = {7, 9, 10, 0, 2, 3, 5}

v5 = json.loads((OUT / "v5_notes.json").read_text(encoding="utf-8"))
notes = v5["notes"]
PARTS = ['1 Lead Melody', '2 Strings', '3 Piano', '4 Guitar', '5 Banjo Pluck', '6 Bass', '7 Drums']
PITCHED = PARTS[:6]
R = {}

# sanity: grid positions
frac = collections.Counter(round((n["pos_e8"] % 1), 3) for n in notes)
print("pos_e8 fractional distribution:", frac.most_common(6))

# ---------- build merged sounding intervals per part ----------
sounding = collections.defaultdict(list)  # part -> list (t0,t1,midi)
for part in PITCHED:
    by_midi = collections.defaultdict(list)
    for n in notes:
        if n["part"] == part:
            by_midi[n["midi"]].append((n["t0"], n["t1"]))
    for m, segs in by_midi.items():
        segs.sort()
        cur = None
        for a, b in segs:
            if cur and a <= cur[1] + 0.02:
                cur[1] = max(cur[1], b)
            else:
                if cur: sounding[part].append((cur[0], cur[1], m))
                cur = [a, b]
        if cur: sounding[part].append((cur[0], cur[1], m))

# noteheads (exclude tie stop)
nh = collections.defaultdict(list)
for n in notes:
    if "stop" in n["tie"]:
        continue
    nh[n["part"]].append(n)
print("noteheads:", {p: len(nh[p]) for p in PARTS})

# ---------- audio ----------
az = np.load(OUT / "audio_slot.npz")
cz = np.load(OUT / "cqt.npz")
cqt_o_max = cz["cqt_o_max"]
cqt_o = cz["cqt_o"]
cqt_m = cz["cqt_m"]
o_chroma = az["o_chroma"]; m_chroma = az["m_chroma"]
ev = np.load(r"D:\transcribe_work\qianqiu_evidence.npz")
sal_beat = ev["sal_beat"]; low_beat = ev["low_beat"]; mid_chroma = ev["mid_chroma"]

def band_db(x): return 10 * np.log10(np.maximum(x, 1e-12))
def rms_db(x): return 20 * np.log10(np.maximum(x, 1e-9))

# ============================================================
# 1. ARRANGEMENT TABLE
# ============================================================
print("\n================ 1. ARRANGEMENT ================")
arr = {}
for nm, a, z in SECTIONS:
    nb = z - a + 1
    print(f"\n--- Section {nm} bars {a}-{z} ({nb} bars) ---")
    row = {}
    for part in PARTS:
        ns = [n for n in nh[part] if a <= n["bar"] <= z]
        bars_active = len(set(n["bar"] for n in ns))
        allnh = [n for n in nh[part] if a <= n["bar"] <= z and n["midi"] is not None]
        rng = (min(n["midi"] for n in allnh), max(n["midi"] for n in allnh)) if allnh else None
        mdur = np.median([n["dur_ql"] for n in ns]) if ns else 0
        row[part] = {"n": len(ns), "bars_active": bars_active, "per_bar": round(len(ns) / nb, 2), "range": rng, "med_dur_ql": float(mdur)}
        print(f"  {part:16s} notes={len(ns):4d} active_bars={bars_active:2d}/{nb} notes/bar={len(ns)/nb:5.2f} range={rng} med_dur_ql={mdur}")
    # original evidence
    sl = slice(a * 12, (z + 1) * 12)
    bl = slice(a * 4, (z + 1) * 4)
    slb = slice(a * 3 * 12, (z + 1) * 12)
    od = band_db(az["o_band_p"][:, sl].mean(1)); md = band_db(az["m_band_p"][:, sl].mean(1))
    print(f"  ORIG mix bands dB [30-150,150-500,500-2k,2-6k,6-11k]: {[round(float(x),1) for x in od]}  centroid={az['o_centroid'][sl].mean():.0f} rms={rms_db(np.sqrt((az['o_rms'][sl]**2).mean())):.1f} flat={az['o_flat'][sl].mean():.4f}")
    print(f"  MOCK mix bands dB: {[round(float(x),1) for x in md]}  centroid={az['m_centroid'][sl].mean():.0f} rms={rms_db(np.sqrt((az['m_rms'][sl]**2).mean())):.1f} flat={az['m_flat'][sl].mean():.4f}")
    st = {}
    for snm in ["drums", "bass", "other", "vocals"]:
        s = np.load(OUT / f"stem_{snm}.npz")
        str_ = rms_db(np.sqrt((s["rms"][sl] ** 2).mean()))
        st[snm] = float(str_)
        if snm == "drums":
            db = band_db(s["band_p"][:, sl].mean(1))
            print(f"  ORIG demucs stems rms dB: {st} ; drums-band {[round(float(x),1) for x in db]}")
    ob = az["o_bflux"][:, sl].mean(1); mb = az["m_bflux"][:, sl].mean(1)
    print(f"  ORIG slot max-flux by band: {[round(float(x),1) for x in ob]} ; MOCK: {[round(float(x),1) for x in mb]}")
    print(f"  ORIG slot mean RMS dB range p10..p90: {rms_db(np.percentile(az['o_rms'][sl],10)):.1f}..{rms_db(np.percentile(az['o_rms'][sl],90)):.1f}; MOCK {rms_db(np.percentile(az['m_rms'][sl],10)):.1f}..{rms_db(np.percentile(az['m_rms'][sl],90)):.1f}")
    arr[nm] = {"parts": row, "orig_bands": [float(x) for x in od], "mock_bands": [float(x) for x in md], "stems_rms": st}
R["arrangement"] = arr

# 4-bar density matrix
print("\n4-bar windows: notehead counts per part (row=window start bar) and total-slots-with-notes")
dens = {}
for w0 in range(0, 72, 4):
    row = {}
    for part in PARTS:
        row[part] = sum(1 for n in nh[part] if w0 <= n["bar"] < w0 + 4)
    dens[w0] = row
    print(f"  bars {w0:2d}-{w0+3:2d}: " + " ".join(f"{p.split()[0]}={row[p]:3d}" for p in PARTS))
R["density4"] = dens

# parts active per bar
print("\nparts-with-notes per bar histogram:", collections.Counter(sum(1 for p in PARTS if any(n["bar"] == b for n in nh[p])) for b in range(72)))
runs = []
for p in PARTS:
    ab = sorted(set(n["bar"] for n in nh[p]))
    # contiguous runs
    rs = []; a = ab[0]; prev = ab[0]
    for b in ab[1:]:
        if b != prev + 1:
            rs.append((a, prev)); a = b
        prev = b
    rs.append((a, prev))
    print(f"  {p:16s} active bar runs: {rs}")

# ============================================================
# 2. MELODY
# ============================================================
print("\n================ 2. MELODY ================")
mel = sorted(nh["1 Lead Melody"], key=lambda n: n["t0"])
# merge notehead durations using sounding merge for lead
lead_snd = sorted(sounding["1 Lead Melody"])
def dur_of(t0, p):
    for a, b, m in lead_snd:
        if abs(a - t0) < 0.02 and m == p:
            return b - a
    return None
ms = []
for n in mel:
    s = int(round(n["t0"] / E8))
    d = dur_of(n["t0"], n["midi"])
    d8 = int(round((d if d else n["dur_ql"] / 6 * BAR) / E8))
    ms.append({"bar": n["bar"], "slot": s, "pos": s % 12, "beat": (s // 3) % 4, "pitch": int(n["midi"]), "dur8": max(1, d8)})
print("melody notes:", len(ms), "pitch range:", min(x["pitch"] for x in ms), max(x["pitch"] for x in ms), nname(min(x["pitch"] for x in ms)), nname(max(x["pitch"] for x in ms)))
durs = collections.Counter(x["dur8"] for x in ms)
print("duration(slots) hist:", sorted(durs.items()))
intervals = [ms[i + 1]["pitch"] - ms[i]["pitch"] for i in range(len(ms) - 1)]
absiv = [abs(x) for x in intervals]
print("intervals: mean|d| %.2f max %d, >=7: %d, >=9: %d, ==0 (repeat): %d, leaps>=12: %d" % (np.mean(absiv), max(absiv), sum(1 for x in absiv if x >= 7), sum(1 for x in absiv if x >= 9), sum(1 for x in absiv if x == 0), sum(1 for x in absiv if x >= 12)))
# gaps between consecutive notes (slot difference > dur8)
gaps = []
for i in range(len(ms) - 1):
    end_s = ms[i]["slot"] + ms[i]["dur8"]
    if ms[i + 1]["slot"] - end_s >= 3:
        gaps.append((ms[i]["bar"], round(end_s / 12, 1), ms[i + 1]["bar"], ms[i + 1]["slot"] - end_s))
print("rest gaps >=1 beat: (end_bar, end_pos_bar, next_bar, gap_slots):", gaps)
# per-section melody note count
print("melody notes per section:", {nm: sum(1 for x in ms if a <= x["bar"] <= z) for nm, a, z in SECTIONS})

# evidence per note
mel_check = []
for x in ms:
    s = x["slot"]; p = x["pitch"]; b = min(287, s // 3)
    # own CQT
    row = cqt_o_max[s]
    mid_max = row[36:72].max() + 1e-9
    rel = float(row[p - 24] / mid_max)
    rank = int((row[36:72] > row[p - 24]).sum()) + 1
    top_bin = 36 + int(np.argmax(row[36:72])); top_p = top_bin + 24
    oct_lo = float(row[p - 12 - 24] / mid_max) if p - 12 >= 36 else 0.0
    oct_hi = float(row[p + 12 - 24] / mid_max) if p + 12 <= 95 else 0.0
    # sal_beat
    salrow = sal_beat[b]
    melmax = salrow[60:97].max() + 1e-9
    sal_rel = float(salrow[p] / melmax) if p >= 60 else float(salrow[p] / (salrow.max() + 1e-9))
    top3 = np.argsort(salrow)[::-1][:3].tolist()
    # same-slot scores (cqt mean) top pitch & pc
    mel_check.append({**x, "cqt_rel": rel, "cqt_rank": rank, "cqt_top": int(top_p), "oct_lo": oct_lo, "oct_hi": oct_hi,
                      "sal_rel": sal_rel, "sal_top3": top3,
                      "in_scale": (p % 12) in SCALE, "pc_mid_chroma": float(mid_chroma[b, p % 12])})
crs = np.array([x["cqt_rel"] for x in mel_check]); srs = np.array([x["sal_rel"] for x in mel_check])
print("own-CQT rel: mean %.3f median %.3f; <0.25: %d, <0.15: %d, rank==1: %d, rank<=3: %d" % (crs.mean(), np.median(crs), (crs < 0.25).sum(), (crs < 0.15).sum(), sum(x["cqt_rank"] == 1 for x in mel_check), sum(x["cqt_rank"] <= 3 for x in mel_check)))
print("sal_beat rel: mean %.3f median %.3f; <0.35: %d, <0.20: %d" % (srs.mean(), np.median(srs), (srs < 0.35).sum(), (srs < 0.20).sum()))
# octave-dominance: where p-12 or p+12 much stronger than p in CQT
oct_issue = [x for x in mel_check if max(x["oct_lo"], x["oct_hi"]) > x["cqt_rel"] * 1.2 and x["cqt_rel"] < 0.6]
print("possible octave error (adjacent octave >1.2x own salience, own<0.6):", len(oct_issue))
for x in oct_issue[:15]:
    print("   bar %2d pos %2d %s cqt_rel %.2f  oct_lo %.2f oct_hi %.2f top=%s" % (x["bar"], x["pos"], nname(x["pitch"]), x["cqt_rel"], x["oct_lo"], x["oct_hi"], nname(x["cqt_top"])))
print("\nlowest-support melody notes (by own CQT rel):")
for x in sorted(mel_check, key=lambda x: x["cqt_rel"])[:25]:
    print("   bar %2d pos %2d (t=%.2fs) %-3s dur8=%2d cqt_rel=%.2f rank=%2d top=%-3s sal_rel=%.2f sal_top=%s" % (
        x["bar"], x["pos"], BAR0 + x["slot"] * E8, nname(x["pitch"]), x["dur8"], x["cqt_rel"], x["cqt_rank"], nname(x["cqt_top"]), x["sal_rel"], [PCN[t % 12] for t in x["sal_top3"]]))
print("\nper-section melody support:")
for nm, a, z in SECTIONS:
    sub = [x for x in mel_check if a <= x["bar"] <= z]
    if sub:
        print("  %-5s n=%2d cqt_rel mean %.2f (<0.25: %d) sal_rel mean %.2f (<0.35: %d)" % (nm, len(sub), np.mean([x["cqt_rel"] for x in sub]), sum(x["cqt_rel"] < 0.25 for x in sub), np.mean([x["sal_rel"] for x in sub]), sum(x["sal_rel"] < 0.35 for x in sub)))

# compare with source tracks
def pool_tracks(tracks, names):
    tmp = collections.defaultdict(list)
    for t in tracks:
        if t["name"] in names:
            for on, off, p, v in t["notes"]:
                s = int(round((on - BAR0) / E8))
                tmp[s].append((int(p), s + max(1, int(round((off - on) / E8)))))
    return {s: max(v) for s, v in tmp.items()}
dt = json.loads((OUT / "dettato_tracks.json").read_text(encoding="utf-8"))
mt = json.loads((OUT / "muscriptor_tracks.json").read_text(encoding="utf-8"))
ct = json.loads((OUT / "muscriptor_condA_tracks.json").read_text(encoding="utf-8"))
pools = {
    "det_synthlead": pool_tracks(dt, {"synth lead"}),
    "det_str": pool_tracks(dt, {"string ensemble"}),
    "mus_str": pool_tracks(mt, {"string ensemble"}),
    "condA_lead": pool_tracks(ct, {"synth lead"}),
    "condA_str": pool_tracks(ct, {"string ensemble"}),
}
print("\nmelody vs model source trajectories (match within +-1 slot):")
src_stats = {}
for sn, pool in pools.items():
    same = octv = other = miss = 0; deltas = []
    for x in ms:
        hit = None
        for ds in [0, -1, 1]:
            if x["slot"] + ds in pool:
                hit = pool[x["slot"] + ds]; break
        if hit is None:
            miss += 1; continue
        d = x["pitch"] - hit[0]
        deltas.append(d)
        if d == 0: same += 1
        elif abs(d) % 12 == 0: octv += 1
        else: other += 1
    tot = len(ms)
    src_stats[sn] = {"same": same, "octave": octv, "other": other, "miss": miss, "total": tot,
                     "median_abs_delta": float(np.median(np.abs(deltas))) if deltas else None,
                     "exact_incl_oct": round((same + octv) / tot, 3)}
    print("  %-13s same=%3d/127 octave=%3d other=%3d miss=%3d  |delta|med=%s" % (sn, same, octv, other, miss, src_stats[sn]["median_abs_delta"]))
R["melody"] = {"notes": mel_check, "gaps": gaps, "src_stats": src_stats}

# masking: lead vs rest in parts_v4 stems per slot
import librosa
parts_y = {}
for p in sorted((ROOT / "10_总谱工程/renders/parts_v4").glob("*.wav")):
    y, _ = librosa.load(str(p), sr=22050, mono=True)
    parts_y[p.stem] = y.astype(np.float32)
print("parts loaded for masking:", list(parts_y))
SRp = 22050
slot_rms = {}
for k, y in parts_y.items():
    v = np.zeros(N_SLOT)
    for s in range(N_SLOT):
        a = int((s * E8 + 0.0) * SRp); b_ = int(((s + 1) * E8) * SRp)
        a = max(0, a); b_ = min(len(y), b_)
        if b_ > a: v[s] = np.sqrt((y[a:b_] ** 2).mean())
    slot_rms[k] = v
lead = slot_rms["01_Lead"]
others_keys = ["02_Strings", "03_Piano", "04_Guitar", "05_Banjo", "06_Bass", "07_Drums"]
rest = np.sqrt(sum(slot_rms[k] ** 2 for k in others_keys))
print("\nlead-to-rest dB at melody onset slots (v4 stems):")
ltr = []
for x in ms:
    s = x["slot"]
    # active during note: max over note duration slots
    sl = slice(s, min(N_SLOT, s + max(1, x["dur8"])))
    l = np.sqrt((lead[sl] ** 2).mean()); r = np.sqrt((rest[sl] ** 2).mean())
    ltr.append(20 * np.log10((l + 1e-9) / (r + 1e-9)))
ltr = np.array(ltr)
print("  mean %.1f dB median %.1f dB; <0 dB (lead quieter than rest): %d/127; <-3 dB: %d; >+3dB: %d" % (ltr.mean(), np.median(ltr), (ltr < 0).sum(), (ltr < -3).sum(), (ltr > 3).sum()))
for nm, a, z in SECTIONS:
    sub = [ltr[i] for i, x in enumerate(ms) if a <= x["bar"] <= z]
    if sub: print("   %-5s mean lead-to-rest %.1f dB (n=%d)" % (nm, np.mean(sub), len(sub)))
# per-stem per-section RMS
print("part stem RMS dB by section (parts_v4):")
hdr = "       " + " ".join(f"{nm:>7s}" for nm, _, _ in SECTIONS)
print(hdr)
for k, v in slot_rms.items():
    vals = []
    for nm, a, z in SECTIONS:
        vals.append(20 * np.log10(np.sqrt((v[a * 12:(z + 1) * 12] ** 2).mean()) + 1e-9))
    print(f"  {k:14s} " + " ".join(f"{x:7.1f}" for x in vals))
# whole rms
print("  whole: " + "  ".join(f"{k}={20*np.log10(np.sqrt((v**2).mean())+1e-9):.1f}" for k, v in slot_rms.items()))
R["stem_slot_rms"] = {k: v.tolist() for k, v in slot_rms.items()}

# ============================================================
# 3. HARMONY
# ============================================================
print("\n================ 3. HARMONY ================")
# score chroma per beat
score_ch = np.zeros((N_BEAT, 12))
score_bass = [None] * N_BEAT
bass_snd = sorted(sounding["6 Bass"])
beat_dur = 3 * E8
for b in range(N_BEAT):
    t0 = b * beat_dur; t1 = t0 + beat_dur
    for part in PITCHED:
        for a, z, m in sounding[part]:
            ov = min(z, t1) - max(a, t0)
            if ov > 0.02:
                score_ch[b, m % 12] += ov
    # bass at beat: sounding at t0+0.06 else first onset within beat
    cur = [m for a, z, m in bass_snd if a <= t0 + 0.08 < z]
    if cur: score_bass[b] = min(cur)
    else:
        cand = [(a, m) for a, z, m in bass_snd if t0 <= a < t1]
        if cand: score_bass[b] = min(cand, key=lambda x: x[0])[1]
score_ch_n = score_ch / (np.linalg.norm(score_ch, axis=1, keepdims=True) + 1e-9)
o_ch_n = o_chroma / (np.linalg.norm(o_chroma, axis=1, keepdims=True) + 1e-9)
m_ch_n = m_chroma / (np.linalg.norm(m_chroma, axis=1, keepdims=True) + 1e-9)
mid_n = mid_chroma / (np.linalg.norm(mid_chroma, axis=1, keepdims=True) + 1e-9)
cos_os = (score_ch_n * o_ch_n).sum(1)
cos_om = (o_ch_n * m_ch_n).sum(1)
cos_sm = (score_ch_n * m_ch_n).sum(1)
print("chroma cosine score-vs-orig: mean %.3f median %.3f p10 %.3f | render-vs-orig: mean %.3f median %.3f | score-vs-render: mean %.3f" % (cos_os.mean(), np.median(cos_os), np.percentile(cos_os, 10), cos_om.mean(), np.median(cos_om), cos_sm.mean()))
for nm, a, z in SECTIONS:
    sl = slice(a * 4, (z + 1) * 4)
    print("  %-5s score-vs-orig cos %.3f | render-vs-orig %.3f | score bpm-active" % (nm, cos_os[sl].mean(), cos_om[sl].mean()))
# root checks
root_src = {"07root": [d["root_pc"] for d in json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))["beat_chords"]]}
bass_pc = np.array([(b % 12) if b is not None else -1 for b in score_bass])
low_top = low_beat.argmax(1)
och_top = o_chroma.argmax(1)
mch_top = m_chroma.argmax(1)
def acc(a, b): return float(np.mean(a == b))
print("bass part pc == 07 root_pc: %.3f (%d/288)" % (acc(bass_pc, np.array(root_src["07root"])), int((bass_pc == np.array(root_src["07root"])).sum())))
print("score bass pc == orig low_beat top pc: %.3f ; == orig chroma top pc: %.3f ; == render chroma top pc: %.3f" % (acc(bass_pc, low_top), acc(bass_pc, och_top), acc(bass_pc, mch_top)))
print("score bass pc in G-minor scale: %.3f" % np.mean([p in SCALE for p in bass_pc if p >= 0]))
# chroma membership: score pcs in orig chroma top-5?
top5_hit = []
for b in range(N_BEAT):
    sset = set(np.where(score_ch[b] > 0)[0].tolist())
    top5 = set(np.argsort(o_chroma[b])[::-1][:5].tolist())
    if sset: top5_hit.append(len(sset & top5) / len(sset))
print("avg fraction of score pcs inside orig chroma top-5: %.3f" % np.mean(top5_hit))
# worst beats
print("\nworst 25 beats by chroma cosine (score vs orig):")
worst = np.argsort(cos_os)[:25]
wb = []
for b in worst:
    bar, bi = b // 4, b % 4
    sset = [PCN[i] for i in np.where(score_ch[b] > 0)[0]]
    otop = [PCN[i] for i in np.argsort(o_chroma[b])[::-1][:3]]
    st_ = [(PCN[i], round(float(score_ch[b, i]), 2)) for i in np.argsort(score_ch[b])[::-1][:4] if score_ch[b, i] > 0]
    wb.append({"beat": int(b), "bar": int(bar), "beat_in_bar": int(bi), "cos": float(cos_os[b]), "render_cos": float(cos_om[b]), "score_pcs": st_, "orig_top": otop, "bass": PCN[int(bass_pc[b])] if bass_pc[b] >= 0 else None, "t_orig": round(BAR0 + b * beat_dur, 2)})
    print("  beat %3d bar %2d.%d t=%6.2f cos=%.2f (render %.2f) bass=%-2s score=%s orig_top=%s" % (b, bar, bi + 1, BAR0 + b * beat_dur, cos_os[b], cos_om[b], wb[-1]["bass"], st_, otop))
# per-bar worst (mean of 4 beats)
bar_cos = cos_os.reshape(72, 4).mean(1)
print("\nworst 15 bars by mean chroma cos:")
for b in np.argsort(bar_cos)[:15]:
    print("  bar %2d (%s) cos %.3f | render cos %.3f | score bass pcs %s | orig top %s" % (b, sec_of_bar(b), bar_cos[b], cos_om[b * 4:b * 4 + 4].mean(), [PCN[int(bass_pc[i])] for i in range(b * 4, b * 4 + 4)], [PCN[o_chroma[i].argmax()] for i in range(b * 4, b * 4 + 4)]))
# 分析数据 flags
ad = json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))["beat_chords"]
star = [d for d in ad if "*" in d["display"]]
q = [d for d in ad if "?" in d["display"]]
both = [d for d in ad if "*" in d["display"] or "?" in d["display"]]
src_cnt = collections.Counter(d["bass_src"] for d in ad)
print("\n07 分析数据 beat_chords (288): '*' %d (%.1f%%), '?' %d (%.1f%%), either %d (%.1f%%); bass_src %s" % (len(star), 100 * len(star) / 288, len(q), 100 * len(q) / 288, len(both), 100 * len(both) / 288, dict(src_cnt)))
by_sec = collections.defaultdict(list)
for d in ad:
    if "*" in d["display"] or "?" in d["display"]:
        by_sec[sec_of_bar(d["bar"])].append(d["bar"])
for k in by_sec:
    bs = sorted(set(by_sec[k]))
    print("   %-5s flagged beats %3d, bars %s" % (k, len(by_sec[k]), bs if len(bs) < 30 else f"{bs[:30]}..."))
# out-of-scale pcs in score
oos = 0; tot_ = 0
for b in range(N_BEAT):
    for pc in np.where(score_ch[b] > 0.05)[0]:
        tot_ += 1
        if pc not in SCALE: oos += 1
print("score sounding pc-beats out of G-minor scale: %d/%d = %.1f%%" % (oos, tot_, 100 * oos / tot_))
# note counts out of scale per part
for part in PITCHED:
    ns = nh[part]
    o = sum(1 for n in ns if n["midi"] is not None and (n["midi"] % 12) not in SCALE)
    print("   %-16s out-of-scale notes %d/%d" % (part, o, len(ns)))
R["harmony"] = {"bar_cos": bar_cos.tolist(), "beat_cos": cos_os.tolist(), "worst_beats": wb, "score_ch": score_ch.tolist(), "bass_pc": bass_pc.tolist()}

# ============================================================
# 6. REDUNDANCY / DENSITY / SUPPORT
# ============================================================
print("\n================ 6. REDUNDANCY / SUPPORT ================")
# sounding sets per slot
uni = collections.Counter(); pairs = collections.Counter(); multi3 = 0
poly = np.zeros(N_SLOT)
dup_inst = np.zeros(N_SLOT)
lead_dup = {"unison": 0, "octave": 0, "none": 0}
part_pairs = collections.Counter()
for s in range(N_SLOT):
    t = s * E8 + 0.05
    by_pitch = collections.defaultdict(set)
    for part in PITCHED:
        for a, z, m in sounding[part]:
            if a <= t < z:
                by_pitch[m].add(part)
    poly[s] = sum(len(v) for v in by_pitch.values())
    for m, ps in by_pitch.items():
        if len(ps) >= 2:
            dup_inst[s] += len(ps) - 1
            uni[(m, tuple(sorted(ps)))] += 1
            if len(ps) >= 3: multi3 += 1
            for p1 in ps:
                for p2 in ps:
                    if p1 < p2: part_pairs[(p1, p2)] += 1
    # melody at this slot?
    mp = [x["pitch"] for x in ms if x["slot"] == s]
    if mp:
        p = mp[0]
        others = set()
        for q in PITCHED:
            if q == "1 Lead Melody": continue
            for a, z, m in sounding[q]:
                if a <= t < z: others.add((q, m))
        if any(m == p for q, m in others): lead_dup["unison"] += 1
        elif any(abs(m - p) == 12 for q, m in others): lead_dup["octave"] += 1
        elif any(m % 12 == p % 12 for q, m in others): lead_dup["octave"] += 1
        else: lead_dup["none"] += 1
print("polyphony (pitched note instances sounding) per slot: mean %.2f median %.0f p90 %.0f max %.0f" % (poly.mean(), np.median(poly), np.percentile(poly, 90), poly.max()))
for nm, a, z in SECTIONS:
    sl = slice(a * 12, (z + 1) * 12)
    print("  %-5s poly mean %.1f max %.0f | unison-dup instances/slot %.2f | slots with any unison %.0f%%" % (nm, poly[sl].mean(), poly[sl].max(), dup_inst[sl].mean(), 100 * np.mean(dup_inst[sl] > 0)))
print("-> total unison-duplicate instances (slot-level): %d ; slots with >=3-part same pitch: %d" % (int(dup_inst.sum()), multi3))
print("top part pairs unison overlap (slots):", part_pairs.most_common(10))
print("top duplicated pitches (pitch, parts): ", [(nname(m), [p.split()[0] for p in ps], c) for (m, ps), c in uni.most_common(12)])
print("melody note slots: also in another pitched part unison=%d octave=%d none=%d (of %d)" % (lead_dup["unison"], lead_dup["octave"], lead_dup["none"], len(ms)))
# per-part support
print("\nper-part note support in original (own CQT rel, onset flux):")
flux_o = az["o_flux"]
flux_thr = np.percentile(flux_o, 70)
sup = {}
for part in PITCHED:
    ns = [n for n in nh[part] if n["midi"] is not None]
    rels = []
    for n in ns:
        s = int(round(n["t0"] / E8)); p = int(n["midi"])
        if s >= N_SLOT or p - 24 < 0 or p - 24 >= 96: continue
        row = cqt_o_max[s]
        if p < 55:
            den = row[0:36].max() + 1e-9
        else:
            den = row[36:72].max() + 1e-9
        rels.append(float(row[p - 24] / den))
    rels = np.array(rels)
    ons = np.array([flux_o[int(round(n["t0"] / E8))] >= flux_thr for n in ns if int(round(n["t0"] / E8)) < N_SLOT])
    sup[part] = {"median_rel": float(np.median(rels)), "mean_rel": float(rels.mean()), "lt025": float((rels < 0.25).mean()), "lt015": float((rels < 0.15).mean()), "onset_top30": float(ons.mean()),
                 "range": (int(min(n["midi"] for n in ns)), int(max(n["midi"] for n in ns))),
                 "p5_p95": (int(np.percentile([n["midi"] for n in ns], 5)), int(np.percentile([n["midi"] for n in ns], 95)))}
    print("  %-16s n=%4d rel med %.2f mean %.2f | <0.25 %.1f%% <0.15 %.1f%% | onset in orig top30%% flux %.1f%% | midi range %d-%d (p5-p95 %d-%d)" % (
        part, len(ns), sup[part]["median_rel"], sup[part]["mean_rel"], 100 * sup[part]["lt025"], 100 * sup[part]["lt015"], 100 * sup[part]["onset_top30"], *sup[part]["range"], *sup[part]["p5_p95"]))
# support by section for each part
print("\nper-part median CQT support by section:")
print("       " + " ".join(f"{nm:>6s}" for nm, _, _ in SECTIONS))
for part in PITCHED:
    vals = []
    for nm, a, z in SECTIONS:
        rels = []
        for n in nh[part]:
            if not (a <= n["bar"] <= z) or n["midi"] is None: continue
            s = int(round(n["t0"] / E8)); p = int(n["midi"])
            if s >= N_SLOT: continue
            row = cqt_o_max[s]
            den = row[0:36].max() + 1e-9 if p < 55 else row[36:72].max() + 1e-9
            rels.append(float(row[p - 24] / den))
        vals.append(np.median(rels) if rels else np.nan)
    print(f"  {part:14s} " + " ".join(f"{x:6.2f}" for x in vals))
R["redundancy"] = {"poly_mean": float(poly.mean()), "dup_total": int(dup_inst.sum()), "lead_dup": lead_dup, "support": sup}
(OUT / "analysis_mel_harm_red.json").write_text(json.dumps(R, ensure_ascii=False), encoding="utf-8")
print("\nsaved analysis_mel_harm_red.json")
