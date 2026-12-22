# 门禁运行：final_v12

- XML：`agents/accompaniment/final/千秋岁_总谱_v12_candidate.musicxml`
- 基线：`10_总谱工程/audits/v11_audit.json`
- 契约：PASS
- 结构问题：无
- 退出码：**0**（0 通过 / 1 FAIL / 2 回归或设置错误）

## 与基线比

- 回归：0，改善：1，缺失检查：0

| 改善检查 | 基线 | 候选 |
|---|---|---|
| 分段频带平衡（每段每带 |diff|≤3 dB） | FAIL (3 段不合格) | PASS (0 段不合格) |

## 指标 delta

| 指标 | 基线 | 候选 |
|---|---|---|
| harmony_mean_cos_nonempty | 0.701 | 0.728 |
| melody_top1_pct | 69.4 | 69.4 |
| melody_doubled_pct | 0.0 | 0.0 |
| melody_empty_bars | 2 | 2 |
| melody_leaps_ge9 | 14 | 14 |
| weak_support_pct | 13.4 | 9.6 |
| section_band_value | 3 段不合格 | 0 段不合格 |
| section_rms_value | 0 段不合格 | 0 段不合格 |
| redundancy_value | p90=12.0, P×G=0 | p90=12.0, P×G=0 |
| worst_window_mae | 2.79 | 2.77 |
| loudness_corr | 0.95 | 0.949 |
| onset_corr | 0.791 | 0.796 |
| stereo_corr_LR | 0.761 | 0.769 |
| rms_dB | {'orig': -14.2, 'mock': -14.8} | {'orig': -14.2, 'mock': -14.7} |


## 回归测试

- test_accompaniment.py: rc=0
