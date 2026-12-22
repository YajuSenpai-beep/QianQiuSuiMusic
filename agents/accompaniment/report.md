# Agent C 报告：伴奏织体与分段频带配平（accompaniment v11 → v12）

- 角色：Agent C（伴奏织体与分段频带配平）
- 分支：`agent/accompaniment`（基于 W0 `030a179`）
- 产出层：`layers/accompaniment_v12.json`（严格契约 PASS）
- 生成脚本：`10_总谱工程/scripts/flow/accompaniment.py`（可重跑 CLI）
- 输入基线：`layers/accompaniment_v11.json`、`10_总谱工程/audits/v11_audit.json`
- 和弦来源：**`facts/chords_v12.json` 在本工作区不存在**，按协议用旧 `EC.beat_chords_legacy()` + 原曲 beat chroma + 现有 Bass 层做只读回退；逻辑已参数化，集成时可直接接 Agent A 的 chords 重跑。

## 0. 结果摘要

| 指标 | v11 基线 | v12 候选 | 判定 |
|---|---|---|---|
| 严格契约（`contracts.py validate layers/accompaniment_v12.json`，不带 `--allow-overlap`） | 140 同音高重叠 + 重复事件，FAIL | **PASS**（2124 notes） | 修复 |
| 分段频带（每段每带 \|diff\|≤3 dB） | **3 段不合格** | **0 段不合格** | FAIL → PASS |
| 分段 RMS（每段 \|diff\|≤2 dB） | 0 段不合格 | 0 段不合格 | 保持 PASS |
| 全局频带（low / lowmid / mid / high / air） | −2.1 / +1.0 / +0.7 / −1.6 / −1.9 | −1.8 / +1.0 / +0.5 / −1.7 / −1.1 | PASS |
| 最差 4 小节窗口 MAE（≤4 dB） | 2.79 dB (bars 4–7) | 2.77 dB (bars 4–7) | PASS |
| 响度包络相关（≥0.90；±0.02 内） | 0.950 | 0.949 | PASS（−0.001） |
| onset 相关（≥0.75；±0.02 内） | 0.791 | 0.796 | PASS（+0.005） |
| 有音高弱证据比例 rel<0.25（≤15%，目标 <13%） | 13.4% | **9.6%** | PASS |
| Guitar 弱证据比例 | 26.1% | **2.7%** | 大幅下降 |
| 声部冗余 | p90=12.0，P×G=0，同度实例 1712，max 20 | p90=12.0，P×G=0，同度实例 **1527**，max 14 | PASS / 同度下降 |
| 和声逐拍余弦（WARN；Agent A 目标 ≥0.75） | 0.701 | **0.728**（各段均不低于基线） | WARN 改善 |
| 门禁计数 | PASS 16 / WARN 2 / FAIL 1 | **PASS 17 / WARN 2 / FAIL 0** | 回归 0，改善 1 |
| `run_gates.py` | — | exit_code=0，blocking=0，regression 0，test rc=0 | 通过 |

- 其它层未改：`1 Lead Melody` 232 音、`6 Bass` 394 音、`7 Drums` 1186 击与 v11 完全一致；`expression_v12.json` 未修改（compose `missing_targets=0`）。
- 乐器类型未改（Flute / StringInstrument / Piano / ElectricGuitar / Banjo / ElectricBass / Drums）。
- 逐段密度：伴奏起音数每段 ≥ v11 XML 的 **92.5%**，同时发声均值每段 ≥ **92.0%**（硬下限 85%）。

## 1. 可重跑命令

