# Agent D — 记谱/可演奏性/表情深化（expression，W2 启动）

> 先读 `agents/README.md` 和 `12_挑刺审查/多Agent工程实施方案.md` §2/§3。
> 工作区：`C:\Users\lappland\Desktop\扒谱\worktrees\agent-expression`，分支 `agent/expression`（W2 才建立/启动）。

## 目标

把 v11 静态表情层升级为可排练总谱，同时**绝不改变音高/时值/声部归属**（expression 层只加记号/力度）：
1. 依据原曲响度包络/分段动态（`evidence_cache.slot_audio()`、原曲 FLAC 或 `audits/v11_audit.json` 的 section RMS / loudness）设计分段力度曲线（在 `layers/expression_v12.json` 的 `dynamics` 中；考虑 MuseScore `<sound dynamics>` 对回放的影响，用 `sound` 明确数值；保留现有 v11 dynamics 的合理部分：Lead `{0:mf,5:f,19:ff,35:mf,44:ff,68:mf}`、Drums `{0:ff,1:ff,5:mf,19:f,51:ff}` 等，任何改动需对比 section RMS/band 影响）。
2. 乐句渐强渐弱（wedges）、连音/断奏/重音/tenuto、Piano 踏板（逐小节或和声变化处）、Strings 弓法/换气提示（如可行）、鼓谱图例/段落标签/排练号（在 MusicXML 中可读且 MuseScore 可打开）；Lead 呼吸/分句合理。
3. 可演奏性检查：Flute 音域（当前 MIDI 60–84）、同时音数、Piano 和弦跨度/手分配、弦乐同时发声音数、呼吸/换指；只报告建议，不直接改音符。
4. 检查 PDF/谱面可读性抽查（MuseScore 导 PDF/PNG 如需；PDF 渲染命令同 mp3 用 `-o x.pdf`）。

## 写权限

- `10_总谱工程/scripts/flow/expression_layer.py`（保留 `apply_expression_v9` 兼容；`apply_expression_spec` 是 `compose_score.py` 的接口，不要破坏签名；新增规则可扩展 expr JSON 字段需先在报告说明，集成者批准 schema 变更）
- `layers/expression_v12.json`
- `agents/expression/`：report、result、实验脚本、听校清单
- **不要改**：任何音符层 `layers/*_v12.json`、`compose_score.py`、`contracts.py`、`audit_score.py`、`configs/`、别的 `agents/`。

## 验收

- `layers/expression_v12.json` 通过 `contracts.py validate`；`compose_score.py` 能从 layers 生成 v12 MusicXML；表情门禁 PASS（wedge/slur/pedal/articulations 存在且合理）。
- 与 v11/无新表情候选相比：Notation 指标不变（音符完全一致）、Production 响度/频带/onset/分段 RMS 不显著变差（允许 ±0.3 dB / ±0.02 相关；若某力度调整显著改变 section RMS/band，需回调并在报告给出前后表）。
- 报告有可演奏性问题清单、3+ 听校时间戳（哪处表情需要人判断）、所有修改记号数量统计。

## 交付物

- `expression_layer.py`（若改）+ `layers/expression_v12.json`
- `agents/expression/report.md` + `result.json`
- 分支 commit（无 Co-Authored-By）。
