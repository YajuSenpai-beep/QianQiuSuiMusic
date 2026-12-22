# 金/银标评测：v11

> 由 `10_总谱工程/scripts/flow/eval_golden.py` 生成。银标（silver）= 多证据共识，**不是人工真值**；
> 低置信/冲突条目在 `golden/review_list.md`，人工覆盖在 `golden/human/*.json`。

- XML：`10_总谱工程\千秋岁_总谱_v11.musicxml`
- 金标目录：`golden`，label 选择：**all**
- 配置：pitch_match=exact，onset_tol=0 slot，dur_tol=2 slot，drum_slot_tol=0 slot，min_confidence=0.0，exclude_review=False
- 加载文件：silver=['A_bars09-16.json', 'E_bars52-59.json']，human=[]

## 1. 主指标（按段落）

| 段 | 主旋律 F1 | Bass F1 | 和弦根音准确率 | 和弦性质准确率 | 鼓 key-slot F1 |
|---|---|---|---|---|---|
| A | 0.157 | 0.138 | 1.000 | 0.312 | 0.946 |
| E | 0.225 | 0.673 | 0.875 | 0.594 | 0.829 |
| overall | 0.185 | 0.556 | 0.938 | 0.453 | 0.879 |

### 1.1 明细（P / R / TP / FP / FN 与候选/金标数量）

| 段 | 分量 | 金标数 | 候选数 | TP | FP | FN | P | R | F1/Acc |
|---|---|---|---|---|---|---|---|---|---|
| A | melody | 76 | 39 | 9 | 30 | 67 | 0.231 | 0.118 | 0.157 |
| A | bass | 18 | 11 | 2 | 9 | 16 | 0.182 | 0.111 | 0.138 |
| A | chords | 32 beats | — | 32 | 10 (q) | 0 | — | — | root 1.000 / q 0.312 |
| A | drums | 146 | 131 | 131 | 0 | 15 | 1.000 | 0.897 | 0.946 |
| E | melody | 44 | 36 | 9 | 27 | 35 | 0.250 | 0.204 | 0.225 |
| E | bass | 64 | 40 | 35 | 5 | 29 | 0.875 | 0.547 | 0.673 |
| E | chords | 32 beats | — | 28 | 19 (q) | 0 | — | — | root 0.875 / q 0.594 |
| E | drums | 219 | 155 | 155 | 0 | 64 | 1.000 | 0.708 | 0.829 |
| overall | melody | 120 | 75 | 18 | 57 | 102 | 0.240 | 0.150 | 0.185 |
| overall | bass | 82 | 51 | 37 | 14 | 45 | 0.726 | 0.451 | 0.556 |
| overall | chords | 64 beats | — | 60 | 29 (q) | 0 | — | — | root 0.938 / q 0.453 |
| overall | drums | 365 | 286 | 286 | 0 | 79 | 1.000 | 0.784 | 0.879 |

### 1.2 音高匹配诊断（同音级/八度等价）

| 段 | 主旋律 exact F1 | 主旋律 同音级 F1 | 主旋律 不计时值 F1 | Bass exact F1 | Bass 同音级 F1 |
|---|---|---|---|---|---|
| A | 0.157 | 0.383 | 0.174 | 0.138 | 0.414 |
| E | 0.225 | 0.375 | 0.250 | 0.673 | 0.712 |
| overall | 0.185 | 0.380 | 0.205 | 0.556 | 0.647 |

## 2. 可信子集（review=false 且 confidence≥0.5）

| 段 | 主旋律 F1 | Bass F1 | 和弦根音准确率 | 鼓 key-slot F1 | 金标数 m/b/c/d |
|---|---|---|---|---|---|
| A | 0.176 | 0.087 | 1.000 | 0.916 | 29/12/18/120 |
| E | 0.264 | 0.395 | 0.938 | 0.854 | 17/36/16/159 |
| overall | 0.215 | 0.323 | 0.971 | 0.881 | 46/48/34/279 |

## 局限与口径说明

- **银标不是真值**：由 dettato / MuScriptor / condA / 07 MIDI 模型轨、原曲 CQT/beat chroma、Demucs stem 特征与 07 旧和弦/旋律分析共识生成；未读 v11 谱面。
- 银标低置信与冲突（单源、CQT 弱、模型争议）已标 `review`，见 `golden/review_list.md`；看 `trusted` 子集可判断结论是否依赖争议标签。
- 和弦根音/性质评估的是**谱面隐含和声**（MusicXML `<harmony>` 优先，否则对谱面音级做 maj/min/5/dim 模板拟合并加 Bass 先验），不是已记谱的和弦符号。
- 鼓 key-slot F1 使用 canonical GM 键（drum_layer 家族映射）与八分槽；单槽多键按集合计。
- `exact` 音高按 MIDI 号精确匹配；`octave_equiv` 为同音级诊断（八度写法差异不计错，但另列）。

## 4. 典型差异样例（最多 8 条/分量/段）

