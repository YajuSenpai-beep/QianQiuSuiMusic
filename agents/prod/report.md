# Agent F（S5 生产混音/渲染）— 千秋岁 v12 空间化生产轨

> 分支 `agent/prod`；主提交 `b51e6f1`（HEAD `0e11da3` 只追加 result.json）；无 Co-Authored-By，未 push。
> 本文件由集成者根据 Agent F 的 hand-back 报告补落盘（子 agent Write 被 SDK 策略拦截）。

## 0. 结论（初版，基于当时 v12 候选和声 .777 的 Bass 层）

- v12 空间化生产审计 **PASS 20 / WARN 0 / FAIL 0**（当时 v12 原始 19/1/0，唯一 WARN 立体声 .766 → 空间化 .448 PASS）；只做混音/渲染，未改 MusicXML/音符/层/契约/审计阈值。
- **注意**：集成后默认 Bass 已切换为证据保守版 `harmony_bass_v12_supported.json`（和声 .728 WARN，保留 v11/银标 Bass F1），因此主分支的最终 `v12_spatial_*` 审计已按新 v12 重跑；本报告第 3 节表中和声 .777 等数字对应分支初版（当时使用的 harmony-driven Bass），其它混音参数/指标结论仍适用，最终数字见 `10_总谱工程/audits/v12_spatial_audit.json` / `v12_spatial_审计.md`。

## 1. 交付物与命令

- 新增：`10_总谱工程/scripts/flow/spatial_mix.py`（参数化：`--version/--parts/--full-wav/--out/--stats-out/--target-side-mid/--calib-offset-db/--pan-scale/--rev-scale/--rev-gain/--rev-decay/--rev-len/--pan/--rev/--layout-json/--mp3-compression-level/--no-mp3`；v11 默认逻辑兼容，`spatial_mix_v11.py` 未动）。
- 修改：`10_总谱工程/scripts/export_parts.py`（保留 `export_parts.py <score> <out_dir>`；新增 `--wav --full-wav PATH --musescore EXE` 直接渲染 0 延迟 WAV/分轨）。
- 审计/参数：`audits/v12_spatial_audit.json`、`v12_spatial_审计.md`、`v12_spatial_mix.json`。
- agents/prod：`result.json`、`render_v12.log`、`variants/{v12_spatial_mp3,v12_spatial_wide_B,v12_spatial_compact_C}_{audit.json,审计.md}`、`variants/{wide_B_mix,compact_C_mix}.json`。
- 渲染（ignored）：`renders/千秋岁_总谱_v12_full.wav`、`renders/parts_v12/0*.wav`、`renders/千秋岁_总谱_v12_空间化.{wav,mp3}`、`_宽场B` / `_紧凑C`。

一条命令重生成：
```
D:/Python/python.exe 10_总谱工程/scripts/flow/spatial_mix.py --version v12 \
 --parts 10_总谱工程/renders/parts_v12 \
 --full-wav 10_总谱工程/renders/千秋岁_总谱_v12_full.wav \
 --out 10_总谱工程/renders/千秋岁_总谱_v12_空间化.wav \
 --stats-out 10_总谱工程/audits/v12_spatial_mix.json --calib-offset-db -0.10
```
渲染：`export_parts.py 10_总谱工程/千秋岁_总谱_v12.musicxml 10_总谱工程/renders/parts_v12 --wav --full-wav 10_总谱工程/renders/千秋岁_总谱_v12_full.wav`。

## 2. 对齐与兼容验证

- MuseScore 全曲/分轨 WAV 均 0 延迟（8,326,344 帧 = 188.806 s @44.1k）；输出 prepend 46.01 ms（2029 样本）；audit 按 MOCK_LAT=46 ms 偏移对齐；空间化 mp3 再审计 onset 最佳滞后 0.0s。
- v11 兼容：新脚本 `--version v11` 输出与旧空间化 WAV 逐采样 max abs diff 0.0。
- 分轨 RMS v11→v12（初版）：Lead −18.9→−19.0、Strings −24.5→−23.6、Piano −28.3→−27.9、Guitar −25.8→−27.2、Banjo −38.2、Bass −20.7→−20.4、Drums −22.9。

## 3. 指标总表（audit_score.py 同口径，初版 v12 候选，和声 .777）

| 指标 | 原曲 | v11 原始 | v11 空间化 | v12 原始 | v12 空间化 |
|---|---|---|---|---|---|
| L/R corr | 0.440 | 0.761 | 0.446 | 0.766 | **0.448** |
| side/mid | 0.389 | 0.136 | 0.389 | 0.133 | **0.389** |
| 整体 RMS mono (dBFS) | −14.2 | −14.8 | −14.4 | −14.7 | **−14.5** |
| 立体声段 RMS | −12.79 | — | −13.03 | — | **−13.13** |
| 响度包络相关 | — | .950 | .949 | .950 | **.950** |
| onset (lag 0) | — | .791 | .771 | .796 | **.774** |
| 峰值 WAV | — | — | .990 | — | **.990** |
| 全局频带 dB | 0 | −2.1/+1.0/+0.7/−1.6/−1.9 | −1.7/+1.4/+1.2/−1.2/−1.6 | −1.7/+1.0/+0.5/−1.7/−1.1 | **−1.5/+1.3/+0.8/−1.4/−0.9** |
| 分段 RMS 超±2 | — | 0/7 | 0/7 | 0/7 | **0/7** |
| 分段频带超±3 | — | 3/7 | 3/7 | 0/7 | **0/7** |
| 最差 4 小节 MAE | — | 2.79 | 3.02 | 2.81 | **2.60** |

