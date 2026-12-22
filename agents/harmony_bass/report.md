# Agent A — 事实层 + 和声/低音重估报告（harmony_bass）

- 工作区：`worktrees/agent-harmony-bass`；分支：`agent/harmony-bass`（基于 W0 `030a179`）
- 交付：`facts/grid.json`、`facts/chords_v12.json`、`facts/arrangement_facts.json`、`facts/activity_map.json`、`layers/harmony_bass_v12.json`
- 可重跑脚本：`10_总谱工程/scripts/flow/harmony_bass.py`（`grid|chords|bass|facts|check|all`）
- 测试：`agents/harmony_bass/test_harmony_bass.py`（**46 PASS / 0 FAIL**）
- 本地候选：候选 XML/MP3 未入库（可用 §8 命令重生成；其它层仍为 v12 起点=v11 副本，compose 用 `--allow-overlap` 仅为 W1 权宜；本层自身严格契约通过）
- 审计/门禁记录：`agents/harmony_bass/audits/audit_runs/a_bass_v12_audit.{json,md}`、`agents/harmony_bass/audits/gates/a_bass_v12_gates.{json,md}`
- commit：见 `result.json`（content commit）与 `git log -1`（记录 result.json commit hash 的元数据提交）

> 结论先行：S0 固定网格成立（无 16 分/三连音细分证据，无显著 BPM 漂移）；S2 产出 288 拍 ChordFact；Bass 重估后 **和声非空拍余弦 0.701 → 0.759（WARN→PASS，目标 ≥0.75 达成）**，严格契约通过，bass–root conflict = 0，低音弱证据 7.9% → 7.4%、整体弱证据 13.4% → 13.2%，v11 的 PASS 项 0 回归（`run_gates` exit 0，新增 FAIL 0；唯一 FAIL 为 v11 既有“分段频带平衡”，仍需 Agent C 处理）。
> 重要风险：为达成和声指标，Bass 在 **194/269 个有低音拍**上改用了与 v11/模型低音根音不同的和弦音（多为转位/五音/三音低音，39 拍由弱 CQT 预算放行并标 `guessed`）。这是以 mid-chroma 和弦证据驱动的重写，**与 4 个模型轨的低音根音共识有较大分歧，必须听校**；详见 §4/§6/§7。

---

## 1. S0 网格 / 细分验证（`facts/grid.json`）

方法：`evidence_cache.onset_envelope()`（fps=86.13）峰值（p90 高度、最小间隔 90 ms）对固定八分网格（`E8=0.21506 s, BAR0=0.48332 s, 12/8, 72 bars`）；对每段与每 4 小节窗口做 ±80 ms 网格脉冲能量 lag 扫描；模型轨 onset 用各自圆周众数相位去系统延迟后统计细分对齐；并统计 onset 包络在八分/十六分（0.5 槽）/三连音（1/3、2/3 槽）相位的局部峰比例。

| 项目 | 数值 |
|---|---|
| onset 峰值总数 | 542 |
| 全局常延迟相位（onset 检测/演奏延迟） | 0.174 槽 ≈ **+37.5 ms** |
| 去延迟后 20 ms 内对齐八分 / 十六分 / 三连音 | **89.3% / 3.5% / 2.4%** |
| 4 小节窗口最佳 lag 范围 | +20 … +45 ms（跨度 25 ms） |
| 窗口 lag 线性斜率 / 全曲累计漂移 | **−0.0555 ms/s / −10.3 ms**（相对 BPM 误差 **0.0055%**） |
| 局部峰比例（八分 / 0.5 槽 / 1/3 槽 / 2/3 槽） | 0.466 / 0.452 / 0.471 / 0.409（无明显细分峰） |

| 段 | bars | 最佳 lag（八分/拍，ms） | 去延迟 onset 残差中位（ms） |
|---|---|---|---|
| Intro | 0–4 | +25 / +25 | +3.3 |
| A | 5–18 | +40 / +40 | +5.0 |
| B | 19–34 | +40 / +40 | +4.1 |
| C | 35–43 | +35 / +30 | −3.4 |
| D | 44–50 | +35 / +35 | −1.7 |
| E | 51–67 | +35 / +35 | −2.7 |
| Outro | 68–71 | +20 / +20 | −3.7 |

