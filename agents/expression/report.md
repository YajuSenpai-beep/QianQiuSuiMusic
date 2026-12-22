# Agent D（expression，W2）交付报告 — 记谱/可演奏性/表情深化

- 角色：Agent D（记谱 / 可演奏性 / 表情深化，W2）
- 工作区：`C:\Users\lappland\Desktop\扒谱\worktrees\agent-expression`
- 分支：`agent/expression`（基于 `363d72b` v12 集成候选）
- 交付核心：`layers/expression_v12.json`（可排练/可演奏总谱表情层）+ `10_总谱工程/scripts/flow/expression_layer.py`（向后兼容扩展）
- 约束遵守：**未改动任何音符音高/时值/声部归属**；未改 `compose_score.py` / `contracts.py` / `audit_score.py` / `configs/` / 其它层/其它 agents；Audit 阈值未动；未改 contracts schema。

---

## 1. 做了什么（摘要）

1. **分段力度曲线（dynamics）**：保留 v11/v12 既有 Lead 6 个锚点与 Drums 5 个关键力度；为 Strings / Piano / Guitar / Banjo / Bass / Drums 补齐各段（Intro/A/B/C/D/E/Outro）可读的力度复位；所有 `sound` 显式写成契约默认数值；删除 Guitar 第 51 小节同刻重复的 `mp`（实验证明 XML 中 `mf` 在后、实际生效，删 `mp` 后音频 MD5 与基线**完全一致**）。总 dynamics 23 → **42**。
2. **乐句渐强渐弱（wedge）**：保留 Strings 原有 E 段 51→60 cresc. / 60→68 dim.；新增 Strings Intro 0→5、D 44→51；Guitar E 51→60 / 60→68；Lead A→B 15→19 cresc.、B→C 33→35 dim.；Piano 48→51 进入 E 段 cresc.。共 **9 个 hairpin（18 个 wedge 指令）**。
3. **Piano 踏板**：保留全部 49 个 Piano 活跃小节的 bar 级 `start/stop`（覆盖率 100%），并依据 `harmony_bass` 逐拍和弦（root_pc + quality 变化）在 **42 个小节**内加了 **67 处换踏板点**（bar 内 `stop`+`start`，位置对齐该小节下一个 Piano 起音；用 `slot` 字段精确定位）。pedal 指令 98 → **232**。
4. **奏法 / 连音 / 呼吸 / 弓法（note_marks）**：
   - Lead：按**完整时值**（跨小节长音不再被 tie 截断）重新分句：55 句、48 条乐句连音、55 个句首重音、长音 tenuto、29 个气口 `breath-mark`（句末休止 ≥2 八分槽）、24 个句末短音 staccato。
   - Strings：高音旋律线（MIDI ≥70）7 条级进连音 slur；各段首次进入 7 个 down-bow + 长休止后 1 个 up-bow（写入 `<technical>`，符合 MusicXML 4）；2 个段首重音；长和弦（≥9 槽）28 个 tenuto；5 个孤立短音 staccato。
   - Piano：10 条小节内级进连音、3 个段首重音、9 个长音 tenuto。
   - Guitar：5 个 B 段和弦重音、40 个句末短音 staccato、19 个长音 tenuto。
   - Banjo：17 个句末短音 staccato（见 §4，重音会推高高频段，故 Banjo 不加 accent）。
   - Bass：13 个句首/段落重音、21 个长音 tenuto。
   - 合计 note_marks 278 → **510**；XML 中 `tie_start/tie_stop` 仍为 760/720（未改任何连音）。
