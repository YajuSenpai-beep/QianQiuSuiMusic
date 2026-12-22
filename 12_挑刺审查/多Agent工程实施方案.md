# 千秋岁总谱 · 多 Agent 系统性改进工程方案

> 基线：v11（`10_总谱工程/千秋岁_总谱_v11.musicxml`，审计 PASS 16 / WARN 2 / FAIL 1）+ S5 空间化混音（`renders/千秋岁_总谱_v11_空间化.wav`，生产轨 PASS 17 / WARN 1 / FAIL 1）。
> 目标：用多个并行 agent 系统性推进剩余问题，避免互相踩文件、重复造轮子、刷指标。
> 原则：**单源真相、分层模块、契约先行、独立验收、工作区隔离、可回归**。

---

## 0. 当前基线与剩余问题（只列事实）

| 项目 | 现状 |
|---|---|
| 正式谱面 | v11 MusicXML；`build_full_score_v11.py` + `flow/melody_layer.py` + `flow/drum_layer.py` + `flow/cleanup_layer.py` + `flow/expression_layer.py` |
| 审计（原始 mp3） | PASS 16 / WARN 2（和声 .701、立体声 .761）/ FAIL 1（分段频带 3 段轻微） |
| 空间化混音 | `renders/千秋岁_总谱_v11_空间化.{wav,mp3}`；stereo .446/.389 对齐原曲 .440/.389；生产审计 17/1/1 |
| 关键 PASS 内容 | 主旋律 232 音、top1 69.4%、叠奏 0%、空小节 2；弱证据 13.4%；冗余 p90 12/P×G 0；表情 PASS；鼓 4 项 PASS；分段 RMS 0/7；最差窗口 2.79 dB |
| 主要待解 | ①和声余弦 .701（Intro .532 / A .656 / C .658 最低）；②分段频带 Intro lowmid −4.3/air −7.2、E low −3.2/air −3.2、Outro lowmid −3.3/high +3.4；③主旋律 fallback 段（bars 15–17/35/39–40/42/69）未听校、大跳 14；④无人工金标 F1；⑤速度漂移/细分网格未验证；⑥Git 新文件全部 untracked |
| 硬约束 | 乐器优先保留原始类型；不加 AI Co-Authored-By；评测不能靠改阈值/删音符刷分；Mod Production 与 Notation 分离 |

---

## 1. 目标架构：事实层 → 分层产物 → 组合器 → 审计/渲染

```
                    ┌─────────────────────────────────────────┐
 原曲 FLAC ───────► │ S0/S1 事实层：grid / evidence / facts    │ ──► facts/
 模型输出(只读) ───► │ 段落、活动图、逐拍和弦+置信度、节奏型     │
                    └──────────────┬──────────────────────────┘
                                   ▼
        ┌───────────────┬──────────┴─────────┬────────────────┐
        ▼               ▼                    ▼                ▼
  harmony+bass     melody layer        accompaniment      expression
  (chords+bass)    (Lead only)        (Strings/Piano/     (slurs/pedal/
                                      Guitar/Banjo)       wedges/dynamics)
        └───────────────┴──────────┬─────────┴────────────────┘
                                   ▼
                    compose_v12.py + config_v12.json
                    (只负责：合并/排他规则/分句/写 MusicXML)
                                   ▼
                    audit_score.py + run_gates.py + test suite
                                   ▼
                    MuseScore 渲染 → stems → spatial_mix（S5）
                                   ▼
                    版本 v12：文档/快照/git（用户确认后 commit）
```

### 1.1 要新建的稳定接口（先做脚手架，再放 agent）