```bash
D:/Python/python.exe 10_总谱工程/scripts/flow/accompaniment.py \
  --base layers/accompaniment_v11.json --out layers/accompaniment_v12.json \
  --chords facts/chords_v12.json --baseline-audit 10_总谱工程/audits/v11_audit.json \
  --log agents/accompaniment/build_report.json
D:/Python/python.exe 10_总谱工程/scripts/flow/contracts.py validate layers/accompaniment_v12.json
# 本地候选（其它层 v12 仍继承 v11 重叠 bug，故临时 layers 副本 + --allow-overlap；集成时严格）
D:/MinerU/venv/Scripts/python.exe 10_总谱工程/scripts/flow/compose_score.py \
  --layers <tmp_layers> --version v12 --config configs/config_v12.json \
  --out agents/accompaniment/final/千秋岁_总谱_v12_candidate.musicxml --allow-overlap
"E:/musescore4/bin/MuseScore4.exe" -f -b 192 -o "<abs>/final/千秋岁_总谱_v12_candidate.mp3" "<abs>/final/千秋岁_总谱_v12_candidate.musicxml"
D:/Python/python.exe 10_总谱工程/scripts/flow/run_gates.py \
  --xml agents/accompaniment/final/千秋岁_总谱_v12_candidate.musicxml --name final_v12 \
  --render agents/accompaniment/final/千秋岁_总谱_v12_candidate.mp3 \
  --layers <tmp_layers> --version v12 --allow-overlap \
  --baseline 10_总谱工程/audits/v11_audit.json --out-dir agents/accompaniment/final \
  --regression-test agents/accompaniment/test_accompaniment.py
```

最终证据：`agents/accompaniment/final/audit_runs/final_v12_audit.json`、`final_v12_gates.{json,md}`。mp3 被 `.gitignore` 忽略（按仓库约定不入库，可本地重渲染）。

## 2. 和弦回退策略（依赖 Agent A）

- `load_chords()` 优先读 `--chords facts/chords_v12.json`（支持 `{"chords":[...]}` / `{"beat_chords":[...]}` / 裸列表）；文件不存在时用旧 `beat_chords` 根音/低音假设 + 原曲 `beat_chroma()` 的 G 自然小调自然和弦按拍拟合（Gm/Adim/Bb/Cm/Dm/Eb/F），并用现有 Bass 层在 guess 拍补根音。
- 外部 chords 适配器与 build 契约测试已通过（`external_chords_adapter`、`external_chords_build_valid`）。
- 集成时切到 Agent A chords 后请重跑；频带余量只有 0.6–1.0 dB，需重跑 audit 复核；调参集中在 `DEFAULT_POLICY` / `--policy`。

## 3. 严格契约修复：规则与清单

起点问题：140 对同声部同音高重叠 + 9 个重复事件（9 完全相同、11 同起点不同终点、120 后音起点落入前音内部）。`resolve_overlaps()` 规则：

1. 完全相同 → 保留“攻击槽 CQT rel 更高 → 更长 → 更靠前”者，其余丢弃。
2. 同起点不同终点 → 保留证据更强/更长，丢弃另一条。
3. 后音起点落入前音内部 → 前音终点裁剪到后音起点（保留两个起音，标 `overlap_trimmed`）。

| 阶段 | exact duplicate 丢弃 | 同起点冲突丢弃 | 前音裁剪 |
|---|---|---|---|
| v11 初始清理 | 9 | 11 | 120 |
| 新增音后二次清理 | 0 | 5 | 6 |

逐条清单：`overlap_cleanup.json`（151 条）；总清单 `deletion_manifest.json`。输出严格通过 `contracts.py validate`。

## 4. Guitar 弱证据清理

- 规则：`rel<0.25` 的 Guitar 音：同和弦音内找 `rel≥0.35`、距离 ≤16 半音、不触发旋律同音叠奏、不与现有 Guitar 同音高重叠、不与 Piano 同度（P×G）的替代音 → 重配（保留时值，更新 source/confidence/evidence/flags=`revoiced`）；找不到 → 删除。
- 结果：**重配 88、删除 45**；Guitar 弱证据 26.1%→2.7%（剩余 12 条为 Intro lowmid `rel∈[0.20,0.25)` 新增和弦音）。逐条清单 `weak_guitar_cleanup.json`。

## 5. 角色化织体与分段频带配平

角色：Strings=长音/和声垫；Piano=和弦/分解；Guitar=节奏/分解/高音点缀；Banjo=固定音型/高音点缀（A 保留 v11）。新增音受“旋律同音保护”“原曲 slot RMS 活动度门控”约束，避免在弱起/静音/衰减尾臆造音。

