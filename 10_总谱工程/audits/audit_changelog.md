# 审计/门禁口径变更日志（audit_changelog）

> 规则（来自 `12_挑刺审查/多Agent工程实施方案.md` §4）：任何 `audit_score.py` 门禁阈值/口径变更都必须在此记录理由，并同时重跑 v8/v9/v10/v11 对照；默认不允许为了通过而改阈值。新增诊断/新门禁也要过负对照测试。

## 2026-12-22 W0 脚手架
- 未修改 `audit_score.py` 任何阈值或口径；v11 基线审计仍为 PASS 16 / WARN 2 / FAIL 1。
- 新增 `run_gates.py` 仅封装既有审计并做基线对比；不改评分。
- 新增 `contracts.py` 校验约束（非评分阈值）：Lead Melody 与 Bass 单音、同声部同音高不重叠；v11 基线快照以 `--allow-overlap` 保留，v12 起严格。
