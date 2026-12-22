# 审计门禁端到端变异/负对照测试 v2（Agent E）

- 用例 24，通过 24，失败 0
- 方法：在真实 v11 解析谱面上注入缺陷，运行 `audit_score` 真函数（notation_scorecard / note_support_audit / harmony_audit / build_checks），
  音频侧用只读 `evidence_cache` 槽级缓存；Production 门禁喂入 v11_audit.json 真实 production 块。
- 新门禁：`鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁）`（见 audit_changelog.md）。

| 用例 | 目标 | 期望 | 实际 | 结果 | 备注 |
|---|---|---|---|---|---|
| baseline_statuses_match_v11_audit | original 19 gates | identical statuses | identical | PASS |  |
| baseline_new_drum_density_gate_PASS | 鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁） | PASS | PASS | PASS | 0 段低于 50% |
| production_checks_reproduce_v11 | 7 production gates | identical | identical | PASS | 7 checks |
| melody_shuffle | 主旋律 top1 | FAIL | FAIL | PASS | top1 79.3 -> 6.9 |
| melody_octave_up_12 | 主旋律 top1 | FAIL | FAIL | PASS | top1 79.3 -> 2.6 |
| melody_delete_high_support | 主旋律 top1 + 旋律空小节数 | FAIL / FAIL | FAIL / FAIL | PASS | removed 203 high-support notes; top1 -> 0.0 |
| single_note_octave_targeted_no_false_alarm | 逐音 CQT 支撑（单音）+ 无门禁状态翻转 | rel drops; no status change | rel 1.0->0.242; diff={'主旋律音为原曲中音区最强峰比例 (top1)': ('PASS', 'PASS', '79.3%', '78.9%')} | PASS | slot 9 midi 67->79 |
| chord_root_transpose6 | 和声逐拍余弦 | FAIL | FAIL | PASS | harmony 0.701 -> 0.411 |
| chord_quality_flip | 和声逐拍余弦 + 弱音频证据 | harmony ↓≥0.01 & weak=WARN | harmony -0.016; weak=WARN | PASS | 0.701 -> 0.685 |
| delete_drum_segment_bars52_59 | 鼓分段落活跃槽密度（新门禁） | FAIL; E slots drops ≥40% | FAIL; E slots 136->70 | PASS |  |
| delete_one_drum_bar_no_false_alarm | 鼓分段落活跃槽密度 | PASS; no status change | PASS; diff={} | PASS |  |
| delete_one_drum_hit_no_false_alarm | 鼓分段落活跃槽密度 | PASS; no status change | PASS; diff={} | PASS |  |
| noise_inject_150_weak_WARN | 有音高音符弱音频证据 | WARN | WARN | PASS | weak 13.6 -> 18.3 (+150 notes) |
| noise_inject_500_weak_FAIL | 有音高音符弱音频证据 | FAIL | FAIL | PASS | weak 13.6 -> 27.5 (+500 notes) |
| melody_doubling_piano | 旋律被伴奏同音叠奏 + 声部冗余 | FAIL / FAIL | FAIL / FAIL | PASS | doubled 100.0% p90=13.0 |
| dynamics_only_notation_invariant | all notation gates | no status/value change; dynamics +1 | diff={}; dynamics 23->24 | PASS | production block passed to build_checks is unchanged; actual loudness effect requires render |
| expression_removed | 表情/奏法记号 | FAIL | FAIL | PASS |  |
| tiny_change_no_false_alarm | all gates | no status/value change | diff={} | PASS |  |
| empty_energetic_beat | 谱面空白拍对应原曲有声 | FAIL | FAIL | PASS | energetic_empty=[208] |
| measure_ql_broken | 小节结构 | FAIL | FAIL | PASS |  |
| drum_mapping_missing | 鼓 MusicXML 键位映射 | FAIL | FAIL | PASS |  |
| drum_overstack_7_keys | 鼓槽物理合理性 | FAIL | FAIL | PASS | max_keys_per_slot=7, slots_ge5=1 |
| drum_nonkit_key | 鼓键位均在常规鼓组 | WARN | WARN | PASS |  |
| production_independent_of_pitch_mutation | 7 production gates | identical | identical | PASS |  |
