# Agent B 报告 — 主旋律验证与细化（melody v12）

- 角色：Agent B（主旋律验证与细化）
- 工作区：`C:\Users\lappland\Desktop\扒谱\worktrees\agent-melody`（分支 `agent/melody`，基线 `030a179`）
- 主方案：`layers/melody_v12.json`（231 音）；备选：`layers/melody_v12_smooth.json`（229 音）、`layers/melody_v12_conservative.json`（232 音）
- 渲染/审计产物：`agents/melody/out/`、`agents/melody/out/audits/`（主方案 XML/MP3 + 三方案审计 JSON/审计 MD + 主方案门禁 JSON/MD）

## 1. 做了什么

### 1.1 修复 v11 audio_fallback 重叠 bug（硬指标）

根因：v10/v11 用“音符**起始**小节集合”判断 missing bar（`{s // 12 for s, e, p in notes}`），而 Viterbi 长音可跨小节：
- `(501, 514, 67)`（起于 bar41 pos9，跨入 bar42）使 bar42 被误判为空小节，fallback 在 504/507/510/513 补音并与之重叠；
- `(825, 837, 79)`（起于 bar68 pos9，跨入 bar69）使 bar69 被误判为空小节，fallback 在 828 补音并重叠。

v12 修复（`melody_layer.extract_melody_v12`）：
1. 只在“无模型候选槽”的小节内，对**未被任何现有音符覆盖**的拍起点做 fallback（逐槽覆盖检查）；
2. 遇到跨小节长音与 CQT top1 拍冲突时，默认 `bar_conflict_mode="truncate_fill"`：把跨小节长音在该小节线截断（保留前段），再由 fallback 填满该小节 4 拍；保守方案同样截断但保留 v11 全部 fallback 音高/选择；
3. 函数末尾断言 Lead 严格单音/零重叠；`contracts.py validate` 不带 `--allow-overlap` 严格 PASS。

结果：
- bar42：`(501, 504, 67)`（截断原 501–514，flag `cross_bar_truncated`）+ fallback `504:74, 507:67, 510:72, 513:60`（与 v11 fallback 音高一致，但不再与长音重叠）；
- bar69：Viterbi 原 `(825, 837, 79)` 是 mstr 的 `67` 的 +12 八度折叠（pool 在 825 有 67: em 3.22 top1 vs 79: em 1.93）；v12 按“bar69 四拍 CQT top1 一致为 67 且 amp≥2.0”核对为 67：`(825, 828, 67)` + `(828, 840, 67)`（bar69 正拍保留起音）。

### 1.2 保留的 audio_fallback 音验证与 provenance

所有 231 个音均有 `source/confidence/evidence/flags`；Viterbi 音记录 `viterbi_em / model_sources / cqt_rel / cqt_rank / cqt_top1 / chord_root_pc / chord_tone / in_g_minor`；fallback 音记录 `bar_has_no_model_candidates / uncovered_beat_slots / cqt_rel / cqt_rank / cqt_top1 / cqt_amp / threshold / chord_root_pc / chord_tone`，平滑改动另记 `slot*_top1_was / prev_midi / next_ref / smooth_score`。**无 guessed 音，无 confidence<0.4 音**（最低 0.50）。

主方案最终保留的 fallback/核对音（22 个；confidence 为层 JSON 值，括号内为审计 CQT 的补充复核）：