5. **排练号 / 段落标签 / 鼓谱图例 / 可读性**：7 个段落排练号（Intro/A/B/C/D/E/Outro，按 0-based bar 0/5/19/35/44/51/68，置于最上方 `1 Lead Melody` 谱表，全谱只出现一次）；鼓谱下方两行完整 GM 鼓组图例（36 Bass Drum 1 … 54 Tambourine，按实际使用的 10 个键生成）；Strings 自 bar 53 起加 `divisi ...` 文字提示；Piano bar 0 加 “Pedal: change at harmony”。`apply_expression_spec` 通过 `metadata.rehearsals` / `metadata.text_directions`（契约本就允许的 `metadata` 对象 + 自由字段）写入，**不修改 contracts.py**。
6. **可演奏性检查（只报告，不改音）**：`agents/expression/scripts/playability_check.py` 输出 14 条问题（1 high / 6 warn / 7 info），见 §5。
7. **`expression_layer.py` 兼容扩展**：
   - `apply_expression_spec(xml_path, spec)` 签名不变；v9/v11 spec 行为不变（`test_expression_extension.py` 13/13 PASS）。
   - 新增可选：dynamics/directives 的 `slot`（bar 内八分槽精确插入）；`metadata.rehearsals`；`metadata.text_directions`（含 `default_x/default_y/font_size/font_weight`）；弓法类 `up-bow/down-bow/...` 写入 `<notations><technical>` 而非 `<articulations>`；`add_slur` 保证 MusicXML 子元素顺序（slur 在 technical/articulations 之前）。
   - 统计新增 `rehearsals`/`text_directions` 键，原有键保留；`apply_expression_v9` 未改。

---

## 2. 修改统计（before / after）

| 项目 | v12 基线（HEAD，refresh_expression_v9style） | 本次最终 | 说明 |
|---|---:|---:|---|
| dynamics | 23 | **42** | Lead 6 保留；Strings 3→6；Piano 3→6；Guitar 4→6（-1 重复 +3 复位）；Banjo 1→4；Bass 1→7；Drums 5→7 |
| directives 合计 | 102 | **250** | |
| ├ pedal 指令 | 98（49 小节×start/stop） | **232**（98 + 67 换踏板×2） | bar 级覆盖 49/49 = 100% |
| ├ wedge 指令 | 4（2 个 hairpin） | **18**（9 个 hairpin） | Strings 4、Guitar 2、Lead 2、Piano 1 |
| ├ rehearsal 标记 | 0 | **7**（定义 7，Lead 顶层谱表 7 个标签） | 每段一个 |
| └ text_directions | 0 | **4**（定义 4：鼓图例 2 行 + divisi 1 + 踏板提示 1） | |
| note_marks 合计 | 278 | **510** | |
| ├ slur（标签数 / 条数） | 108 / 54 | **130 / 65** | Lead 48、Strings 7、Piano 10 |
| ├ accent | 74（全部 Lead） | **78** | Lead 55、Strings 2、Piano 3、Guitar 5、Bass 13、Banjo 0 |
| ├ tenuto | 96 | **179** | Lead 102、Strings 28、Piano 9、Guitar 19、Bass 21 |
| ├ staccato | 0 | **86** | Lead 24、Strings 5、Guitar 40、Banjo 17 |
| ├ breath-mark | 0 | **29** | Lead 句末休止 ≥2 槽 |
| └ down-bow / up-bow | 0 / 0 | **7 / 1** | Strings（`<technical>`） |
| tie_start / tie_stop | 760 / 720 | 760 / 720 | 未改任何连音 |
| 音符事件（audit 解析） | 4352 | 4352 | 逐事件一致（仅 music21 随机 part id 不同） |

Audit XML 计数（final）：`dynamics_direction=42, wedge=18, articulations=312, staccato=86, accent=78, tenuto=179, slur=130, pedal=232, fermata=0`；表情门禁 **PASS**。
注：`articulations=312` 为带 `<articulations>` 标签的 note 数（同一 note 可叠加 accent+tenuto 等，故小于 86+78+179+29 之和 372）。

### Dynamics 变更清单（除 Guitar bar51 `mp` 外只增不减，Lead/Drums 锚点未改）
- 删除：`4 Guitar bar 51 mp`（与同刻 `mf` 重复；实测 MuseScore 取后者，删除后音频 MD5 = 基线 `35cdb72e…`）
- 新增：Strings 19 mp / 35 p / 44 mp；Piano 19 mp / 44 mp / 68 mf；Guitar 5 p / 35 mp / 44 mp；Banjo 9 mp / 36 mp / 54 mp；Bass 5/19/35/44/51/68 f；Drums 35 f / 68 ff。
- `sound` 字段全部显式写入契约默认表数值（ppp16/pp33/p44/mp57/mf69/f88/ff107/fff120；Drums 沿用 v11 的 ff=100）。

---

