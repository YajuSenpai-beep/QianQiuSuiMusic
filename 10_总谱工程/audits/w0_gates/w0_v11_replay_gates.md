# 门禁运行：w0_v11_replay

- XML：`C:/Users/lappland/AppData/Local/Temp/w0/v11_replay.musicxml`
- 基线：`C:\Users\lappland\Desktop\扒谱\QianqiuSui_Orchestral\10_总谱工程\audits\v11_audit.json`
- 契约：PASS
- 结构问题：无
- 退出码：**0**（0 通过 / 1 FAIL / 2 回归或设置错误）

## 与基线比

- 回归：0，改善：0，缺失检查：0

## 指标 delta

| 指标 | 基线 | 候选 |
|---|---|---|
| harmony_mean_cos_nonempty | 0.701 | 0.701 |
| melody_top1_pct | 69.4 | 69.4 |
| melody_doubled_pct | 0.0 | 0.0 |
| melody_empty_bars | 2 | 2 |
| melody_leaps_ge9 | 14 | 14 |
| weak_support_pct | 13.4 | 13.4 |
| section_band_value | 3 段不合格 | 3 段不合格 |
| section_rms_value | 0 段不合格 | 0 段不合格 |
| redundancy_value | p90=12.0, P×G=0 | p90=12.0, P×G=0 |
| worst_window_mae | 2.79 | 2.79 |
| loudness_corr | 0.95 | 0.95 |
| onset_corr | 0.791 | 0.791 |
| stereo_corr_LR | 0.761 | 0.761 |
| rms_dB | {'orig': -14.2, 'mock': -14.8} | {'orig': -14.2, 'mock': -14.8} |

- 基线已有 FAIL：分段频带平衡（每段每带 |diff|≤3 dB）

## 警告

- 1 pre-existing baseline FAIL(s) allowed

## 回归测试

- test_audit_checks.py: rc=0