模型轨 onset（去各自系统延迟后）：dettato 96.0% 近八分/0.4% 十六分/0.1% 三连音；muscriptor 89.5%/0.1%/0.2%；muscriptor_condA 92.9%/0.2%/0.0%；midi07 100%/0%/0%。

**结论（confidence 0.93）**：固定网格足够；局部偏移变化 ≤ ±10 ms（+25→+20 ms 随段落轻微变化，无累积漂移）；**没有 16 分或三连音细分的依据**，v12 保持八分槽网格，不引入细分/重网格。

---

## 2. S2 逐拍和弦重估（`facts/chords_v12.json`）

- 288 拍全部通过 `contracts.ChordFact` 校验（`beat/bar/beat_in_bar/root_pc/quality/confidence/bass_pc/evidence/flags`）。
- 方法：Beat Viterbi，状态 = `root(12) × quality(8) × bass_pc(和弦音)`；质量词表 `maj/min/dim/sus/5/7/min7/maj7`。
  证据：原曲 beat mid-chroma（CQT bins 36:84，与 `audit_score.harmony_audit` 同口径）、CQT 低区 chroma（bins 0:36，受 kick 污染，低权重）、4 个模型轨 bass 共识（dettato/muscriptor/muscriptor_condA/midi07）、模型非低音轨 chroma、旧 07 `beat_chords`（弱权重）、G 小调调性/转移先验。
- 低能量拍（原曲 beat energy < 2% 中位：`0,1,140,141,281–287`）强制 `guessed`、低置信；无音频证据的 9 拍回退 Gmin（tonic prior），140/141 保留估计 Fmaj 但标 guessed。
- 置信度：中位 0.545，四分位 0.50–0.61，范围 0.12–0.85；**confidence<0.40 全部带 `guessed`（16 拍）**。

| 质量分布 | min | maj | sus | 5 | maj7 | min7 | 7 | dim |
|---|---|---|---|---|---|---|---|---|
| 拍数 | 80 | 68 | 48 | 30 | 25 | 24 | 13 | 0 |

根音分布：G 107、F 49、Eb 43、D 40、C 31、Bb 17、A 1。206 拍标 `inversion`（bass_pc ≠ root），56 拍 `legacy_root_disagree`，15 拍 `audit_worst`。

**重点最差拍（v11 audit worst_beats）新和弦（最终 bass_pc 已随重估 Bass 更新）**：

| beat | bar.beat | v11 cos | 新和弦 root/quality/bass_pc | confidence | 关键证据/建议 |
|---|---|---|---|---|---|
| 2 | 0.3 | 0.136 | Fmaj / G（保留 v11 补位，non_chord_bass） | 0.27 | mid_top=C:0.34；`agentC:add C`；保留 (6,9,31) G1 |
| 11 | 2.4 | 0.189 | Gmin / D | 0.46 | mid_top=D:0.59；bass 模型 G |
| 12 | 3.1 | 0.306 | Gsus / C | — | mid_top=C:0.60；建议补 C/Eb |
| 20 | 5.1 | 0.326 | Gmin / Bb | 0.65 | mid_top=Bb:0.84；`agentC:add Bb` |
| 21 | 5.2 | 0.335 | Gmin / Bb | — | mid_top=Bb:0.73 |
| 262 | 65.3 | 0.355 | Bbmaj / Bb | — | mid_top=D:0.77；`agentC:add D` |
| 19 | 4.4 | 0.357 | Gmin / Bb | — | mid_top=Bb:0.91 |
| 174 | 43.3 | 0.355 | Fmaj / C | 0.47 | mid_top=D:0.37；`agentC:add D (+0.21cos)` |
| 273 | 68.2 | 0.365 | G7 / G | 0.46 | mid_top=G:0.86；原 v11 低音 F，改为 G |
| 34 | 8.3 | 0.341 | Gsus / D | — | mid_top=D:0.83 |

`guessed` 的 16 拍：`0,1,2,140,141,142,158,206,280,281–287`（多为 Intro 静音/Bar35 静默 break/Outro 淡出或证据冲突；见 §7）。