## 3. 音频 / 审计 前后表

渲染流程：`compose_score.py --layers layers --version v12 --config configs/config_v12.json` → MuseScore 4 (`E:/musescore4/bin/MuseScore4.exe -f -b 192`) → `audit_score.py`（stems=parts_v11）。
基线 mp3 为用 HEAD 层重渲染；MD5 `35cdb72e491eee7382514dfcd35c8bcc` 与原 `10_总谱工程/renders/千秋岁_总谱_v12.mp3` 原值一致（该共享 hardlink 文件在 00:09 被其它 worktree 改写，本报告一律以自渲染一致性基线为准）。
无表情参考 = HEAD 层 `--no-expression` 渲染；最终 mp3 MD5 `8ea6b444eaf37457d4b9982f36a80db1`。

### 3.1 门禁状态

| 候选 | PASS | WARN | FAIL | 备注 |
|---|---:|---:|---:|---|
| 无表情参考 | 14 | 2 | 4 | 表情 FAIL、分段频带 FAIL(7 段)、分段 RMS FAIL(7 段)、最差窗口 FAIL(8.73 dB) |
| v12 基线（HEAD 表情） | 19 | 1 | 0 | WARN=立体声 0.766（既有） |
| **最终表情层** | **19** | **1** | **0** | 状态与 v12 基线完全一致；WARN=立体声 0.765（既有） |

### 3.2 Production 指标（orig 为原曲）

| 指标 | 无表情参考 | v12 基线 | **最终** | 最终−基线 |
|---|---:|---:|---:|---:|
| 整体 RMS mock (dB) | -20.7 | -14.7 | **-14.7** | 0.0 |
| 全局频带 diff_dB（low / lowmid / mid / high / air） | -8.1 / -3.4 / -7.3 / -4.6 / -6.5 | -1.7 / +1.0 / +0.5 / -1.7 / -1.1 | **-1.6 / +1.2 / +0.3 / -1.5 / -0.9** | +0.1 / +0.2 / -0.2 / +0.2 / +0.2 |
| 响度包络相关 ≥0.90 | 0.948 | 0.950 | **0.948** | -0.002 |
| 动态范围 p95−p5 mock (orig 10.3 dB) | 7.4 | 8.7 | **9.6** | +0.9（更接近原曲） |
| onset 包络相关 ≥0.75 | 0.786 | 0.796 | **0.796** | 0.000 |
| 最差 4 小节窗口频带 MAE ≤4 dB | 8.73 (bars 60–63) | 2.81 (bars 4–7) | **2.78 (bars 4–7)** | -0.03 |
| 立体声 corr_LR（WARN 既有） | 0.732 | 0.766 | **0.765** | -0.001 |
| 和声余弦（Notation） | 0.777 | 0.777 | **0.777** | 0 |

### 3.3 分段 RMS（mock − orig，±2 dB PASS）与分段频带

| 段 | 原曲 RMS | 无表情 mock diff | v12 基线 mock(diff) | 最终 mock(diff) | 最终−基线 | 频带 diff>3dB 段数 |
|---|---:|---:|---:|---:|---:|---:|
| Intro | -16.6 | -19.1 (-2.5) | -17.8 (-1.2) | **-17.6 (-1.0)** | +0.2 | 0 |
| A | -16.8 | -21.0 (-4.2) | -17.6 (-0.8) | **-17.5 (-0.7)** | +0.1 | 0 |
| B | -14.6 | -20.6 (-6.0) | -14.1 (+0.5) | **-14.3 (+0.3)** | -0.2 | 0 |
| C | -16.6 | -22.2 (-5.6) | -17.0 (-0.4) | **-16.9 (-0.3)** | +0.1 | 0 |
| D | -13.6 | -20.7 (-7.1) | -13.7 (-0.1) | **-13.8 (-0.2)** | -0.1 | 0 |
| E | -11.5 | -20.1 (-8.6) | -12.5 (-1.0) | **-12.5 (-1.0)** | 0.0 | 0 |
| Outro | -17.9 | -23.8 (-5.9) | -18.7 (-0.8) | **-18.8 (-0.9)** | -0.1 | 0 |

