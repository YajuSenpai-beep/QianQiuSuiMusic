# 银标复核清单（review queue，供人工听校）

> 由 `golden/build_silver.py` 生成。银标≠真值；以下条目为证据冲突、支持弱、CQT 支持低或单模型来源，
> 请按原曲时间试听后用 `golden/human/*.json` 覆盖（见 `golden/README.md`）。

- 条目总数：235

## A 段 bars 9–16（93 条）

- 分量分布：{'melody': 47, 'bass': 6, 'chords': 14, 'drums': 26}

| 时间 s | 小节.拍 | 分量 | 标签 | 置信 | 问题 | 证据摘要 |
|---|---|---|---|---|---|---|
| 24.57 | 9.2 | melody | C3 | 0.325 | low_cqt,low_support | vote_weight=0.7/0.7; support_frac=1.0; lead_sources=1 |
| 24.79 | 9.2 | melody | G3 | 0.448 | ensemble_only,low_support | vote_weight=0.88/1.58; support_frac=0.56; lead_sources=0 |
| 25.00 | 9.3 | chords | G5 | 0.765 | quality_ambiguous | chroma_top=['D', 'G', 'F', 'F#']; root_scores_top3=[('G', 1.01), ('D', 0.63), ('B', 0.61)]; quality_cos={'5... |
| 25.00 | 9.3 | melody | G3 | 0.528 | ensemble_only,low_support | vote_weight=1.0/1.7; support_frac=0.59; lead_sources=0 |
| 25.64 | 9.4 | drums | key 41 | 0.561 | single_source | models=['muscriptor']; drum_stem_flux=301.4 (p50, vs p90=590.2); drum_stem_rms=0.1264 (x1.78 median) |
| 25.64 | 9.4 | drums | key 43 | 0.561 | single_source | models=['muscriptor_condA']; drum_stem_flux=301.4 (p50, vs p90=590.2); drum_stem_rms=0.1264 (x1.78 median) |
| 26.51 | 10.1 | melody | F3 | 0.332 | low_cqt,low_support | vote_weight=0.7/0.7; support_frac=1.0; lead_sources=1 |
| 27.58 | 10.3 | chords | Ddim | 0.63 | quality_ambiguous | chroma_top=['D', 'C', 'C#', 'G']; root_scores_top3=[('D', 0.85), ('G', 0.69), ('Ab', 0.58)]; quality_cos={'... |
| 27.58 | 10.3 | drums | key 41 | 0.538 | single_source | models=['muscriptor']; drum_stem_flux=189.1 (p31, vs p90=590.2); drum_stem_rms=0.09 (x1.27 median) |
| 27.58 | 10.3 | drums | key 43 | 0.538 | single_source | models=['muscriptor_condA']; drum_stem_flux=189.1 (p31, vs p90=590.2); drum_stem_rms=0.09 (x1.27 median) |
| 27.80 | 10.3 | drums | key 41 | 0.481 | single_source | models=['muscriptor']; drum_stem_flux=201.2 (p33, vs p90=590.2); drum_stem_rms=0.0643 (x0.9 median) |
| 27.80 | 10.3 | drums | key 43 | 0.481 | single_source | models=['muscriptor_condA']; drum_stem_flux=201.2 (p33, vs p90=590.2); drum_stem_rms=0.0643 (x0.9 median) |
| 28.01 | 10.3 | drums | key 41 | 0.497 | single_source | models=['muscriptor']; drum_stem_flux=280.6 (p47, vs p90=590.2); drum_stem_rms=0.056 (x0.79 median) |
| 28.01 | 10.3 | drums | key 43 | 0.497 | single_source | models=['muscriptor_condA']; drum_stem_flux=280.6 (p47, vs p90=590.2); drum_stem_rms=0.056 (x0.79 median) |
| 28.23 | 10.4 | drums | key 41 | 0.543 | single_source | models=['muscriptor']; drum_stem_flux=213.0 (p35, vs p90=590.2); drum_stem_rms=0.1058 (x1.49 median) |
| 28.23 | 10.4 | drums | key 43 | 0.543 | single_source | models=['muscriptor_condA']; drum_stem_flux=213.0 (p35, vs p90=590.2); drum_stem_rms=0.1058 (x1.49 median) |
| 28.87 | 11.1 | drums | key 42 | 0.617 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=84.9 (p19, vs p90=590.2); drum_stem_rms=0.0478 (x0.67 median) |
| 29.09 | 11.1 | melody | F3 | 0.327 | low_cqt,low_support | vote_weight=0.7/0.7; support_frac=1.0; lead_sources=1 |
| 29.52 | 11.2 | melody | C4 | 0.457 | ensemble_only,low_support | vote_weight=0.66/1.36; support_frac=0.49; lead_sources=0 |
| 29.95 | 11.2 | melody | D4 | 0.448 | low_support | vote_weight=0.7/0.7; support_frac=1.0; lead_sources=1 |
| 30.38 | 11.3 | drums | key 42 | 0.618 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=89.7 (p19, vs p90=590.2); drum_stem_rms=0.053 (x0.75 median) |
| 30.38 | 11.3 | melody | F3 | 0.428 | ensemble_only,low_support | vote_weight=1.0/3.0; support_frac=0.33; lead_sources=0 |
| 30.59 | 11.3 | melody | G3 | 0.567 | conflict | vote_weight=1.7/3.0; support_frac=0.57; lead_sources=1 |
| 30.81 | 11.4 | chords | C5 | 0.743 | quality_ambiguous | chroma_top=['C', 'C#', 'G', 'D']; root_scores_top3=[('C', 1.02), ('Ab', 0.62), ('F', 0.58)]; quality_cos={'... |
| 30.81 | 11.4 | melody | C5 | 0.756 | conflict,octave_ambiguity | vote_weight=2.6/4.18; support_frac=0.62; lead_sources=3 |
| 31.02 | 11.4 | drums | key 42 | 0.618 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=88.3 (p19, vs p90=590.2); drum_stem_rms=0.0649 (x0.91 median) |
| 31.45 | 12.1 | chords | C | 0.778 | quality_ambiguous | chroma_top=['C', 'F', 'Bb', 'G']; root_scores_top3=[('C', 1.0), ('F', 0.68), ('A', 0.62)]; quality_cos={'ma... |
| 32.10 | 12.2 | melody | F4 | 0.439 | low_support | vote_weight=0.7/0.7; support_frac=1.0; lead_sources=1 |
| 32.53 | 12.2 | melody | G4 | 0.553 | ensemble_only,low_support | vote_weight=1.0/2.3; support_frac=0.43; lead_sources=0 |
| 33.17 | 12.3 | melody | C5 | 0.471 | low_confidence | vote_weight=1.7/4.0; support_frac=0.42; lead_sources=2 |
| 33.39 | 12.4 | chords | G5 | 0.641 | quality_ambiguous | chroma_top=['C', 'D', 'C#', 'Eb']; root_scores_top3=[('G', 0.8), ('C', 0.65), ('Ab', 0.59)]; quality_cos={'... |
| 33.39 | 12.4 | melody | C4 | 0.632 | ensemble_only,low_support | vote_weight=0.66/1.26; support_frac=0.52; lead_sources=0 |
| 33.60 | 12.4 | melody | D4 | 0.632 | ensemble_only,low_support | vote_weight=0.66/0.66; support_frac=1.0; lead_sources=0 |
| 33.82 | 12.4 | melody | G3 | 0.675 | ensemble_only,low_support | vote_weight=0.88/0.88; support_frac=1.0; lead_sources=0 |
| 34.03 | 13.1 | melody | G5 | 0.568 | octave_ambiguity | vote_weight=1.26/1.26; support_frac=1.0; lead_sources=1 |
| 34.46 | 13.1 | melody | G3 | 0.512 | ensemble_only,low_support | vote_weight=0.88/0.88; support_frac=1.0; lead_sources=0 |
| 34.68 | 13.2 | chords | Gm | 0.738 | quality_ambiguous | chroma_top=['D', 'A', 'G', 'C']; root_scores_top3=[('G', 0.94), ('D', 0.65), ('A', 0.53)]; quality_cos={'mi... |
| 34.89 | 13.2 | drums | key 42 | 0.618 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=88.0 (p19, vs p90=590.2); drum_stem_rms=0.0161 (x0.23 median) |
| 34.89 | 13.2 | melody | D5 | 0.46 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 35.11 | 13.2 | melody | A4 | 0.632 | ensemble_only,low_support | vote_weight=0.66/0.66; support_frac=1.0; lead_sources=0 |
| 35.32 | 13.3 | bass | G1 | 0.839 | conflict | vote_weight=3.6/3.6; sources=4; cqt_low_rel=1.0 (rank 1) |
| 35.32 | 13.3 | chords | G5 | 0.75 | quality_ambiguous | chroma_top=['G', 'D', 'F', 'F#']; root_scores_top3=[('G', 0.99), ('C', 0.58), ('D', 0.58)]; quality_cos={'5... |
| 35.32 | 13.3 | melody | D5 | 0.481 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 35.54 | 13.3 | melody | G4 | 0.621 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 35.97 | 13.4 | chords | D | 0.652 | quality_ambiguous | chroma_top=['D', 'C#', 'G', 'C']; root_scores_top3=[('D', 0.86), ('G', 0.63), ('C', 0.56)]; quality_cos={'m... |
| 36.40 | 13.4 | drums | key 42 | 0.611 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=52.4 (p14, vs p90=590.2); drum_stem_rms=0.0693 (x0.97 median) |
| 36.61 | 14.1 | drums | key 42 | 0.608 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=40.9 (p11, vs p90=590.2); drum_stem_rms=0.0524 (x0.74 median) |
| 36.61 | 14.1 | melody | F5 | 0.63 | conflict | vote_weight=1.26/2.16; support_frac=0.58; lead_sources=1 |
| 36.83 | 14.1 | drums | key 42 | 0.608 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=37.7 (p10, vs p90=590.2); drum_stem_rms=0.0452 (x0.64 median) |
| 36.83 | 14.1 | melody | D5 | 0.526 | conflict,ensemble_only,low_support | vote_weight=1.0/1.9; support_frac=0.53; lead_sources=0 |
| 37.04 | 14.1 | drums | key 42 | 0.609 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=43.6 (p12, vs p90=590.2); drum_stem_rms=0.041 (x0.58 median) |
| 37.04 | 14.1 | melody | G5 | 0.625 | low_support | vote_weight=0.9/1.56; support_frac=0.58; lead_sources=1 |
| 37.26 | 14.2 | drums | key 42 | 0.609 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=44.2 (p12, vs p90=590.2); drum_stem_rms=0.0316 (x0.44 median) |
| 37.26 | 14.2 | melody | D5 | 0.516 | conflict,ensemble_only,low_support | vote_weight=1.0/1.9; support_frac=0.53; lead_sources=0 |
| 37.47 | 14.2 | melody | C5 | 0.519 | conflict,ensemble_only,low_support | vote_weight=1.0/1.9; support_frac=0.53; lead_sources=0 |
| 37.69 | 14.2 | bass | D1 | 0.908 | conflict | vote_weight=3.6/3.6; sources=4; cqt_low_rel=1.0 (rank 1) |
| 37.69 | 14.2 | melody | C4 | 0.676 | conflict,ensemble_only,low_support | vote_weight=1.0/1.9; support_frac=0.53; lead_sources=0 |
| 37.90 | 14.3 | chords | D | 0.575 | quality_ambiguous | chroma_top=['C', 'D', 'C#', 'G']; root_scores_top3=[('D', 0.74), ('C', 0.64), ('G', 0.59)]; quality_cos={'m... |
| 37.90 | 14.3 | melody | C5 | 0.676 | conflict,ensemble_only,low_support | vote_weight=1.0/1.9; support_frac=0.53; lead_sources=0 |
| 38.12 | 14.3 | bass | D1 | 0.827 | conflict,low_support | vote_weight=3.6/3.6; sources=4; cqt_low_rel=1.0 (rank 1) |
| 38.12 | 14.3 | melody | D5 | 0.534 | conflict,ensemble_only,low_support | vote_weight=1.0/1.9; support_frac=0.53; lead_sources=0 |
| 38.33 | 14.3 | melody | G4 | 0.676 | conflict,ensemble_only,low_support | vote_weight=1.0/1.9; support_frac=0.53; lead_sources=0 |
| 38.55 | 14.4 | bass | Bb0 | 0.508 | conflict,low_cqt | vote_weight=2.0/3.6; sources=2; bass_stem_rms=0.0521 (x0.84 median) |
| 38.55 | 14.4 | melody | A5 | 0.631 | low_cqt,octave_ambiguity | vote_weight=2.6/3.6; support_frac=0.72; lead_sources=3 |
| 39.41 | 15.1 | bass | Bb1 | 0.7 | conflict | vote_weight=1.6/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 39.84 | 15.2 | drums | key 42 | 0.609 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=46.3 (p12, vs p90=590.2); drum_stem_rms=0.0699 (x0.98 median) |
| 40.05 | 15.2 | drums | key 42 | 0.609 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=45.2 (p12, vs p90=590.2); drum_stem_rms=0.0698 (x0.98 median) |
| 40.48 | 15.3 | bass | Bb0 | 0.521 | conflict,low_cqt | vote_weight=2.0/3.6; sources=2; bass_stem_rms=0.0463 (x0.74 median) |
| 40.48 | 15.3 | chords | Bb | 0.633 | quality_ambiguous | chroma_top=['F', 'G', 'C', 'Ab']; root_scores_top3=[('Bb', 0.83), ('F', 0.68), ('D', 0.59)]; quality_cos={'... |
| 40.70 | 15.3 | drums | key 42 | 0.611 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=53.9 (p14, vs p90=590.2); drum_stem_rms=0.068 (x0.96 median) |
| 41.13 | 15.4 | chords | F5 | 0.632 | quality_ambiguous | chroma_top=['C', 'D', 'C#', 'G']; root_scores_top3=[('F', 0.85), ('C', 0.64), ('C#', 0.54)]; quality_cos={'... |
| 41.13 | 15.4 | melody | C4 | 0.698 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 41.34 | 15.4 | melody | D4 | 0.698 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 41.56 | 15.4 | drums | key 42 | 0.617 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=85.1 (p19, vs p90=590.2); drum_stem_rms=0.0522 (x0.73 median) |
| 41.56 | 15.4 | melody | G3 | 0.512 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 41.77 | 16.1 | chords | F | 0.616 | quality_ambiguous | chroma_top=['C', 'Bb', 'G', 'F']; root_scores_top3=[('F', 0.84), ('C', 0.64), ('G', 0.63)]; quality_cos={'m... |
| 41.77 | 16.1 | drums | key 42 | 0.615 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=74.3 (p17, vs p90=590.2); drum_stem_rms=0.034 (x0.48 median) |
| 41.77 | 16.1 | melody | D5 | 0.485 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 41.99 | 16.1 | melody | C5 | 0.573 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 42.20 | 16.1 | melody | G4 | 0.632 | ensemble_only,low_support | vote_weight=0.66/1.32; support_frac=0.5; lead_sources=0 |
| 42.42 | 16.2 | chords | F5 | 0.682 | quality_ambiguous | chroma_top=['F', 'D', 'C', 'G']; root_scores_top3=[('F', 0.9), ('D', 0.62), ('B', 0.58)]; quality_cos={'5':... |
| 42.42 | 16.2 | drums | key 42 | 0.61 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=51.1 (p14, vs p90=590.2); drum_stem_rms=0.0048 (x0.07 median) |
| 42.42 | 16.2 | melody | F5 | 0.571 | ensemble_only,low_support,octave_ambiguity | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 42.63 | 16.2 | melody | D5 | 0.556 | ensemble_only,low_support,octave_ambiguity | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 42.85 | 16.2 | melody | G4 | 0.698 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 43.06 | 16.3 | melody | C5 | 0.698 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 43.28 | 16.3 | melody | D5 | 0.465 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 43.49 | 16.3 | melody | G4 | 0.495 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 43.71 | 16.4 | chords | Fm | 0.64 | quality_ambiguous | chroma_top=['C', 'C#', 'G', 'D']; root_scores_top3=[('F', 0.89), ('C', 0.7), ('Ab', 0.59)]; quality_cos={'m... |
| 43.71 | 16.4 | melody | C4 | 0.698 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 43.92 | 16.4 | drums | key 42 | 0.615 | quiet_stem_slot | models=['dettato', 'midi07']; drum_stem_flux=72.4 (p17, vs p90=590.2); drum_stem_rms=0.0356 (x0.5 median) |
| 43.92 | 16.4 | melody | D4 | 0.698 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |
| 44.14 | 16.4 | melody | G3 | 0.475 | ensemble_only,low_support | vote_weight=1.0/1.0; support_frac=1.0; lead_sources=0 |

## E 段 bars 52–59（142 条）

- 分量分布：{'melody': 27, 'bass': 28, 'chords': 16, 'drums': 71}

| 时间 s | 小节.拍 | 分量 | 标签 | 置信 | 问题 | 证据摘要 |
|---|---|---|---|---|---|---|
| 134.68 | 52.1 | bass | Eb1 | 0.577 | low_cqt | vote_weight=1.6/1.6; sources=2; cqt_low_rel=0.251 (rank 20) |
| 134.68 | 52.1 | chords | Bb5 | 0.529 | root_disagreement,bass_root_differs,legacy_root_differs,quality_ambiguous,low_confidence | chroma_top=['F', 'Bb', 'F#', 'E']; root_scores_top3=[('Bb', 0.75), ('F', 0.68), ('B', 0.62)]; quality_cos={... |
| 134.68 | 52.1 | drums | key 51 | 0.571 | single_source | models=['muscriptor_condA']; drum_stem_flux=348.3 (p58, vs p90=590.2); drum_stem_rms=0.0758 (x1.07 median) |
| 134.68 | 52.1 | melody | F5 | 0.782 | octave_ambiguity | vote_weight=3.2/6.0; support_frac=0.53; lead_sources=5 |
| 134.90 | 52.1 | bass | Eb1 | 0.623 | low_cqt | vote_weight=1.6/1.6; sources=2; cqt_low_rel=0.23 (rank 14) |
| 134.90 | 52.1 | drums | key 51 | 0.56 | single_source | models=['muscriptor_condA']; drum_stem_flux=604.3 (p91, vs p90=590.2); drum_stem_rms=0.0635 (x0.89 median) |
| 135.11 | 52.1 | bass | G1 | 0.796 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 135.33 | 52.2 | bass | G1 | 0.846 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 135.33 | 52.2 | drums | key 46 | 0.539 | single_source | models=['muscriptor_condA']; drum_stem_flux=191.6 (p31, vs p90=590.2); drum_stem_rms=0.0915 (x1.29 median) |
| 135.33 | 52.2 | drums | key 51 | 0.539 | single_source | models=['muscriptor']; drum_stem_flux=191.6 (p31, vs p90=590.2); drum_stem_rms=0.0915 (x1.29 median) |
| 135.33 | 52.2 | melody | G5 | 0.701 | conflict,octave_ambiguity | vote_weight=2.8/5.88; support_frac=0.48; lead_sources=4 |
| 135.76 | 52.2 | drums | key 46 | 0.542 | single_source | models=['muscriptor_condA']; drum_stem_flux=208.6 (p34, vs p90=590.2); drum_stem_rms=0.1305 (x1.84 median) |
| 135.76 | 52.2 | drums | key 51 | 0.542 | single_source | models=['muscriptor']; drum_stem_flux=208.6 (p34, vs p90=590.2); drum_stem_rms=0.1305 (x1.84 median) |
| 135.97 | 52.3 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=608.7 >= p75=445.3; no drum-model key at this slot |
| 135.97 | 52.3 | melody | Bb5 | 0.603 | conflict | vote_weight=3.2/6.78; support_frac=0.47; lead_sources=5 |
| 136.19 | 52.3 | bass | Eb1 | 0.649 | conflict,low_cqt | vote_weight=2.6/3.6; sources=3; cqt_low_rel=0.1 (rank 23) |
| 136.19 | 52.3 | drums | key 46 | 0.547 | single_source | models=['muscriptor_condA']; drum_stem_flux=229.4 (p39, vs p90=590.2); drum_stem_rms=0.1269 (x1.79 median) |
| 136.19 | 52.3 | drums | key 51 | 0.547 | single_source | models=['muscriptor']; drum_stem_flux=229.4 (p39, vs p90=590.2); drum_stem_rms=0.1269 (x1.79 median) |
| 136.19 | 52.3 | melody | Bb5 | 0.651 | conflict | vote_weight=3.2/6.78; support_frac=0.47; lead_sources=5 |
| 136.40 | 52.3 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=514.8 >= p75=445.3; no drum-model key at this slot |
| 136.62 | 52.4 | bass | Eb2 | 0.618 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=0.361 (rank 13) |
| 136.62 | 52.4 | drums | key 46 | 0.552 | single_source | models=['muscriptor_condA']; drum_stem_flux=257.0 (p44, vs p90=590.2); drum_stem_rms=0.1812 (x2.55 median) |
| 136.62 | 52.4 | drums | key 51 | 0.552 | single_source | models=['muscriptor']; drum_stem_flux=257.0 (p44, vs p90=590.2); drum_stem_rms=0.1812 (x2.55 median) |
| 136.62 | 52.4 | melody | A5 | 0.653 | conflict | vote_weight=3.2/7.44; support_frac=0.43; lead_sources=5 |
| 137.05 | 52.4 | bass | Eb1 | 0.6 | low_cqt | vote_weight=1.6/1.6; sources=2; cqt_low_rel=0.118 (rank 31) |
| 137.05 | 52.4 | drums | key 46 | 0.53 | single_source | models=['muscriptor_condA']; drum_stem_flux=443.8 (p75, vs p90=590.2); drum_stem_rms=0.0378 (x0.53 median) |
| 137.05 | 52.4 | drums | key 51 | 0.53 | single_source | models=['muscriptor']; drum_stem_flux=443.8 (p75, vs p90=590.2); drum_stem_rms=0.0378 (x0.53 median) |
| 137.26 | 53.1 | bass | Eb2 | 0.617 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=0.356 (rank 12) |
| 137.48 | 53.1 | bass | Eb1 | 0.588 | bass_stem_quiet,low_cqt | vote_weight=1.6/1.6; sources=2; cqt_low_rel=0.201 (rank 22) |
| 137.48 | 53.1 | drums | key 46 | 0.556 | single_source | models=['muscriptor_condA']; drum_stem_flux=568.1 (p88, vs p90=590.2); drum_stem_rms=0.0635 (x0.89 median) |
| 137.48 | 53.1 | drums | key 51 | 0.556 | single_source | models=['muscriptor']; drum_stem_flux=568.1 (p88, vs p90=590.2); drum_stem_rms=0.0635 (x0.89 median) |
| 137.48 | 53.1 | melody | G4 | 0.597 | conflict | vote_weight=2.36/3.86; support_frac=0.61; lead_sources=2 |
| 137.91 | 53.2 | bass | G1 | 0.846 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 137.91 | 53.2 | chords | F5 | 0.52 | root_disagreement,bass_root_differs,legacy_root_differs,quality_ambiguous,legacy_uncertain,low_confidence | chroma_top=['F', 'E', 'C', 'G']; root_scores_top3=[('F', 0.71), ('D', 0.62), ('C#', 0.61)]; quality_cos={'5... |
| 137.91 | 53.2 | melody | F5 | 0.679 | conflict,octave_ambiguity | vote_weight=2.8/5.88; support_frac=0.48; lead_sources=4 |
| 138.34 | 53.2 | bass | F1 | 0.623 | low_cqt | vote_weight=1.6/1.6; sources=2; cqt_low_rel=0.187 (rank 14) |
| 138.34 | 53.2 | drums | key 46 | 0.578 | single_source | models=['muscriptor_condA']; drum_stem_flux=381.5 (p64, vs p90=590.2); drum_stem_rms=0.1121 (x1.58 median) |
| 138.34 | 53.2 | drums | key 51 | 0.578 | single_source | models=['muscriptor']; drum_stem_flux=381.5 (p64, vs p90=590.2); drum_stem_rms=0.1121 (x1.58 median) |
| 138.55 | 53.3 | melody | D5 | 0.672 | conflict | vote_weight=2.6/6.0; support_frac=0.43; lead_sources=4 |
| 138.77 | 53.3 | drums | key 46 | 0.543 | single_source | models=['muscriptor_condA']; drum_stem_flux=213.2 (p35, vs p90=590.2); drum_stem_rms=0.1824 (x2.57 median) |
| 138.77 | 53.3 | drums | key 51 | 0.543 | single_source | models=['muscriptor']; drum_stem_flux=213.2 (p35, vs p90=590.2); drum_stem_rms=0.1824 (x2.57 median) |
| 138.77 | 53.3 | melody | D5 | 0.653 | conflict,octave_ambiguity | vote_weight=2.6/5.88; support_frac=0.44; lead_sources=4 |
| 138.98 | 53.3 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=536.7 >= p75=445.3; no drum-model key at this slot |
| 139.20 | 53.4 | bass | G1 | 0.75 | low_cqt | vote_weight=3.6/3.6; sources=4; cqt_low_rel=0.863 (rank 3) |
| 139.20 | 53.4 | chords | G5 | 0.798 | quality_legacy_conflict | chroma_top=['D', 'F', 'G', 'Eb']; root_scores_top3=[('G', 0.99), ('D', 0.69), ('Bb', 0.66)]; quality_cos={'... |
| 139.20 | 53.4 | drums | key 46 | 0.551 | single_source | models=['muscriptor_condA']; drum_stem_flux=250.7 (p42, vs p90=590.2); drum_stem_rms=0.1854 (x2.61 median) |
| 139.20 | 53.4 | drums | key 51 | 0.551 | single_source | models=['muscriptor']; drum_stem_flux=250.7 (p42, vs p90=590.2); drum_stem_rms=0.1854 (x2.61 median) |
| 139.63 | 53.4 | drums | key 46 | 0.498 | single_source | models=['muscriptor_condA']; drum_stem_flux=284.2 (p48, vs p90=590.2); drum_stem_rms=0.0621 (x0.87 median) |
| 139.63 | 53.4 | drums | key 51 | 0.498 | single_source | models=['muscriptor']; drum_stem_flux=284.2 (p48, vs p90=590.2); drum_stem_rms=0.0621 (x0.87 median) |
| 139.84 | 54.1 | bass | Bb1 | 0.685 | conflict,low_support | vote_weight=1.0/2.6; sources=1; cqt_low_rel=1.0 (rank 1) |
| 139.84 | 54.1 | chords | Bb | 0.584 | root_disagreement,legacy_root_differs,chroma_root_differs,legacy_uncertain | chroma_top=['D', 'Eb', 'C#', 'A']; root_scores_top3=[('Bb', 0.81), ('D', 0.74), ('Ab', 0.68)]; quality_cos=... |
| 140.06 | 54.1 | bass | Ab1 | 0.846 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 140.06 | 54.1 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=447.2 >= p75=445.3; no drum-model key at this slot |
| 140.49 | 54.2 | chords | G5 | 0.733 | quality_legacy_conflict | chroma_top=['D', 'C#', 'Eb', 'A']; root_scores_top3=[('G', 0.98), ('D', 0.72), ('Bb', 0.62)]; quality_cos={... |
| 140.70 | 54.2 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=463.9 >= p75=445.3; no drum-model key at this slot |
| 140.92 | 54.2 | melody | C5 | 0.577 | conflict,low_cqt | vote_weight=2.6/5.1; support_frac=0.51; lead_sources=3 |
| 141.13 | 54.3 | chords | G | 0.707 | quality_legacy_conflict | chroma_top=['C', 'C#', 'D', 'B']; root_scores_top3=[('G', 0.8), ('C', 0.55), ('F', 0.52)]; quality_cos={'ma... |
| 141.13 | 54.3 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=666.6 >= p75=445.3; no drum-model key at this slot |
| 141.13 | 54.3 | melody | C5 | 0.785 | conflict | vote_weight=2.6/4.98; support_frac=0.52; lead_sources=3 |
| 141.56 | 54.3 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=845.4 >= p75=445.3; no drum-model key at this slot |
| 141.78 | 54.4 | chords | G5 | 0.792 | quality_legacy_conflict | chroma_top=['D', 'C#', 'C', 'Eb']; root_scores_top3=[('G', 0.97), ('D', 0.64), ('Bb', 0.57)]; quality_cos={... |
| 141.78 | 54.4 | melody | D5 | 0.73 | octave_ambiguity | vote_weight=3.5/4.38; support_frac=0.8; lead_sources=5 |
| 141.99 | 54.4 | bass | Ab1 | 0.846 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 142.64 | 55.1 | melody | F4 | 0.718 | conflict | vote_weight=1.9/4.76; support_frac=0.4; lead_sources=2 |
| 142.85 | 55.1 | melody | F5 | 0.57 | conflict,octave_ambiguity | vote_weight=1.7/3.76; support_frac=0.45; lead_sources=3 |
| 143.07 | 55.2 | bass | G1 | 0.846 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 143.07 | 55.2 | chords | G5 | 0.681 | quality_ambiguous | chroma_top=['D', 'F', 'Eb', 'C#']; root_scores_top3=[('G', 0.88), ('D', 0.72), ('Bb', 0.66)]; quality_cos={... |
| 143.07 | 55.2 | melody | D5 | 0.73 | octave_ambiguity | vote_weight=3.1/5.28; support_frac=0.59; lead_sources=4 |
| 143.28 | 55.2 | bass | G1 | 0.744 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=0.992 (rank 2) |
| 143.71 | 55.3 | bass | G1 | 0.725 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=0.899 (rank 3) |
| 143.71 | 55.3 | melody | F5 | 0.671 | octave_ambiguity | vote_weight=2.7/4.76; support_frac=0.57; lead_sources=4 |
| 143.93 | 55.3 | bass | Bb1 | 0.846 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 144.36 | 55.4 | bass | C2 | 0.792 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 144.36 | 55.4 | melody | G4 | 0.468 | conflict | vote_weight=1.6/5.88; support_frac=0.27; lead_sources=2 |
| 144.79 | 55.4 | melody | G4 | 0.681 | conflict | vote_weight=2.6/4.98; support_frac=0.52; lead_sources=3 |
| 145.22 | 56.1 | melody | F4 | 0.491 | low_confidence | vote_weight=1.9/5.66; support_frac=0.34; lead_sources=2 |
| 145.43 | 56.1 | melody | G4 | 0.576 | conflict,low_support | vote_weight=0.9/3.28; support_frac=0.27; lead_sources=1 |
| 145.65 | 56.2 | chords | Cm | 0.72 | quality_ambiguous | chroma_top=['C', 'D', 'C#', 'G']; root_scores_top3=[('C', 0.88), ('G', 0.58), ('Ab', 0.52)]; quality_cos={'... |
| 146.29 | 56.3 | chords | Cm | 0.562 | quality_ambiguous | chroma_top=['D', 'F', 'G', 'F#']; root_scores_top3=[('C', 0.74), ('G', 0.68), ('D', 0.68)]; quality_cos={'m... |
| 146.29 | 56.3 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=728.2 >= p75=445.3; no drum-model key at this slot |
| 146.29 | 56.3 | melody | F5 | 0.574 | conflict,low_cqt,octave_ambiguity | vote_weight=2.3/4.2; support_frac=0.55; lead_sources=3 |
| 146.72 | 56.3 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=779.7 >= p75=445.3; no drum-model key at this slot |
| 146.94 | 56.4 | chords | Cm | 0.633 | quality_ambiguous | chroma_top=['D', 'C', 'C#', 'G']; root_scores_top3=[('C', 0.87), ('G', 0.61), ('Ab', 0.5)]; quality_cos={'m... |
| 146.94 | 56.4 | melody | G5 | 0.598 | conflict,low_cqt | vote_weight=2.7/5.1; support_frac=0.53; lead_sources=4 |
| 147.15 | 56.4 | bass | C2 | 0.698 | low_cqt | vote_weight=2.6/2.6; sources=3; cqt_low_rel=0.141 (rank 16) |
| 147.37 | 56.4 | bass | C2 | 0.724 | low_cqt | vote_weight=2.6/2.6; sources=3; cqt_low_rel=0.269 (rank 11) |
| 147.37 | 56.4 | drums | key 46 | 0.558 | single_source | models=['muscriptor']; drum_stem_flux=581.1 (p89, vs p90=590.2); drum_stem_rms=0.0474 (x0.67 median) |
| 147.37 | 56.4 | drums | key 43 | 0.558 | single_source | models=['muscriptor_condA']; drum_stem_flux=581.1 (p89, vs p90=590.2); drum_stem_rms=0.0474 (x0.67 median) |
| 147.37 | 56.4 | drums | key 45 | 0.558 | single_source | models=['muscriptor_condA']; drum_stem_flux=581.1 (p89, vs p90=590.2); drum_stem_rms=0.0474 (x0.67 median) |
| 147.58 | 57.1 | bass | C2 | 0.687 | low_cqt | vote_weight=2.6/2.6; sources=3; cqt_low_rel=0.085 (rank 29) |
| 147.58 | 57.1 | chords | Cm | 0.492 | quality_ambiguous,low_confidence | chroma_top=['D', 'F', 'C#', 'C']; root_scores_top3=[('C', 0.7), ('D', 0.7), ('Bb', 0.66)]; quality_cos={'mi... |
| 147.58 | 57.1 | drums | key 43 | 0.525 | single_source | models=['muscriptor_condA']; drum_stem_flux=416.5 (p70, vs p90=590.2); drum_stem_rms=0.0678 (x0.95 median) |
| 147.58 | 57.1 | drums | key 45 | 0.525 | single_source | models=['muscriptor_condA']; drum_stem_flux=416.5 (p70, vs p90=590.2); drum_stem_rms=0.0678 (x0.95 median) |
| 147.58 | 57.1 | melody | G4 | 0.634 | conflict | vote_weight=2.4/5.1; support_frac=0.47; lead_sources=2 |
| 147.80 | 57.1 | drums | key 46 | 0.56 | single_source | models=['muscriptor']; drum_stem_flux=651.2 (p94, vs p90=590.2); drum_stem_rms=0.0601 (x0.85 median) |
| 147.80 | 57.1 | drums | key 43 | 0.56 | single_source | models=['muscriptor_condA']; drum_stem_flux=651.2 (p94, vs p90=590.2); drum_stem_rms=0.0601 (x0.85 median) |
| 147.80 | 57.1 | drums | key 45 | 0.56 | single_source | models=['muscriptor_condA']; drum_stem_flux=651.2 (p94, vs p90=590.2); drum_stem_rms=0.0601 (x0.85 median) |
| 148.01 | 57.1 | drums | key 43 | 0.62 | single_source | models=['muscriptor_condA']; drum_stem_flux=985.7 (p99, vs p90=590.2); drum_stem_rms=0.1901 (x2.68 median) |
| 148.01 | 57.1 | drums | key 45 | 0.62 | single_source | models=['muscriptor_condA']; drum_stem_flux=985.7 (p99, vs p90=590.2); drum_stem_rms=0.1901 (x2.68 median) |
| 148.23 | 57.2 | chords | Bb5 | 0.486 | root_disagreement,bass_root_differs,legacy_root_differs,quality_ambiguous,low_confidence | chroma_top=['Bb', 'A', 'B', 'F']; root_scores_top3=[('Bb', 0.73), ('D', 0.69), ('G', 0.65)]; quality_cos={'... |
| 149.52 | 57.4 | bass | G1 | 0.846 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 150.16 | 58.1 | chords | G5 | 0.805 | quality_legacy_conflict | chroma_top=['D', 'G', 'Eb', 'Ab']; root_scores_top3=[('G', 1.08), ('D', 0.64), ('Bb', 0.57)]; quality_cos={... |
| 150.38 | 58.1 | drums | key 46 | 0.56 | single_source | models=['muscriptor_condA']; drum_stem_flux=735.4 (p97, vs p90=590.2); drum_stem_rms=0.0555 (x0.78 median) |
| 150.38 | 58.1 | drums | key 51 | 0.56 | single_source | models=['muscriptor']; drum_stem_flux=735.4 (p97, vs p90=590.2); drum_stem_rms=0.0555 (x0.78 median) |
| 150.59 | 58.1 | bass | G1 | 0.796 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 150.81 | 58.2 | bass | G1 | 0.846 | conflict | vote_weight=2.0/3.6; sources=2; cqt_low_rel=1.0 (rank 1) |
| 150.81 | 58.2 | chords | G5 | 0.806 | quality_legacy_conflict | chroma_top=['D', 'G', 'Eb', 'C#']; root_scores_top3=[('G', 1.01), ('D', 0.6), ('Ab', 0.58)]; quality_cos={'... |
| 150.81 | 58.2 | drums | key 46 | 0.534 | single_source | models=['muscriptor_condA']; drum_stem_flux=168.8 (p29, vs p90=590.2); drum_stem_rms=0.0908 (x1.28 median) |
| 150.81 | 58.2 | drums | key 51 | 0.534 | single_source | models=['muscriptor']; drum_stem_flux=168.8 (p29, vs p90=590.2); drum_stem_rms=0.0908 (x1.28 median) |
| 151.24 | 58.2 | drums | key 46 | 0.53 | single_source | models=['muscriptor_condA']; drum_stem_flux=148.1 (p26, vs p90=590.2); drum_stem_rms=0.0864 (x1.22 median) |
| 151.24 | 58.2 | drums | key 51 | 0.53 | single_source | models=['muscriptor']; drum_stem_flux=148.1 (p26, vs p90=590.2); drum_stem_rms=0.0864 (x1.22 median) |
| 151.46 | 58.3 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=628.0 >= p75=445.3; no drum-model key at this slot |
| 151.67 | 58.3 | bass | Eb1 | 0.699 | conflict,low_cqt | vote_weight=2.6/3.6; sources=3; cqt_low_rel=0.24 (rank 10) |
| 151.67 | 58.3 | drums | key 46 | 0.532 | single_source | models=['muscriptor_condA']; drum_stem_flux=157.4 (p27, vs p90=590.2); drum_stem_rms=0.1085 (x1.53 median) |
| 151.67 | 58.3 | drums | key 51 | 0.532 | single_source | models=['muscriptor']; drum_stem_flux=157.4 (p27, vs p90=590.2); drum_stem_rms=0.1085 (x1.53 median) |
| 151.67 | 58.3 | melody | G5 | 0.517 | conflict | vote_weight=1.1/3.2; support_frac=0.34; lead_sources=2 |
| 151.89 | 58.3 | drums | — | 0.2 | stem_transient_no_model_keys | drum_stem_flux=826.5 >= p75=445.3; no drum-model key at this slot |
| 151.89 | 58.3 | melody | G4 | 0.49 | ensemble_only,low_support | vote_weight=1.0/3.2; support_frac=0.31; lead_sources=0 |
| 152.10 | 58.4 | drums | key 46 | 0.532 | single_source | models=['muscriptor_condA']; drum_stem_flux=158.8 (p28, vs p90=590.2); drum_stem_rms=0.2013 (x2.83 median) |
| 152.10 | 58.4 | drums | key 51 | 0.532 | single_source | models=['muscriptor']; drum_stem_flux=158.8 (p28, vs p90=590.2); drum_stem_rms=0.2013 (x2.83 median) |
| 152.53 | 58.4 | drums | key 46 | 0.56 | single_source | models=['muscriptor_condA']; drum_stem_flux=679.0 (p95, vs p90=590.2); drum_stem_rms=0.0552 (x0.78 median) |
| 152.53 | 58.4 | drums | key 51 | 0.56 | single_source | models=['muscriptor']; drum_stem_flux=679.0 (p95, vs p90=590.2); drum_stem_rms=0.0552 (x0.78 median) |
| 152.75 | 59.1 | drums | key 46 | 0.554 | single_source | models=['muscriptor_condA']; drum_stem_flux=263.4 (p44, vs p90=590.2); drum_stem_rms=0.1984 (x2.79 median) |
| 152.96 | 59.1 | drums | key 46 | 0.47 | single_source | models=['muscriptor_condA']; drum_stem_flux=148.5 (p27, vs p90=590.2); drum_stem_rms=0.027 (x0.38 median) |
| 152.96 | 59.1 | drums | key 51 | 0.47 | single_source | models=['muscriptor']; drum_stem_flux=148.5 (p27, vs p90=590.2); drum_stem_rms=0.027 (x0.38 median) |
| 153.18 | 59.1 | drums | key 46 | 0.56 | single_source | models=['muscriptor_condA']; drum_stem_flux=999.9 (p100, vs p90=590.2); drum_stem_rms=0.0599 (x0.84 median) |
| 153.18 | 59.1 | melody | C5 | 0.697 | conflict | vote_weight=2.6/6.0; support_frac=0.43; lead_sources=3 |
| 153.39 | 59.2 | drums | key 46 | 0.546 | single_source | models=['muscriptor_condA']; drum_stem_flux=223.9 (p38, vs p90=590.2); drum_stem_rms=0.0797 (x1.12 median) |
| 153.39 | 59.2 | drums | key 51 | 0.546 | single_source | models=['muscriptor']; drum_stem_flux=223.9 (p38, vs p90=590.2); drum_stem_rms=0.0797 (x1.12 median) |
| 153.61 | 59.2 | drums | key 46 | 0.613 | single_source | models=['muscriptor_condA']; drum_stem_flux=558.0 (p86, vs p90=590.2); drum_stem_rms=0.0815 (x1.15 median) |
| 153.82 | 59.2 | drums | key 46 | 0.541 | single_source | models=['muscriptor_condA']; drum_stem_flux=199.6 (p33, vs p90=590.2); drum_stem_rms=0.1952 (x2.75 median) |
| 153.82 | 59.2 | drums | key 51 | 0.541 | single_source | models=['muscriptor']; drum_stem_flux=199.6 (p33, vs p90=590.2); drum_stem_rms=0.1952 (x2.75 median) |
| 154.04 | 59.3 | drums | key 46 | 0.56 | single_source | models=['muscriptor_condA']; drum_stem_flux=714.5 (p96, vs p90=590.2); drum_stem_rms=0.053 (x0.75 median) |
| 154.25 | 59.3 | drums | key 46 | 0.539 | single_source | models=['muscriptor_condA']; drum_stem_flux=193.9 (p32, vs p90=590.2); drum_stem_rms=0.1922 (x2.71 median) |
| 154.25 | 59.3 | drums | key 51 | 0.539 | single_source | models=['muscriptor']; drum_stem_flux=193.9 (p32, vs p90=590.2); drum_stem_rms=0.1922 (x2.71 median) |
| 154.47 | 59.3 | drums | key 46 | 0.56 | single_source | models=['muscriptor_condA']; drum_stem_flux=736.9 (p97, vs p90=590.2); drum_stem_rms=0.043 (x0.6 median) |
| 154.68 | 59.4 | bass | G1 | 0.672 | conflict,low_support | vote_weight=2.8/3.6; sources=3; cqt_low_rel=0.949 (rank 2) |
| 154.68 | 59.4 | chords | G5 | 0.567 | quality_ambiguous | chroma_top=['F', 'D', 'C', 'F#']; root_scores_top3=[('G', 0.75), ('D', 0.68), ('F', 0.66)]; quality_cos={'5... |
| 154.68 | 59.4 | drums | key 46 | 0.546 | single_source | models=['muscriptor_condA']; drum_stem_flux=228.3 (p38, vs p90=590.2); drum_stem_rms=0.2028 (x2.85 median) |
| 154.68 | 59.4 | drums | key 51 | 0.546 | single_source | models=['muscriptor']; drum_stem_flux=228.3 (p38, vs p90=590.2); drum_stem_rms=0.2028 (x2.85 median) |
| 154.68 | 59.4 | melody | F5 | 0.574 | conflict,octave_ambiguity | vote_weight=1.9/5.88; support_frac=0.32; lead_sources=3 |
| 154.90 | 59.4 | drums | key 46 | 0.527 | single_source | models=['muscriptor_condA']; drum_stem_flux=131.2 (p24, vs p90=590.2); drum_stem_rms=0.0962 (x1.35 median) |

