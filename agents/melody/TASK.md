# Agent B — 主旋律验证与细化（melody）

> 先读 `agents/README.md` 和 `12_挑刺审查/多Agent工程实施方案.md` §2/§3。
> 工作区：`C:\Users\lappland\Desktop\扒谱\worktrees\agent-melody`，分支 `agent/melody`。

## 背景（v11 主旋律现状）

- v11 主旋律 232 音（`layers/melody_v12.json` 起点），来自 `scripts/flow/melody_layer.py` 的 `extract_melody_v8(..., params={"audio_fallback": True})`：
  - v8 Viterbi：dettato/MuScriptor/condA 候选 + CQT 中音区 top1，无八度折叠，音域 60–84，连续同音合并；source 权重 dlead1.2/clead1.0/mstr0.9/dstr0.8/cstr0.6，top1 bonus +0.8，leap penalty −0.10*|Δp|，>9 半音再 −0.5。
  - v10 增加 audio_fallback：对“没有模型候选槽”的小节在每拍起点取 CQT bin 36:72 top1（阈值 bar<68: 0.8，bar≥68: 2.0，MIDI 60–84），同音连续拍合并。补了 22 音，空小节 10→2（70/71 仍空）。
- v11 指标（来自 `audits/v11_audit.json`）：232 音，top1 69.4%（中音区最强峰），mean_rel .931，叠奏 0%，空小节 2，≥9 半音大跳 14，最大跳 15，Δgap≥1 拍 25；Lead 弱证据 0%。
- **已知 bug（必须修）**：audio_fallback 判断 “bar missing” 只用 `melody_notes` 的起始小节（`{s // 12 for s, e, p in notes}`），但 Viterbi 长音可跨小节；导致 bar42 和 bar69 被误判为空小节，fallback 补的音与原长音重叠：
  - (501,514,67) 与 fallback (504,507,74)/(507,510,67)/(510,513,72)/(513,516,60) 重叠；
  - (825,837,79) 与 bar69 fallback 音重叠。
  严格契约（Lead Melody 必须单音、同音不重叠）现在报 `overlapping same-pitch notes in 1 Lead Melody midi 67: [501,514) vs [507,510)`。
- 原曲证据只读入口：`evidence_cache.py`（`cqt()`、`cqt_rel(slot,midi)`、`cqt_top1_rank(slot,midi)`、`beat_chroma()`、`beat_energy()`、`model_tracks(...)`）；原曲秒：`t = 0.48332 + slot*0.21506`。

## 任务

1. **修 fallback 重叠 bug 并验证 fallback 音**：
   - 修正 missing-bar 判定（例如按长音覆盖的 `[s, e)` 槽或拍判断），去掉/替换 bar42、bar69 与长音冲突的 fallback 音；检查空小节仍 ≤5（70/71 可继续空）。
   - 对每个 fallback 音（bar15–17/35/39–40/42/69 中最终保留者）在 `layers/melody_v12.json` 的 `source`/`evidence`/`confidence` 写明依据（例如 `audio_top1 cqt_rel=#, rank=1`、与模型候选/和弦的关系）；低置信（<0.4）或 guessed 要在报告单列，并给原曲听校时间戳。
2. **降低大跳**：≥9 半音大跳 14 → **≤10**（目标），最大跳 15 → 尽量 ≤12；可在不破坏 top1≥60%（目标 ≥65%）、叠奏 0%、空小节 ≤5、弱证据不恶化的前提下调整 fallback 音/转移惩罚/八度选择。不要做整段删音让旋律变薄。
3. **备选方案**：产出至少 2 个可比较版本（例如 `layers/melody_v12.json` 主方案 + `layers/melody_v12_smooth.json` 或 `_conservative.json` 备选），在报告给两方案指标表，供集成者/用户选。
4. **保留 v11 兼容**：修改 `melody_layer.py` 时 `extract_melody_v8()` 的既有默认行为尽量保持不变（现有 v8/v9/v10/v11 回归/审计依赖历史输出）；新逻辑用参数（例如默认 `audio_fallback` 行为或 `fallback_mode="v12"`）或新函数。自己补测试（放 `agents/melody/`，不要动 Agent E 的 `flow/test_*.py`）。

## 写权限

- `10_总谱工程/scripts/flow/melody_layer.py`
- `layers/melody_v12.json`、`layers/melody_v12_smooth.json`、`layers/melody_v12_conservative.json`（后两者可选但建议）
- `agents/melody/`：`report.md`、`result.json`、`test_melody_v12.py`、实验脚本
- **不要改**：其它 `layers/*_v12.json`、鼓/伴奏/低音/表情层、`audit_score.py`、`compose_score.py`、`configs/`、别的 `agents/`。

## 验收（硬指标）

- `D:\Python\python.exe 10_总谱工程/scripts/flow/contracts.py validate layers/melody_v12.json` 严格 PASS（无需 `--allow-overlap`）；Lead 单音无重叠。
- 用 `compose_score.py` 与 v12 其它层（W1 其他层未清理前可加 `--allow-overlap` 做本地实验；你的层必须自身严格合格）合成 → MuseScore 渲染 mp3 → `audit_score.py`：
  - top1 ≥60%（目标 ≥65%），叠奏 0%，空小节 ≤5（当前 2），Lead mean_rel 不低于 .90；
  - ≥9 半音大跳 ≤10，最大跳尽量 ≤12；
  - A/C 段不恶化（和弦/弱证据/旋律支持度），不引入新的 FAIL。
- 所有修改音符带 `source/confidence/evidence/flags`；fallback 音全部有解释。
- 报告至少 3 个原曲时间听校片段（旋律期望音 + 当前选择的理由）。

## 交付物

- 更新后的 `melody_layer.py` + 测试
- `layers/melody_v12.json`（+ 备选）
- `agents/melody/report.md` + `result.json`
- 分支 commit（无 Co-Authored-By）；最终回复给 commit hash、前后指标、风险、听校点。