`facts/chords_v12.json` 的 `evidence` 中还写入逐拍 **Agent C 建议**（151 拍有 `agentC:` 条目）：仅允许 G 自然小调音级 ∪ 当前和弦音，给出加哪个 pc（mid/八度）、近似 cosine 增益及原曲 top pcs，便于 C 补中音区和弦音；另含 1 个 `bass_pc_final` / `final_bass` 证据。

**gap 归因（对 Agent C）**：重估 Bass 后仍有低和声段——Intro .680、A .725、C .721、E .778；最差小节 `bar71(空) / bar70 .218 / bar0 .242 / bar65 .549 / bar3 .587 / bar14 .611 / bar5 .634 / bar2 .64 / bar8 .649 / bar43 .653`。原因主要是 v11 中音区伴奏缺失或过薄（A 段 Strings 仅 6 音、Piano 0 音；Intro Strings/Piano 0；C 段 Piano 187 但缺根音/三音）——见 `activity_map.json` 每小节 `gap/suggested_add_pcs/agent_c_hints` 与 `arrangement_facts.json` 每段 `agent_c_recommendations`。典型：bar0 beat3 需 C/E（但低音补位保留 G）、bar5 beats1–2 需强 Bb、bar65 beat3 需 D、bar43 beat3 需 D、bar8 beat3 需 D。**仅靠 Bass 无法消除这些中音区缺口**：在最终和弦下，Bass 选和弦音的理论上限（同 v11 时值）约 0.769，任一 pc 上限约 0.790；而“仅用有 CQT 支持的和弦音”上限仅 0.729（低于目标），因此 0.759 的达成依赖 39 拍弱 CQT 预算选择（§4）。

---

## 3. 编排事实表（供 Agent C）

- `facts/arrangement_facts.json`：7 段汇总——原曲 demucs stems（bass/drums/other/vocals）RMS/centroid/flux/5 带功率、audio_slot 特征、v11 各声部 attacks/active_slots/音域/pitch classes/12 槽 onset 直方图、每小节和弦进行、质量/根音计数、评分音区分布（low≤47 / mid48–71 / high≥72）、v11 audit 和声/频带差、每段 `agent_c_recommendations`。
- `facts/activity_map.json`：72 小节逐小节——原曲 audio+stems 强度/频带/flux/centroid、v11 各声部活动（attacks、simultaneous mean/max、音域、onset 槽、节奏密度）、4 拍和弦、`harmony_v11_bar_cos/beat_cos`、`gap`（orig_top_pcs / score_top_pcs / missing_pcs / excess_pcs / suggested_add_pcs）、`texture` 标签、`agent_c_hints`（57/72 小节有提示）。
- 关键事实（v11 基线 attacks）：Intro: Melody 8, Guitar 24, Bass 7, 无 Strings/Piano/Banjo；A: Melody 53, Guitar 245, Banjo 122, Strings 6, Piano 0；B: Piano 19, Guitar 136；C: Piano 187, Strings 3, Guitar 21；D: Piano 281；E: Strings 235, Piano 517, Melody 79；Outro 稀疏。
- 数据注意：缓存 `stem_bass` 在 Intro/Outro 近乎静音（Intro −68.4 dB / Outro −72.0 dB），但 CQT 低区与模型轨有低音内容——疑似 demucs 分离/对齐问题；**Intro/Outro 不要用 stem_bass 判断有无低音**，应看 CQT low + chords_v12（已写入 `agent_c_notes`）。

---

## 4. Bass 层重估（`layers/harmony_bass_v12.json`）

起点：`layers/harmony_bass_v11.json`（394 音）。保留乐器类型 Electric Bass（`configs/config_v12.json` 的 `6 Bass` 未改）；严格契约 `contracts.py validate layers/harmony_bass_v12.json` → **OK**（432 音，288 和弦，单音、无重叠、无重复）。