| 小节 | 槽 (start–end) | MIDI | confidence | flags | 依据（层 evidence 摘要） |
|---|---|---|---|---|---|
| 15 | 180–183 | 70 | 0.80 | audio_fallback | bar 无模型候选槽；cqt_rel=1.00 rank1 amp=1.58；和弦根 10 和弦音 |
| 15 | 183–186 | 72 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.00 |
| 15 | 186–189 | 69 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.09（审计 CQT rank2 rel .963） |
| 15 | 189–192 | **65** | **0.50** | audio_fallback, fallback_leap_smoothed | top1 原为 60（与 69 成 9 半音跳）；因前后均为大跳改选 65（cached rel=0.58 rank4，和弦音，smooth_score=0.441；审计 CQT rel .617 rank2） |
| 16 | 192–195 | 70 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.48 |
| 16 | 195–198 | 65 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.07；和弦音 |
| 16 | 198–204 | **72** | **0.68** | audio_fallback, fallback_leap_smoothed | 合并 198（top1 72，amp 1.43）与 201（top1 原 60；前后均大跳，改选 72，cached rel=0.90 rank2，和弦音；审计 rel .757 rank3）；连续同音合并 |
| 17 | 204–207 | 70 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.83 |
| 17 | 210–213 | 65 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.02；和弦音（207 拍 amp 0.78<0.8 未取） |
| 17 | 213–216 | 67 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.21 |
| 35 | 429–432 | 70 | 0.70 | audio_fallback | cached top1 70 amp=0.99（<1.0 故 0.70）；**审计 CQT top1 实为 72，70 排 rank4 rel .837**（低置信听校项） |
| 39 | 468–474 | 62 | 0.75 | audio_fallback | 合并 468/471；cqt_rel=1.00 rank1 amp=1.40 |
| 39 | 474–480 | 60 | 0.80 | audio_fallback | 合并 474/477；cqt_rel=1.00 rank1 amp=1.48；和弦音 |
| 40 | 480–486 | 60 | 0.80 | audio_fallback | 合并 480/483；cqt_rel=1.00 rank1 amp=1.37 |
| 40 | 486–489 | 65 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.42 |
| 40 | 489–492 | 62 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.12；和弦音（审计 CQT rank2 rel .989） |
| 42 | 504–507 | 74 | 0.80 | audio_fallback | 截断长音后该拍未覆盖；cqt_rel=1.00 rank1 amp=1.89 |
| 42 | 507–510 | 67 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.22；和弦音 |
| 42 | 510–513 | 72 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.25 |
| 42 | 513–516 | 60 | 0.80 | audio_fallback | cqt_rel=1.00 rank1 amp=1.20；和弦音；下一音 64（bar43 519）为小跳，故保留 top1 |
| 68/69 | 825–828 | 67 | 0.85 | audio_fallback, v12_reconciled | 替换 Viterbi 79（mstr 67+12 八度折叠）；四拍同 top1=67 amp≥2.0；pool 67:3.22 top1 vs 79:1.93；mstr/condA/midi07 lead 均 67 |
| 69 | 828–840 | 67 | 0.85 | audio_fallback, v12_reconciled | 同上；缓存 CQT 828/831/834/837 amp 3.64/3.46/3.20/2.61，cqt_top1=true |

补充说明：
- bar42 的 `(495,496,67)`、`(497,498,67)` 为 Viterbi 音；截断后的 `(501,504,67)` 标 `cross_bar_truncated`（conf 0.60）。dettato synth lead 与 07 Lead Melody 模型均给 501–513.6 持续 67；CQT 拍点 top1 则为 74/67/72/60，属“模型持续音 vs 音频拍点峰”分歧，已列为听校点 #3。
- bar69 核对还参考了 `evidence_cache.model_tracks` 中 `midi07 Lead Melody` 与 `muscriptor_condA string ensemble` 的 825–837=67（melody_layer 的候选池源只含 dettato/muscriptor/condA 子集，故层 evidence 内写 `model_sources=mstr`）。

### 1.3 降低大跳 / 保持指标

- Viterbi 转移惩罚默认保持 v11 值（`leap_w=0.10, big_leap=0.5, chord_w=0.15`），主方案只做局部可解释修正：
  - **fallback 平滑**：仅对“夹在两个 ≥9 半音大跳之间”的 fallback top1 音，在前后 7 半音内按 `rel + 0.25*和弦音 + 0.05*G小调 − 0.08*距离 − 0.04*(rank−1)`（并对下一参考音大跳 −0.5）择优；改动 189（60→65）与 201（60→72，并与 198 合并）；保留单侧大跳的 top1（如 bar42 513=60）。
  - **Viterbi 最大跳平滑**（`max_leap_target=12`）：对造成 >12 半音相邻跳的音，在同一槽候选池中找同时满足两侧 ≤12、em≥原 50%、cached rel≥0.35、不与伴奏同音、且整音跨度 CQT 损失最小的候选；仅改 bar53 `(645,646)` 77→74（62→74 12、74→79 5；原 62→77 15），flag `leap_smoothed`，conf 0.57。
- 备选 `smooth`：Viterbi `big_leap=1.2, chord_w=0.25` + `avoid_active` 同音避让（避免与伴奏/低音层同度），大跳 14→8，改动 Viterbi 音更多（B/E 段支撑度下降，详见下表）。
- 备选 `conservative`：不动任何音高/平滑/参数，只截断两条冲突长音并保留 v11 全部 fallback 音（232 音，指标与 v11 等价，只是严格单音）。

