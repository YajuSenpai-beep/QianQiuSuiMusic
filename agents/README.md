# 千秋岁总谱 · 多 Agent 协作协议（W0/W1）

> 必读：`12_挑刺审查/多Agent工程实施方案.md`（总方案）、本文件（操作协议）、`agents/<role>/TASK.md`（你的任务）。
> 基线：v11（tag `v0.6-v11-20261222`，commit `00384b0`）；v12 初版 layers/config 已从 v11 复制成起点。

## 0. 工作区与分支（重要）

- 每个执行 agent 使用自己的 **git worktree + 分支**，不要直接在主仓库目录改文件：
  - 主仓库：`C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral`
  - worktree 根：`C:\Users\lappland\Desktop\扒谱\worktrees\agent-<role>`
  - 分支：`agent/<role>`（例如 `agent/harmony-bass`、`agent/melody`、`agent/accompaniment`、`agent/eval`、`agent/expression`、`agent/prod`）
- 每个 worktree 是完整仓库副本（含 `layers/`、`configs/`、`facts/`、`audits/`、脚本、`12_挑刺审查/` 数据缓存）；原曲 FLAC 已在 worktree 内 hardlink。
- **只写自己的文件和目录**（见各 TASK 的写权限）。不要修改 `layers/*_v12.json` 里不属于你的层，不要修改别的 agent 的脚本，不要改评测阈值来通过。
- 不要 rebase/force-push/amend；完成后在自己的分支 commit（**不加 Co-Authored-By AI 共同作者 trailer**），并在最终回复里给出 commit hash、改动文件、指标 delta、风险。
- 若你需要别的 agent 的产物（如 C 需要 A 的 `facts/chords_v12.json`），先在自己的 worktree 用 v11/现有证据做，报告里写明依赖与假设；集成者会负责跨分支合并和二次验证。

## 1. 当前状态（W0 完成）

- 正式基线：`10_总谱工程/千秋岁_总谱_v11.musicxml`；审计 `10_总谱工程/audits/v11_audit.json`（PASS 16 / WARN 2 / FAIL 1；WARN=和声 .701、立体声 .761；FAIL=分段频带 3 段轻微）。
- 空间化生产轨：`renders/千秋岁_总谱_v11_空间化.{wav,mp3}`（`audits/v11_spatial_audit.json`: PASS17/WARN1/FAIL1）。
- 脚手架（W0 新增）：
  - `10_总谱工程/scripts/flow/contracts.py` — 层 JSON 契约（NoteEvent / ChordFact / LayerOutput / expression spec）
  - `10_总谱工程/scripts/flow/evidence_cache.py` — 只读原曲证据缓存（CQT/节拍色度/模型轨/分轨特征）
  - `10_总谱工程/scripts/flow/export_layers.py` / `export_v11_baseline.py` — v11 分层快照导出
  - `10_总谱工程/scripts/flow/compose_score.py` — 从 `layers/*_<version>.json` + `configs/config_<version>.json` 生成 MusicXML
  - `10_总谱工程/scripts/flow/run_gates.py` — 契约 + 结构 + audit_score + 基线对比 + 回归测试
  - `10_总谱工程/scripts/flow/test_w0_scaffold.py` — W0 自测（22/22 PASS）
  - `layers/*_v11.json`（冻结基线快照）；`layers/*_v12.json`（**v12 起点 = v11 副本**，各层负责人修改自己的那个）
  - `configs/config_v11.json` / `configs/config_v12.json`
  - `baseline_v11.sha256`（冻结产物哈希）；`10_总谱工程/audits/W0_报告.md`
- **已知 v11 缺陷（需要负责的层修）**：
  - `layers/melody_v12.json` 继承 v11 的 audio_fallback 重叠 bug：长音跨小节（bar41→42 的 501–514 midi67 与 fallback 504/507… 重叠；bar68→69 的 825–837 与 fallback 重叠）。严格契约会报 `overlapping same-pitch notes` / `Lead Melody must be monophonic`。→ **Agent B 修**。
  - `layers/accompaniment_v12.json` 继承 v11 的 140 个同音高重叠 + 1 个重复事件（来自 07 原始 MIDI 轨多声部）。严格契约会报错。→ **Agent C 修**。
  - `layers/harmony_bass_v12.json`、`drums_v12.json`、`expression_v12.json` 当前严格契约已通过。

## 2. 契约速查（`contracts.py`）

- 网格：72 小节 × 12 个八分槽 = 864 槽；`start_e8/end_e8` 为八分槽区间 `[start, end)`。
- 归属（独占）：
  - `1 Lead Melody` → `melody`
  - `2 Strings` / `3 Piano` / `4 Guitar` / `5 Banjo Pluck` → `accompaniment`
  - `6 Bass` → `harmony_bass`
  - `7 Drums` → `drums`（事件 `midi` = GM 鼓键，时值固定 1 槽）
- `NoteEvent` 字段：`part,start_e8,end_e8,midi,layer,source,confidence,evidence[],flags[]`；`source` 非空；`confidence∈[0,1]`。未知字段会报错。
- `LayerOutput`：`{"layer","version","notes":[...],"metadata":{...},"chords":[...]}`；`chords` 仅 harmony_bass 可带 `ChordFact`（`beat,bar,beat_in_bar,root_pc,quality,confidence,bass_pc?,evidence,flags`）。
- 严格校验（v12 必须过）：同声部同音高不得重叠；`1 Lead Melody` 与 `6 Bass` 必须单音（任何重叠都不行）；同一声部不同音高可同时（和弦）。
- 无证据猜音必须 `flags` 含 `"guessed"` 且 `confidence<0.4` 的在 `report.md` 列出供听校。
- 表达式层 `layers/expression_v12.json`：`dynamics/directives/note_marks`，只添加力度/踏板/渐强渐弱/连音/奏法，**不改音高/时值**。
- 校验命令：`D:\Python\python.exe 10_总谱工程/scripts/flow/contracts.py validate layers/*_v12.json`

