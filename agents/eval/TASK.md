# Agent E — 评测/金标/对抗/CI（独立验收）

> 先读 `agents/README.md` 和 `12_挑刺审查/多Agent工程实施方案.md` §2/§3。
> 工作区：`C:\Users\lappland\Desktop\扒谱\worktrees\agent-eval`，分支 `agent/eval`。
> 你是独立验收方：**不改正式谱面、不改各层音符、不降低已有门禁严格度**；目标是让“是否真的更像原曲”可测、可复现、可被负对照检验。

## 现状

- `scripts/flow/audit_score.py`：19 项门禁（Notation + Production），输出 `<name>_audit.json/.md`；v11 结果 PASS16/WARN2/FAIL1（WARN 和声 .701、立体声 .761；FAIL 分段频带 3 段）。
- `scripts/flow/test_audit_checks.py`：26 个缺陷变异用例（26/26 PASS）。
- `scripts/flow/run_gates.py`（W0 新增）：契约/结构/audit/基线对比/回归测试一键；已验证 v11 重放 0 回归。
- 已有 `audits/golden_template_v6.md`、`scripts/flow/make_golden_template.py`（A 9–16、E 52–59 逐拍模板，只有题目没有答案）。
- 无人工金标；当前指标有被“刷分”风险（例如删音可降弱证据比例、改混音可改 segment band）。

## 任务

1. **金标/银标机制落地**（优先级最高）：
   - 建 `golden/README.md` + 格式：逐拍（或逐音）标注，字段含 `bar/beat/slot/midi|drum_key/source/confidence/evidence/provenance/label(human|silver)`；支持人工覆盖文件 `golden/human/*.json` 优先于银标。
   - 生成**银标**（不是 ground truth，明确标 silver）：至少覆盖 A 段 bars 9–16 与 E 段 bars 52–59 的逐拍：主旋律（note-level）、Bass（note-level）、和弦根音/性质、鼓键位（槽级键位集合）。银标证据用原曲 CQT/chroma、dettato/MuScriptor/condA 共识、07 现有材料（`evidence_cache.py`）；每个标签带 confidence 与 evidence；多证据冲突/低置信标 `review` 供用户听校（不要编造）。
   - 写 `scripts/flow/eval_golden.py`：对任意 MusicXML + 金/银标计算音符级 F1（pitch+slot，±时值容差可配）：旋律 F1、Bass F1、和弦根音准确率、鼓 key-slot F1；输出 JSON + markdown，支持 `--label human|silver|all`。
   - 生成 v11 基线报告 `agents/eval/v11_baseline_score.json` 与 `agents/eval/v11_silver_f1.md`；并说明银标局限。
2. **评测完整性/对抗/负对照**：
   - 扩展现有变异测试（保持原 26 项，新建 `scripts/flow/test_audit_gate_v2.py` 或扩展但不得删除原用例）：覆盖 ① 旋律乱序/改八度/删高支持音、② 和弦换根/换性质（对 harmony 指标）、③ 删鼓段、④ 单音改八度、⑤ 低支持音噪声注入、⑥ 重复叠奏、⑦ 改力度仅影响 Production、⑧ 改极少量音不应触发假报警等；每条门禁都要有“能抓住目标缺陷且不误伤正常”的用例。
   - 验证 `run_gates.py` 基线对比、`--allow-baseline-fails`、回归检测、退出码；写 `scripts/flow/test_run_gates.py`（临时目录运行，不污染正式 audits）。
   - 对抗样本：可复用 `run_adversarial.py` 思路，产出 `agents/eval/adversarial_report.md`（Notation 指标应明显区分乱序/移调，Production 基本不变）。
3. **不刷分守则与基线分**：
   - 整理 `10_总谱工程/audits/audit_changelog.md`（若不存在则创建/追加）：记录任何阈值/口径变更理由 + 重跑 v8/v9/v10/v11 对照；默认不允许改阈值。
   - 给 v11 出一份“分数卡”和 v12 候选对比工具/报告模板；指出当前评测体系的残余漏洞（例如 golden 未覆盖段落、时值/细分未验、loudness 地板等）。
   - 可以扩展 `audit_score.py` 增加新诊断/新门禁，但**必须保持所有既有门禁名称/阈值不变**；新增门禁需通过负对照测试并写入 changelog；若认为某处阈值/口径确实有 bug，先在报告论证，不要静默修改。

## 写权限

- `10_总谱工程/scripts/flow/audit_score.py`（保持既有门禁行为；新增需谨慎 + changelog + 全历史不变）
- `10_总谱工程/scripts/flow/test_*.py`（含新增 test_audit_gate_v2.py、test_run_gates.py）
- `10_总谱工程/scripts/flow/eval_golden.py`、`make_golden_template.py`、`run_adversarial.py`、`golden/`
- `agents/eval/`：`report.md`、`result.json`、`v11_baseline_score.json`、`v11_silver_f1.md`、`adversarial_report.md` 等
- `10_总谱工程/audits/audit_changelog.md`（只追加，不改历史）
- **不要改**：`layers/*.json`、`configs/`、`compose_score.py`、`contracts.py`、其它 agent 的层脚本、`renders/` 正式产物。`run_gates.py` 如需改请先在报告给 patch 建议（集成者审）。

## 验收（硬指标）

- `D:\Python\python.exe 10_总谱工程/scripts/flow/test_audit_checks.py` 仍 26/26；新增变异/对抗测试全部通过；`test_run_gates.py` 通过；`eval_golden.py` 能对 v11 MusicXML 产出确定性 F1 报告。
- v11 现有 19 项门禁状态/数值未因你改动发生变化（改前后跑 v11 audit 对比一致；如果有意新增诊断项，原 19 项必须完全一致）。
- 银标覆盖 A 9–16 / E 52–59 的 melody/bass/chords/drums，带 confidence/evidence；低置信项列入 review 清单。
- 输出 `agents/eval/report.md` + `result.json`，含至少 3 个“人工听校建议”（原曲时间 + 该处银标可信度/争议点）。

## 交付物

- `golden/`（README、silver/*.json、human 模板、review 清单）
- `scripts/flow/eval_golden.py`、测试脚本、更新后的 `audit_score.py`（若有）
- `agents/eval/report.md`、`result.json`、`v11_baseline_score.json`、`v11_silver_f1.md`、`adversarial_report.md`
- 分支 commit（无 Co-Authored-By）；最终回复给 commit hash、测试结果、评价体系发现。
