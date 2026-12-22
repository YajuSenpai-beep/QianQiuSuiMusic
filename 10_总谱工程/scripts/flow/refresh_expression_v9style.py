#!/usr/bin/env python3
"""Refresh v9-style expression marks for a composed score after note layers changed (integrator helper).

Keeps the existing full dynamics list (all 23 v11 dynamics) and regenerates Lead phrase slurs/accents/
tenuto, Piano pedal, Strings wedges and extra Piano/Guitar dynamics for the current note layers by
running expression_layer.apply_expression_v9 on a no-expression rendering and exporting the marks.

Run with D:\\MinerU\\venv\\Scripts\\python.exe from repo root:
  python 10_总谱工程/scripts/flow/refresh_expression_v9style.py --layers layers --version v12 \
      --config configs/config_v12.json --out 10_总谱工程/千秋岁_总谱_v12.musicxml
"""
import argparse
import copy
import json
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
import contracts as C  # noqa: E402
import compose_score as CS  # noqa: E402
import export_layers as EL  # noqa: E402
import expression_layer as X  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers", default=str(ROOT / "layers"))
    ap.add_argument("--version", default="v12")
    ap.add_argument("--config", default=str(ROOT / "configs" / "config_v12.json"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--dynamics-from", default=None,
                    help="expression json to take the full dynamics list from (default: current layer)")
    args = ap.parse_args()
    layers_dir = Path(args.layers); version = args.version
    cur_expr_path = layers_dir / C.layer_filename("expression", version)
    src_expr_path = Path(args.dynamics_from) if args.dynamics_from else cur_expr_path
    if not src_expr_path.exists():
        src_expr_path = layers_dir / C.layer_filename("expression", "v11")
    src_expr = json.loads(src_expr_path.read_text(encoding="utf-8"))
    dynamics = copy.deepcopy(src_expr.get("dynamics", []))

    with tempfile.TemporaryDirectory() as td:
        core = Path(td) / "core.musicxml"
        CS.compose(layers_dir, version, args.config, core, allow_overlap=False, expression=False)
        tmp_expr = Path(td) / "expr.musicxml"
        tmp_expr.write_bytes(core.read_bytes())
        stats_v9 = X.apply_expression_v9(tmp_expr)
        root = ET.parse(str(tmp_expr)).getroot()
        fresh = EL.export_expression(root, EL._part_names(root))

    spec = {
        "layer": "expression",
        "version": version,
        "dynamics": dynamics,
        "directives": fresh["directives"],
        "note_marks": fresh["note_marks"],
        "metadata": {
            "generator": "refresh_expression_v9style.py (apply_expression_v9 on current layers)",
            "dynamics_source": str(src_expr_path.name),
            "v9_stats": stats_v9,
        },
    }
    C.validate_expression_dict(spec)
    C.save_json(cur_expr_path, spec)
    print(f"refreshed {cur_expr_path}: dynamics={len(spec['dynamics'])} directives={len(spec['directives'])} "
          f"note_marks={len(spec['note_marks'])} v9_stats={stats_v9}")

    summ = CS.compose(layers_dir, version, args.config, Path(args.out), allow_overlap=False, expression=True)
    print(json.dumps(summ, ensure_ascii=False, indent=1))
    if summ["expression"].get("missing_targets", 0) != 0:
        raise SystemExit("expression missing_targets != 0 after refresh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