硬目标核对：corr 0.448（0.44±0.03）；side/mid 0.389；RMS 误差 −0.3 dB；stereo 段误差 −0.34 dB；loudness .950；onset .774；峰值 .990；分段 RMS 0/7；立体声/响度/onset PASS。

## 4. 参数与限幅统计

- mid = 全曲 WAV (L+R)/2；side = 7 分轨 pan + 合成大厅混响 (L−R)/2，缩放 side/mid=.389（`side_energy_scale 1.687`）。
- 站位/干增益/send 沿用 v11：Lead −0.18/1.00/.30；Strings −0.55/.92/.45；Piano +0.28/.90/.35；Guitar +0.50/.85/.30；Banjo +0.38/.85/.40；Bass 0/.95/.05；Drums +0.04/.95/.25；混响 wet .35、decay .55s、len 2.2s、band 150–6000Hz、IR mix .30、seed 7；prepend 46.01 ms（2029 samples）。
- 响度标定：原曲立体声段 −12.79；`--calib-offset-db -0.10`（目标 −12.89），calib_gain 1.0129；标定前 stereo −13.00 → 限幅后 **−13.13**；mid RMS −14.55。
- 限幅：2 ms look-ahead（L/R 公共增益），ceiling .99；限幅前峰值 2.0298 → 0.9900；gain<0.999 样本 3.42%；min gain .488（v11 3.98% / .45，更温和）；mid 限幅净损失 ~0.14 dB；动态 8.7→8.4（原曲 10.3）。
- 输出 WAV PCM24 44.1k stereo，MP3 **320kbps CBR**（v11 用 160k；可 `--mp3-compression-level 0.5` 回旧）；MP3 解码峰值 1.0068（有损过冲；WAV .990 为门禁值）。

## 5. 参数对比 A/B/C（均 PASS 20/0/0，同一 side/mid .389）

| 版本 | 参数 | corr/side-mid | RMS/loud/onset | 文件 |
|---|---|---|---|---|
| A 默认 | v11 默认 | .448/.389 | −14.5/.950/.774 | `…空间化.{wav,mp3}` |
| B 宽场 | pan1.25/rev1.20/decay.65/gain.38 | .451/.389 | −14.5/.949/.774 | `…_宽场B.{wav,mp3}` |
| C 紧凑 | pan.75/rev.80/decay.40/gain.30 | .444/.390 | −14.4/.950/.774 | `…_紧凑C.{wav,mp3}` |

side 差异 A vs B corr .9919/12.7% RMS，A vs C .9897/14.3%；mono 差 <0.1 dB。B 更宽更湿、C 更紧更干；主交付保留 A。

## 6. 归因与不退化

- `notation/support/harmony` 在原始与空间化审计中完全相等；和声不变；无混音反推音符。
- 全局频带相对 v12 原始变化 +0.2~+0.3 dB 为公共电平标定/无损 WAV 差异；去公共平移后逐带变化 ≤0.06 dB；仍 PASS。
- 分段频带 0/7；各段最大绝对偏差 Intro 1.3/A 2.6/B 2.7/C 2.7/D 1.4/E 2.6/Outro 2.9（v12 原始 1.6/2.3/2.4/2.5/1.7/2.4/2.8）；残余属谱面内容。
- 最差窗口 bars4–7 MAE 2.81→2.60；单声道 (L+R)/2=gain·mid 无 side 泄漏；与 raw mid 相关 .998+。

## 7. 听校点（原曲时间 t=0.48332+bar×2.58072s）

1. 0:10.8–0:21.1（bars4–7，最差窗口）：Intro→A 过渡偏薄（low −3.3/air −4.9）听低频厚度/空气感与左右定位。
2. 1:23.1–1:33.4（bars32–35）及 B 段 mid 偏厚：听 Piano(+0.28) 是否盖过 Lead、混响浑浊、限幅削峰。
3. 1:30.8–1:53.9（C 段）：安静段空气感、Guitar(+0.50)/Banjo(+0.38) 右侧定位、假宽/相位感。
4. 2:12.1–2:56.0（E 段）：低音下潜、密集织体清晰度、单声道折叠、限幅抽吸。
5. 2:56.0–3:06.3（Outro）：高频/镲偏亮？长混响尾衰减；最紧门禁边界（high +2.9，余量 0.1 dB）。
- A/B/C 试听点：0:00.5–0:13.4、2:12.1–2:56.0、3:06.3–3:08.9。

## 8. 风险/未解决

- Outro high +2.9 dB（原始 +2.6），属谱面内容，余量 0.1 dB；后续谱面变动可能越界，不得改阈值。
- onset .796→.774（−0.022，略超 ±0.02 软线 0.002，硬目标 PASS），为 side 去相关+限幅代价（v11 同 −0.020）。
- MP3 解码峰值 1.0068；WAV 峰值 .990 为门禁。
- 限幅 3.5% 样本、min gain .488、动态 8.7→8.4；潜在极密段轻微峰值压平。
- A/B/C 未人耳确认；主交付 A。
