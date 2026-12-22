# Agent E — 评测/金标/对抗/CI 交付报告

> 分支 `agent/eval`；内容 commit `1aeeb9e2afab142e79f2483a83ac3f9c0c30fda1`（HEAD `843f3c9` 仅更新 result.json 记录提交哈希）；无 Co-Authored-By，未 push。
> 本文件由集成者根据 Agent E 的 hand-back 报告补落盘（Agent E 的 Write 被 SDK 策略拦截）；所有数据/脚本/JSON 均已在 `agent/eval` 合并提交中。

## 一、交付与机制

### 1. 金/银标 `golden/`

- `golden/README.md` + `golden/schema.json`：`qianqiugolden/v1`；字段含 `bar/beat/slot/midi|drum_key/source/confidence/evidence/provenance/label/flags/review`。
- `golden/build_silver.py` 只读 `evidence_cache`（dettato / muscriptor / condA / midi07 + CQT / beat chroma / stem bass·drums + 07 旧和弦/旋律分析），不读 v11 XML/layers，避免循环。
- 银标：
  - `golden/silver/A_bars09-16.json`：76 melody / 18 bass / 32 chords / 96 drum slots / 146 hits；
  - `golden/silver/E_bars52-59.json`：44 melody / 64 bass / 32 chords / 71 drum slots / 219 hits。
- `golden/review_list.{json,md}`：235 条（A 93 / E 142：单源、冲突、低 CQT、八度歧义、stem 有声无模型键）。
- `golden/human/README.md` + `template.json`：`label=human`，按 小节×分量 覆盖 silver，`replace_bars` 可清空；已单测验证。
- 银标明确标为 silver（不是真值），每条带 confidence/evidence/provenance/flags/review。

### 2. `eval_golden.py`（纯标准库，D:\Python 与 MinerU Python 双环境可用）

- 音符级 F1（melody/bass）：MIDI 音高（exact 或同音级）+ 起音槽 + 时值容差（默认 2 槽，可配），二分图最大匹配；同时输出 `no_dur`、`octave_equiv` 诊断。
- 和弦根音准确率 + 性质准确率：逐拍，MusicXML `<harmony>` 优先，否则谱面音级模板拟合 + Bass 先验。
- 鼓 key-slot F1：GM 键按 MusicXML `<midi-unpitched>` 1-based 减 1 归一。
- 支持 `--label silver|human|all`、human 覆盖、`--min-confidence/--exclude-review`、trusted 子集、`--baseline` 同口径 delta。
- v11 基线（`agents/eval/v11_baseline_score.json` / `v11_silver_f1.md`）：
  - A：Melody F1 0.157（同音级 0.383）/ Bass 0.138（同音级 0.414）/ 根音 1.000 / 性质 0.312 / 鼓 0.946
  - E：Melody 0.225（同音级 0.375）/ Bass 0.673（同音级 0.712）/ 根音 0.875 / 性质 0.594 / 鼓 0.829
  - 合计：Melody 0.185（同音级 0.380）/ Bass 0.556 / 根音 0.938 / 性质 0.453 / 鼓 0.879
  - trusted 子集（review=false & conf≥0.5）合计 .215/.323/.971/.881；结论不依赖争议标签。

### 3. 测试结果（全部通过）

- `test_audit_checks.py` 原脚本未改：**26/26**
- 新增 `test_audit_gate_v2.py`：**24/24**（真实 v11 谱面 + audit_score 真函数 + evidence_cache 音频；旋律乱序/整体八度/删高支持音、单音改八度、和弦换根(+6)/换性质、删鼓段/小节/单击、低支持噪声注入 WARN/FAIL、旋律叠奏进 Piano、力度仅 Notation 不变、极小改动无假报警、空白能量拍、结构破坏、鼓叠键/缺映射/non-kit）
- 新增 `test_run_gates.py`：**10/10**（临时目录 + --skip-audio；基线对比、回归 exit2、新 FAIL exit1、`--allow-baseline-fails`、契约失败 exit2、结构 exit1、regression-test 钩子、baseline 缺失 warning、新门禁存在）
- 新增 `test_eval_golden.py`：**8/8**（双 Python 环境；解析/确定性/人工覆盖+replace_bars/八度/baseline）
- v11 全量审计重跑：原 19 项 `name/status/value/detail` 与 `v11_audit.json` 逐项完全一致（PASS16/WARN2/FAIL1）；新增第 20 项诊断门禁 PASS。
- `test_w0_scaffold.py`：MinerU Python 22/22；D:\Python 下 recompose 因 music21 需 ≥3.11 失败（W0 环境说明）。

### 4. 门禁变更（已追加 `audit_changelog.md`）

- 原 19 项阈值/口径零改动；末尾追加第 20 项诊断门禁：`鼓分段落活跃槽密度（A–E 各段 ≥50% 八分槽，诊断门禁）`（原 19 项不抓“删整段鼓”）。
- v11 ratios A .750 / B .870 / C .870 / D .929 / E .667 → PASS；删 bars52–59 鼓 FAIL；删 1 小节/1 击 PASS；原 26 单元测试仍 26/26。

### 5. 对抗样本（真 MuseScore 渲染，`agents/eval/adversarial_report.md`）

