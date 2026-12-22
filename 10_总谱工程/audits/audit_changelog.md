# 审计/门禁口径变更日志（audit_changelog）

> 规则（来自 `12_挑刺审查/多Agent工程实施方案.md` §4）：任何 `audit_score.py` 门禁阈值/口径变更都必须在此记录理由，并同时重跑 v8/v9/v10/v11 对照；默认不允许为了通过而改阈值。新增诊断/新门禁也要过负对照测试。

## 2026-12-22 W0 脚手架
- 未修改 `audit_score.py` 任何阈值或口径；v11 基线审计仍为 PASS 16 / WARN 2 / FAIL 1。
- 新增 `run_gates.py` 仅封装既有审计并做基线对比；不改评分。
- 新增 `contracts.py` 校验约束（非评分阈值）：Lead Melody 与 Bass 单音、同声部同音高不重叠；v11 基线快照以 `--allow-overlap` 保留，v12 起严格。

## 2026-12-22 Agent E：新增诊断门禁 + 金/银标评测（既有 19 项阈值/口径零改动）
- **未修改** `audit_score.py` 既有 19 项门禁的名称、阈值、口径或顺序；v11 全量重跑（`--render renders/千秋岁_总谱_v11.mp3 --stems-dir renders/parts_v11`）与 `v11_audit.json` 的前 19 项逐项 `name/status/value/detail` 完全一致（PASS 16 / WARN 2 / FAIL 1）。
- **新增诊断门禁（追加在 checks 末尾）**：`鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁）`
  - 依据：原有 19 项无法抓住“整段鼓被删除/清空”（`test_audit_gate_v2.py` 删除 bars 52–59 鼓后仅 `drums.section_slots['E']` 变化，无门禁翻转）。
  - 口径：`notation.drums.section_slots` 中 A–E 各段活跃槽数 / (小节数×12) ≥ 0.50；`section_slots` 缺失（历史/合成 audit 字典）时记 `n/a` + PASS 以兼容既有 26 项单元测试。
  - v11 实测：A .750 / B .870 / C .870 / D .929 / E .667 → PASS；负对照（`test_audit_gate_v2.py`）：删除 bars 52–59 鼓 → FAIL；删 1 小节鼓 / 删 1 击 → PASS 且其余门禁不变。原 `test_audit_checks.py` 仍 26/26。
  - 未改 `run_gates.py`（不在写权限）；其与基线对比时新门禁不在 baseline 的 19 项里，仅在其自身 FAIL 时作为 `new FAIL` 计入。
- **未改任何阈值/口径的疑点记录（只报告，不静默改）**：
  1) MusicXML `<midi-unpitched>` 为 1-based，`audit_score.py` 的鼓 `key_counts/non_kit` 直接用原始值（v11 显示 37/43/…，即 GM 36/42/… +1），而 `make_golden_template.py` 与 `golden/build_silver.py`/`eval_golden.py` 按 GM=midi_unpitched−1。现有鼓 3 项门禁阈值在 v11 上结论不受影响（raw 最大 55、最小 37）；若未来出现 GM 34/35 或 59 键，口径差异可能影响 `GM35–59` 判定。建议集成者决定是否统一（会改变 `detail` 数字，故本次未动）。
  2) 只读缓存 `evidence_cache.cqt('cqt_o_max')` 与 `audit_score.analyze_audio` 现场计算的 CQT 高度相关（r≈0.997，槽 top1 一致）但数值非逐位相同；用缓存跑 v11 得 top1 79.3% / weak 13.6%（`v11_audit.json` 为 69.4% / 13.4%），门禁状态一致。`test_audit_gate_v2.py` 的基线/变异对照均用同一缓存，故相对变化有效；正式门禁仍以 `audit_score.py` 全量重算为准。
  3) `run_gates.py` 可用性：v11 `--skip-audio` 重放时 `missing_in_candidate=11`（7 个 Production + 4 个依赖音频的 Notation 项）不计阻塞，`baseline not found` 也仅为 warning；建议集成者考虑在非 `--skip-audio` 场景把缺失检查/缺失基线升级为阻塞（见 agents/eval/report.md patch 建议）。
- 评测/金标新增（不属于 audit_score 阈值口径）：`golden/`（silver A 9–16 / E 52–59 + human 覆盖 + review 清单）、`scripts/flow/eval_golden.py`、`test_audit_gate_v2.py`、`test_run_gates.py`、`test_eval_golden.py`、扩展 `run_adversarial.py`（Notation + 金标 F1 对照）。历史 v8/v9/v10 审计未重跑（本次未改既有阈值/口径，无需重跑）。
