# run_gates.py 测试（基线对比 / 退出码 / 回归检测）

- 用例 10，通过 10，失败 0
- 全部在临时目录运行（`--skip-audio`），不写正式 audits。

| 用例 | 结果 | 细节 |
|---|---|---|
| baseline_replay_skip_audio_exit0 | PASS | {'rc': 0, 'missing_in_candidate': 11, 'blocking': []} |
| audit_output_written_in_temp_only | PASS | C:\Users\lappland\AppData\Local\Temp\qianqiu_run_gates_raksem94\a\audit_runs\replay_audit.json |
| regression_vs_baseline_exit2 | PASS | {'rc': 2, 'regressions': ['表情/奏法记号（wedge/slur/pedal/articulations）'], 'blocking': ['1 gate regression(s) vs baseline', '1 new FAIL gate(s)']} |
| new_fail_exit1 | PASS | {'rc': 1, 'new_fails': ['表情/奏法记号（wedge/slur/pedal/articulations）'], 'blocking': ['1 new FAIL gate(s)']} |
| allow_baseline_fails_toggle | PASS | {'rc_without': 1, 'rc_with': 0, 'blocking_without': ['1 FAIL gate(s) (use --allow-baseline-fails for baseline)'], 'warnings_with': ['1 pre-existing baseline FAIL(s) allowed']} |
| contract_failure_exit2 | PASS | {'rc': 2, 'contract': {'status': 'FAIL', 'error': 'ContractError: missing layer file C:\\Users\\lappland\\Desktop\\扒谱\\QianqiuSui_Orchestral\\layers\\melody_v99_missing.json'}, 'blocking': ['contract: missing layer file  |
| structure_issue_exit1 | PASS | {'rc': 1, 'structure_issues': ['part Pa842839f9a3d464913cb7477628d7d35 has 71 measures (expected 72)'], 'blocking': ['structure: part Pa842839f9a3d464913cb7477628d7d35 has 71 measures (expected 72)']} |
| regression_test_hook | PASS | {'fail_rc': 2, 'pass_rc': 0, 'fail_blocking': ['regression test failed: fail_test.py'], 'fail_test_rc': 1} |
| missing_baseline_is_warning_only | PASS | {'rc': 0, 'warnings': ['baseline not found: C:\\Users\\lappland\\AppData\\Local\\Temp\\qianqiu_run_gates_raksem94\\does_not_exist.json']} |
| new_drum_density_gate_present_skip_audio | PASS | {'n_checks': 9, 'last': '鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁）'} |