- 分段 RMS 变化全部在 **±0.2 dB** 内；全局 5 个频带 diff_dB 变化全部在 **±0.2 dB** 内；响度/onset 相关变化 ≤0.002；均在任务允许的 ±0.3 dB / ±0.02 内。
- 逐段频带 diff_dB 相对基线有 3 处超过 0.3 dB：Intro low -1.3→-0.7（+0.6，离 0 更近，改善）、B lowmid +1.2→+1.9（+0.7，略差）/mid +2.4→+1.5（-0.9，改善）、D high -0.6→+0.5（+1.1，幅度变小）；所有段所有带都远小于 ±3 dB 门限（**0 段不合格**）。来源主要是 B 段稀疏 Guitar 重音（保持 B 段 RMS）与 D 段 Strings/Piano 进入 E 的渐强。若集成者要求逐段频带也严格 ≤0.3 dB，可去掉 D 段 Strings/Piano 渐强与 B 段 5 个 Guitar 重音换取，但会牺牲 B 段 RMS 与乐句塑形（已实测消融，见 §4）。

### 3.4 Notation 一致性

- 用 `audit_score.parse_score` 对比最终 XML 与 `10_总谱工程/千秋岁_总谱_v12.musicxml`：4352 个 note 事件（part/bar/onset/dur/midi/unpitched/tie/notehead）在忽略 music21 随机 `part_id` 后**完全一致**；`measures` 完全一致；`part_meta` 语义一致（7 声部、乐器/通道/鼓键不变）。
- `notation.part_stats`、`melody`、`simultaneous_pitched_notes`、`support.overall`、`harmony.mean_cos_nonempty_beats` 与 v12 基线逐项相等。

### 3.5 Gate delta（`run_gates.py`，均 exit 0 / blocking 0）

- **对 v12 基线**（`--baseline audits/v12_audit.json`）：回归 0、改善 0、新 FAIL 0、既有 FAIL 0；changed 3 项（最差窗口 2.81→2.78；响度 0.950→0.948；立体声 0.766→0.765，仍 WARN）。contract **PASS**。
- **对 v11 基线**（`--baseline audits/v11_audit.json --allow-baseline-fails`）：回归 0、新 FAIL 0；改善 2 项（和声 0.701 WARN→0.777 PASS；分段频带 3 段 FAIL→0 段 PASS）；changed 6 项（弱证据 13.4→9.7%、top1 69.4→68.8%、最差窗口 2.79→2.78、响度 0.95→0.948、onset 0.791→0.796、立体声 0.761→0.765）。

---

## 4. MuseScore 4 回放行为实测（设计依据）

用同一份 v12 音符层做消融渲染（每项约 28 s），指导力度/记号取舍：

| 实验（从基线或候选删改） | 观察 |
|---|---|
| 无表情 vs 基线 | 无表情整体低约 6 dB（-20.7 vs -14.7），分段 RMS/频带多项 FAIL → 现表情层是响度达标的关键 |
| 只改 `<sound dynamics>`（不换符号） | 音频完全不变 → **MuseScore 4 回放按动态符号（p/mp/mf…）取内置力度表，忽略 `<sound dynamics>` 数值**；`sound` 仍按契约默认值显式写出（与符号一致，兼容其它渲染器） |
| 删 Guitar bar51 `mp`（保留 `mf`） | 音频与基线 MD5 **完全相同** → 重复记号中 `mf` 生效，清理无副作用 |
| 删全部 wedge（Strings 51–68 等） | E 段 -0.6 dB → hairpin 会改变回放力度 |
| 删全部 accent | 整体 -0.58 dB（Intro -0.85 / B -1.07）→ accent 对回放力度影响很大 |
| 删全部 tenuto / staccato | 变化 ≤0.02 dB / ≤0.02 dB → 对 RMS 基本无影响 |
| 删全部 pedal | 整体 -0.07 dB（E -0.13 / Outro -0.18）→ 踏板只轻微影响延音 |
| 删 Strings+Piano accent（7 个） | 分段 RMS 仅 ≤0.05 dB 变化，频带 high -0.05 dB |
| 仅保留 Lead+Bass accent（删 19 个其他） | B 段 -0.58 dB（低于 ±0.3 容差），mid -0.39 dB |
| 删 Guitar/Banjo accent + 保留 5 个 B 段 Guitar accent | 最终取舍：分段 RMS 全部 ≤±0.2 dB，全局频带 ≤±0.2 dB，0 新 FAIL |