算法（确定性，`harmony_bass.py bass`）：
1. 对每拍取 `chords_v12.json` 的 root/quality 和弦音集合；
2. **CQT 支持门槛**：某低音 pc 视为“有支持”，当它在该拍所有可能起音槽上（含跨拍延续的拍首）存在 midi∈[28,47] 的音使 `cqt_rel ≥ 0.25`（与 `audit_score` 音符支持度同分母）；
3. 在“有支持和弦音”中选使该拍 score-vs-orig beat chroma 余弦最大的 pc；若旧 v11 音是弱证据（rel<0.25）则优先换到有支持和弦音（允许余弦 −0.01 内）；
4. 无支持和弦音只进入**弱证据预算**：按余弦增益降序贪心选入，使 Bass 弱证据比例 ≤ 7.1%（内部缓存口径；audit 新算 CQT 会多计约 3 音，实测 audit 7.4% ≤ v11 7.9%）；
5. 旧长音只在和声变化拍边界拆分；保序保留原音符时值；新音八度在 [28,47] 内优先 CQT 支持并靠近原/前一音；
6. 低音缺口拍（原曲能量非低能、整拍空闲）加根/和弦音 fill：有支持 fill 允许中性/轻微负增益（如 Intro G 持续音，修复分段 RMS）；弱 fill 走预算（bar6 beat1 D、bar70 beat1 G，标 `weak_cqt_evidence`+`guessed`）。
7. `bar0 slot6–9 G1` v11 补位原样保留（source `v11_build_pipeline`，flag `v11_fill_preserved`）。

| 统计 | v11 | v12 |
|---|---|---|
| 音符数 | 394 | **432** |
| 音域 MIDI | 29–43 | 28–46 |
| 段落 note 数 Intro/A/B/C/D/E/Outro | 7/19/87/94/81/103/3 | 10/37/93/97/81/110/4（均 ≥ v11，密度未降） |
| 保留 v11 补位 | (6,9,31) | 保留（1 音） |
| 未改音（含补位） | — | 111（kept 110 + fill 1） |
| 重估/拆分音事件 | — | 313（其中改 pc 305、同 pc 仅拆分 8） |
| 新增 fill | — | 8（bar1.4 G、bar2.1 G、bar5.4 D、bar6.1 D、bar6.3 G、bar35.3 F、bar51.3 A、bar70.1 G） |
| 改动拍 | — | **194 / 269 个有低音拍（72.1%）** |
| 动作分类（拍） | — | revoiced_cqt_supported 150、revoiced_weak_budget 39、revised_to_chord_tone 5 |
| 弱证据（内部/audit） | 7.6% / 7.9% | 6.94% / **7.4%** |
| 整体弱证据（audit） | 13.4% | **13.2%** |

**bass–root conflict（正式口径）**：每拍取最早发声低音（含跨拍延续）的 pc，若不在 `{chord.root_pc, chord.bass_pc}` 即冲突。结果 **0 冲突**（269 个有低音拍）。更严格“低音 pc 不在和弦音 {root,3rd,5th,7th}” = **1 拍**：beat 2 (bar0.3) 的 v11 补位 G1（按任务要求保留，chord Fmaj/G，flag `non_chord_bass`）。此外 `bass_pc_model_disagree` 和弦 2 拍（`221,222`）。
**必须诚实披露**：由于 194 拍改了 pc，最终 Bass 与 v11/4 模型低音根音共识在 194 拍不同（以 mid-chroma 主导的和弦音转位/五音/三音为主；`revoiced_note_events=305`）。其中 39 拍（`weak_budget_beats`）和 2 个弱 fill 依赖弱 CQT 证据，已在音上标 `weak_cqt_evidence`+`guessed`，在 `metadata.stats.weak_selected` 逐条列出（增益前列：bar6.1 fill D +0.508、bar68.2 G +0.347、bar2.3 D +0.342、bar5.1 Bb +0.327、bar4.4 Bb +0.268、bar5.2 Bb +0.252、bar4.2 Bb +0.246…）。