## 2. 指标对比（同一 audit_score 口径，含 MuseScore 渲染；本地其它层仍为 v11 副本，合成时加 `--allow-overlap`，我的 layer 单独严格校验）

| 指标 | v11 baseline | **v12 main** | v12 smooth | v12 conservative |
|---|---|---|---|---|
| 主旋律音数 | 232 | 231 | 229 | 232 |
| top1（中音区最强峰） | 69.4% | **68.8%** | 67.7% | 69.4% |
| Lead mean_rel | 0.931 | **0.928** | 0.925 | 0.931 |
| Lead rel<0.15 | 0.0% | 0.0% | 0.0% | 0.0% |
| 叠奏（同音同度） | 0.0% | **0.0%** | 0.0% | 0.0% |
| 空小节数（列表） | 2 (70,71) | **2 (70,71)** | 2 (70,71) | 2 (70,71) |
| ≥9 半音大跳 | 14 | **10** | **8** | 14 |
| 最大跳 | 15 | **12** | **12** | 15 |
| A 段旋律支撑 n / top1 / mean_rel | 53 / 77.4% / 0.964 | 52 / 75.0% / 0.956 | 52 / 75.0% / 0.956 | 53 / 77.4% / 0.964 |
| C 段旋律支撑 n / top1 / mean_rel | 27 / 66.7% / 0.949 | **27 / 66.7% / 0.949** | 27 / 66.7% / 0.949 | 27 / 66.7% / 0.949 |
| E 段旋律支撑 n / top1 / mean_rel | 79 / 69.6% / 0.914 | 79 / 68.4% / 0.908 | 77 / 67.5% / 0.912 | 79 / 69.6% / 0.914 |
| Outro n / top1 / mean_rel | 3 / 66.7% / 0.884 | **3 / 100% / 1.000** | 3 / 100% / 1.000 | 3 / 66.7% / 0.884 |
| 全声部弱证据 rel<0.25 | 13.4% | 13.4% | 13.4% | 13.4% |
| 全声部 rel<0.15 | 0.8% | 0.8% | 0.8% | 0.8% |
| 和声余弦（非空拍均值） | 0.701 | 0.700 | 0.699 | 0.701 |
| 和声 A / C 段 | 0.656 / 0.658 | 0.654 / 0.655 | 0.654 / 0.655 | 0.656 / 0.655 |
| 表情 note_marks 应用 / missing | 281 / 0 | 273 / 8 | 264 / 17 | 281 / 0 |
| 分段频带 | FAIL 3 段 | FAIL 3 段（无新增；Outro 由双带变单带 mid −3.7） | FAIL 3 段 | FAIL 3 段 |
| 分段 RMS | PASS 0 段 | PASS 0 段 | PASS 0 段 | PASS 0 段 |
| 响度包络相关 | 0.95 | 0.95 | 0.95 | 0.95 |
| onset 相关 | 0.791 | 0.792 | 0.791 | 0.792 |
| 弱证据/top1/叠奏/空小节 门禁 | PASS/PASS/PASS/PASS | PASS/PASS/PASS/PASS | PASS/PASS/PASS/PASS | PASS/PASS/PASS/PASS |

- **A 段**：main 因 189→65、198–204 合并，n 53→52、top1 77.4→75.0、mean_rel .964→.956；这是把 ≥9 大跳压到 ≤10 的必要代价（每音夹在两处大跳之间，改 1 音消 2 跳）。
- **C 段**：main n/top1/mean_rel 与 v11 完全一致；和声 .658→.655（−0.003，在方案允许 ±0.02 抖动内）。
- **密度/不放薄**：main 各段 active-slot 覆盖 100%（Intro 49/49, A 108/108, B 163/163, C 75/75, D 75/75, E 156/156, Outro 17/17）；音符数 A 52/53（98.1%），其余段 100%；没有任何段低于 85%。

### 门禁 delta（`run_gates.py --allow-overlap --allow-baseline-fails`，主方案）

