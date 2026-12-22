# 门禁运行：v12_spatial_gates

- XML：`10_总谱工程/千秋岁_总谱_v12.musicxml`
- 基线：`10_总谱工程/audits/v11_audit.json`
- 契约：PASS
- 结构问题：无
- 退出码：**0**（0 通过 / 1 FAIL / 2 回归或设置错误）

## 与基线比

- 回归：0，改善：2，缺失检查：0，候选新增检查：1

- 候选新增门禁（基线无）：鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁）

| 改善检查 | 基线 | 候选 |
|---|---|---|
| 分段频带平衡（每段每带 |diff|≤3 dB） | FAIL (3 段不合格) | PASS (0 段不合格) |
| 立体声宽度（corr_LR 接近原曲 ±0.15） | WARN (0.761) | PASS (0.445) |

## 指标 delta

| 指标 | 基线 | 候选 |
|---|---|---|
| harmony_mean_cos_nonempty | 0.701 | 0.728 |
| melody_top1_pct | 69.4 | 68.8 |
| melody_doubled_pct | 0.0 | 0.0 |
| melody_empty_bars | 2 | 2 |
| melody_leaps_ge9 | 14 | 10 |
| weak_support_pct | 13.4 | 9.8 |
| section_band_value | 3 段不合格 | 0 段不合格 |
| section_rms_value | 0 段不合格 | 0 段不合格 |
| redundancy_value | p90=12.0, P×G=0 | p90=12.0, P×G=0 |
| worst_window_mae | 2.79 | 2.86 |
| loudness_corr | 0.95 | 0.947 |
| onset_corr | 0.791 | 0.775 |
| stereo_corr_LR | 0.761 | 0.445 |
| rms_dB | {'orig': -14.2, 'mock': -14.8} | {'orig': -14.2, 'mock': -14.5} |