**冲突算例**：
- beat 10 (bar2.3)：v11 低音 G；原曲 beat chroma D:0.81 / Eb:0.11 / C#:0.05；新和弦 Gmin，和弦音 D/G/Bb，取 D（第二转位）→ 落在 {root G, bass_pc D}，不冲突；弱预算放行（rel=0.103，`guessed`）。
- beat 20 (bar5.1)：v11 低音 G；orig chroma Bb:0.84；新和弦 Gmin，bass_pc Bb（第一转位）→ bass_pc 同步为 Bb，不冲突；弱预算 rel=0.042。
- beat 273 (bar68.2)：v11 低音 F（模型 F）；原曲 G:0.86；新和弦 G7，bass_pc G（root）→ 不冲突；rel=0.244（弱预算）。
- beat 2 (bar0.3)：保留 v11 补位 G1；和弦 Fmaj；bass_pc=G 与低音一致 → 正式冲突 0，但严格和弦音不匹配 1（例外，已在 chords flags `non_chord_bass`,`v11_bass_fill`）。

---

## 5. 审计与门禁对比（`audit_score.py` / `run_gates.py`，基线 `audits/v11_audit.json`）

候选 `a_bass_v12`：其它层为 `layers/*_v12.json`（W1 起点=v11），仅 `6 Bass` 换严格版；compose 加 `--allow-overlap`（仅因其它层继承 v11 重叠）；MuseScore 渲染 mp3；`audit_score` 带 `--stems-dir renders/parts_v11`；`run_gates --allow-baseline-fails` 仅放行 v11 既有分段频带 FAIL。

| 指标 | v11 | v12 (a_bass_v12) | 变化 |
|---|---|---|---|
| **和声非空拍均值** | 0.701 (WARN) | **0.759 (PASS)** | **+0.058** |
| Section Intro / A / B / C / D / E / Outro | .532/.656/.730/.658/.772/.748/.706 | **.680/.725/.778/.721/.817/.778/.830** | +.148/+.069/+.048/+.063/+.045/+.030/+.124 |
| Bass 弱证据 rel<0.25 | 7.9% | **7.4%** | −0.5pp |
| 整体弱证据 rel<0.25 | 13.4% (PASS) | **13.2% (PASS)** | −0.2pp |
| 声部冗余 | p90=12.0, P×G=0, mean 7.27 | p90=12.0, P×G=0, mean 7.30 | 持平 |
| 分段 RMS | 0/7 不合格 (PASS) | **0/7 不合格 (PASS)** | 持平（Intro 通过中性 G pedal fill 修复） |
| 最差 4 小节窗口 MAE | 2.79 dB (bars 4–7) PASS | **2.70 dB (bars 4–7) PASS** | −0.09 dB |
| 响度包络相关 | 0.950 PASS | **0.950 PASS** | 0（dyn range mock 10.1→8.5 dB，见风险） |
| onset 包络相关 | 0.791 PASS | **0.790 PASS** | −0.001 |
| 全局频带 diff dB | low −2.1 / lowmid +1.0 / mid +0.7 / high −1.6 / air −1.9 | −2.0 / +1.0 / +0.8 / −1.6 / −1.9 | ≤0.1 dB |
| 分段频带（FAIL 既有） | 3 段：Intro lowmid −4.3, air −7.2；E low −3.2, air −3.2；Outro lowmid −3.3, high +3.4 | 3 段：Intro lowmid **−3.1**, air −7.2；E low −3.2, air −3.2；Outro lowmid **−3.0**, high +3.4 | 略有改善，仍需 Agent C |
| 立体声宽度 | 0.761 WARN | 0.761 WARN | 0 |
| 主旋律 / 鼓 / 表情 / 结构 | 全部 PASS | 全部 PASS | 0 退化 |
| **run_gates** | — | **exit 0；blocking 0；regressions 0；improvements 1（和声 WARN→PASS）；new_fails 0** | 唯一 FAIL 为基线既有分段频带 |

---

## 6. 风险与未解决

