# 版本记录 / VERSION LOG（千秋岁扒谱工程）

> 自 2026-12-19 起本目录改为 **git 本地仓库 + `_versions/` 里程碑快照 + SHA256 清单** 管理。
> 之前的版本只有零散文件（`*_v1/_v2` 及 05–11 目录），没有统一版本号，部分中间版本已被覆盖，见下方“丢失/覆盖说明”。

## 版本时间线

### v0 · 2026-06-12 ~ 2026-07-06 · 旧 AI 扒谱尝试（原始文件，未改动）
- 目录：`archive/`（脚本）、`01_Source/`（原始 FLAC）、`02_Stems/`（demucs htdemucs 4 轨：drums/bass/other/vocals WAV）、`03_MIDI/`（basic-pitch 各 stem + melody_candidates）、`04_Output/`（residual.wav、skeleton.mid）。
- 结论：basic-pitch 在管弦混音上退化为泛音鬼影（other 轨 50 音/秒、中位 9 音同时响、73% 低音有八度鬼影），此路线放弃。文件保留作对照。

### v1 · 2026-12-19 上午 · 换新模型：dettato 多乐器转谱
- `05_Dettato/`：`千秋岁_dettato.mid`（7 轨 2065 有音高音 + 1213 鼓）、`千秋岁_dettato.json`（原始逐音数据）、`dettato_summary.json`、`dettato_pianoroll.png`。
- 环境：`D:\transcribe_work`（weights/、pkgs/、run_dettato.py、dettato_raw.json，位于工程外）。

### v2 · 2026-12-19 下午 · MuScriptor-small 对照 + 骨架
- `05_MuScriptor/`：`千秋岁_muscriptor-small.mid`、`模型对比.md`、`千秋岁_共识音符.mid`（两模型一致 1146 音）。
- `06_骨架/`：`千秋岁_量化草稿.mid`、`千秋岁_主旋律.mid`、`千秋岁_和弦走位.mid`、`千秋岁_骨架报告.md`、`骨架总览.png`、`grid.json`、`scripts/`。12/8 网格（八分 0.21506 s，四分 139.5 BPM，72 小节），调性修正为 G 小调 / 降 B 大调。

### v3 · 2026-12-19 · 成品 07（其后被多次重建覆盖）
- `07_成品/`：`千秋岁_总谱.mid`（合并 7 轨）、`千秋岁_主旋律.mid`、`千秋岁_和弦参考.mid`、`lead_sheet.musicxml`、`千秋岁_简谱和弦谱.html/.md`、`分析数据.json`、`成品总览.png`、`成品说明.md`、`scripts/`。
- **覆盖说明**：07 目录在以下节点被原地重建（旧内容未单独备份）：
  1. 初始生成（旋律 dur8 未随单声部截断同步，41 处重叠；被 gate_check 抓到后修复回写）；
  2. gate 修复后重建（15:5x）；
  3. 改短 MusicXML 标题后重建（16:59，`千秋岁 · Lead Sheet`）。
  音符内容自首次生成后未变，变化仅 `dur8` 字段、标题与重建时间戳。

### v4 · 2026-12-19 · 工具调试 + 鲁棒性测试
- `08_工具调试/`：`工具调试记录.md`、`muscriptor_safe.py`、`dev_muscriptor_exp2.py`、`dev_dettato_diag.py`、`dev_patch_dettato.py`、`exp2_results.json`、`muscriptor_condA_full.mid`、日志。
- `09_鲁棒性测试/`：`run_robustness.py`、`robustness_results.json`、`gate_check.py`、`鲁棒性测试报告.md`。