据此：Lead/Drums 锚点不动；非 Lead accent 只保留稀疏的段落/句首（Banjo 不加，Outro 不加非 Lead accent，Strings/Piano 集中在 D/E，Guitar 仅 B 段 5 处），B 段少掉的 Lead accent 由 Guitar 5 个和弦重音补足响度。

---

## 5. 可演奏性问题清单（只报告；脚本 `agents/expression/scripts/playability_check.py`，共 14 条：1 high / 6 warn / 7 info）

| ID | 声部 | 级别 | 问题与证据 | 建议（需音符层/集成者决定，本层未改音） |
|---|---|---|---|---|
| GUITAR-1 | 4 Guitar | **high** | **25 个音 MIDI 89–94（A#5–A#6）超出 24 品电吉他最高 E6=88**；来源全部 `source=guitar_high_air_accent_v12`；位于 bars 2–3、51–67 | 降八度（→77–82）或改由 Strings/Flute 泛音承担 |
| PIANO-1 | 3 Piano | warn | 289 个同时起音和弦组中 **12 组无法两手在八度内按下**（11 组 >14 半音）；34 组同时 ≥6 音；最差 bar63 slot3：7 音跨度 41 半音（最优分手下单手仍 19 半音）[38,45,50,53,60,74,79]；bar68 slot9：7 音跨度 36（17）；bar59 slot9：6 音跨度 34（17）；同时发声最大 9 | 柱式和弦改滚奏/琶音，或把最高音分给 Strings/Guitar；或按声部拆两谱表 |
| STRINGS-1 | 2 Strings | warn | **28 个 ≥4 音同时起音和弦组**（≥5 音 8、≥6 音 5；最大 7 音，bar62/65/66/67；最大跨度 40 半音 bar53 slot0；同时发声最大 9） | 必须 divisi（已在谱面 bar 53 起加文字提示）或拆成高/低声部 |
| STRINGS-2 | 2 Strings | warn | 音域 MIDI 39–91（Eb2–G6，4.3 个八度），全用高音谱号；<40 有 2 音、>84 有 16 音，下加线极多 | 低音区改低音谱号/另设大提琴低音谱表，或拆分小提琴/大提琴 |
| GUITAR-2 | 4 Guitar | warn | 30 个 ≥4 音同时起音组（≥5 音 8，≥6 音 1=bar3 7 音跨度 52 半音）；多音组需扫弦/分指或删内声部 | 与 Agent C 协调减薄或重排指法 |
| BANJO-1 | 5 Banjo Pluck | warn | 32 处双音中 **10 处跨度 >12 半音**（最大 24 半音：bar17 slot3/6/7）；5 弦班卓无法同时按出 | 改琶音或拆声部/删低音 |
| BANJO-2 | 5 Banjo Pluck | info | 23 个音低于标准 5 弦空弦 G3（MIDI 55），最低 MIDI 46（Bb2）；分布 bars 9,13,15–18,37,39–43 | 需 drop-C/低音定弦或降八度 |
| FLUTE-1 | 1 Lead Melody | info | 音域 MIDI 60–79（C4–G5），单声部，在长笛标准音域内（60–96） | 无需改 |
| FLUTE-2 | 1 Lead Melody | warn | 连续吹奏不断句最长 **7.53 s**（bars 46–49，8 音）与 **7.31 s**（bars 49–52，14 音）；≥6 s 共 5 处（另 bars 24–25 6.24 s、bars 3–5 6.02 s、bars 61–64 6.02 s）；空小节 2（bars 70、71） | 已在 29 个句末加气口 `breath-mark`；长段需循环呼吸或由编曲加休止 |
| FLUTE-3 | 1 Lead Melody | info | ≥9 半音大跳 10 处（最大 12 半音，均为八度级） | 已由 Agent B 记录，供听校 |
| BASS-1 | 6 Bass | info | 音域 MIDI 28–46（E1–Bb2），单声部，4 弦电贝斯可演奏 | 无需改 |
| DRUMS-1 | 7 Drums | info | 单槽最多 4 键、无 ≥5 键槽；10 个 GM 键均在常规鼓组 36–54 | 已加鼓组图例 |
| PEDAL-1 | 3 Piano | info | Piano 活跃 49 小节，踏板覆盖 **49/49 = 100%**；42 个小节有和声变化（共 44 个含变化小节），新增 67 个换踏板点 | 可按听校意见减少/增加换踏板频率 |