| 段 / 目标带 | 缺口(v11) | 动作 | 证据/规则 | 存活数量 |
|---|---|---|---|---|
| Intro lowmid | −4.3 dB | Guitar 低音区八分分解/扫弦（40–52，每槽最多 3 和弦音） | chroma 拟合和弦 + cqt_rel≥0.20 + 活动度门控 | 71（生成 75） |
| Intro lowmid | −4.3 dB | Strings 长音垫（root/fifth/third，43–59，active 和弦 run） | 同上 | 29 |
| Intro lowmid | −4.3 dB | Piano 长音垫（60–72，避开吉他在响同音高，防 P×G） | 同上 | 17 |
| Intro air | −7.2 dB | Guitar 高把位和弦音点缀（86/87/93，8 分） | cqt_rel≥0.30，高把位标志 | 7 |
| E low | −3.2 dB | Strings 低音长音垫（每小节 root+fifth+third，38–52；覆盖同音高 v11 短音） | 拟合和弦 + cqt_rel≥0.20 | 51（替换现有同音高 28、裁剪 6） |
| E air | −3.2 dB | Guitar 高把位点缀（91 为主，另 93/89/94，逐小节 1–2） | cqt_rel≥0.30 | 20 |
| Outro lowmid/mid | −3.3 / −2.7 dB | Piano 分解和弦（53–79，原曲 chroma 过滤 G 小调音，每槽 2 音） | chroma + cqt_rel≥0.20 + 活动度门控（仅 bars 68–69 活跃槽，跳过 26 静音槽） | 37 |
| Outro air | −2.1 dB | Guitar 高把位点缀 1 个（G6=91，slot 816 = 175.97s） | cqt_rel≈1.0 | 1 |
| Outro high | +3.4 dB(v11) | 不启用跨段裁剪：严格去重后 Outro high 已自动降至 +1.7→+2.0 | 严格清理 | — |

- E 低音垫优先级：让同音高且落在垫音区间的 v11 音被持续垫替换（丢弃 28、裁剪 6，记录于 `deletion_manifest.json`），E low 由严格基线 −3.2（初版垫音约 −2.7）改善到 −2.4。
- 冗余预算：`enforce_redundancy_budget()` 在不动旋律/贝斯/鼓的前提下，对最密槽优先裁剪伴奏延音尾（保留起音），否则丢弃弱/同度起音，把 p90 拉回 **12.0**（裁剪 103、丢弃 15）。
- Outro 不填静音尾：只补 bars 68–69，响度包络相关 0.949（铺满曾掉到 0.594，已放弃）。

## 6. 音频验证

### 6.1 分段频带差（mock−orig，dB；±3 PASS）

| 段 | low v11→v12 (Δ) | lowmid v11→v12 (Δ) | mid v11→v12 (Δ) | high v11→v12 (Δ) | air v11→v12 (Δ) | 状态 |
|---|---|---|---|---|---|---|
| Intro | -1.1 → -1.1 (+0.0) | -4.3 → -2.3 (+2.0) | +0.0 → +0.6 (+0.6) | -2.8 → -1.0 (+1.8) | -7.2 → -1.6 (+5.6) | PASS |
| A | -2.1 → -2.1 (+0.0) | +0.7 → +0.4 (-0.3) | +1.3 → +1.2 (-0.1) | +0.4 → +0.7 (+0.3) | +2.3 → +2.3 (+0.0) | PASS |
| B | -1.1 → -1.1 (+0.0) | +1.7 → +1.1 (-0.6) | +2.5 → +2.4 (-0.1) | -2.3 → -2.0 (+0.3) | -1.5 → -1.5 (+0.0) | PASS |
| C | -1.3 → -1.3 (+0.0) | +1.9 → +1.9 (+0.0) | -0.6 → -1.0 (-0.4) | -1.3 → -0.6 (+0.7) | +2.5 → +2.5 (+0.0) | PASS |
| D | -1.2 → -1.2 (+0.0) | +1.5 → +1.1 (-0.4) | +1.1 → +1.1 (+0.0) | -1.1 → -0.6 (+0.5) | -0.4 → -0.4 (+0.0) | PASS |
| E | -3.2 → -2.4 (+0.8) | +1.2 → +1.6 (+0.4) | -0.2 → -0.6 (-0.4) | -1.6 → -2.2 (-0.6) | -3.2 → -1.7 (+1.5) | PASS |
| Outro | +0.9 → +0.9 (+0.0) | -3.3 → -1.5 (+1.8) | -2.7 → -2.2 (+0.5) | +3.4 → +2.0 (-1.4) | -2.1 → +2.0 (+4.1) | PASS |