| 文件 | 职责 |
|---|---|
| `10_总谱工程/scripts/flow/contracts.py` | `NoteEvent`/`LayerOutput`/`ChordFact` 等 schema 与校验（JSON 可序列化；pydantic 可选，纯 dataclass + 校验函数即可） |
| `10_总谱工程/scripts/flow/evidence_cache.py` | 统一读取/缓存原始音频证据：CQT slot max、mid chroma、beat energy、原曲分轨特征；**只读**，不各自重复算 |
| `10_总谱工程/scripts/flow/compose_score.py` | 从 `layers/*.json` + `config_v{N}.json` 生成 MusicXML；替代多份复制粘贴的 `build_full_score_v*.py` |
| `10_总谱工程/scripts/flow/run_gates.py` | 一条命令跑：契约校验 → XML 结构 → `audit_score.py` → 回归/对抗测试 → 输出 PASS/WARN/FAIL + 与 baseline(v11) 的 delta；非零退出码表示门禁失败 |
| `facts/` | `grid.json` / `arrangement_facts.json` / `chords_v12.json` / `activity_map.json` 等事实产物 |
| `layers/` | `harmony_bass_v12.json` / `melody_v12.json` / `accompaniment_v12.json` / `expression_v12.json` |
| `agents/<role>/` | 每个 agent 独立报告 `report.md` + `result.json` + 仅属于它的实验脚本/中间数据 |

### 1.2 统一事件契约（所有层输出同一格式）

```json
{
  "part": "3 Piano",
  "start_e8": 120,
  "end_e8": 123,
  "midi": 60,
  "layer": "accompaniment",
  "source": "piano_chord_v12",
  "confidence": 0.82,
  "evidence": ["mid_chroma_cos=0.78", "chord_root=G", "cqt_rel=0.61"],
  "flags": ["reviewed"]
}
```
规则：
- `start_e8/end_e8` 为八分槽（与现有 864 槽一致）；单声部内部不重叠；跨小节由 composer 拆连音。
- 每个音符必须有权重/来源；无证据的猜音必须 `"flags": ["guessed"]` 并在报告中列出。
- 一个 part 只由一个 layer 拥有：`1 Lead Melody`=melody；`2 Strings/3 Piano/4 Guitar/5 Banjo Pluck`=accompaniment；`6 Bass`=harmony_bass；`7 Drums`=鼓层（当前冻结，除非明确指派）。
- expression 层**不改音高/时值**，只添加记号与力度（composer 阶段以 postprocess 应用）。
- 任一层都不得修改别人的文件；合并只通过 composer/config。

---

## 2. Agent 分工（推荐 5 个执行 agent + 1 个集成者）

> 每个 agent 的交付物、可写目录、验收标准写死；最好用 git worktree 或独立分支/独立输出目录隔离。
> 统一只读入口：`audit_score.py`、`evidence_cache.py`、v11 baseline 文件。

### Agent A — S0/S1/S2 事实层 + 和声/低音重估（最高优先）
- **写权限**：`facts/`、`scripts/flow/harmony_bass.py`、`scripts/flow/facts_*.py`、`agents/harmony_bass/`
- **任务**：
  1. 验证 grid/局部 BPM 漂移与 16 分/三连音细分证据（S0）；产出 `facts/grid.json`。
  2. 做原曲逐拍和弦重估：基于原曲 mid chroma / bass 音级 / 模型共识，输出 `chords_v12.json`（每拍 root/quality/confidence/evidence，标明 guess；重点 Intro/A/C 与最差拍 bar0/2/3/5/6/8/43/65/68）。
  3. 重估 Bass 线（`6 Bass`）：与逐拍根音一致，解决 12 拍冲突；产出 `layers/harmony_bass_v12.json`；保留 Bass 原始类型。
  4. 在 `facts/arrangement_facts.json` 给出逐段活动图/节奏型/密度（供 Agent C 使用）。
- **硬指标**：`audit_score` 中 harmony cosine 非空均值从 .701 → **≥ .75**；bass–root 冲突 0；同时不破坏 weak/redundancy/section RMS。
- **非目标**：不改 Lead/伴奏/鼓/表情文件；不通过改 audit 阈值来“达标”。

