# v11 分数卡（基线冻结；Notation + Production + 银标 F1）

> 基线：`10_总谱工程/千秋岁_总谱_v11.musicxml`（tag `v0.6-v11-20261222`, commit `00384b0`）；渲染 `renders/千秋岁_总谱_v11.mp3`；空间化生产轨另见 `audits/v11_spatial_audit.json`。
> 本卡只做汇总，不改谱面；所有数字按当前口径从 JSON 读取。新增诊断门禁见 changelog（原 19 项不变）。

## 1. 自动审计门禁（v11_audit.json，19 项）

- **PASS 16 / WARN 2 / FAIL 1**

| 状态 | 门禁 | 实测 | 细节 |
|---|---|---|---|
| PASS | 小节结构：每声部 72 小节 × 6 ql | True | {'1 Lead Melody': (72, [6.0]), '2 Strings': (72, [6.0]), '3 Piano': (72, [6.0]), '4 Guitar': (72, [6.0]), '5 Banjo Pluck': (72, [6.0]), '6 Bass': (72, [6.0]), ' |
| PASS | 鼓 MusicXML 键位映射 | True | keys=10 missing_mapping=0 display_positions=8 |
| PASS | 鼓槽物理合理性（单槽叠键 ≤6 且 ≥5 键槽数=0） | max_keys_per_slot=4, slots_ge5=0 | keys/slot 均值=1.94 |
| PASS | 鼓键位均在常规鼓组 GM35–59（无拉丁/装饰类临键） | non_kit={} | key_counts={'37': 345, '39': 161, '42': 2, '43': 579, '44': 4, '46': 2, '47': 5, '50': 8, '52': 70, '55': 10} |
| PASS | 有音高音符弱音频证据比例 (rel<0.25) | 13.4% | rel<0.15=0.8% lower_octave_dominant=33.4% subharm_weak=64.6% |
| PASS | 主旋律音为原曲中音区最强峰比例 (top1) | 69.4% | mean_rel=0.931 rel<0.15=0.0% |
| PASS | 旋律被伴奏同音叠奏比例 | 0.0% | 0/232；跨声部同度槽-实例=1712 |
| PASS | 旋律空小节数 | 2 | ≥1拍休止 25 处；≥9半音大跳 14 次 |
| WARN | 和声逐拍余弦（非空拍均值 ≥0.75） | 0.701 | median=0.745 empty_beats=9 means_by_section={'Intro': 0.532, 'A': 0.656, 'B': 0.73, 'C': 0.658, 'D': 0.772, 'E': 0.748, 'Outro': 0.706} |
| PASS | 谱面空白拍对应原曲有声（能量>10%中位） | 0 | empty=9 energetic_empty=[] |
| PASS | 声部冗余（同时发声 p90 ≤12 且 Piano×Guitar 同度槽 ≤200） | p90=12.0, P×G=0 | mean=7.27 max=20 section_mean={'Intro': 4.13, 'A': 5.36, 'B': 6.36, 'C': 5.12, 'D': 9.98, 'E': 11.43, 'Outro': 3.92} |
| PASS | 表情/奏法记号（wedge/slur/pedal/articulations） | True | dynamics=23 marks={'dynamics_direction': 23, 'wedge': 4, 'articulations': 133, 'staccato': 0, 'accent': 76, 'tenuto': 97, 'slur': 108, 'pedal': 88, 'fermata': 0 |
| PASS | 全局频带平衡（各带 |diff|≤3 dB，仅全局不是结论） | True | {'low_30_150': -2.1, 'lowmid_150_500': 1.0, 'mid_500_2k': 0.7, 'high_2_6k': -1.6, 'air_6_11k': -1.9} |
| FAIL | 分段频带平衡（每段每带 |diff|≤3 dB） | 3 段不合格 | [{'Intro': {'lowmid_150_500': -4.3, 'air_6_11k': -7.2}}, {'E': {'low_30_150': -3.2, 'air_6_11k': -3.2}}, {'Outro': {'lowmid_150_500': -3.3, 'high_2_6k': 3.4}}] |
| PASS | 分段 RMS（每段 |diff|≤2 dB） | 0 段不合格 | [] |
| PASS | 最差 4 小节窗口频带 MAE ≤4 dB | 2.79 dB (bars 4–7) | RMS diff -1.9 dB; band diffs [-2.6, -2.6, 0.6, -2.9, -5.2] |
| PASS | 响度包络相关 ≥0.90 | 0.95 | dyn range orig/mock 10.3/10.1 dB |
| PASS | onset 包络相关 ≥0.75 | 0.791 | best lag 0.0s; lag0 0.791 |
| WARN | 立体声宽度（corr_LR 接近原曲 ±0.15） | 0.761 | orig corr=0.44 side/mid=0.389; mock side/mid=0.136 |

> Agent E 新增诊断门禁（全量重跑 v11 时为第 20 项，原 19 项逐项一致）：`鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁）` = **PASS**（A .750 / B .870 / C .870 / D .929 / E .667）。

## 2. 关键 Notation 指标（audit）

- 主旋律：232 音，top1 69.4%，≥9 大跳 14，最大 15，空小节 2，叠奏 0.0%
- 弱证据（全部有音高声部 rel<0.25）：13.4%；rel<0.15：0.8%；下八度占优：33.4%
- 和声逐拍余弦（非空拍）：0.701（中位 0.745）；分段 {'Intro': 0.532, 'A': 0.656, 'B': 0.73, 'C': 0.658, 'D': 0.772, 'E': 0.748, 'Outro': 0.706}
- 同时发声音数：p90 12.0，max 20；Piano×Guitar 同度槽 0；跨声部同度槽-实例 1712
- 鼓：1186 击 / 610 槽；canonical 键（GM：midi_unpitched−1）10 种；分段落活跃槽 {'Intro': 7, 'A': 126, 'B': 167, 'C': 94, 'D': 78, 'E': 136, 'Outro': 2}
- 表情：力度 23 个；marks {'dynamics_direction': 23, 'wedge': 4, 'articulations': 133, 'staccato': 0, 'accent': 76, 'tenuto': 97, 'slur': 108, 'pedal': 88, 'fermata': 0, 'tie_start': 956, 'tie_stop': 892}

## 3. 关键 Production 指标（v11 mp3）

- RMS 原曲/渲染：-14.2/-14.8 dBFS；响度包络相关 0.95；onset 相关 0.791（lag 0.0s）
- 立体声：原曲 corr_LR 0.44 / side-mid 0.389；渲染 0.761 / 0.136
- 全局频带差：{'low_30_150': -2.1, 'lowmid_150_500': 1.0, 'mid_500_2k': 0.7, 'high_2_6k': -1.6, 'air_6_11k': -1.9}；最差窗口 {'w0': 4, 'band_mae_dB': 2.79, 'rms_diff_dB': -1.9, 'centroid_orig': 376.0, 'centroid_mock': 583.0, 'centroid_log2_ratio': 0.63, 'band_diffs_dB': [-2.6, -2.6, 0.6, -2.9, -5.2], 'score': 4.4}

## 4. 银标 F1（golden/silver，A 9–16 / E 52–59；**silver 不是真值**）

| 段 | 主旋律 F1（exact） | 主旋律 同音级 F1 | Bass F1（exact） | Bass 同音级 F1 | 和弦根音 Acc | 和弦性质 Acc | 鼓 key-slot F1 |
|---|---|---|---|---|---|---|---|
| A | 0.1565 | 0.3826 | 0.1379 | 0.4138 | 1.0 | 0.3125 | 0.9458 |
| E | 0.225 | 0.375 | 0.6731 | 0.7115 | 0.875 | 0.5938 | 0.8289 |
| overall | 0.1846 | 0.3795 | 0.5564 | 0.6466 | 0.9375 | 0.4531 | 0.8786 |

trusted 子集（review=false 且 confidence≥0.5）：

| 段 | 主旋律 F1 | Bass F1 | 根音 Acc | 鼓 F1 | 金标数 m/b/c/d |
|---|---|---|---|---|---|
| A | 0.1765 | 0.087 | 1.0 | 0.9163 | 29/12/18/120 |
| E | 0.2642 | 0.3947 | 0.9375 | 0.8535 | 17/36/16/159 |
| overall | 0.2149 | 0.3232 | 0.9706 | 0.8814 | 46/48/34/279 |

**解读要点（v11 基线）**：
- 鼓与和弦根音最稳：鼓 F1 A .946 / E .829（缺的主要是单源 tom/开源 ride）；根音准确率 A 1.000 / E 0.875（E 的 4 拍为低置信 silver：bar52.1/53.2/54.1/57.2，见 review_list）。
- 主旋律 F1 低且 A/E 原因不同：A 段 silver 取多模型一致的拨弦动机（低八度 C3–B3），v11 Lead 写高八度且只覆盖部分起音（同音级 F1 .383）；E 段模型共识（G5/Bb5…）与原曲 CQT 峰（低八度）系统性冲突，v11 Lead 多取低八度/其他音（同音级 F1 .375）——“八度记谱/旋律走向”是首要听校项。
- Bass F1 E .673 较好（35/40 候选命中，漏的集中在 muscriptor/condA 与 dettato 的低音分歧）；A 段 v11 多处把模型低音（D1/C1…）高八度记谱，exact F1 .138、同音级 .414。
- 银标局限与听校队列见 `golden/README.md`、`golden/review_list.md`（A 93 条 / E 142 条）；人工覆盖写 `golden/human/*.json`。

## 5. 不刷分守则（验收 checklist）

- [ ] 任何阈值/口径变更必须写 `audits/audit_changelog.md` 并同时重跑 v8/v9/v10/v11；默认禁止改阈值。
- [ ] 音符修改只看 Notation Scorecard + 金/银标 F1；混音/空间化只看 Production（Agent F）。
- [ ] 每段音符密度/同时音数不得低于 v11 的 85%；删音带证据理由与复核清单。
- [ ] 无证据不猜：新增/修改音带 source/confidence/evidence；confidence<0.4 或 guessed 列报告听校。
- [ ] 对比必须同口径：基线与候选都跑 `test_audit_checks.py`(26) + `test_audit_gate_v2.py`(24) + `test_run_gates.py`(10) + `test_eval_golden.py`(8)，并附 `run_gates.py` 的 gate delta 与 `eval_golden.py --baseline` delta。
- [ ] 不得用 Production 指标替代谱面正确性（见 `adversarial_report.md`）。