- 分段 RMS：v11 0/7 不合格 → v12 0/7（各段 mock−orig：Intro −2.0→−1.3，A −1.1→−1.2，B +0.6→+0.4，C −0.5→−0.6，D +0.2→+0.1，E −1.2→−1.0，Outro −1.6→−1.1）。
- 全局频带：low -2.1→-1.8, lowmid +1.0→+1.0, mid +0.7→+0.5, high -1.6→-1.7, air -1.9→-1.1（均 PASS）。
- 最差 4 小节窗口：2.79→2.77 dB (bars 4–7；≤4 PASS)。
- 响度：0.950→0.949（Δ−0.001）；onset：0.791→0.796（lag 0.0s）。全曲 RMS orig −14.2 / mock −14.8→−14.7 dBFS。
- 立体声：mock corr_LR 0.761→0.769，side/mid 0.136→0.130（原曲 0.440/0.389）；仍为基线 WARN，属 Agent F 空间化范围。
- 和声（WARN）：0.701→0.728；分段 {'Intro': 0.532, 'A': 0.656, 'B': 0.73, 'C': 0.658, 'D': 0.772, 'E': 0.748, 'Outro': 0.706} → {'Intro': 0.669, 'A': 0.678, 'B': 0.742, 'C': 0.666, 'D': 0.781, 'E': 0.772, 'Outro': 0.811}（各段均不低于 v11）。

## 7. 密度、冗余与弱证据

### 7.1 逐段伴奏起音数 / 同时发声密度（v11 XML audit vs v12）

| 段 | v11 伴奏起音 | v12 伴奏起音 | 起音比例 | v11 同时发声均值 | v12 同时发声均值 | 同时比例 | ≥85% |
|---|---|---|---|---|---|---|---|
| Intro | 24 | 144 | 600.0% | 4.13 | 8.02 | 194.2% | 是 |
| A | 369 | 349 | 94.6% | 5.36 | 4.93 | 92.0% | 是 |
| B | 173 | 160 | 92.5% | 6.36 | 6.09 | 95.8% | 是 |
| C | 233 | 232 | 99.6% | 5.12 | 5.12 | 100.0% | 是 |
| D | 354 | 348 | 98.3% | 9.98 | 9.8 | 98.2% | 是 |
| E | 817 | 838 | 102.6% | 11.43 | 11.56 | 101.1% | 是 |
| Outro | 15 | 53 | 353.3% | 3.92 | 4.27 | 108.9% | 是 |

逐声部起音数（v11→v12）：

| 声部 | 总计 | Intro | A | B | C | D | E | Outro |
|---|---|---|---|---|---|---|---|---|
| 2 Strings | 303→347 | 0→29 | 6→6 | 25→25 | 3→3 | 30→29 | 235→251 | 4→4 |
| 3 Piano | 1015→1064 | 0→17 | 0→0 | 19→19 | 187→187 | 281→281 | 517→512 | 11→48 |
| 4 Guitar | 514→561 | 24→98 | 241→221 | 128→115 | 21→20 | 42→38 | 58→68 | 0→1 |
| 5 Banjo Pluck | 153→152 | 0→0 | 122→122 | 1→1 | 22→22 | 1→0 | 7→7 | 0→0 |
| 合计 | 1985→2124 | 24→144 | 369→349 | 173→160 | 233→232 | 354→348 | 817→838 | 15→53 |

说明：A/B/D 伴奏起音下降来自弱 Guitar 删除（16 半音内无可重配）与 p90 预算丢弃弱/同度起音；段合计仍 ≥92.5%。声部级最低 Guitar B 89.8%、D 90.5%，Banjo D 1→0（段总 98.3%）。

### 7.2 冗余与弱证据

| 指标 | v11 | v12 |
|---|---|---|
| 同时发声音 p90 / max / mean | 12.0 / 20 / 7.27 | 12.0 / 14 / 7.43 |
| Piano×Guitar 同度槽 | 0 | 0 |
| 跨声部同度实例 | 1712 | 1527（−185） |
| 旋律被伴奏同音叠奏 | 0/232 (0.0%) | 0/232 (0.0%) |
| 表情记号门禁 | PASS（23 dyn / 281 marks） | PASS（23 dyn / 281 marks；missing_targets=0） |

