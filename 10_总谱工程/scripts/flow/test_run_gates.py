#!/usr/bin/env python3
"""Tests for run_gates.py (baseline compare / exit codes / regression detection / regression hooks).

All runs use a temporary directory (never writes into 10_总谱工程/audits). Uses --skip-audio so each
run only executes audit_score's notation path (~1-2 s). Requires the D:\\Python environment
(audit_score imports librosa/numpy), same as the other test scripts.

Run with D:\\Python\\python.exe 10_总谱工程/scripts/flow/test_run_gates.py
"""
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FLOW = Path(__file__).resolve().parent
RUN_GATES = FLOW / "run_gates.py"
V11_XML = ROOT / "10_总谱工程" / "千秋岁_总谱_v11.musicxml"
V11_AUDIT = ROOT / "10_总谱工程" / "audits" / "v11_audit.json"
OUT_DIR = ROOT / "agents" / "eval"
PY = sys.executable


def run_gates(xml, name, out_dir, baseline=None, extra=None):
    cmd = [PY, str(RUN_GATES), "--xml", str(xml), "--name", name,
           "--skip-audio", "--out-dir", str(out_dir), "--python", PY]
    if baseline is not None:
        cmd += ["--baseline", str(baseline)]
    if extra:
        cmd += list(extra)
    p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    gates_json = Path(out_dir) / f"{name}_gates.json"
    gates_md = Path(out_dir) / f"{name}_gates.md"
    rep = json.loads(gates_json.read_text(encoding="utf-8")) if gates_json.exists() else None
    return {"returncode": p.returncode, "stdout": p.stdout[-2000:], "stderr": p.stderr[-2000:],
            "gates": rep, "gates_json_exists": gates_json.exists(), "gates_md_exists": gates_md.exists()}


def strip_expression_xml(src, dst):
    raw = Path(src).read_text(encoding="utf-8")
    raw2 = re.sub(r"<articulations>.*?</articulations>", "", raw, flags=re.S)
    raw2 = re.sub(r"<wedge\b[^>]*/>", "", raw2)
    raw2 = re.sub(r"<slur\b[^>]*/>", "", raw2)
    raw2 = re.sub(r"<pedal\b[^>]*/>", "", raw2)
    Path(dst).write_text(raw2, encoding="utf-8")


def break_structure_xml(src, dst):
    raw = Path(src).read_text(encoding="utf-8")
    # drop the first <measure ...>...</measure> block found (part 1 loses a measure)
    raw2 = re.sub(r"<measure[^>]*number=\"1\">.*?</measure>", "", raw, count=1, flags=re.S)
    Path(dst).write_text(raw2, encoding="utf-8")