### Agent B — S3d 主旋律验证与细化
- **写权限**：`scripts/flow/melody_layer.py`（保留 v11 兼容默认参数）、`agents/melody/`
- **任务**：
  1. 验证 v10/v11 audio_fallback 补的 22 个音（bars 15–17/35/39–40/42/69）是否合理；给每个 fallback 音标注 `source/evidence/confidence`；建立人工/可听校清单（时间戳+音）。
  2. 在不破坏 top1≥60%、叠奏 0%、空小节≤5 的前提下，降低 ≥9 半音大跳（当前 14）与最大跳 15（例如 fallback 音做八度/邻音平滑，或提高转移惩罚）。
  3. 产出 `layers/melody_v12.json`（232±音，含 provenance），并提供 2 个备选方案（保守/平滑）供集成者选。
- **硬指标**：主旋律门禁保持 PASS；大跳次数下降；top1 ≥ 65%；无新增空小节；A/C 段不恶化。
- **非目标**：不动伴奏/鼓/和声。

### Agent C — S3c 伴奏织体与分段频带配平
- **写权限**：`scripts/flow/accompaniment.py`（可复用/包装 `cleanup_layer.py`）、`agents/accompaniment/`
- **任务**：
  1. 使用 Agent A 的 `chords_v12.json` + facts，重建/清理 `2 Strings/3 Piano/4 Guitar/5 Banjo Pluck`：按角色排他分配（主奏/和弦垫/分解/拨弦固定音型），清理 Guitar 剩余弱证据（rel<0.25 仍 26%），不得造成整体变薄。
  2. 重点修分段频带：Intro（lowmid/air 缺）、E（low/air 缺）、Outro（lowmid 缺/high 多）；可用织体/音区/力度（与 Agent D 协调，不能直接改 expression 文件）。
  3. 产出 `layers/accompaniment_v12.json`。
- **硬指标**：分段频带 **0 段超 ±3 dB**；分段 RMS 0/7；weak <15%；冗余 p90 ≤12、P×G≤200 保持；鼓/旋律不变。
- **非目标**：不改 melody/bass/drums/expression；不删除到低于密度下限（需记录每段音符数并对比 v11，单段降幅 >15% 要报告）。

### Agent D — S3e 记谱/可演奏性/表情深化
- **写权限**：`scripts/flow/expression_layer.py`、`agents/expression/`
- **任务**：
  1. 把当前 v11 的静态表情升级为可排练总谱：段落力度曲线（依据原曲响度/包络）、乐句渐强渐弱、弓法/呼吸/连音/断奏/踏板、鼓谱图例/标记、反复/排练号/段落标签。
  2. 检查可演奏性：音域（Flute MIDI60–84 已限）、同时音数、手跨度/换气、多声部可读性；只输出 expression 层配置/事件（不改音高时值）。
  3. 若发现个别声部需移调/拆分，仅提交建议报告，不直接改音符。
- **硬指标**：表情门禁 PASS；PDF/谱面可读性抽查；不改变响度/频带/和声主要指标（允许 ±0.3 dB / ±0.02 相关内波动，否则回退）。
- **非目标**：不改音符音高/节奏/声部归属。

### Agent E — 评测/金标/对抗/CI（独立验收）
- **写权限**：`scripts/flow/audit_score.py`、`scripts/flow/test_*.py`、`golden/`、`agents/eval/`
- **任务**：
  1. 建金标方案：`golden/` 格式与听校模板（A 9–16 + E 52–59 逐拍：旋律/贝斯/和弦/鼓键位），可先做“银标”（多证据共识+标注 confidence），支持人工覆盖；实现音符级 F1/根音/和弦/鼓逐键位 F1 评测脚本。
  2. 评测完整性：参数化版本、临时目录运行；对抗/变异测试扩展（旋律乱序、和弦换根、删鼓段、单音改八度、低支持音噪声）；每条门禁必须有负对照。
  3. 输出 v11 基线分与“不刷分”守则：任何阈值调整需写变更理由并重跑所有历史版本对比。