---

## 6. 听校时间戳（原曲时间；`t = 0.48332 + bar×2.58072`，bar 为 0-based）

1. **0:39.19 – 0:49.52（bars 15–19，谱面第 16–20 小节）**：Lead `f` 经新增 15→19 cresc. 进 B 段 `ff`，伴随完整时值分句后的 2 条 slur、句首 accent、长音 tenuto、句末 breath-mark。怀疑点：渐强是否过早/过强；与 v9 相比 B 段 Lead accent 由 18 减到 9（因修正跨小节 tie 断句），是否仍符合原曲语气。
2. **1:54.03 – 2:12.10（bars 44–51，谱面第 45–52 小节）**：新增 Strings 44→51 cresc. 与 Piano 48→51 cresc. 推入 E 段；实测 D 段 high 频带 +1.1 dB（但相对原曲幅度改善 -0.6→+0.5 dB）。听校：D 段是否被渐强推得过早、与 E 段主渐强是否叠加过头。
3. **2:12.10 – 2:35.33（bars 51–60，谱面第 52–61 小节）**：Strings 既有 51→60 cresc. / 60→68 dim. + 新增 Guitar 51→68 同形 hairpin；Strings 自 bar 53 标 `divisi`；Piano 每和声变化换踏板（bars 51–60 多处）。听校：E 段渐强幅度、踏板换得是否过碎/过浊、Guitar hairpin 是否与 Strings 打架。
4. **2:43.71（bar 63 slot 3，谱面第 64 小节第 4 拍）**：Piano 7 音跨度 41 半音柱式和弦 [38,45,50,53,60,74,79]（双手八度内不可按）叠加 Strings 同类 4–7 音和弦；听校回放是否应视为滚奏/琶音，是否需要上游改音或分声部。
5. **2:55.97 – 3:03.71（bars 68–71，谱面第 69–72 小节）**：Outro 复位力度（Lead mf / Piano mf / Bass f / Drums ff；未加非 Lead accent，避免高频段偏离），Lead 句末 breath-mark/tenuto；实测 Outro 分段 RMS 差 -0.9 dB（基线 -0.8）、各频带几乎不变。听校：结尾收束力度与回放尾音是否自然。
6. **0:05.63 – 0:09.52（bars 2–3，谱面第 3–4 小节）**：Guitar `guitar_high_air_accent_v12` 高音 93（A#6）与 bar3 slot6 的 7 音跨度 52 半音扫弦——不可演奏/需降八度或改派（见 GUITAR-1/2）。

---

## 7. 谱面可读性抽查（MuseScore PDF，31 页，`agents/expression/work/final_v12.pdf`）

- 第 1 页：标题/速度/拍号正常；Intro 排练号只在最上方 Lead 谱表出现 1 次（若放全谱表会 7 次重复，已改）；Drum kit 图例拆为鼓谱下方 2 行、完整可见无截断；Piano 首小节下方 “Pedal: change at harmony” 可读；Strings 首个 down-bow 可见。
- 第 23 页（bars 54 起，E 段）：Strings 上方 `divisi (a2/a3: chords of 3-7 notes)` 可见；Strings/Guitar 渐强渐弱 hairpin、Piano 多次换踏板 Ped. 钩子、Lead 重音/tenuto/气口清晰。
- 第 30 页（bars 68 起，Outro）：`Outro` 排练号在 0-based bar 68（谱面第 69 小节）系统内正确位置；Strings hairpin 在 bar 68 收束；力度复位、气口、tenuto 可读。
- 结论：**MuseScore 4 正常打开/导出 PDF；记号无截断/遮挡**。谱面部分系统仍很密（Piano/Strings 多声部 4–9 音和弦），这是音符层织体密集导致，非表情记号造成；已在 §5 报告。

---

## 8. 测试与校验