| 声部 | v11 音数/rel均值/rel<0.25 | v12 音数/rel均值/rel<0.25 | 变化 |
|---|---|---|---|
| 1 Lead Melody | 232 / 0.931 / 0.0% | 232 / 0.931 / 0.0% | +0.0pp |
| 2 Strings | 303 / 0.538 / 12.9% | 347 / 0.493 / 19.3% | +6.4pp |
| 3 Piano | 1015 / 0.544 / 12.2% | 1064 / 0.544 / 12.2% | +0.0pp |
| 4 Guitar | 514 / 0.49 / 26.1% | 561 / 0.575 / 2.7% | -23.4pp |
| 5 Banjo Pluck | 153 / 0.635 / 13.7% | 152 / 0.636 / 13.8% | +0.1pp |
| 6 Bass | 394 / 0.661 / 7.9% | 394 / 0.661 / 7.9% | +0.0pp |
| **合计** | 2611 / 0.59 / 13.4% | 2750 / 0.598 / 9.6% | -3.8pp |

注：Strings 弱证据上升来自 E/Intro 低音长垫（多条 rel∈[0.15,0.25)）；总体 9.6% 达标，若需压低 Strings 可调高 pad 的 min_rel/减少声部（会收窄 E low/Intro lowmid 余量）。

## 8. 变更/删除/替换理由分布

| 类别 | 动作 | 数量 | 原因 |
|---|---|---|---|
| 严格契约清理（初始） | trim / drop | 120 / 20 | 后音同音高 → 前音裁到后音起点；9 重复 + 11 同起点冲突保留更强证据 |
| 新增后清理 | trim / drop | 6 / 5 | 新增与既有同音高同起点冲突，保留更强证据 |
| Guitar 弱证据 | revoice / drop | 88 / 45 | rel<0.25 → 和弦音 rel≥0.35（≤16st）；无候选则删 |
| E 低音垫优先级 | drop / trim | 28 / 6 | 同音高 v11 短音被持续低音垫替换/裁剪 |
| 冗余预算 | trim / drop | 103 / 15 | 最密槽裁剪延音尾（起音保留）或丢弃弱/同度起音 |
| 段配平新增 | add | 75+29+17+7+51+20+37+1 | 活度和弦音 + 原曲 CQT 证据（详见 §5） |

新增音证据分布（存活音，`build_report.json::added_evidence_summary`）：

| source | 数量 | rel<0.25 | guessed | 平均 confidence |
|---|---|---|---|---|
| strings_intro_lowmid_pad_v12 | 29 | 16 | 16 | 0.557 |
| strings_low_pad_v12 | 51 | 31 | 31 | 0.534 |
| piano_intro_lowmid_pad_v12 | 17 | 6 | 6 | 0.667 |
| piano_outro_arpeggio_v12 | 37 | 1 | 1 | 0.81 |
| guitar_intro_lowmid_arp_v12 | 71 | 12 | 0 | 0.76 |
| guitar_high_air_accent_v12 | 28 | 0 | 0 | 0.769 |
| guitar_weak_revoice_v12 | 88 | 0 | 0 | 0.731 |

所有新增音 evidence 含 `cqt_rel=`、`chord_root=`、`chord_quality=`、`chord_conf=`、`section=`、`target_band=`、`deficit_db=`、角色/规则；高把位 Guitar 均带 `high_register_extension`。`deletion_manifest.json` 记录 348 条删除/裁剪/替换动作（含理由、区间、source）。

### 8.1 低置信猜测音清单（flags 含 `guessed`，confidence=0.39；54 条）