- **硬指标**：`run_gates.py` 一键可跑；所有 test_* PASS；对抗样本能被 Notation 指标明显区分；输出 `agents/eval/v11_baseline_score.json` 与 v12 对比报告。
- **非目标**：不改正式谱面/音频；不降低已有门禁的严格度。

### Agent F — S5 生产混音/渲染（可选并行）
- **写权限**：`scripts/flow/spatial_mix_*.py`、`renders/` 脚本、`agents/prod/`
- **任务**：将 v11 的空间化脚本泛化到 v12（参数化 parts/stems 路径）；复现 stereo .44、side/mid .389、peak<1.0、loudness≥.94；试听对比不同 pan/reverb 参数；维护 `production scorecard` 与 Notation 分离。
- **硬指标**：`v12_spatial` 生产审计 stereo PASS、loudness/onset/section RMS PASS；不得用混音指标反推音符。
- **非目标**：不改 MusicXML/音符。

### 集成者（主会话/你）
- 负责：脚手架、baseline 冻结、composer/config、合并各层 JSON、冲突裁决、版本（v12/v13）、文档、快照、git commit/tag、最终向用户汇报。
- 绝不直接采纳未通过独立审计的层产出；不改别人的层脚本。

---

## 3. 协作与版本控制协议

1. **先冻结基线**：把当前 v11 + audit + spatial 混音 + 新脚手架提交到一个基线 commit/tag（`v0.6-v11-20261222`；不加 Co-Authored-By）。`baseline_v11.sha256` 记录关键 XML/JSON/stems hash。
2. **每个 agent 独立分支/worktree**：分支名 `agent/harmony-bass`、`agent/melody`、`agent/accompaniment`、`agent/expression`、`agent/eval`；互不 rebase 别人；只在自属目录/模块写。
3. **接口冻结**：`contracts.py` schema 变更只能由集成者批准；层文件必须通过 schema 校验。
4. **输出提交**：agent 完成后交付：
   - `agents/<role>/report.md`（中文：做了什么、数据、风险、未解决）
   - `agents/<role>/result.json`（机器可读：门禁 delta、指标、变更文件列表）
   - 层 JSON 产物 + 对应测试。
5. **集成节奏**：每个 agent 完成后集成者跑 `run_gates.py --candidate ... --baseline v11`；若与 v11 相比任一 PASS 退化，拒绝或要求修复。所有层合并成 `v12` 后统一渲染/听校。
6. **版本/文档**：`总谱v12_质检.md`、`VERSION_LOG.md`、`HANDOFF.md`、快照/MANIFEST 同步；git commit 推送用户仓库（无 AI Co-Authored-By）；不 force-push。

---

## 4. 防止“刷指标/变薄/走回头路”的硬护栏

- **Notation vs Production 分离**：音符修改只看 Notation Scorecard；混音只走 S5 production。
- **负对照集**：保留对抗样本（音高乱序/移调/删旋律/换和弦/删鼓）+ 白噪声/平移原曲的 chroma 地板；任何新指标必须通过“能区分 v11 与乱序 v11”测试。
- **密度/响度下限**：每段音符密度/同时音数不得低于 v11 的 85%；删音必须带弱证据理由与复核清单；避免 v2 式“变薄”。
- **无证据不猜**：新加音符必须带 source/evidence/confidence；confidence <0.4 必须 flag 并在报告列出供听校。
- **可听校清单**：每个 agent 至少提交 3 个“人工需要听”的时间戳片段（原曲时间 + 谱面期望），集成者汇总给用户。
- **禁止修改评测来通过**：阈值/口径变更需在 `audit_changelog.md` 记录原因，并同时重跑 v8/v9/v10/v11 对照。

---

## 5. 建议执行波次与并行计划

