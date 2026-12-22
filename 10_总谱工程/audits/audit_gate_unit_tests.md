# 审计门禁单元测试（变异测试）

- 用例 26，通过 26，失败 0
- 方法：构造全部 PASS 的假审计对象，然后逐个注入目标缺陷，断言对应门禁翻转为预期状态。

| 变异用例 | 目标门禁 | 期望 | 实际 | 结果 |
|---|---|---|---|---|
| baseline_fake_audit | all | PASS | PASS | PASS |
| measure_ql_wrong | 小节结构 | FAIL | FAIL | PASS |
| drum_mapping_missing | 鼓 MusicXML 键位映射 | FAIL | FAIL | PASS |
| drum_only_one_display | 鼓 MusicXML 键位映射 | FAIL | FAIL | PASS |
| drum_stack_19_keys | 鼓槽物理合理性 | FAIL | FAIL | PASS |
| drum_non_kit_key | 鼓键位均在常规鼓组 | WARN | WARN | PASS |
| weak_support_20pct | 弱音频证据 | WARN | WARN | PASS |
| weak_support_30pct | 弱音频证据 | FAIL | FAIL | PASS |
| melody_top1_20pct | 主旋律音为原曲中音区最强峰 | FAIL | FAIL | PASS |
| melody_top1_50pct | 主旋律音为原曲中音区最强峰 | WARN | WARN | PASS |
| melody_doubling_70pct | 旋律被伴奏同音叠奏 | FAIL | FAIL | PASS |
| melody_empty_bars_21 | 旋律空小节数 | FAIL | FAIL | PASS |
| harmony_cos_0.70 | 和声逐拍余弦 | WARN | WARN | PASS |
| harmony_cos_0.60 | 和声逐拍余弦 | FAIL | FAIL | PASS |
| harmony_empty_energetic | 谱面空白拍对应原曲有声 | FAIL | FAIL | PASS |
| redundancy_p90_15 | 声部冗余 | FAIL | FAIL | PASS |
| redundancy_piano_guitar_960 | 声部冗余 | FAIL | FAIL | PASS |
| expression_removed | 表情/奏法记号 | FAIL | FAIL | PASS |
| global_band_5dB | 全局频带平衡 | WARN | WARN | PASS |
| section_band_5dB | 分段频带平衡 | FAIL | FAIL | PASS |
| section_rms_3dB | 分段 RMS | FAIL | FAIL | PASS |
| worst_window_7dB | 最差 4 小节窗口 | FAIL | FAIL | PASS |
| loud_corr_0.80 | 响度包络相关 | WARN | WARN | PASS |
| onset_0.70 | onset 包络相关 | WARN | WARN | PASS |
| onset_0.60 | onset 包络相关 | FAIL | FAIL | PASS |
| stereo_narrow | 立体声宽度 | WARN | WARN | PASS |