| source | part | slot（原曲秒） | midi | conf |
|---|---|---|---|---|
| piano_intro_lowmid_pad_v12 | 3 Piano | 12 (3.06s) | 70 | 0.39 |
| piano_intro_lowmid_pad_v12 | 3 Piano | 24 (5.64s) | 70 | 0.39 |
| piano_intro_lowmid_pad_v12 | 3 Piano | 30 (6.94s) | 65 | 0.39 |
| piano_intro_lowmid_pad_v12 | 3 Piano | 30 (6.94s) | 69 | 0.39 |
| piano_intro_lowmid_pad_v12 | 3 Piano | 41 (9.3s) | 63 | 0.39 |
| piano_intro_lowmid_pad_v12 | 3 Piano | 42 (9.52s) | 69 | 0.39 |
| piano_outro_arpeggio_v12 | 3 Piano | 837 (180.49s) | 79 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 12 (3.06s) | 50 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 12 (3.06s) | 58 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 21 (5.0s) | 48 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 21 (5.0s) | 51 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 24 (5.64s) | 43 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 24 (5.64s) | 50 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 24 (5.64s) | 58 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 30 (6.94s) | 45 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 30 (6.94s) | 50 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 30 (6.94s) | 53 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 41 (9.3s) | 51 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 42 (9.52s) | 50 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 42 (9.52s) | 53 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 45 (10.16s) | 50 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 48 (10.81s) | 50 | 0.39 |
| strings_intro_lowmid_pad_v12 | 2 Strings | 48 (10.81s) | 58 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 612 (132.1s) | 46 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 612 (132.1s) | 50 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 648 (139.84s) | 41 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 648 (139.84s) | 45 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 648 (139.84s) | 50 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 660 (142.42s) | 45 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 660 (142.42s) | 50 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 672 (145.0s) | 48 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 672 (145.0s) | 51 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 684 (147.58s) | 41 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 684 (147.58s) | 45 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 684 (147.58s) | 50 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 696 (150.17s) | 46 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 696 (150.17s) | 50 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 708 (152.75s) | 45 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 708 (152.75s) | 48 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 720 (155.33s) | 50 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 732 (157.91s) | 45 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 744 (160.49s) | 39 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 756 (163.07s) | 46 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 768 (165.65s) | 41 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 768 (165.65s) | 46 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 768 (165.65s) | 50 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 780 (168.23s) | 41 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 780 (168.23s) | 46 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 780 (168.23s) | 50 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 792 (170.81s) | 46 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 792 (170.81s) | 50 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 804 (173.39s) | 41 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 804 (173.39s) | 45 | 0.39 |
| strings_low_pad_v12 | 2 Strings | 804 (173.39s) | 48 | 0.39 |

（时间为原曲对齐 `t = 0.48332 + slot × 0.21506 s`；完整 evidence 见 `build_report.json::guessed_low_confidence`。）

## 9. 听校时间戳（原曲时间）

1. **0.48–13.39s（Intro 0–4）**：1.77s 起 Guitar 低中音八分分解 + Strings/Piano 长垫（补 lowmid）；2.20s 高把位 Eb6(87)，7.15/7.37/9.52/9.73s A6/G6 点缀（补 air）；核对低音分解密度与高把位音色。
2. **132.10–138.70s（E 51–53）**：Strings 低音 root/fifth/third 长垫（补 low）+ Guitar 高把位 132.10/132.32s G6(91)、136.19s Bb6(94)、137.48/137.69s G6；核对低频是否过闷、高把位是否自然。
3. **149.95–175.97s（E 57–68 高把位/低垫带）**：逐小节 G6/A6 点缀（155.54s、163.28s、172.10s、175.76s）与 E 低音垫（含 31 条低置信长垫）；核对与鼓/镲高频叠加是否刺耳。
4. **175.97–180.70s（Outro 68–69）**：175.97s 单 G6(91) + Piano 分解（G3/D4/G4/D5/G5）；核对 Outro 开头单高音是否突兀、bars 70–71 淡出不补音是否自然。
5. **19.19–90.16s（A/B/D 弱 Guitar 重配）**：19.19s(60→72)、45.22s(41→57)、72.74s(53→69)、82.42s(53→69)、89.73s(41→57)、90.16s(53→69)；核对 16 半音内和弦音重配的跳变与音区。
6. **3.06–173.39s（低置信长垫 54 条，§8.1）**：Intro 3.06–10.81s 与 E 132.10–173.39s Strings/Piano 长垫（CQT rel<0.25，confidence=0.39）；核对与低音/和声是否冲突，必要时调高 `E_low_pad.min_rel` 或减少 pad 声部。

## 10. 测试与门禁