- exit_code=0，blocking=0；contract PASS（melody 231）；结构问题 0；回归 0；新 FAIL 0；仅基线已有 FAIL 1（分段频带）被 `--allow-baseline-fails` 放行。
- 状态变化：无 PASS→WARN/FAIL；changed 3 项均为同状态数值变化：top1 PASS 69.4%→68.8%、和声 WARN 0.701→0.700、onset PASS 0.791→0.792。
- 我的层严格契约（不带 `--allow-overlap`）：三个方案均 PASS（Lead 单音无重叠；无需例外）。

## 3. 低置信 / guessed / 听校点

- **guessed 音**：无。
- **confidence<0.4**：无（最低 0.50）。
- **低置信（≤0.70，建议听校）**：
  1. `189–192 midi 65`（bar15，conf 0.50，fallback_leap_smoothed）：cached rel .58 rank4；审计 CQT rel .617 rank2。
  2. `645–646 midi 74`（bar53，conf 0.57，leap_smoothed）：原 77 为审计 CQT top1（amp 2.04），74 审计 rel .53；为把最大跳 15 压到 12 而改。
  3. `198–204 midi 72`（bar16，conf 0.68，fallback_leap_smoothed）：198 top1（audit rel 1.0）；201 由 top1 60 改 72（audit rel .757）。
  4. `429–432 midi 70`（bar35，conf 0.70）：cached top1，但审计 CQT top1=72（70 rank4 rel .837）。

### 原曲时间听校片段（`t = 0.48332 + slot*0.21506` 秒）

1. **39.19–46.94 s（bars 15–17，A 段，fallback 主区）**：期望/怀疑：主方案 70-72-69-65-70-65-72(198–204)-70-65-67；请核对 189 拍（65 vs 原 CQT top1 60）与 201 拍（72 vs top1 60），以及 177(60)→180(70) 的 10 半音上行是否真实。v11 原为 70-72-69-60-70-65-72-60-70-65-67。
2. **92.74–93.39 s（bar35）**：唯一 fallback 音 70（Bb4，conf 0.70）；cached CQT 最强峰 70，但审计 CQT 第一峰为 72（C5）。请听该拍旋律是 Bb 还是 C。
3. **108.23–111.45 s（bars 41–42，C 段）**：主方案：501–504 保持 G4(67) 后截断，504–516 取 CQT 拍点峰 74-67-72-60（D5-G4-C5-C4）；模型 dettato synth lead / 07 Lead 给 501–513.6 持续 G4。请听第42小节是持续 G4，还是 D-G-C-C 的跳动（若持续 G4，可切 `bar_conflict_mode="keep_sustain"`）。
4. **139.20–139.63 s（bar53 slot645，E 段）**：原 Viterbi 短音 `(645,646)` 为 77（F5，CQT top1），与前后形成 15 半音跳；主方案平滑为 74（D5，pool dstr/mstr 候选，cached rel .59）。请听该短高音是 F5 还是 D5。
5. **177.91–181.13 s（bars 68–69，Outro）**：原 Viterbi `(825,837)` 79（mstr 67 的 +12 八度折叠）；主方案按四拍 CQT top1=67 与 condA/midi07 的 67 改为 G4：825–828 与 828–840（bar69 正拍起音）。请听结尾旋律是 G4 还是高八度 G5。

## 4. 风险 / 未解决