def main():
    tmp = Path(tempfile.mkdtemp(prefix="qianqiu_run_gates_"))
    cases = []

    def add(name, ok, detail):
        cases.append({"case": name, "pass": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + ": " + str(detail)[:300])

    try:
        # A. baseline replay (skip-audio): original notation checks available; production checks missing
        out_a = tmp / "a"
        r = run_gates(V11_XML, "replay", out_a, baseline=V11_AUDIT)
        g = r["gates"] or {}
        missing = (g.get("compare") or {}).get("missing_in_candidate", [])
        ok = (r["returncode"] == 0 and r["gates_json_exists"] and r["gates_md_exists"]
              and g.get("exit_code") == 0 and len(missing) == 11  # 19 baseline - 8 original notation checks
              and g.get("contract") is None and not g.get("structure_issues"))
        add("baseline_replay_skip_audio_exit0", ok,
            {"rc": r["returncode"], "missing_in_candidate": len(missing), "blocking": g.get("blocking")})
        cand_audit = out_a / "audit_runs" / "replay_audit.json"
        add("audit_output_written_in_temp_only", cand_audit.exists() and str(out_a) in str(cand_audit), str(cand_audit))
        cand_doc = json.loads(cand_audit.read_text(encoding="utf-8"))
        check_names = [c["name"] for c in cand_doc["checks"]]

        # B. regression detection: candidate loses expression marks while baseline (skip-audio replay) PASS -> rc 2
        bad_xml = tmp / "v11_no_expr.musicxml"
        strip_expression_xml(V11_XML, bad_xml)
        out_b = tmp / "b"
        r = run_gates(bad_xml, "regress", out_b, baseline=cand_audit)
        g = r["gates"] or {}
        regs = (g.get("compare") or {}).get("regressions", [])
        ok = (r["returncode"] == 2 and g.get("exit_code") == 2 and len(regs) >= 1
              and any("表情/奏法记号" in x["name"] for x in regs)
              and any("regression" in b for b in g.get("blocking", [])))
        add("regression_vs_baseline_exit2", ok,
            {"rc": r["returncode"], "regressions": [x["name"] for x in regs], "blocking": g.get("blocking")})

        # C. new FAIL only (baseline lacks expression gate; candidate expression FAIL) -> exit code 1
        base_c = copy.deepcopy(cand_doc)
        base_c["checks"] = [c for c in base_c["checks"] if "表情/奏法记号" not in c["name"]]
        base_c_path = tmp / "base_no_expr_check.json"
        base_c_path.write_text(json.dumps(base_c, ensure_ascii=False, indent=1), encoding="utf-8")
        out_c = tmp / "c"
        r = run_gates(bad_xml, "noexpr", out_c, baseline=base_c_path)
        g = r["gates"] or {}
        new_fails = g.get("new_fails_vs_baseline", [])
        ok = (r["returncode"] == 1 and g.get("exit_code") == 1
              and any("表情/奏法记号" in x for x in new_fails)
              and any("new FAIL" in b for b in g.get("blocking", []))
              and not (g.get("compare") or {}).get("regressions"))
        add("new_fail_exit1", ok, {"rc": r["returncode"], "new_fails": new_fails, "blocking": g.get("blocking")})

        # D. --allow-baseline-fails: pre-existing FAIL in baseline is allowed -> exit 0; without flag -> exit 1
        noexpr_audit = out_c / "audit_runs" / "noexpr_audit.json"
        out_d1 = tmp / "d1"
        r1 = run_gates(bad_xml, "noexpr_nb", out_d1, baseline=noexpr_audit)
        g1 = r1["gates"] or {}
        out_d2 = tmp / "d2"
        r2 = run_gates(bad_xml, "noexpr_abf", out_d2, baseline=noexpr_audit, extra=["--allow-baseline-fails"])
        g2 = r2["gates"] or {}
        ok = (r1["returncode"] == 1 and any("pre-existing" in b or "FAIL gate(s)" in b for b in g1.get("blocking", []))
              and r2["returncode"] == 0 and g2.get("exit_code") == 0
              and any("pre-existing baseline FAIL" in w for w in g2.get("warnings", []))
              and any("表情/奏法记号" in x for x in g2.get("pre_existing_baseline_fails", []))
              and not g2.get("new_fails_vs_baseline"))
        add("allow_baseline_fails_toggle", ok,
            {"rc_without": r1["returncode"], "rc_with": r2["returncode"],
             "blocking_without": g1.get("blocking"), "warnings_with": g2.get("warnings")})

        # E. contract failure (missing version files) -> exit code 2
        out_e = tmp / "e"
        r = run_gates(V11_XML, "contract_bad", out_e, baseline=V11_AUDIT,
                      extra=["--layers", str(ROOT / "layers"), "--version", "v99_missing"])
        g = r["gates"] or {}
        ok = (r["returncode"] == 2 and g.get("contract", {}).get("status") == "FAIL"
              and any(b.startswith("contract:") for b in g.get("blocking", [])))
        add("contract_failure_exit2", ok, {"rc": r["returncode"], "contract": g.get("contract"), "blocking": g.get("blocking")})

        # F. structure issue (missing measure) -> exit code 1 (no baseline compare to isolate structure)
        bad_xml2 = tmp / "v11_bad_structure.musicxml"
        break_structure_xml(V11_XML, bad_xml2)
        out_f = tmp / "f"
        r = run_gates(bad_xml2, "bad_structure", out_f, baseline=tmp / "no_baseline.json")
        g = r["gates"] or {}
        ok = (r["returncode"] == 1 and bool(g.get("structure_issues"))
              and any(b.startswith("structure:") for b in g.get("blocking", [])))
        add("structure_issue_exit1", ok, {"rc": r["returncode"], "structure_issues": g.get("structure_issues"), "blocking": g.get("blocking")})

        # G. regression test hook: failing test script blocks with exit 2; passing script exit 0
        fail_test = tmp / "fail_test.py"
        fail_test.write_text("import sys\nprint('intentional fail')\nsys.exit(1)\n", encoding="utf-8")
        pass_test = tmp / "pass_test.py"
        pass_test.write_text("print('ok')\n", encoding="utf-8")
        out_g1 = tmp / "g1"
        r1 = run_gates(V11_XML, "test_hook_fail", out_g1, baseline=V11_AUDIT, extra=["--regression-test", str(fail_test)])
        g1 = r1["gates"] or {}
        out_g2 = tmp / "g2"
        r2 = run_gates(V11_XML, "test_hook_pass", out_g2, baseline=V11_AUDIT, extra=["--regression-test", str(pass_test)])
        g2 = r2["gates"] or {}
        ok = (r1["returncode"] == 2 and g1.get("tests") and g1["tests"][0]["returncode"] == 1
              and any("regression test failed" in b for b in g1.get("blocking", []))
              and r2["returncode"] == 0 and g2.get("tests") and g2["tests"][0]["returncode"] == 0)
        add("regression_test_hook", ok,
            {"fail_rc": r1["returncode"], "pass_rc": r2["returncode"],
             "fail_blocking": g1.get("blocking"), "fail_test_rc": (g1.get("tests") or [{}])[0].get("returncode")})

        # H. baseline missing -> warning (not blocking); audit still runs
        out_h = tmp / "h"
        r = run_gates(V11_XML, "missing_baseline", out_h, baseline=tmp / "does_not_exist.json")
        g = r["gates"] or {}
        ok = r["returncode"] == 0 and any("baseline not found" in w for w in g.get("warnings", []))
        add("missing_baseline_is_warning_only", ok, {"rc": r["returncode"], "warnings": g.get("warnings")})

        # I. new v12 drum-density gate appears in candidate checks (skip-audio: 8 original notation + 1 new)
        ok = any("鼓分段落活跃槽密度" in n for n in check_names) and len(check_names) == 9
        add("new_drum_density_gate_present_skip_audio", ok, {"n_checks": len(check_names), "last": check_names[-1]})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    n_pass = sum(1 for c in cases if c["pass"])
    res = {"n_cases": len(cases), "n_pass": n_pass, "n_fail": len(cases) - n_pass,
           "cases": cases, "note": "All runs used a temp dir and --skip-audio; exit codes 0/1/2 verified."}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "run_gates_tests.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["# run_gates.py 测试（基线对比 / 退出码 / 回归检测）", "",
         f"- 用例 {res['n_cases']}，通过 {res['n_pass']}，失败 {res['n_fail']}",
         "- 全部在临时目录运行（`--skip-audio`），不写正式 audits。", "",
         "| 用例 | 结果 | 细节 |", "|---|---|---|"]
    for c in cases:
        L.append(f"| {c['case']} | {'PASS' if c['pass'] else 'FAIL'} | {str(c['detail'])[:220].replace('|', '/')} |")
    (OUT_DIR / "run_gates_tests.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"run_gates tests: cases={res['n_cases']} pass={res['n_pass']} fail={res['n_fail']}")
    return 0 if res["n_fail"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
