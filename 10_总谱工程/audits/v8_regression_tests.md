# v8 回归测试

- 测试 14，通过 14，失败 0

| 测试 | 结果 | 细节 |
|---|---|---|
| drums_identical_v7_v8 | PASS | n7=1186 n8=1186 |
| bass_identical_v7_v8 | PASS |  |
| v8_melody_count_210 | PASS | 210 |
| v8_melody_range_flute_60_84 | PASS | (60, 79) |
| v8_melody_monophonic_grid | PASS |  |
| v8_melody_not_old_fold_register | PASS | (60, 79) |
| dedupe_reduced:2 Strings | PASS | 379->324 |
| dedupe_reduced:3 Piano | PASS | 1180->1103 |
| dedupe_reduced:4 Guitar | PASS | 1162->1099 |
| dedupe_reduced:5 Banjo Pluck | PASS | 201->194 |
| v8_melody_doubling_zero | PASS | 0 |
| v8_drums_same_stats | PASS | 1186 |
| v8_measures_ok | PASS |  |
| v8_part_count_7 | PASS | 7 |
