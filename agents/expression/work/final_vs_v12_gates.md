# 门禁运行：final_vs_v12

- XML：`C:/Users/lappland/AppData/Local/Temp/qianqiu_expr/cand7.musicxml`
- 基线：`10_总谱工程/audits/v12_audit.json`
- 契约：PASS
- 结构问题：无
- 退出码：**0**（0 通过 / 1 FAIL / 2 回归或设置错误）

## 与基线比

- 回归：0，改善：0，缺失检查：0

## 指标 delta

| 指标 | 基线 | 候选 |
|---|---|---|
| harmony_mean_cos_nonempty | 0.777 | 0.777 |
| melody_top1_pct | 68.8 | 68.8 |
| melody_doubled_pct | 0.0 | 0.0 |
| melody_empty_bars | 2 | 2 |
| melody_leaps_ge9 | 10 | 10 |
| weak_support_pct | 9.7 | 9.7 |
| section_band_value | 0 段不合格 | 0 段不合格 |
| section_rms_value | 0 段不合格 | 0 段不合格 |
| redundancy_value | p90=12.0, P×G=0 | p90=12.0, P×G=0 |
| worst_window_mae | 2.81 | 2.78 |
| loudness_corr | 0.95 | 0.948 |
| onset_corr | 0.796 | 0.796 |
| stereo_corr_LR | 0.766 | 0.765 |
| rms_dB | {'orig': -14.2, 'mock': -14.7} | {'orig': -14.2, 'mock': -14.7} |

