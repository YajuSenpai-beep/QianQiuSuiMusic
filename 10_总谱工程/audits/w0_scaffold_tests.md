# W0 脚手架自测

- 测试 22，通过 22，失败 0

| 测试 | 结果 | 细节 |
|---|---|---|
| contract_valid_note_accepted | PASS |  |
| contract_rejects_wrong_layer | PASS | part '2 Strings' belongs to layer 'accompaniment', not 'melody' |
| contract_rejects_bad_midi | PASS | midi out of range 0..127: 200 |
| contract_rejects_bad_interval | PASS | invalid interval [5, 5) |
| contract_rejects_bad_confidence | PASS | confidence out of range [0, 1]: 1.5 |
| contract_rejects_drum_duration | PASS | drum event must span exactly 1 eighth slot: 0..2 |
| contract_strict_rejects_overlap | PASS | overlapping same-pitch notes in 1 Lead Melody midi 60: [0,4) vs [2,5) |
| contract_allow_overlap_baseline_exception | PASS | 2 |
| contract_expression_rejects_notes | PASS | expression layer must not contain 'notes' |
| evidence_cache_cqt_shape | PASS | (864, 96) |
| evidence_cache_rel_rank | PASS | rel=0.9999999992482256 rank=1 |
| evidence_cache_beat_arrays | PASS | ((288, 12), (288,)) |
| evidence_cache_models | PASS | ['dettato', 'muscriptor', 'muscriptor_condA', 'midi07'] |
| v11_layer_counts | PASS | {'melody': 232, 'harmony_bass': 394, 'accompaniment': 1999, 'drums': 1186} expected {'melody': 232, 'accompaniment': 1999, 'harmony_bass': 394, 'drums': 1186} |
| v11_expression_counts | PASS | dyn=23 dir=92 marks=281 |
| v11_strict_contract_fails_known_overlaps | PASS | overlapping same-pitch notes in 1 Lead Melody midi 67: [501,514) vs [507,510) |
| recompose_expression_targets | PASS | {'dynamics': 23, 'directives': 92, 'note_marks': 281, 'missing_targets': 0, 'rehearsals': 0, 'text_directions': 0} |
| recompose_notes_counts | PASS | {'1 Lead Melody': 232, '2 Strings': 303, '3 Piano': 1015, '4 Guitar': 528, '5 Banjo Pluck': 153, '6 Bass': 394, '7 Drums': 1186} |
| recompose_pitched_events_identical | PASS | {'1 Lead Melody': (232, 232), '2 Strings': (303, 303), '3 Piano': (1015, 1015), '4 Guitar': (519, 519), '5 Banjo Pluck': (153, 153), '6 Bass': (394, 394)} |
| recompose_drums_identical | PASS | (1186, 1186) |
| recompose_expression_identical | PASS | {'dynamics': 23, 'directives': 92, 'note_marks': 281} |
| recompose_drum_kit_first | PASS | Drum Kit |
