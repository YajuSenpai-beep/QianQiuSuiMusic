# v6 回归测试

- 测试 18，通过 18，失败 0

| 测试 | 结果 | 细节 |
|---|---|---|
| pitched_part_identical_v5_vs_v6:1 Lead Melody | PASS | n5=183 n6=183 |
| pitched_part_identical_v5_vs_v6:2 Strings | PASS | n5=521 n6=521 |
| pitched_part_identical_v5_vs_v6:3 Piano | PASS | n5=1296 n6=1296 |
| pitched_part_identical_v5_vs_v6:4 Guitar | PASS | n5=1442 n6=1442 |
| pitched_part_identical_v5_vs_v6:5 Banjo Pluck | PASS | n5=207 n6=207 |
| pitched_part_identical_v5_vs_v6:6 Bass | PASS | n5=431 n6=431 |
| v5_drums_broken_baseline | PASS | {'part': '7 Drums', 'noteheads': 1442, 'slots': 655, 'distinct_keys': 0, 'keys_midi_unpitched': [], 'key_counts': {}, 'non_kit_keys': {}, 'missing_mapping': 1442, 'display_position |
| v6_drum_hits_1580 | PASS | 1580 |
| v6_drum_keys_23 | PASS | 23 |
| v6_drum_no_missing_mapping | PASS | 0 |
| v6_drum_display_positions_ge_3 | PASS | 13 |
| v6_drum_instrument_refs_on_every_note | PASS |  |
| v6_first_score_instrument_is_Drum_Kit | PASS |  |
| v6_midi_unpitched_present | PASS | 24 |
| v6_part_count_7 | PASS | 7 |
| v6_measures_72_each | PASS |  |
| map_covers_all_used_keys | PASS | 23 keys |
| map_midi_unpitched_is_gm_plus_1 | PASS |  |