| 波次 | 谁 | 内容 | 交付/门禁 |
|---|---|---|---|
| W0（集成者，半天级） | 集成者 | 冻结 v11 baseline；建 `contracts.py` / `evidence_cache.py` / `compose_score.py` / `run_gates.py` 骨架；把现有 v11 导出成 layer JSON 快照 | 脚手架自测通过；v11 重放门禁分数一致 |
| W1（并行 4 路） | A / C / E /（B 可选） | A 事实层+和弦+bass；C 伴奏配平（先只读 A 的早期 chords / 原 v11 facts）；E 金标+CI+对抗；B fallback 听校清单+平滑变体 | A: harmony≥.75；C: section band 0 失败；E: 一键 gates；B: 主旋律 PASS 不退化 |
| W2（并行） | D / F / 集成者 | D 表情可演奏深化；F 空间化泛化;集成者合并 v12 | 表情 PASS；v12 全审计 PASS≥18/19 或仅剩人工金标项；空间化 stereo .44 |
| W3（集成者+用户） | 用户试听 | 听校 fallback/副歌/Intro/Outro；必要时修正金标 | 听校记录归档；v12 冻结 |

**依赖**：C 依赖 A 的 chords（可先接 v11 现状，后切换 v12 chords）；B/D/F 独立；E 贯穿所有波次。

---

## 6. 具体验收目标（v12）

必须同时满足：
- [ ] 现有 v11 的 16 项 PASS 无退化（允许 ±0.3 dB / ±0.02 相关内的数值抖动，但状态不得从 PASS 变 WARN/FAIL）
- [ ] 和声非空拍均值 **≥0.75**（当前 .701；重点 Intro/A/C）
- [ ] 分段频带 **0 段**超 ±3 dB（当前 3 段轻微）
- [ ] 主旋律：top1≥60%、叠奏≤5%、空小节≤5、≥9 大跳 ≤10；fallback 乐句标注完成
- [ ] 弱证据比例 ≤15%、冗余 p90≤12、P×G≤200、表情 PASS、鼓 4 项 PASS、分段 RMS 0/7、最差窗口 ≤4 dB
- [ ] 金标/银标 F1 报告生成（可用性优先；用户听校可后补）
- [ ] 空间化 v12：stereo corr 0.44±0.03、side/mid 0.39±0.03、loudness≥.90、RMS 误差≤0.5 dB、peak≤0.99
- [ ] 文档与快照/回归测试/manifest 完整；git commit/tag（用户确认后）

---

## 7. 风险与应对

| 风险 | 应对 |
|---|---|
| agent 互相覆盖/各自造轮子 | 写权限表 + worktree + 统一 composer/contracts；禁止复制 build_full_score_v*.py |
| 为指标乱删音/改阈值 | 密度下限、对抗集、audit_changelog、集成者复核 |
| 和声重估与伴奏清理冲突 | A 先出 chords JSON，C 只消费；集成者跑联合回归 |
| fallback 主旋律“好听但不真” | 人工听校清单；保留保守备选（去掉 fallback 的 v11 版本分支）；不得把猜测当事实 |
| 空间化引入相位/峰值失真 | 保留 mid = 母带单声道和，side 只做宽度；look-ahead limiter；验证 mono 降混 |
| 无金标导致“自我感觉良好” | Agent E 强制金/银标 + 人工抽听；报告里明确“无金标”局限 |
| 工作量大/无收敛 | 每波次只允许 1 个主改动维度；先达成 harmony 与 section band 两个剩余主目标 |

---

## 8. 启动前 Checklist（集成者执行）

1. 把当前 v11 + 空间化 + 审计/文档提交 baseline（tag `v0.6-v11-20261222`；无 Co-Authored-By）。
2. 建 `contracts.py` / `evidence_cache.py` / `compose_score.py` 骨架，并能从 v11 导出各层 JSON 再无损重组出等价 MusicXML。
3. 建 `run_gates.py`：封装 `audit_score.py` + `test_*` + 回归/对抗；输出机器可读 scorecard + 与 v11 delta。
4. 创建每个 agent 的 worktree 分支与 `agents/<role>/TASK.md`（复制本方案对应小节 + 输入/输出/验收命令）。
5. 把 `12_挑刺审查/多Agent工程实施方案.md` 设为各 agent 必读入口；先在集成者侧跑通一次 W0 后再放行 W1。