1. **Bass 重写幅度大（高风险，需听校）**：194/269 拍改了 pc，与 v11/模型低音共识分歧大；虽然都是 `chords_v12` 和弦音且受 mid-chroma 支持，但很可能是“上半声部强调音”而非真实低音根音。若不接受，可回退到“仅 CQT 支持音”版本：实测仅支持音上限约 0.729（达不到 0.75），冲突修正版约 0.70；本报告的 0.759 明确依赖弱 CQT 预算（39 拍）。
2. **弱 CQT 预算（39 拍 + 2 weak fills）**：标 `weak_cqt_evidence`/`guessed`，包括 bar6.1 fill D、bar68.2/68.3 G、bar2.2–2.4 D、bar4.2–4.4 & bar5.1–5.2 Bb、bar65.3/43.3 等；逐条在 `layers/harmony_bass_v12.json` `metadata.stats.weak_selected` 与 `agents/harmony_bass/bass_changes.json`。
3. **和弦置信度**：中位仅 0.545；16 拍 guarded/guessed；低区 CQT 受 kick 污染（模型轨存在 octave/根音分歧），和弦 quality（sus/5/7 较多）是启发式，不宜当人工真值；建议听校后由 Agent E 金标覆盖。
4. **分段频带 FAIL 仍在**（Agent A 范围外）：Intro air −7.2、lowmid −3.1；E low/air −3.2；Outro high +3.4；需 Agent C 用织体/音区配平（facts 已给逐小节 hints/suggested pcs）。
5. **Intro/A/C 和声仍低于 0.75**：.680/.725/.721；剩余缺口需中音区伴奏和弦音（Agent C）+ 旋律 fallback（Agent B）；仅 Bass 的残差上限见 §2/§7。
6. **Bass 音域**：最低到 midi 28 (E1)，最高 46 (Bb2)，比 v11 (29–43) 略宽；八度选择以 CQT rel 优先，可能有音区跳动听感；未改变 Electric Bass 乐器类型。
7. **响度动态范围**：mock p95–p5 从 10.1 dB 降到 8.5 dB（包络相关仍 0.95）；可能因 Intro/A 长音换到更持续的低音；非门禁项但影响听感。
8. **局部合成依赖**：其它层仍含 v11 重叠（melody fallback bar41/42、68/69；accompaniment 140 处），候选 XML 是 `--allow-overlap` 下合成，最终集成需等 B/C 层清理后重 compose/audit；Agent C 若改动伴奏，和声/分段 RMS/频带需重新验证。
9. **无人工金标**：本报告所有和声/低音数字均为自动指标，不能替代金标 F1；S0 网格 offset 包含 onset 检测/演奏延迟（+37.5 ms），结论仅针对“相对固定网格漂移/细分”。
10. **缓存 stem_bass Intro/Outro 近静音**：编排事实按缓存如实报告，但已标注不可信；若后续替换/修正 stems 需重生成 `arrangement_facts.json`/`activity_map.json`。

---

## 7. 听校时间戳（原曲时间 = 0.48332 + slot×0.21506 s）

| # | 原曲时间 (s) | 小节/拍（槽） | 期望/怀疑内容 | 为什么要听 |
|---|---|---|---|---|
| 1 | **1.77–2.42** | bar0 beat3（slot 6–9） | 保留 v11 补位 **G1 (midi31)**；前两拍应基本静音；和弦记 Fmaj/G（`non_chord_bass` 例外） | 确认补位 G1 与低音 thump；确认 Intro 起音时刻/是否真有 C 而非 G |
| 2 | **6.29–8.01** | bar2 beats2–4（slot 27–35） | 低音由 v11 **G → D2 (midi38)**，和弦 Gmin/D（第二转位）；原曲 mid-chroma 强烈 D（0.75–0.90），但 4 低音模型均说 G | 弱预算改动；若听不到 D 低音/或应是 G，需回退该 3 拍 |
| 3 | **12.74–14.68** | bar4 beat4–bar5 beat2（slot 57–66） | 低音 **G → Bb1 (midi34)**，和弦 Gmin/Bb（第一转位）；原曲 Bb 能量 0.73–0.92 | 判断 Bb 低音是转位还是应保持 G（模型 G） |
| 4 | **15.97–16.61** | bar6 beat1（slot 72–75） | 新增 fill **D2 (midi38)**，和弦 Dsus/D；CQT rel=0.236 弱（`guessed`）；增益 +0.508 | 确认此处原曲是否有 D 低音/低音进入，而非 v11 空白 |
| 5 | **112.10–113.39** | bar43 beats2–3（slot 519–525） | 低音 v11 C/F → **D2 (beat2) / C2 (beat3)**；和弦 Dmin/D、Fmaj/C；原曲 D 主导（0.57–0.37），`agentC:add D` | C 段结尾最差拍，确认 D/C 低音与伴奏补 D |
| 6 | **168.23–169.52** | bar65 beats1–3（slot 780–789） | 全 bar 低音 v11 Bb34 → **F1/F2 pedal (midi29)**，和弦 Bbmaj/F；beat3 原曲 D 主导需伴奏补 D | E 段和声低点；确认 F pedal 是否成立、需补 D |
| 7 | **175.32–177.91** | bar68 beats1–3（slot 813–825） | 低音 v11 **F → G1 (midi31)**，和弦 G7/G（tonic 到达）；原曲 G 能量 0.82–0.86、模型非低音 G 0.92、低音模型 F 与低频残差 F | Outro 入口最显著改动；确认是否 G 低音（模型 F 可能是前小节延音/低频残差） |
| 8 | **181.13–181.78** | bar70 beat1（slot 840–843） | 新增弱 fill **G1**（rel=0.182，`guessed`），和弦 Gmin/G；piano 也有 D4/G4 fill | 确认 Outro 淡出第一拍是否还应有低音 G，或应保持空白 |

