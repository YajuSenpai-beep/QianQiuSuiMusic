# 千秋岁 · 金/银标评测数据（golden/）

> 覆盖试点段：**A 段 bars 9–16**（slots 108–203）与 **E 段 bars 52–59**（slots 624–719），
> 内容：主旋律（note-level）、Bass（note-level）、和弦根音/性质（逐拍）、鼓键位（槽级键位集合）。
> 网格：72 小节 × 12 个八分槽 = 864 槽；`BAR0=0.48332 s`，`E8=0.21506 s`，原曲时间 `t = BAR0 + slot*E8`。

## 1. 目录

| 路径 | 说明 |
|---|---|
| `README.md` | 本文件：格式、口径、命令、局限 |
| `schema.json` | JSON Schema（`qianqiugolden/v1`），逐字段约束 |
| `silver/A_bars09-16.json` | A 段银标（多证据共识，**不是真值**） |
| `silver/E_bars52-59.json` | E 段银标 |
| `review_list.json` / `review_list.md` | 低置信/冲突/单源的待听校队列（含原曲时间与证据） |
| `human/README.md` | 人工覆盖填写说明 |
| `human/template.json` | 人工覆盖空模板（加载时忽略） |
| `build_silver.py` | 银标生成脚本（只读 `evidence_cache` 与模型缓存；**不读 v11 谱面/层 JSON**，避免循环评测） |

## 2. silver 是什么、不是什么

- **不是人工真值**。silver = 确定性多证据共识，每个标签带 `confidence`、`evidence[]`、`provenance[]`、`flags[]`，有争议/弱证据的条目 `review: true` 并进入 `review_list.md`。
- 证据来源（均经 `10_总谱工程/scripts/flow/evidence_cache.py` 只读读取）：
  - 模型轨：`dettato_tracks.json`（synth lead/string ensemble/synth bass/banjo/electric guitar/Drums）、`muscriptor_tracks.json`、`muscriptor_condA_tracks.json`、`midi07_tracks.json`（Lead Melody/Bass/Guitar/Banjo/Drums…）。
  - 原曲音频：`cqt.npz` 的 `cqt_o_max`（槽级 CQT）、`audio_slot.npz` 的 beat chroma、`stem_bass.npz` / `stem_drums.npz` 的槽级 rms/flux。
  - 07 现有材料：`07_成品/分析数据.json` 的 `beat_chords`（旧和弦猜测）、`analysis_mel_harm_red.json` 的 `melody.notes`。
- 银标**没有读取** `10_总谱工程/千秋岁_总谱_v11.musicxml` 或 `layers/*.json`。

### 生成口径（`build_silver.py`）

1. **主旋律 melody**（对应 `1 Lead Melody`）
   - 源：`midi07 Lead Melody`(1.0)、`dettato synth lead`(0.9)、`condA synth lead`(0.7)、`07_analysis_melody`(0.7)、`dettato/muscriptor/condA string ensemble` 顶声部(0.6/0.5/0.4)。
   - **合奏桥接**：当 ≥3 条非主旋律模型轨（Guitar/Banjo/Piano/Strings 等）在槽内同音且该音 CQT 支持 ≥0.25 时，作为补充票（权重最高 1.0）——A 段的拨弦动机在多个模型轨中一致，而 condA 也把它标成 synth lead。
   - 逐槽取加权票最高者；CQT 支持（按音区分窗：低音 C1–B2 / 中音 C3–B4 / 高音 C4–B5）与 top1 作为加权/证据。
   - `review` 条件：单源/弱支持、次选票接近（conflict）、CQT 支持 <0.30；高音区旋律若 CQT 中音区峰在低八度（`cqt_mid_peak_is_lower_octave`）加 `octave_ambiguity`——这是 E 段模型共识（G5/Bb5…）与原曲 CQT 峰（G4…）的系统性八度分歧，需人耳裁决。
   - 连续同音槽合并成长音；只有 ≥2 个支持源在该槽起音才切分为重复音。
2. **Bass**（`6 Bass`）：4 个模型 Bass 轨（dettato/midi07/muscriptor/condA）逐槽 MIDI 投票 + CQT 低频区（C1–B2）支持 + bass stem rms；保留模型原始音高（低至 D1/C1 等），不自动折八度；冲突/低支持/CQT 低/静音 stem 标 review。
3. **和弦 chords**：逐拍（全局 beat 0..287）
   - 根音：原曲 beat chroma 对 `maj/min/5/dim` 模板拟合 + Bass 音级先验 + 07 旧和弦根音先验；三者一致度高则置信高。
   - 性质：优先沿用 07 非不确定性质（若模板不强烈反对），否则模板最佳；性质模糊/与旧猜测冲突标 review。
   - 字段：`root_pc/root_name/quality/chord/bass_pc`。
4. **鼓 drums**：4 个模型鼓轨按 `drum_layer.py` 的 canonical GM 家族映射投票（kick→36、snare→38、hat 42/44/46、tom 41/43/45、crash 49、ride 51、tamb 54）；槽级键位集合与逐键 hits；≥2 模型支持为共识，单模型加 `single_source` review；stem 鼓 flux 高但无模型键位的槽单列审查（`stem_transient_no_model_keys`）。

