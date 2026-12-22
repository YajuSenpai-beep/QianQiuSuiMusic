# v7 回归测试

- 测试 19，通过 19，失败 0

| 测试 | 结果 | 细节 |
|---|---|---|
| pitched_part_identical_v6_vs_v7:1 Lead Melody | PASS | n6=183 n7=183 |
| pitched_part_identical_v6_vs_v7:2 Strings | PASS | n6=521 n7=521 |
| pitched_part_identical_v6_vs_v7:3 Piano | PASS | n6=1296 n7=1296 |
| pitched_part_identical_v6_vs_v7:4 Guitar | PASS | n6=1442 n7=1442 |
| pitched_part_identical_v6_vs_v7:5 Banjo Pluck | PASS | n6=207 n7=207 |
| pitched_part_identical_v6_vs_v7:6 Bass | PASS | n6=431 n7=431 |
| v6_drums_had_unphysical_stack | PASS | max=19 ge5=59 |
| v7_drum_hits_1186 | PASS | 1186 |
| v7_drum_keys_10 | PASS | 10 |
| v7_drum_no_missing_mapping | PASS | 0 |
| v7_drum_max_keys_per_slot_le_4 | PASS | 4 |
| v7_drum_slots_ge5_zero | PASS | 0 |
| v7_drum_no_non_kit_keys | PASS | {} |
| v7_drum_keys_core_only | PASS | [37, 39, 42, 43, 44, 46, 47, 50, 52, 55] |
| v7_first_score_instrument_is_Drum_Kit | PASS |  |
| v7_part_count_7 | PASS | 7 |
| v7_measures_72_each | PASS |  |
| v7_no_duplicate_family_per_slot(allow<=2 toms) | PASS | [] |
| v7_intro_low_only | PASS |  |
