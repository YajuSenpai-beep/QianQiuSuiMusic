# -*- coding: utf-8 -*-
import json, sys, os
from pathlib import Path
import numpy as np

ROOT = Path(r"C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral")
print("== npz ==")
z = np.load(r"D:\transcribe_work\qianqiu_evidence.npz")
for k in z.files:
    a = z[k]
    print(k, a.shape, a.dtype, float(a.min()), float(a.max()))

print("\n== analysis json ==")
d = json.loads((ROOT / "07_成品/分析数据.json").read_text(encoding="utf-8"))
print(type(d), list(d.keys()) if isinstance(d, dict) else len(d))
for k, v in d.items():
    if isinstance(v, list):
        print(k, "list", len(v), "first:", str(v[0])[:400] if v else None)
    elif isinstance(v, dict):
        print(k, "dict", list(v.keys())[:20], str(v)[:300])
    else:
        print(k, v)

print("\n== dettato json ==")
dj = json.loads((ROOT / "05_Dettato/千秋岁_dettato.json").read_text(encoding="utf-8"))
print(type(dj), list(dj.keys()) if isinstance(dj, dict) else len(dj))
if isinstance(dj, dict):
    for k, v in dj.items():
        print(" ", k, type(v), (len(v) if hasattr(v, "__len__") else v), str(v)[:300])
else:
    print(str(dj[0])[:400])

print("\n== v5 musicxml head ==")
xml = (ROOT / "10_总谱工程/千秋岁_总谱_v5.musicxml").read_text(encoding="utf-8")
print(len(xml))
print(xml[:1500])

print("\n== parts_v4 ==")
for p in sorted((ROOT / "10_总谱工程/renders/parts_v4").iterdir()):
    print(p.name, p.stat().st_size)

print("\n== scripts in 10 ==")
for p in sorted((ROOT / "10_总谱工程/scripts").iterdir()):
    print(p.name, p.stat().st_size)

print("\n== 06 grid ==")
print((ROOT / "06_骨架/grid.json").read_text(encoding="utf-8"))