- Production 几乎不变：base/shuffle/transpose loud_env .950/.937/.952，onset .791/.780/.790，chroma .875/.791/.717（Δ loud/onset ≤0.013）。
- Notation 明显区分：Lead top1 79.3→0.4/0.4；弱证据 13.6→32.9/31.5；和声余弦 .701→.554/.363。
- 金/银标 F1 区分：合计旋律 .185→.021/.021，Bass .556→.030/.000，根音 .938→.141/.000，鼓（未改）.879→.879。

## 二、评价体系发现

1. 原 19 项门禁对“删整段鼓”无感 → 已加第 20 项诊断门禁。
2. Production 指标无法区分音高乱序/移调；谱面正确性必须用 Notation + 金/银标 F1 判定。
3. v11 主旋律低分主因是八度/走向而非随机错音：A 段银标为多模型共识低八度拨弦动机（Bb3/F3/G3/D3…），v11 Lead 高八度且起音更少（exact .157 vs 同音级 .383）；E 段模型共识（G5/Bb5/A5）与原曲 CQT 峰（低八度 G4）系统性冲突。
4. v11 A 段 Bass 多处把模型 D1/C1/Eb1 折到 D2/C2/Eb2（exact .138 / 同音级 .414）；E 段 Bass .673 较好。
5. 和弦根音稳（.938）但性质弱（.453）；银标性质模糊/旧 07 猜测带 `*`，性质准确率只宜诊断。
6. 鼓 F1 高（.879）但有循环性偏乐观：银标鼓与 v11 鼓层同用 dettato 模型轨基座，且只到八分槽，不评价 16 分/装饰击。
7. 口径疑点（只报告未静默改）：`audit_score` 鼓 `midi_unpitched` 用 1-based 原值，golden/eval_golden 按 GM=raw−1；v11 结论不变，但边界键（GM34/35/59）可能受影响。`evidence_cache.cqt('cqt_o_max')` 与 audit_score 现场 CQT r≈0.997、槽 top1 一致但数值非逐位相同（缓存基线 top1 79.3% vs 正式 69.4%，weak 13.6 vs 13.4，门禁状态一致）。
8. 残余漏洞：仅覆盖 A9–16/E52–59 16 小节；无人工金标；无细分/速度漂移/时值容差硬门禁；银标不是真值。

## 三、`run_gates.py` 检查与 patch 建议（本次未改）

- 可用性通过 10/10（exit 0/1/2、回归检测、`--allow-baseline-fails`、回归测试钩子均正常）。
- 建议：① 非 `--skip-audio` 时 `missing_in_candidate` 应阻塞（`--skip-audio` 候选只含 9 checks 少 11 项但 exit 0）；② `--baseline` 文件缺失应阻塞或显式 `--no-baseline`；③ `compare_checks` 增加 `extra_in_candidate`；④ 推荐命令默认带四项 `test_*`。

## 四、听校点（原曲时间 `t = 0.48332 + slot×0.21506`）

1. 23.71 s（A bar 9.1 slot 108）：银标旋律 Bb3(58)（多模型共识，conf .67）vs v11 Lead Bb4(70)；CQT 中音区峰为高八度 Bb4 泛音。确认 A 段动机八度。
2. 135.33 s（E bar 52.3 slot 627）：银标 G5(79)（conf .70，review conflict/octave_ambiguity）vs CQT 峰/v11 Lead G4(67)。
3. 134.68–135.20 s（E bar 52.1–52.2 slot 624–626）：Bass 624–625 银标 Eb1(27) 低置信 .58 vs 627 起 G1(31)；和弦 52.1 银标 Bb5 vs 旧 07 Gm（conf .53），52.2 Gm。确认低音根音/和弦。
4. 138.55 s（E bar 53.6 slot 642）：银标旋律 D5(74) vs dettato/v11 Lead D4(62)。确认八度。
5. 142.64 s（E bar 55.2 slot 661）：银标 F4(65) vs 弦乐/07 analysis F5(77)。
6. 137.91 s（E bar 53.3 slot 639）：银标旋律 F5(77) vs CQT/v11 F4(65)；和弦 F5 与 Bass G1、旧 07 Gm 三源分歧。

## 五、风险/未解决

- 人工金标仍为空（仅模板），需用户听校覆盖；E 段旋律八度与 A 段动机八度未裁决，v11 旋律 F1 低不能直接等同“全错”。
- 银标覆盖仅 16 小节、鼓层循环性偏乐观、和弦性质银标弱；不能外推全曲或把性质 Acc 当硬门禁。
- 新第 20 项门禁使 checks 数 19→20；正式 `v11_audit.json` 保持 19 项冻结未重写。
- `run_gates.py` patch 待集成者评审；鼓 1-based 口径未统一；对抗仅覆盖 v11（v12 用 `v12_compare_template.md` 重跑）。

## 六、主要文件

`golden/`；`scripts/flow/eval_golden.py`、`test_audit_gate_v2.py`、`test_run_gates.py`、`test_eval_golden.py`、`audit_score.py`、`run_adversarial.py`；`audits/audit_changelog.md`；`agents/eval/{v11_baseline_score.json,v11_silver_f1.md,adversarial_report.md,v11_scorecard.md,v12_compare_template.md,result.json,*_tests.*}`。
