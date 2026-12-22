# v9 回归测试

- 测试 17，通过 17，失败 0

| 测试 | 结果 | 细节 |
|---|---|---|
| lead_identical_v8_v9 | PASS | n8=254 n9=254 |
| drums_identical_v8_v9 | PASS | n=1186 |
| v9_backing_reduced:2 Strings | PASS | 324->304 |
| v9_backing_reduced:3 Piano | PASS | 1103->1021 |
| v9_backing_reduced:4 Guitar | PASS | 1099->961 |
| v9_backing_reduced:5 Banjo Pluck | PASS | 194->160 |
| bass_fill_bar0_slot6_G1 | PASS | [(31, 1.5)] |
| piano_fill_bar70_beat1_D4_G4 | PASS | [(62, 1.5), (67, 1.5)] |
| no_sustained_strings_fill_bars70_71 | PASS | 0 |
| expression_wedges | PASS | 4 |
| expression_slurs | PASS | 98 |
| expression_pedal | PASS | 88 |
| expression_articulations | PASS | 111 |
| dynamics_count_gt_13 | PASS | 20 |
| v9_measures_ok | PASS |  |
| v9_part_count_7 | PASS | 7 |
| v9_drums_stats_same_v8 | PASS | 1186 |
