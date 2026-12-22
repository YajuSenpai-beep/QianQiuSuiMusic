"""Run compose + MuseScore + quick bands (optionally full audit) for a candidate accompaniment JSON."""
import argparse, json, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FLOW = ROOT / "10_总谱工程" / "scripts" / "flow"
PY_M = r"D:\MinerU\venv\Scripts\python.exe"
PY_A = r"D:\Python\python.exe"
MUSE = r"E:/musescore4/bin/MuseScore4.exe"

def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        print(p.stdout[-1500:]); print(p.stderr[-1500:])
        raise SystemExit(f"cmd failed: {cmd}")
    return p

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--acc", required=True, help="accompaniment layer json")
    ap.add_argument("--name", required=True)
    ap.add_argument("--full-audit", action="store_true")
    ap.add_argument("--layers-dir", default=str(ROOT / "layers"))
    args = ap.parse_args()
    out = ROOT / "agents" / "accompaniment" / "exp" / args.name
    out.mkdir(parents=True, exist_ok=True)
    ld = out / "layers"; ld.mkdir(exist_ok=True)
    for role in ["melody", "harmony_bass", "drums", "expression"]:
        shutil.copy2(Path(args.layers_dir) / f"{role}_v12.json", ld / f"{role}_v12.json")
    shutil.copy2(args.acc, ld / "accompaniment_v12.json")
    xml = out / "score.musicxml"; mp3 = out / "score.mp3"
    r = run([PY_M, str(FLOW / "compose_score.py"), "--layers", str(ld), "--version", "v12",
             "--config", str(ROOT / "configs" / "config_v12.json"), "--out", str(xml), "--allow-overlap"])
    print("compose ok")
    run([MUSE, "-f", "-b", "192", "-o", str(mp3), str(xml)])
    print("render ok", mp3)
    q = run([PY_A, str(ROOT / "agents/accompaniment/exp/quick_bands.py"), str(mp3)])
    print(q.stdout)
    if args.full_audit:
        ad = out / "audit"; ad.mkdir(exist_ok=True)
        r = run([PY_A, str(FLOW / "audit_score.py"), "--xml", str(xml), "--name", args.name,
                 "--render", str(mp3), "--out-dir", str(ad)])
        print(r.stdout[-4000:])

if __name__ == "__main__":
    main()