- `agents/accompaniment/test_accompaniment.py`：**33/33 PASS**（`tests_result.json`）：严格契约；overlap 规则单测；确定性重跑逐音一致；provenance/guessed<0.4/高把位标志/音域/乐器类型未改；弱证据（总体<13%、Guitar≤5% 且下降≥20pp）；p90/P×G/同度实例/旋律叠奏；旋律保护单测；逐段起音/同时密度≥85%；7 类新增源；外部 chords 适配与 build 契约。
- `run_gates.py`（临时 layers 副本 + `--allow-overlap` 仅因其它层继承 v11 重叠）：exit 0，blocking 0，契约 PASS，结构问题 0，回归 0，改善 1（分段频带 FAIL→PASS），新 FAIL 0，回归测试 rc=0；我的层另用严格 `contracts.py validate` 单独 PASS。
- 表情：`compose_score` 报告 missing_targets=0；dynamics=23 / directives=92 / note_marks=281 应用成功；tie 数 956/892→792/750（重叠清理后音符时值减少，预期）。

## 11. 风险与未解决

1. **和弦依赖**：`facts/chords_v12.json` 缺失时用 legacy+chroma 回退；集成 A 的 chords 后必须重跑 `accompaniment.py --chords facts/chords_v12.json ...` 并复核 0 段 FAIL（当前余量 0.6–1.0 dB）；可调 `DEFAULT_POLICY`。
2. **高把位 Guitar**：28 条 MIDI 86–94（带 `high_register_extension`）补 air；需听校是否人工/过亮。若嫌刺耳可换 Banjo/Strings 高音（air 效率更低）或找 Agent D 协配。
3. **54 条低置信长垫**：confidence=0.39、`guessed`，列于 §8.1；Strings 弱证据 12.9%→19.3%，总体 9.6% 达标。若听校拒绝某段低垫需调 policy（牺牲频带余量）。
4. **冗余预算副作用**：裁剪 103 延音尾、丢弃 15 弱/同度起音（`deletion_manifest.json`）；A/B/D 伴奏起音降 5.4%/7.5%/1.7%，同时发声降 8%/4.2%/1.8%，仍 ≥85%；若认为偏薄可放宽 `max_slots_gt` 或等其它层降密度后再调。
5. **Outro 灵敏度**：单个 G6(91) 使 Outro air −3.4→+2.0、high +1.7→+2.0；集成渲染偏差时可调 `high_guitar.sections.Outro.max_notes`（0/1/2）。`outro_trim_boundary` 已关闭（严格去重后 high 不再是 +3.4）。
6. **余量较紧的带**：Intro lowmid −2.3、E low −2.4、Outro mid −2.2 / high +2.0 / air +2.0（约 0.6–1.0 dB 到 ±3）；其它层/chords/mix 变动后必须复核。
7. **立体声 WARN**：corr_LR 0.761→0.769（side/mid 0.130 vs 0.389），基线已有 WARN，属 Agent F。
8. **无人工金标/F1**（Agent E）；结论基于原曲 CQT/chroma 与音频启发式。
9. **段内单声部密度**：Guitar B 89.8%、D 90.5%，Banjo D 1→0；段合计满足 ≥85%，若要求逐声部逐段 ≥85% 需放宽重配距离/补音。
10. **只改伴奏层**：未改 melody/bass/drums/expression 层或 `expression_v12.json`；严格清理使伴奏 tie 减少（表情门禁仍 PASS）。

## 12. 交付文件清单

- `10_总谱工程/scripts/flow/accompaniment.py`（新增）
- `layers/accompaniment_v12.json`（修改）
- `agents/accompaniment/report.md`、`result.json`
- `agents/accompaniment/test_accompaniment.py`、`tests_result.json`
- `agents/accompaniment/build_report.json`、`build_summary.json`
- `agents/accompaniment/overlap_cleanup.json`、`weak_guitar_cleanup.json`、`deletion_manifest.json`
- `agents/accompaniment/exp/{quick_bands.py,run_candidate.py,static_metrics.py}`
- `agents/accompaniment/final/{千秋岁_总谱_v12_candidate.musicxml,compose_summary.json,final_v12_gates.json,final_v12_gates.md,audit_runs/final_v12_audit.json,audit_runs/final_v12_审计.md}`（mp3 本地生成、被 .gitignore 忽略）
- 未改：`layers/{melody,harmony_bass,drums,expression}_v12.json`、`configs/`、`audit_score.py`、`compose_score.py`、`cleanup_layer.py`、其它 `agents/` 文件。