## 3. 常用命令（在各自 worktree 根目录运行）

环境（必须用对应 Python）：
- `D:\Python\python.exe` — 3.9：librosa / soundfile / numpy / scipy / audit / evidence_cache
- `D:\MinerU\venv\Scripts\python.exe` — 3.13 + `D:\transcribe_work\pkgs`：music21 / pretty_midi / compose_score / export_v11_baseline
- MuseScore：`"E:/musescore4/bin/MuseScore4.exe"`（mp3 导出有 +46 ms 延迟；audit 已处理）
- 原曲：`01_Source/塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac`（每个 worktree 已 hardlink）

1) 合成候选 MusicXML（用你改过的层 + 其它层 v12 起点）：
```
D:\MinerU\venv\Scripts\python.exe 10_总谱工程/scripts/flow/compose_score.py \
  --layers layers --version v12 --config configs/config_v12.json \
  --out 10_总谱工程/千秋岁_总谱_v12.musicxml
```
（v12 严格契约；若别的层仍有 v11 重叠，集成者会在合并阶段处理；单独测试自己的层可用一个临时 layers 目录，仅把你的层换成严格版，其它层保留 v11 并加 `--allow-overlap`。**不要**把 `--allow-overlap` 当成 v12 交付状态。）

2) 渲染 mp3（MuseScore，绝对路径）：
```
"E:/musescore4/bin/MuseScore4.exe" -f -b 192 -o "<abs>/v12.mp3" "<abs>/千秋岁_总谱_v12.musicxml"
```
PDF：`-o <abs>.pdf`。

3) 跑统一审计（写 JSON/MD；可加 `--stems-dir renders/parts_v11` 算分轨 RMS，候选分轨可用 `scripts/export_parts.py` 导出后渲染）：
```
D:\Python\python.exe 10_总谱工程/scripts/flow/audit_score.py \
  --xml 10_总谱工程/千秋岁_总谱_v12.musicxml --name v12_experiment \
  --render 10_总谱工程/renders/千秋岁_总谱_v12.mp3 \
  --stems-dir 10_总谱工程/renders/parts_v11 \
  --out-dir 10_总谱工程/audits/experiments
```

4) 一键门禁（推荐每次候选都跑）：
```
D:\Python\python.exe 10_总谱工程/scripts/flow/run_gates.py \
  --xml 10_总谱工程/千秋岁_总谱_v12.musicxml --name v12_experiment \
  --render 10_总谱工程/renders/千秋岁_总谱_v12.mp3 \
  --layers layers --version v12 \
  --baseline 10_总谱工程/audits/v11_audit.json \
  --out-dir 10_总谱工程/audits/experiments
```
（`--skip-audio` 只查 Notation；基线有 1 个既有 FAIL 时加 `--allow-baseline-fails` 仅用于本地实验，最终 v12 目标 0 FAIL。）

5) 只读证据：`import evidence_cache as EC`（加 `sys.path.insert(0, "10_总谱工程/scripts/flow")`）：
- `EC.cqt()/EC.cqt_rel(slot,midi)/EC.cqt_top1_rank(slot,midi)`
- `EC.beat_chroma()/EC.beat_energy()`
- `EC.model_tracks("dettato"|"muscriptor"|"muscriptor_condA"|"midi07")`
- `EC.slot_audio()`、`EC.stem("bass"|"drums"|"other"|"vocals")`、`EC.SECTIONS`、`EC.section_of_bar(bar)`
- 原曲时间：`t = BAR0 + slot*E8`（`BAR0=0.48332s`，`E8=0.21506s`）

## 4. 交付物（每个 agent 必须给全）

在 `agents/<role>/` 下：
- `report.md`（中文）：做了什么、数据/对比表、风险、未解决、**至少 3 个需要用户听校的时间戳片段**（原曲时间 + 期望/怀疑内容）、变更文件清单。
- `result.json`：至少含 `role, branch, commit, changed_files, metrics_before, metrics_after, gate_delta, tests, listening_cues, unresolved`。
- 你的层 JSON（`layers/*_v12.json`）或评测工具/金标文件。
- 在自己的分支 commit（无 AI Co-Authored-By），commit message 说明层/目标。完成后在最终回复里给出 commit hash、关键指标、风险。

## 5. 硬护栏

- 不改 `audit_score.py` 的既有阈值来“达标”（Agent E 若要改口径必须写入 `10_总谱工程/audits/audit_changelog.md` 并重跑 v8–v11 对比；默认禁止）。
- 音符修改只看 Notation Scorecard（弱证据/冗余/和声/旋律/支持度）；混音/空间化只看 Production（Agent F）。
- 不放薄：每段音符密度/同时音数不得低于 v11 的 85%；删音要带证据理由和复核清单。
- 无证据不猜：新增/修改音都要有 `source/confidence/evidence`；低置信标注。
- 保留原始乐器类型：Flute / StringInstrument / Piano / ElectricGuitar / Banjo / ElectricBass / Drums，不替换。
- 基准对照：任何指标声称改善，都要给出 v11 baseline 与候选的同一口径数字。
