#!/usr/bin/env python3
"""One-command gate runner for 千秋岁 score candidates (W0 scaffold, stdlib only).

Steps:
  1. optional contract validation of layer JSONs (--layers DIR --version vX; strict unless --allow-overlap)
  2. basic MusicXML structural check (7 parts x 72 measures, drum kit first instrument)
  3. run audit_score.py with D:\\Python\\python.exe (full audio audit when --render is given)
  4. compare every gate status against a baseline audit JSON (default: v11) + key metric deltas
  5. optional regression test scripts (--regression-test script.py ...)
  6. write <name>_gates.json + <name>_gates.md into --out-dir

Exit codes: 0 = pass; 1 = candidate has a blocking FAIL; 2 = regression vs baseline / setup error.
With --allow-baseline-fails, FAILs already present in the baseline do not block (still reported).
"""
import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "10_总谱工程"
FLOW = Path(__file__).resolve().parent
sys.path.insert(0, str(FLOW))
import contracts as C  # noqa: E402

RANK = {"PASS": 0, "WARN": 1, "FAIL": 2}
AUDIT_PY = Path(r"D:\Python\python.exe")
DEFAULT_BASELINE = OUT / "audits" / "v11_audit.json"


def check_xml_basic(xml_path):
    issues = []
    try:
        root = ET.parse(str(xml_path)).getroot()
    except Exception as e:  # noqa: BLE001
        return [f"xml parse error: {type(e).__name__}: {e}"]
    part_list = root.find("part-list")
    if part_list is None:
        return ["missing part-list"]
    score_parts = part_list.findall("score-part")
    names = [sp.findtext("part-name") for sp in score_parts]
    if len(score_parts) != 7:
        issues.append(f"expected 7 parts, got {len(score_parts)}")
    if names != list(C.PART_LAYER.keys()):
        issues.append(f"part names/order mismatch: {names}")
    parts = root.findall("part")
    if len(parts) != 7:
        issues.append(f"expected 7 <part>, got {len(parts)}")
    for p in parts:
        nm = len(p.findall("measure"))
        if nm != C.N_BARS:
            issues.append(f"part {p.get('id')} has {nm} measures (expected {C.N_BARS})")
    drum_sp = next((sp for sp in score_parts if sp.findtext("part-name") == C.DRUM_PART), None)
    if drum_sp is not None:
        sis = drum_sp.findall("score-instrument")
        first = sis[0].findtext("instrument-name") if sis else None
        if first != "Drum Kit":
            issues.append(f"drums first score-instrument must be 'Drum Kit', got {first!r}")
    return issues


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def checks_to_map(audit):
    return {c["name"]: c for c in audit.get("checks", [])}


def metric_summary(audit):
    ns = audit.get("notation", {})
    mel = ns.get("melody", {})
    sup = audit.get("support", {})
    harm = audit.get("harmony", {})
    prod = audit.get("production", {})
    ww = audit.get("worst_windows", [])
    checks = checks_to_map(audit)

    def find_check(prefix):
        for k, v in checks.items():
            if k.startswith(prefix):
                return v
        return None

    sec_band = find_check("分段频带")
    sec_rms = find_check("分段 RMS")
    weak = find_check("有音高音符弱音频证据")
    red = find_check("声部冗余")
    loud = prod.get("loudness", {}).get("loud_env_corr")
    onset = prod.get("onset", {}).get("full_best_corr")
    stereo = prod.get("stereo", {}).get("mock", {}).get("corr_LR")
    return {
        "harmony_mean_cos_nonempty": harm.get("mean_cos_nonempty_beats"),
        "harmony_section_mean_cos": harm.get("section_mean_cos"),
        "melody_notes": mel.get("notes"),
        "melody_top1_pct": ((sup.get("per_part", {}).get("1 Lead Melody", {}) or {}).get("mid_region_top1_pct")
                            if sup.get("per_part", {}).get("1 Lead Melody") is not None else None),
        "melody_doubled_pct": mel.get("doubled_same_midi_pct"),
        "melody_empty_bars": mel.get("empty_bars"),
        "melody_leaps_ge9": mel.get("leaps_ge9"),
        "melody_max_leap": mel.get("max_leap"),
        "weak_support_pct": sup.get("overall", {}).get("rel_lt_0.25_pct"),
        "weak_support_check": weak.get("value") if weak else None,
        "section_band_value": sec_band.get("value") if sec_band else None,
        "section_band_status": sec_band.get("status") if sec_band else None,
        "section_rms_value": sec_rms.get("value") if sec_rms else None,
        "redundancy_value": red.get("value") if red else None,
        "worst_window_mae": ww[0].get("band_mae_dB") if ww else None,
        "loudness_corr": loud,
        "onset_corr": onset,
        "stereo_corr_LR": stereo,
        "rms_dB": prod.get("rms_dB"),
        "global_bands_dB": {k: v.get("diff_dB") for k, v in (prod.get("bands") or {}).items()},
    }


