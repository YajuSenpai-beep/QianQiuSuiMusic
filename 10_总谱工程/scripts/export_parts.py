"""Split a multi-part MusicXML into single-part MusicXML files for per-stem rendering.

Usage: python export_parts.py <score.musicxml> <out_dir>
Writes 01_Lead.musicxml ... 07_Drums.musicxml (part order based) into out_dir.
"""
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

NAMES = ["01_Lead", "02_Strings", "03_Piano", "04_Guitar", "05_Banjo", "06_Bass", "07_Drums"]

def main(src, out_dir):
    src = Path(src); out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    tree = ET.parse(src)
    root = tree.getroot()
    part_list = root.find("part-list")
    score_parts = part_list.findall("score-part")
    parts = root.findall("part")
    assert len(score_parts) == len(parts), (len(score_parts), len(parts))
    # map part id -> score-part element (ids are equal in music21 and our injected drum part)
    sp_by_id = {sp.attrib["id"]: sp for sp in score_parts}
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

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: export_parts.py <score.musicxml> <out_dir>")
    main(sys.argv[1], sys.argv[2])