1. **无金标**：top1/大跳均为启发式指标；bar42（持续 G4 vs 拍点 D-G-C-C）与 bar53（77 vs 74）是“证据冲突/指标权衡”而非定论，已给听校段。
2. **A 段旋律支撑略降**：top1 77.4%→75.0%、mean_rel .964→.956（为压大跳到 ≤10 所必需）；C 段保持不变；全曲 top1 68.8% 仍 ≥65% 目标，Lead mean_rel .928 ≥ .90。
3. **表情层目标漂移**：`layers/expression_v12.json` 仍是 v11 标记，针对 v11 音符；主方案改动起点/音高后 `apply_expression_spec` 有 8 个 `missing_targets`（note_marks 273/281；smooth 17 个）。门禁仍 PASS；合并时需由 Agent D/集成者按 v12 旋律重生成或重映射 note_marks（保守方案 0 缺失）。
4. **跨层集成**：本次本地合成用其它层 v12（仍是 v11 副本，accompaniment 有已知重叠）并加 `--allow-overlap`；合并 Agent A/C 后需**不带** `--allow-overlap` 重跑 compose/audit；`avoid_active` 用的是当前 `accompaniment_v12.json` 的活跃音，伴奏层更新后主旋律的叠奏检查需重跑（主方案对当前层为 0/231）。
5. **基线已有 FAIL**：分段频带仍 3 段不合格（Intro 低中/air、E low/air 与 v11 相同；Outro 由 v11 的 lowmid −3.3 / high +3.4 变为主方案 mid −3.7），未新增 FAIL，属 Agent C/生产频带问题，未动阈值。
6. **CQT 口径差异**：`melody_layer`/`evidence_cache` 用缓存的 `cqt_o_max`（同一 v11 音符 cached top1≈79%），官方 `audit_score` 用从原曲 FLAC 重算的 slot CQT（top1=69.4%）；fallback/平滑选择基于 cached（与既有管线一致），因此个别选择（如 429=70、189=65）在审计 CQT 排名略低，已在表中注明并给 conf/听校。
7. **平滑音证据权衡**：189→65、201→72、645→74、bar69 79→67 均保留原始证据于 `evidence` 并打 flag；若集成者不接受其中任一改动，可用参数关闭（`smooth_fallback=False` / `max_leap_target=None` / `reconcile_strong_bar=False`），或采用 `conservative` 版本（除两条长音截断外与 v11 等价）。
8. **长音截断的演奏含义**：bar42 `(501,504)` 与 bar69 `(825,828)` 在 MusicXML 中成为独立起音（非跨小节延音线）；如希望续音而非重新起音，可由 compose/expression 层处理 tie，但这属于编排层，不在本层改动范围。

## 5. 修改文件与复现

改动/新增：
- `10_总谱工程/scripts/flow/melody_layer.py`：新增 `extract_melody_v12()`、`V12_DEFAULTS`、`_merge_path_events`、`_audio_fallback_v12`、`_leap_smooth_viterbi`、`_split_empty_bars_covered_by_sustain` 等；`extract_melody_v8()` 未改，默认/`audio_fallback=True` 与 v11 逐音一致。
- `layers/melody_v12.json`、`layers/melody_v12_smooth.json`、`layers/melody_v12_conservative.json`
- `agents/melody/test_melody_v12.py`、`agents/melody/test_melody_v12_result.json`（49/49 PASS）
- `agents/melody/build_melody_v12.py`、`agents/melody/explore_v12.py`
- `agents/melody/out/audits/*_audit.json`、`*_审计.md`、`v12_melody_main_gates.{json,md}`
- `agents/melody/report.md`、`agents/melody/result.json`

复现：
```bash
# 生成三套层（严格契约）
D:/Python/python.exe agents/melody/build_melody_v12.py
D:/Python/python.exe 10_总谱工程/scripts/flow/contracts.py validate layers/melody_v12.json layers/melody_v12_smooth.json layers/melody_v12_conservative.json
D:/Python/python.exe agents/melody/test_melody_v12.py

# 合成/渲染/审计/门禁（主方案；其它层当前仍有 v11 重叠，故合成用 --allow-overlap）
D:/MinerU/venv/Scripts/python.exe 10_总谱工程/scripts/flow/compose_score.py \
  --layers layers --version v12 --config configs/config_v12.json \
  --out agents/melody/out/v12_melody_main.musicxml --allow-overlap
"E:/musescore4/bin/MuseScore4.exe" -f -b 192 -o "<abs>/agents/melody/out/v12_melody_main.mp3" "<abs>/agents/melody/out/v12_melody_main.musicxml"
D:/Python/python.exe 10_总谱工程/scripts/flow/audit_score.py \
  --xml agents/melody/out/v12_melody_main.musicxml --name v12_melody_main \
  --render agents/melody/out/v12_melody_main.mp3 --out-dir agents/melody/out/audits
D:/Python/python.exe 10_总谱工程/scripts/flow/run_gates.py \
  --xml agents/melody/out/v12_melody_main.musicxml --name v12_melody_main \
  --render agents/melody/out/v12_melody_main.mp3 --layers layers --version v12 --allow-overlap \
  --baseline 10_总谱工程/audits/v11_audit.json --out-dir agents/melody/out/audits \
  --allow-baseline-fails --regression-test agents/melody/test_melody_v12.py
```
（备选方案复现时把 `layers/melody_v12_smooth.json` 或 `melody_v12_conservative.json` 复制为含其它 v12 层的临时目录中的 `melody_v12.json` 再 compose。）