### 当前银标规模（v1，2026-12-22）

| 段 | melody 音 | bass 音 | chords 拍 | 鼓槽 | 鼓 hit | review 条 |
|---|---|---|---|---|---|---|
| A 9–16 | 76 | 18 | 32 | 96 | 146 | 93 |
| E 52–59 | 44 | 64 | 32 | 71 | 219 | 142 |

## 3. 人工覆盖（golden/human/）

- `golden/human/*.json`（`label: "human"`）**按 小节 × 分量 覆盖**银标；细则见 `human/README.md`。
- `eval_golden.py --label all` 先载入 silver，再用 human 覆盖；`--label silver` 仅银标；`--label human` 仅人工条目。
- 人工条目通常应把 `confidence` 设为 0.8–1.0、`review: false`、`source: "human_listening"`。

## 4. 评测脚本 `10_总谱工程/scripts/flow/eval_golden.py`

纯标准库（任意 Python 3 可跑；推荐 `D:\Python\python.exe`），确定性输出：

```bash
D:\Python\python.exe 10_总谱工程/scripts/flow/eval_golden.py \
  --xml 10_总谱工程/千秋岁_总谱_v11.musicxml --golden-dir golden --label all \
  --name v11 --out-json agents/eval/v11_baseline_score.json \
  --out-md agents/eval/v11_silver_f1.md
# v12 候选对比（同口径 delta）：
D:\Python\python.exe 10_总谱工程/scripts/flow/eval_golden.py \
  --xml 10_总谱工程/千秋岁_总谱_v12.musicxml --golden-dir golden --label all \
  --name v12 --baseline agents/eval/v11_baseline_score.json \
  --out-json agents/eval/v12_score.json --out-md agents/eval/v12_silver_f1.md
```

参数：`--pitch-match exact|octave`、`--onset-tol N`(默认 0 槽)、`--dur-tol N`(默认 2 槽，负值不计时值)、`--drum-slot-tol N`(默认 0)、`--min-confidence X`、`--exclude-review`、`--melody-part/--bass-part/--drum-part`。

指标口径：
- **melody / bass 音符级 F1**：音高 + 起音槽（容差 `onset-tol`）+ 时值（`±dur-tol` 八分槽），一对一二分部最大匹配；同时输出 `no_dur`（不计时值）与 `octave_equiv`（同音级/八度等价）诊断。候选音符只取落在金标小节范围内的起音；延音线合并总时值。
- **和弦根音准确率 / 性质准确率**：逐拍比较；候选谱面若含 `<harmony>` 则直接用，否则按与银标同口径的模板拟合（谱面音级 chroma + 谱面 Bass 先验）推断隐含和声。
- **鼓 key-slot F1**：`(slot, drum_key)` 对集合的一对一匹配；MusicXML `<midi-unpitched>` 按 1-based 规范减 1 转 GM 键。
- 每段同时报告 **trusted 子集**（`review=false` 且 `confidence≥0.5`）以检查结论是否依赖争议标签。

### v11 基线（同口径，见 `agents/eval/v11_baseline_score.json` / `v11_silver_f1.md`）

| 段 | 主旋律 F1（exact / 同音级） | Bass F1（exact / 同音级） | 和弦根音 Acc | 和弦性质 Acc | 鼓 key-slot F1 |
|---|---|---|---|---|---|
| A 9–16 | 0.157 / 0.383 | 0.138 / 0.414 | 1.000 | 0.313 | 0.946 |
| E 52–59 | 0.225 / 0.375 | 0.673 / 0.712 | 0.875 | 0.594 | 0.829 |
| 合计 | 0.185 / 0.380 | 0.556 / 0.647 | 0.938 | 0.453 | 0.879 |

## 5. 已知局限

- 仅覆盖 A 9–16、E 52–59 共 16 小节（全曲 72 小节）；其它段无金/银标，不能用本评测做全曲结论。
- 银标不是人耳真值；`review_list.md` 中约 1/3 条目带 review。E 段旋律存在系统性八度分歧（模型 G5 vs 原曲 CQT 峰 G4）；A 段主旋律"高八度拨弦动机 vs 低八度拨弦动机"也需听校。
- A 段银标 melody 以多模型一致的拨弦动机为主（低八度 C3–B3 音区）；若总谱把该动机写进 Guitar/Banjo 而非 Lead，Lead 的 melody F1 会偏低，需结合同音级诊断与人工听校解释。
- 和弦性质由 4 类模板（maj/min/5/dim）从音频/谱面拟合，密集混音中三音弱、性质准确率天然偏低；根音准确率更可靠。
- 鼓银标基于模型共识 + stem 特征，不识别 16 分细分/装饰击；v11 鼓层已冻结，鼓 F1 主要反映模型一致键位，单源 tom/ride 不计入共识。
- 时值容差是固定 ±槽数，长音时值分歧会被判错；看 `no_dur` 可分离“音高/起音”与“时值”误差。