| 检查 | 结果 |
|---|---|
| `contracts.py validate layers/*_v12.json`（strict） | 全部 OK（expression dynamics=42 directives=250 note_marks=510） |
| `compose_score.py --layers layers --version v12 --config configs/config_v12.json` | 成功；`missing_targets=0`，`rehearsals=7`，`text_directions=4` |
| `agents/expression/scripts/test_expression_extension.py` | **13/13 PASS**：v9 spec 兼容、notes 前后 5245 事件完全一致（含 rest）、bowing 在 `<technical>`、breath 在 `<articulations>`、rehearsal/words、slot 踏板插入在 bar 内正确位置（bar44 stop 在 9 个 note 元素之后） |
| `run_gates.py --baseline audits/v12_audit.json` | exit 0，blocking 0，PASS 19 / WARN 1 / FAIL 0，回归 0 |
| `run_gates.py --baseline audits/v11_audit.json --allow-baseline-fails` | exit 0，blocking 0，回归 0，改善 2 |
| `audit_score.py`（最终） | 表情门禁 PASS；Notation 全项与基线相同；Production 0 新 FAIL |
| MuseScore 渲染 mp3 / PDF | 均成功；PDF 31 页 |

---

## 9. 未解决 / 风险 / 集成提示

1. **Guitar 高音 89–94（25 音，bars 2–3、51–67）** 与 **Piano/Strings/Guitar 多音和弦/手跨度** 需在音符层（Agent C）或集成阶段决定改编，本层只能报告 + 给谱面提示（divisi、踏板）。
2. 逐段频带相对基线仍有 B lowmid +0.7 / B mid -0.9 / D high +1.1 / Intro low +0.6 dB 的变化（全部 PASS；全局频带与分段 RMS 均在 ±0.3 dB 容差内）。若集成者要求逐段频带严格 ≤0.3 dB，可按 §4 消融结果去掉 D 段 Strings/Piano 渐强与 B 段 5 个 Guitar 重音，代价是 B 段 RMS 偏低约 0.4 dB、乐句塑形减少。
3. **不要对 v12 重跑 `refresh_expression_v9style.py`**：它会把 `layers/expression_v12.json` 覆盖回 v9 风格（23 dynamics / 102 directives / 278 note_marks）。本层权威生成器是 `agents/expression/scripts/build_expression_v12.py`（确定性，可复现，已验证重跑字节一致）。
4. MuseScore 4 CLI **忽略 `<sound dynamics>`**，回放力度由动态符号决定；本层仍为每个 dynamic 写显式 `sound`（=契约默认值），若未来换用响应 `<sound>` 的渲染器，结果会与当前渲染略有差异。
5. Lead 分句规则从 v9 的 XML 截断时值改为完整时值：跨小节长音不再把乐句错误切开（55 句/48 连音/55 重音 vs v9 54/74 accent），音乐上更合理但 B/D 段 Lead accent 比 v9 少；已用 B 段稀疏 Guitar 重音与 Lead 渐强补足响度，需听校确认语气（听校点 1、2）。
6. `metadata.rehearsals` 目前只写到顶层 `1 Lead Melody`（全谱整洁）；若集成者要分谱自动带排练号，可在生成器中删去 `"parts": [LEAD]`，由 `expression_layer` 默认写到全部 7 个声部（接口已支持，测试覆盖）。

---

## 10. 变更文件清单

- `10_总谱工程/scripts/flow/expression_layer.py`（兼容扩展：slot 指令、rehearsal/words metadata、technical 弓法、notations 顺序；`apply_expression_spec` 签名与 v9 行为不变）
- `layers/expression_v12.json`（最终表情层，42 dynamics / 250 directives / 510 note_marks / metadata）
- `agents/expression/scripts/build_expression_v12.py`（权威生成器，纯 stdlib）
- `agents/expression/scripts/playability_check.py`（可演奏性检查）
- `agents/expression/scripts/test_expression_extension.py`（扩展兼容性单测 13/13）
- `agents/expression/report.md`（本文件）
- `agents/expression/result.json`
- `agents/expression/work/final_summary.json`、`playability.json`、`final_audit.json`、`no_expression_audit.json`、`final_vs_v11_gates.{json,md}`、`final_vs_v12_gates.{json,md}`、`final_v12.pdf`