def compare_checks(base, cand):
    bmap, cmap = checks_to_map(base), checks_to_map(cand)
    regressions, improvements, changed, missing = [], [], [], []
    for name, bc in bmap.items():
        cc = cmap.get(name)
        if cc is None:
            missing.append(name)
            continue
        bs, cs = bc.get("status"), cc.get("status")
        rec = {"name": name, "baseline": bs, "candidate": cs,
               "baseline_value": bc.get("value"), "candidate_value": cc.get("value")}
        if RANK.get(cs, 0) > RANK.get(bs, 0):
            regressions.append(rec)
        elif RANK.get(cs, 0) < RANK.get(bs, 0):
            improvements.append(rec)
        elif bs != cs or bc.get("value") != cc.get("value"):
            changed.append(rec)
    extra = [name for name in cmap if name not in bmap]
    return {"regressions": regressions, "improvements": improvements, "changed": changed,
            "missing_in_candidate": missing, "extra_in_candidate": extra}


def run_cmd(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    return {"cmd": [str(x) for x in cmd], "returncode": p.returncode,
            "stdout_tail": p.stdout[-2000:], "stderr_tail": p.stderr[-2000:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--render", default=None)
    ap.add_argument("--stems-dir", default=None)
    ap.add_argument("--layers", default=None, help="layer JSON dir to contract-validate")
    ap.add_argument("--version", default=None)
    ap.add_argument("--allow-overlap", action="store_true",
                    help="baseline replay only; v12+ must not use this")
    ap.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    ap.add_argument("--out-dir", default=str(OUT / "audits"))
    ap.add_argument("--skip-audio", action="store_true")
    ap.add_argument("--allow-baseline-fails", action="store_true")
    ap.add_argument("--regression-test", action="append", default=[])
    ap.add_argument("--python", default=str(AUDIT_PY))
    args = ap.parse_args()

    out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    report = {"name": args.name, "xml": str(args.xml), "baseline": str(args.baseline),
              "contract": None, "structure_issues": [], "audit": None, "tests": [],
              "blocking": [], "warnings": []}
    rc = 0

    # 1 contract validation
    if args.layers:
        if not args.version:
            raise SystemExit("--layers requires --version")
        try:
            layers = C.validate_layer_set(args.layers, args.version, allow_overlap=args.allow_overlap)
            report["contract"] = {
                "status": "PASS",
                "notes": {k: len(v.notes) for k, v in layers.items() if not isinstance(v, dict)},
                "expression": ("present" if "expression" in layers else "absent"),
            }
        except Exception as e:  # noqa: BLE001
            report["contract"] = {"status": "FAIL", "error": f"{type(e).__name__}: {e}"}
            report["blocking"].append(f"contract: {e}")

    # 2 structure
    report["structure_issues"] = check_xml_basic(args.xml)
    if report["structure_issues"]:
        report["blocking"].append("structure: " + "; ".join(report["structure_issues"]))

    # 3 audit
    audit_dir = out_dir / "audit_runs"
    audit_dir.mkdir(parents=True, exist_ok=True)
    cmd = [args.python, str(FLOW / "audit_score.py"), "--xml", str(Path(args.xml).resolve()),
           "--name", args.name, "--out-dir", str(audit_dir)]
    if args.render and not args.skip_audio:
        cmd += ["--render", str(Path(args.render).resolve())]
        if args.stems_dir:
            cmd += ["--stems-dir", str(Path(args.stems_dir).resolve())]
    else:
        cmd += ["--skip-audio"]
    print("running audit...", flush=True)
    ar = run_cmd(cmd)
    report["audit_cmd"] = ar
    audit_path = audit_dir / f"{args.name}_audit.json"
    if ar["returncode"] != 0 or not audit_path.exists():
        report["blocking"].append(f"audit_score failed rc={ar['returncode']}: {ar['stderr_tail'][-400:]}")
        cand = None
    else:
        cand = load_json(audit_path)
        report["audit"] = str(audit_path)
        report["candidate_metrics"] = metric_summary(cand)

    # 4 compare
    if cand is not None and Path(args.baseline).exists():
        base = load_json(args.baseline)
        cmp = compare_checks(base, cand)
        report["baseline_metrics"] = metric_summary(base)
        report["compare"] = cmp
        if cmp["regressions"]:
            report["blocking"].append(f"{len(cmp['regressions'])} gate regression(s) vs baseline")
        if cmp.get("missing_in_candidate") and not args.skip_audio:
            report["blocking"].append(f"{len(cmp['missing_in_candidate'])} baseline gate(s) missing in candidate audit")
        base_fails = {c["name"] for c in base.get("checks", []) if c["status"] == "FAIL"}
        cand_fails = [c for c in cand.get("checks", []) if c["status"] == "FAIL"]
        new_fails = [c["name"] for c in cand_fails if c["name"] not in base_fails]
        old_fails = [c["name"] for c in cand_fails if c["name"] in base_fails]
        report["candidate_fails"] = [c["name"] for c in cand_fails]
        report["new_fails_vs_baseline"] = new_fails
        report["pre_existing_baseline_fails"] = old_fails
        if new_fails:
            report["blocking"].append(f"{len(new_fails)} new FAIL gate(s)")
        if old_fails:
            if args.allow_baseline_fails:
                report["warnings"].append(f"{len(old_fails)} pre-existing baseline FAIL(s) allowed")
            else:
                report["blocking"].append(f"{len(old_fails)} FAIL gate(s) (use --allow-baseline-fails for baseline)")
    elif cand is not None:
        report["warnings"].append(f"baseline not found: {args.baseline}")

    # 5 regression tests
    for script in args.regression_test:
        sp = Path(script)
        if not sp.is_absolute():
            sp = ROOT / sp
        r = run_cmd([args.python, str(sp)])
        report["tests"].append({"script": str(sp), "returncode": r["returncode"],
                                "stdout_tail": r["stdout_tail"][-800:], "stderr_tail": r["stderr_tail"][-800:]})
        if r["returncode"] != 0:
            report["blocking"].append(f"regression test failed: {sp.name}")

    if report["blocking"]:
        rc = 2 if any("regression" in b or "contract" in b for b in report["blocking"]) else 1
    report["exit_code"] = rc
    C.save_json(out_dir / f"{args.name}_gates.json", report)

    # markdown
    L = [f"# 门禁运行：{args.name}", "",
         f"- XML：`{args.xml}`", f"- 基线：`{args.baseline}`",
         f"- 契约：{report['contract']['status'] if report['contract'] else '未检查'}",
         f"- 结构问题：{report['structure_issues'] or '无'}",
         f"- 退出码：**{rc}**（0 通过 / 1 FAIL / 2 回归或设置错误）", ""]
    if "compare" in report:
        cmp = report["compare"]
        L += ["## 与基线比", "",
              f"- 回归：{len(cmp['regressions'])}，改善：{len(cmp['improvements'])}，缺失检查：{len(cmp['missing_in_candidate'])}，候选新增检查：{len(cmp.get('extra_in_candidate', []))}", ""]
        if cmp.get("extra_in_candidate"):
            L.append("- 候选新增门禁（基线无）：" + ", ".join(cmp["extra_in_candidate"]))
            L.append("")
        if cmp["regressions"]:
            L += ["| 回归检查 | 基线 | 候选 |", "|---|---|---|"]
            for r in cmp["regressions"]:
                L.append(f"| {r['name']} | {r['baseline']} ({r['baseline_value']}) | {r['candidate']} ({r['candidate_value']}) |")
            L.append("")
        if cmp["improvements"]:
            L += ["| 改善检查 | 基线 | 候选 |", "|---|---|---|"]
            for r in cmp["improvements"]:
                L.append(f"| {r['name']} | {r['baseline']} ({r['baseline_value']}) | {r['candidate']} ({r['candidate_value']}) |")
            L.append("")
        bm, cm = report.get("baseline_metrics", {}), report.get("candidate_metrics", {})
        keys = ["harmony_mean_cos_nonempty", "melody_top1_pct", "melody_doubled_pct", "melody_empty_bars",
                "melody_leaps_ge9", "weak_support_pct", "section_band_value", "section_rms_value",
                "redundancy_value", "worst_window_mae", "loudness_corr", "onset_corr", "stereo_corr_LR", "rms_dB"]
        L += ["## 指标 delta", "", "| 指标 | 基线 | 候选 |", "|---|---|---|"]
        for k in keys:
            L.append(f"| {k} | {bm.get(k)} | {cm.get(k)} |")
        L.append("")
    if report.get("new_fails_vs_baseline"):
        L.append("- 新 FAIL：" + ", ".join(report["new_fails_vs_baseline"]))
    if report.get("pre_existing_baseline_fails"):
        L.append("- 基线已有 FAIL：" + ", ".join(report["pre_existing_baseline_fails"]))
    if report["blocking"]:
        L += ["", "## 阻塞项", ""] + [f"- {b}" for b in report["blocking"]]
    if report["warnings"]:
        L += ["", "## 警告", ""] + [f"- {w}" for w in report["warnings"]]
    if report["tests"]:
        L += ["", "## 回归测试", ""] + [f"- {Path(t['script']).name}: rc={t['returncode']}" for t in report["tests"]]
    (out_dir / f"{args.name}_gates.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"gates: exit_code={rc} blocking={len(report['blocking'])}")
    for b in report["blocking"]:
        print("  BLOCK:", b)
    for w in report["warnings"]:
        print("  WARN:", w)
    return rc


if __name__ == "__main__":
    sys.exit(main())
