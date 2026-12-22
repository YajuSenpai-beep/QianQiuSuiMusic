# Agent C — 伴奏织体与分段频带配平（accompaniment）

> 先读 `agents/README.md` 和 `12_挑刺审查/多Agent工程实施方案.md` §2/§3。
> 工作区：`C:\Users\lappland\Desktop\扒谱\worktrees\agent-accompaniment`，分支 `agent/accompaniment`。

## 背景（v11 伴奏现状）

- 你拥有 4 个伴奏声部：`2 Strings`、`3 Piano`、`4 Guitar`、`5 Banjo Pluck`；起点 `layers/accompaniment_v12.json` = v11 快照（1999 事件：Strings 303 / Piano 1015 / Guitar 528 pipeline notes（XML attacks 514）/ Banjo 153）。
- v11 相关指标（`audits/v11_audit.json`）：
  - 整体弱证据 rel<0.25 **13.4%**（Piano 12.2%、Strings 12.9%、Banjo 13.7%、Guitar 26.1%）；Guitar 经 Piano/Guitar 排他后仍偏弱；
  - 声部冗余：同时发声 p90=12.0，Piano×Guitar 同度槽 0，跨声部同度槽实例 1712 — 均 PASS，不要显著退化（p90≤12，P×G≤200，同度实例不要明显回升）；
  - **分段频带 3 段 FAIL（±3 dB）**：Intro bars0–4 lowmid −4.3 / air −7.2；E bars51–67 low −3.2 / air −3.2；Outro bars68–71 lowmid −3.3 / high +3.4；
  - 分段 RMS 0/7 超 ±2 dB（PASS，别破坏）；全局频带 −2.1/+1.0/+0.7/−1.6/−1.9；最差窗口 2.79 dB bars4–7。
- **已知 bug（必须修）**：`accompaniment_v12.json` 有 140 个同音高重叠 + 1 个重复事件（如 Guitar (117,129,50)×2），来自 07 原始 MIDI 多声部；严格契约会报 `duplicate event` / `overlapping same-pitch notes`。需去重/裁决并保留证据最强的。
- 只读证据入口：`evidence_cache.py`（`cqt_rel(slot,midi)`、`cqt_top1_rank`、`beat_chroma()`、`beat_energy()`、`slot_audio()`、`stem("bass"|"drums"|"other"|"vocals")`、`model_tracks(...)`、`SECTIONS`、`section_slots`）；旧和弦参考 `EC.beat_chords_legacy()["beat_chords"]`（不是真值）。Agent A 会产出 `facts/chords_v12.json`；W1 并行时你先把和弦参考当只读假设，集成者在 W2 可把 A 的最终 chords 给你/重跑你的脚本（所以把你的织体/和弦逻辑参数化，便于重跑）。

## 任务

1. **清理严格契约问题**：修 140 同音高重叠/重复，写清裁决规则（建议：同声部同音高重叠保留攻击更强/更长/证据 rel 更高者，或缩短到下一音；删减清单写入报告/agents 目录）。输出必须严格通过 `contracts.py validate layers/accompaniment_v12.json`。
2. **按角色与和弦重建/整理织体**：
   - 角色划分（不换乐器）：Strings = 长音/和声垫/连奏高音；Piano = 和弦/分解和弦；Guitar = 节奏/分解和弦（注意不要与 Piano 同音高重叠）；Banjo = 固定音型/高音点缀；使用 `facts/chords_v12.json`（若未就绪用旧 beat_chords/原曲 chroma 推理，并标明）作为和声约束。
   - 清理 Guitar 剩余弱证据（rel<0.25 26.1%），全曲弱证据保持/改善 ≤15%（目标 <13%）；新加/保留音必须带 `source/confidence/evidence`；不许为指标大量删音。
3. **分段频带配平**：重点修 Intro lowmid/air 缺、E low/air 缺、Outro lowmid 缺/high 多；通过织体音区/密度/和弦音选择（不改 expression 力度、不改 melody/bass/drums），用原曲分段 band/CQT/stem 证据指导：缺的频段在对应段/小节从原曲证据（CQT rel/模型轨）找支撑音；过量的音区减少冗余/重复。目标 **分段频带 0 段超 ±3 dB**；同时保持分段 RMS 0/7、最差窗口 ≤4 dB、全局频带 PASS、loudness/onset 不显著变差（±0.3 dB / ±0.02 相关）。
4. **密度下限**：每段音符数/同时音数不得低于 v11 的 85%；报告逐段 v11 vs v12 音数/密度对比。若需要靠改混音/力度才能修频带，明确写“需 Agent D/F 协配”。

## 写权限

- `10_总谱工程/scripts/flow/accompaniment.py`（新建；可包装/复用 `cleanup_layer.py` 的函数但不要改它）
- `layers/accompaniment_v12.json`（可另存实验版到 `agents/accompaniment/` 或 `layers/accompaniment_v12_*.json`）
- `agents/accompaniment/`：`report.md`、`result.json`、测试脚本、实验数据
- **不要改**：`layers/melody_v12.json`、`layers/harmony_bass_v12.json`、`layers/drums_v12.json`、`layers/expression_v12.json`、`melody_layer.py`、`expression_layer.py`、`audit_score.py`、`compose_score.py`、`configs/`、别的 `agents/`。

## 验收（硬指标）

- 严格契约 PASS（`contracts.py validate`，不用 `--allow-overlap`）。
- 候选（v12 其它层 + 你的伴奏层，W1 其他层未清理前本地可 `--allow-overlap`；集成时严格）渲染 → `audit_score.py`：
  - 分段频带 **0 段不合格**（当前 3 段 FAIL）；
  - 分段 RMS 0/7、全局频带 PASS、最差窗口 ≤4 dB、loudness≥.90、onset≥.75；
  - 弱证据 ≤15%（当前 13.4%，Guitar 26.1% 明显下降）；冗余 p90≤12、P×G≤200；
  - 每段密度 ≥v11 的 85%；melody/bass/drums 不变（你的层只改 2–5 号声部）。
- 报告含逐段 band diff 表（v11 vs v12）、逐段音数/密度表、删除/新增音符理由分布（rel、source、chords）、至少 3 个听校时间戳。

## 交付物

- `scripts/flow/accompaniment.py`（可重跑）
- `layers/accompaniment_v12.json`
- `agents/accompaniment/report.md` + `result.json`
- 分支 commit（无 Co-Authored-By）；最终回复给 commit hash、指标 before/after、风险、依赖/未解决。
