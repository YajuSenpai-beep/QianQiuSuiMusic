# -*- coding: utf-8 -*-
import json
from pathlib import Path
import numpy as np
ROOT = Path(r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral")
OUT = ROOT / "12_挑刺审查/scripts_content/data"
E8 = 0.21506; BAR0 = 0.48332; BAR = 12 * E8; N_BEAT = 288
SECTIONS = [("Intro", 0, 4), ("A", 5, 18), ("B", 19, 34), ("C", 35, 43), ("D", 44, 50), ("E", 51, 67), ("Outro", 68, 71)]
PCN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
cz = np.load(OUT / "cqt.npz"); om = cz["cqt_o_max"]; mm = cz["cqt_m_max"]
ev = np.load(r"D:\transcribe_work\qianqiu_evidence.npz"); ev_mid = ev["mid_chroma"]
def mid_chroma(C, lo=36, hi=84):
    ch = np.zeros((N_BEAT, 12))
    for b in range(N_BEAT):
        v = (C[3 * b:3 * b + 3, lo:hi] ** 2).mean(0)
        for k in range(hi - lo): ch[b, k % 12] += v[k]
    return ch
oc = mid_chroma(om); mc = mid_chroma(mm)
R_ = json.loads((OUT / "analysis_mel_harm_red.json").read_text(encoding="utf-8"))
score_ch = np.array(R_["harmony"]["score_ch"])
def norm(x): return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)
cos_sm = (norm(score_ch) * norm(oc)).sum(1)
cos_rm = (norm(oc) * norm(mc)).sum(1)
cos_ev = (norm(score_ch) * norm(ev_mid)).sum(1)
print("mid-chroma(C4-B7) cosine score-vs-orig: mean %.3f median %.3f | render-vs-orig: mean %.3f median %.3f | score-vs-evidence_mid: %.3f" % (cos_sm.mean(), np.median(cos_sm), cos_rm.mean(), np.median(cos_rm), cos_ev.mean()))
for nm, a, z in SECTIONS:
    sl = slice(a * 4, (z + 1) * 4)
    print("  %-5s score-vs-orig %.3f | render-vs-orig %.3f" % (nm, cos_sm[sl].mean(), cos_rm[sl].mean()))
bar_cos = cos_sm.reshape(72, 4).mean(1); bar_rm = cos_rm.reshape(72, 4).mean(1)
print("worst 15 bars (score vs orig mid-chroma):")
for b in np.argsort(bar_cos)[:15]:
    print("  bar %2d %-5s cos %.3f render %.3f | score pcs %s | orig mid top %s" % (b, [s[0] for s in SECTIONS if s[1] <= b <= s[2]][0], bar_cos[b], bar_rm[b],
          [PCN[i] for i in np.where(score_ch[b * 4:b * 4 + 4].sum(0) > 0)[0]], [PCN[int(oc[i].argmax())] for i in range(b * 4, b * 4 + 4)]))
print("worst 15 beats (score vs orig mid-chroma, non-empty):")
nonempty = [b for b in range(N_BEAT) if score_ch[b].sum() > 0]
for b in sorted(nonempty, key=lambda x: cos_sm[x])[:15]:
    print("  beat %3d bar %2d.%d t=%6.2f cos %.2f (render %.2f) | score %s | orig mid top %s" % (b, b // 4, b % 4 + 1, BAR0 + b * 3 * E8, cos_sm[b], cos_rm[b],
          [(PCN[i], round(float(score_ch[b, i]), 1)) for i in np.argsort(score_ch[b])[::-1][:4] if score_ch[b, i] > 0], [PCN[i] for i in np.argsort(oc[b])[::-1][:3]]))
# render vs orig worst bars
print("worst 10 bars (render vs orig mid-chroma):")
for b in np.argsort(bar_rm)[:10]:
    print("  bar %2d %-5s render-vs-orig %.3f" % (b, [s[0] for s in SECTIONS if s[1] <= b <= s[2]][0], bar_rm[b]))
# overall mid-chroma top pc agreement orig vs render
print("orig mid top-1 pc == render mid top-1 pc: %.1f%%" % (100 * np.mean(oc.argmax(1) == mc.argmax(1))))
# update worst windows using mid chroma
az = np.load(OUT / "audio_slot.npz")
wins = json.loads((OUT / "worst_windows_corrected.json").read_text(encoding="utf-8"))
for w in wins:
    w0 = w["w0"]; w["chroma_d2"] = float(1 - cos_rm[w0 * 4:w0 * 4 + 16].mean())
print("window chroma_d2 (render-vs-orig mid chroma):", [(w["w0"], round(w["chroma_d2"], 2)) for w in wins])
