"""Split a multi-part MusicXML into single-part MusicXML files for per-stem rendering.

Usage:
  python export_parts.py <score.musicxml> <out_dir> [--wav] [--full-wav PATH] [--musescore EXE]
Writes 01_Lead.musicxml ... 07_Drums.musicxml (part order based) into out_dir.
Optional (production, Agent F):
  --wav            also render each part XML to <out_dir>/<name>.wav with MuseScore CLI
  --full-wav PATH  also render the full score to PATH (WAV, 0 latency; mp3 output from
                   MuseScore CLI has +46 ms latency, so production mixes use WAV)
  --musescore EXE  MuseScore4 executable (default: E:/musescore4/bin/MuseScore4.exe)
Plain `export_parts.py <score> <out_dir>` keeps the original behaviour (XML only).
"""
import sys
import argparse
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

NAMES = ["01_Lead", "02_Strings", "03_Piano", "04_Guitar", "05_Banjo", "06_Bass", "07_Drums"]
DEFAULT_MUSESCORE = r"E:/musescore4/bin/MuseScore4.exe"


def export_xml(src, out_dir):
    """Split score into single-part XMLs; return list of (name, xml_path)."""
    src = Path(src); out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    tree = ET.parse(src)
    root = tree.getroot()
    part_list = root.find("part-list")
    score_parts = part_list.findall("score-part")
    parts = root.findall("part")
    assert len(score_parts) == len(parts), (len(score_parts), len(parts))
    # map part id -> score-part element (ids are equal in music21 and our injected drum part)
    sp_by_id = {sp.attrib["id"]: sp for sp in score_parts}
    written = []
    for idx, part in enumerate(parts):
        pid = part.attrib["id"]
        name = NAMES[idx] if idx < len(NAMES) else f"{idx+1:02d}_Part"
        new_root = ET.Element(root.tag, dict(root.attrib))
        for child in list(root):
            if child.tag == "part-list":
                new_pl = ET.SubElement(new_root, "part-list")
                new_pl.append(ET.fromstring(ET.tostring(sp_by_id[pid])))
            elif child.tag == "part":
                if child.attrib["id"] == pid:
                    new_root.append(ET.fromstring(ET.tostring(child)))
            else:
                new_root.append(ET.fromstring(ET.tostring(child)))
        out = out_dir / f"{name}.musicxml"
        ET.ElementTree(new_root).write(out, encoding="utf-8", xml_declaration=True)
        print("wrote", out)
        written.append((name, out))
    return written


def render_wav(musescore, score_path, out_wav):
    """Render a MusicXML to WAV via MuseScore CLI (0 latency)."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    exe = Path(musescore)
    if not exe.exists():
        raise FileNotFoundError(f"MuseScore not found: {exe}")
    cmd = [str(exe), "-f", "-o", str(out_wav.resolve()), str(Path(score_path).resolve())]
    print("render:", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not out_wav.exists():
        sys.stderr.write(r.stdout[-2000:] + "\n" + r.stderr[-2000:] + "\n")
        raise RuntimeError(f"MuseScore failed ({r.returncode}) for {score_path}")
    print("wrote", out_wav, f"{out_wav.stat().st_size/1e6:.1f} MB", flush=True)
    return out_wav


def main(src, out_dir, wav=False, full_wav=None, musescore=DEFAULT_MUSESCORE):
    written = export_xml(src, out_dir)
    if full_wav:
        render_wav(musescore, src, full_wav)
    if wav:
        for name, xml_path in written:
            render_wav(musescore, xml_path, Path(out_dir) / f"{name}.wav")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        raise SystemExit(0)
    # Backwards-compatible positional form: export_parts.py <score> <out_dir>
    if len(sys.argv) >= 3 and not sys.argv[1].startswith("-") and not sys.argv[2].startswith("-"):
        score = sys.argv[1]; out_dir = sys.argv[2]; rest = sys.argv[3:]
    else:
        score = out_dir = None; rest = sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("score_pos", nargs="?")
    ap.add_argument("out_dir_pos", nargs="?")
    ap.add_argument("--wav", action="store_true")
    ap.add_argument("--full-wav", default=None)
    ap.add_argument("--musescore", default=DEFAULT_MUSESCORE)
    args = ap.parse_args(rest)
    score = score or args.score_pos
    out_dir = out_dir or args.out_dir_pos
    if not score or not out_dir:
        raise SystemExit("usage: export_parts.py <score.musicxml> <out_dir> [--wav] [--full-wav PATH]")
    main(score, out_dir, wav=args.wav, full_wav=args.full_wav, musescore=args.musescore)