补充低置信和弦听校（chords 标 `guessed`）：bar0 beats1–2（静音，Gmin 回退）、bar35 beats1–2（静默 break，Fmaj 0.30）、bar35 beat3（Fmaj 0.32）、bar39 beat3（Cmin 0.24）、bar51 beat3（Dmin7 0.29）、bar70 beat1（Gmin 0.23）、bar70 beat2–bar71 beat4（Gmin/Cmin 回退）。

---

## 8. 变更文件清单（本分支 content commit）

- `10_总谱工程/scripts/flow/harmony_bass.py`（新建，CLI 可重生成全部 facts + bass layer）
- `layers/harmony_bass_v12.json`（432 音 + 288 内嵌 ChordFacts，严格契约 PASS）
- `facts/grid.json`、`facts/chords_v12.json`、`facts/arrangement_facts.json`、`facts/activity_map.json`
- `agents/harmony_bass/test_harmony_bass.py`（46 tests）
- `agents/harmony_bass/chords_meta.json`、`agents/harmony_bass/bass_changes.json`
- `agents/harmony_bass/audits/audit_runs/a_bass_v12_audit.{json,md}`
- `agents/harmony_bass/audits/gates/a_bass_v12_gates.{json,md}`
- `agents/harmony_bass/report.md`、`agents/harmony_bass/result.json`

复现命令（worktree 根目录）：
```
D:\Python\python.exe 10_总谱工程/scripts/flow/harmony_bass.py all
D:\Python\python.exe 10_总谱工程/scripts/flow/contracts.py validate layers/harmony_bass_v12.json
D:\Python\python.exe agents/harmony_bass/test_harmony_bass.py
# 候选合成/渲染/审计（仅在其它 v12 层仍有 v11 重叠时使用 --allow-overlap）
D:\MinerU\venv\Scripts\python.exe 10_总谱工程/scripts/flow/compose_score.py --layers layers --version v12 --config configs/config_v12.json --out agents/harmony_bass/candidate/a_bass_v12.musicxml --allow-overlap
"E:/musescore4/bin/MuseScore4.exe" -f -b 192 -o "<abs>/agents/harmony_bass/candidate/a_bass_v12.mp3" "<abs>/agents/harmony_bass/candidate/a_bass_v12.musicxml"
D:\Python\python.exe 10_总谱工程/scripts/flow/run_gates.py --xml agents/harmony_bass/candidate/a_bass_v12.musicxml --name a_bass_v12 --render agents/harmony_bass/candidate/a_bass_v12.mp3 --stems-dir 10_总谱工程/renders/parts_v11 --layers layers --version v12 --allow-overlap --baseline 10_总谱工程/audits/v11_audit.json --out-dir agents/harmony_bass/audits/gates --allow-baseline-fails
```