### A.melody
- FN gold slot 108 (9.0) midi 58 conf 0.673 rev False
- FN gold slot 109 (9.1) midi 53 conf 0.61 rev False
- FN gold slot 110 (9.2) midi 55 conf 0.846 rev False
- FN gold slot 111 (9.3) midi 50 conf 0.703 rev False
- FN gold slot 112 (9.4) midi 48 conf 0.325 rev True
- FN gold slot 113 (9.5) midi 55 conf 0.448 rev True
- FN gold slot 114 (9.6) midi 55 conf 0.528 rev True
- FN gold slot 116 (9.8) midi 55 conf 0.672 rev False
- FP cand slot 108 (bar 9.0) midi 70
- FP cand slot 110 (bar 9.2) midi 67
- FP cand slot 111 (bar 9.3) midi 62
- FP cand slot 112 (bar 9.4) midi 60
- FP cand slot 113 (bar 9.5) midi 62
- FP cand slot 115 (bar 9.7) midi 62
- FP cand slot 119 (bar 9.11) midi 67
- FP cand slot 121 (bar 10.1) midi 65

### A.bass
- FN gold slot 108 (9.0) midi 31 conf 0.893 rev False
- FN gold slot 117 (9.9) midi 26 conf 0.944 rev False
- FN gold slot 129 (10.9) midi 27 conf 0.958 rev False
- FN gold slot 141 (11.9) midi 24 conf 0.922 rev False
- FN gold slot 147 (12.3) midi 26 conf 0.914 rev False
- FN gold slot 165 (13.9) midi 26 conf 0.97 rev False
- FN gold slot 173 (14.5) midi 26 conf 0.908 rev True
- FN gold slot 175 (14.7) midi 26 conf 0.827 rev True
- FP cand slot 117 (bar 9.9) midi 38
- FP cand slot 129 (bar 10.9) midi 39
- FP cand slot 141 (bar 11.9) midi 36
- FP cand slot 147 (bar 12.3) midi 38
- FP cand slot 163 (bar 13.7) midi 29
- FP cand slot 165 (bar 13.9) midi 38
- FP cand slot 177 (bar 14.9) midi 34

### A.drums
- FN gold slot 117 key 41
- FN gold slot 117 key 43
- FN gold slot 126 key 41
- FN gold slot 126 key 43
- FN gold slot 127 key 36
- FN gold slot 127 key 41
- FN gold slot 127 key 43
- FN gold slot 128 key 36

### E.melody
- FN gold slot 624 (52.0) midi 77 conf 0.782 rev True
- FN gold slot 627 (52.3) midi 79 conf 0.701 rev True
- FN gold slot 630 (52.6) midi 82 conf 0.603 rev True
- FN gold slot 631 (52.7) midi 82 conf 0.651 rev True
- FN gold slot 633 (52.9) midi 81 conf 0.653 rev True
- FN gold slot 636 (53.0) midi 79 conf 0.827 rev False
- FN gold slot 637 (53.1) midi 67 conf 0.597 rev True
- FN gold slot 639 (53.3) midi 77 conf 0.679 rev True
- FP cand slot 626 (bar 52.2) midi 65
- FP cand slot 627 (bar 52.3) midi 67
- FP cand slot 629 (bar 52.5) midi 67
- FP cand slot 633 (bar 52.9) midi 67
- FP cand slot 637 (bar 53.1) midi 63
- FP cand slot 639 (bar 53.3) midi 65
- FP cand slot 641 (bar 53.5) midi 65
- FP cand slot 642 (bar 53.6) midi 62

### E.bass
- FN gold slot 624 (52.0) midi 27 conf 0.577 rev True
- FN gold slot 625 (52.1) midi 27 conf 0.623 rev True
- FN gold slot 631 (52.7) midi 27 conf 0.649 rev True
- FN gold slot 634 (52.10) midi 27 conf 0.657 rev False
- FN gold slot 635 (52.11) midi 27 conf 0.6 rev True
- FN gold slot 637 (53.1) midi 27 conf 0.588 rev True
- FN gold slot 641 (53.5) midi 29 conf 0.623 rev True
- FN gold slot 648 (54.0) midi 34 conf 0.685 rev True
- FP cand slot 631 (bar 52.7) midi 39
- FP cand slot 687 (bar 57.3) midi 38
- FP cand slot 703 (bar 58.7) midi 39

### E.chords
- beat 208 (bar 52.1) gold Bb 5 vs score Eb maj conf 0.529 rev True
- beat 216 (bar 54.1) gold Bb maj vs score G 5 conf 0.584 rev True
- beat 229 (bar 57.2) gold Bb 5 vs score D min conf 0.486 rev True
- beat 234 (bar 58.3) gold G min vs score Eb maj conf 0.774 rev False

### E.drums
- FN gold slot 624 key 51
- FN gold slot 625 key 51
- FN gold slot 627 key 46
- FN gold slot 629 key 46
- FN gold slot 631 key 46
- FN gold slot 633 key 46
- FN gold slot 635 key 46
- FN gold slot 637 key 46