### v5 · 2026-12-19 15:57–16:04 · 总谱工程 v1 → v2 + 内容校核
- `10_总谱工程/`：`千秋岁_总谱_v1.musicxml`（首版全声部，已保留）、`千秋岁_总谱_v2.musicxml`（清洗+真实时值多声部；16:59 改短标题后重建，旧长标题版被覆盖）、`总谱v1_质检.md`、`总谱v2_质检.md`、`内容校核报告.md`、`总谱路线图.md`、`scripts/`。
- 16:58–17:02 MuseScore CLI 渲染：`renders/`（PDF、PNG、MP3、分谱 parts/*.wav|musicxml、空间化原型 `千秋岁_v2_空间化原型.wav`、`scripts/spatial_mix.py`）。

### v6 · 2026-12-19 16:08–16:2x · 流程结构实验
- `11_流程结构实验/`：`实验设计与结果.md`、`exp1_family_vote.json`、`exp2_timbre_cohesion.json`、`exp3_stems.json`、`exp4_single_instrument_probe.json`、`投票修正清单.md`、`scripts/`。

### v7 · 2026-12-19 17:0x · 版本管理补齐（本次）
- 新增 `.gitignore`、`VERSION_LOG.md`、`版本管理.md`、`_versions/20261219_基线快照/`（5.2 MB，74 个文本/脚本/MIDI/MusicXML/JSON/PDF/小 PNG）、`_versions/MANIFEST_20261219.sha256`。
- git 初始化并打标签 `v0.1-baseline-20261219`。

## 丢失 / 覆盖说明（诚实记录）
- 07 的三次重建、v2 MusicXML 的改标题重建、`lead_sheet.musicxml` 改标题重建：旧文件被覆盖，未留副本；差异均已知（见上）。
- 10_总谱工程/renders/parts 的 7 个 WAV（466 MB）与 v2_page-*.png（24 页）未纳入快照/git（可由脚本重生成）。
- `D:\transcribe_work` 在工程外（权重 ~113 MB、pkgs 依赖、evidence npz、中间日志）：已只把关键小文件（condA MIDI、实验 JSON、脚本副本）收入工程，清单见 MANIFEST；权重文件哈希已记入 MANIFEST。
- 旧 v0 产物与今天 v1–v6 均未被删除。

## 规则（今后每次改动）
1. 每次生成/修改正式产物前先 `git commit` 当前状态；完成一个阶段就 commit 并写一条 VERSION_LOG。
2. 里程碑（可交付版本）打标签 + 复制一份到 `_versions/<日期>_<名称>/`（只放文本/小文件，大音频不进快照）。
3. 大文件（wav/mp3/flac/safetensors）不进 git，靠 MANIFEST SHA256 校验；修改大文件时重新生成清单。
4. 不改写已发布标签（禁止 force-push / amend 已发布提交）。

### v8 · 2026-12-19 · 内容修订：总谱 v3（回应试听反馈：单薄 / 主旋律 / 打击乐 / 电子乐过响）
- `10_总谱工程/千秋岁_总谱_v3.musicxml`、`总谱v3_质检.md`、`scripts/build_full_score_v3.py`、`scripts/hat_fill_slots.json`。
- `renders/千秋岁_总谱_v3.pdf`（26 页）、`renders/千秋岁_总谱_v3.mp3`、`renders/千秋岁_总谱_v3_p1.png`、`renders/parts_v3/*`。
- 改动：①主旋律三源候选 + 八度折叠 Viterbi 重算（163→127 音，去掉 D6/F6 八度尖峰与碎片）；②恢复 v2 去重删掉的伴奏层（Strings 379 / Piano 1180 / Guitar 1181 / Banjo 201 / Bass 393）；③鼓改用 UnpitchedPercussion（MIDI 通道 10），dettato+MuScriptor 鼓并集 + 音频高频瞬态补 51 个踩镲 = 1604 击；④力度记号平衡（Lead 最响 −22.0 dB，Strings/Bass/Drums −23，Guitar −24.5，Piano −26.6，Banjo −36.7；v2 中 Guitar 最响 −24.2、Drums −30.5）。总混 MP3 RMS −20.6→−16.7 dB。

### v9 · 2026-12-19 · 量化评测（v2 vs v3 vs 原曲）
- `10_总谱工程/量化评测报告.md`、`量化评测数据.json`、`scripts/quant_eval.py`、`v2v3_stats.json`。
- 关键数字：RMS −20.4→−16.6 dBFS；响度包络相关 .932→.955；中频带差 −6.0→−1.0 dB；鼓分轨 −30.5→−23.5 dB；强高频瞬态槽召回 .907→1.0；旋律 ≥9 半音大跳 37→15（最大 24→14）；最响声部 Guitar→Lead（Lead−Guitar −5.1→+2.5 dB）。剩余缺口：低频仍 −4.8 dB、立体声过窄（L/R 相关 .725 vs 原曲 .440）、2–6 kHz +2.1 dB。

### v10 · 2026-12-19 · 总谱 v4：乐器选择修订 + 开头 1–2 秒修正
- `10_总谱工程/千秋岁_总谱_v4.musicxml`、`总谱v4_质检.md`、`scripts/build_full_score_v4.py`；渲染 `renders/千秋岁_总谱_v4.{pdf,mp3,_p1.png}`、`renders/parts_v4/`。
- 开头问题定位：原曲 1.77–2.42 s 是低频闷击（2–8k −22.2 dB，质心 990 Hz）；v3 把该处按鼓组播放（底鼓+两个军鼓+闭镲）变成亮鼓（2–8k −9.1 dB，质心 2419 Hz）。v4 前奏（0–4 小节）剔除鼓组高键位，仅保留底鼓/通鼓 → v4 同一窗口 2–8k −17.0 dB、质心 1253 Hz。
- 乐器修订：Lead Flute→Violin；Strings 名称改为 String Ensemble；Guitar Electric→Acoustic；Banjo→Koto；Bass/Drums 不变。
- 力度重标定：分轨 RMS v4 Bass −20.4 / Lead −21.2 / Strings −23.1 / Drums −23.6 / Guitar −25.4 / Piano −26.6 / Koto −32.8；全曲 RMS −15.9 dBFS，低频差 −3.0 dB（v3 −4.8）。

### v11 · 2026-12-19 · 总谱 v5：恢复原始乐器类型（保留 v4 开头闷击修正与力度优化）
- `10_总谱工程/千秋岁_总谱_v5.musicxml`、`总谱v5_质检.md`、`scripts/build_full_score_v5.py`；渲染 `renders/千秋岁_总谱_v5.{pdf,mp3}`。
- 乐器回到原始选取：Flute / StringInstrument / Piano / Electric Guitar / Banjo / Electric Bass / Percussion(ch10)。
- 保留 v4 改动：前奏鼓组剔除高键位（只留底鼓/通鼓）、小节 0 鼓力度 f；Bass mf→f 补低频。
- 量化：RMS −15.9 dBFS；低频差 −3.1 dB（v3 −4.8）；中频 −1.0；高频 +2.0；开头第一击 2–8k −17.0 dB、质心 1253 Hz。

### v12 · 2026-12-23 · 多 Agent 工程：事实层/旋律/伴奏/Bass/表情/评测/空间化
- 基线 W0：`v0.6-v11-20261222`（00384b0）+ `w0-scaffold-20261222`（030a179）：契约/证据缓存/组合器/门禁/无损重组；W1 合并 A/B/C/E；W2 合并 D/F。
- 产物：`10_总谱工程/千秋岁_总谱_v12.musicxml`、`renders/千秋岁_总谱_v12.{mp3,pdf}`、`renders/千秋岁_总谱_v12_空间化.{wav,mp3}`、`renders/千秋岁_总谱_v12_full.wav`、`renders/parts_v12/`、备选 `renders/千秋岁_总谱_v12_balanced.mp3`。
- 层：facts/grid/chords/arrangement_facts/activity_map；melody v12 231 音（修 fallback 重叠、大跳 10、备选 smooth/conservative）；accompaniment v12 2145 音（严格契约、分段频带 0 FAIL、Guitar 弱 2.7%）；Bass 默认 supported（396 音，v11 394+2 fills，0 拍改音高；balanced/aggressive 留档）；Drums 未改 1186；expression 42 dyn/250 directives/517 marks（排练号/踏板换踩/弓法/气口/Guitar 人工泛音提示）；golden 银标 + eval_golden + 第 20 鼓密度门禁。
- 审计：v12 谱面 **PASS 18 / WARN 2 / FAIL 0**（WARN 和声 .728、立体声 .766；分段频带 3→0 FAIL、worst 2.65、弱证据 9.8%、叠奏 0%、分段 RMS 0/7）；空间化 **PASS 19 / WARN 1 / FAIL 0**（corr .445 / side-mid .390、RMS −14.5、loud .947、onset .775、峰值 .99；唯一 WARN 和声 .728）。银标 F1 v12：旋律 .144 / Bass .556 / 根音 .922 / 性质 .531 / 鼓 .879。
- 文档/清单：`总谱v12_质检.md`、`audits/v12_听校清单.md`、`audits/W0_报告.md`、`baseline_v12.sha256`、各 `agents/<role>/report.md+result.json`；测试全通过（26/24/10/8/22/13/33/49/69）。
- 取舍：为保 Bass/模型共识不硬凑和声 .75（supported .728）；balanced 备选 .751 PASS；细节风险见 QA。

