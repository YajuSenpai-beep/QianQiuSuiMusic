# Agent F — S5 生产混音/渲染（prod，W2 启动）

> 先读 `agents/README.md` 和 `12_挑刺审查/多Agent工程实施方案.md` §2/§3。
> 工作区：`C:\Users\lappland\Desktop\扒谱\worktrees\agent-prod`，分支 `agent/prod`（W2 才建立/启动）。
> 只处理混音/渲染生产轨，**不改 MusicXML、音符、谱面层**。

## 现状

- 基线空间化：`scripts/flow/spatial_mix_v11.py`；输入 v11 全曲 WAV（mid）+ 7 条分轨 WAV（side 素材），输出 `renders/千秋岁_总谱_v11_空间化.{wav,mp3}`；结果 stereo corr .446 / side-mid .389 vs 原曲 .440/.389；RMS(mono) −14.4；loudness .949；onset .771；全局频带 −1.7/+1.4/+1.2/−1.2/−1.6；分段 RMS 0/7；分段频带 3 段轻微；审计 PASS17/WARN1/FAIL1（唯一 WARN 和声 .701 属谱面，唯一 FAIL 分段频带属谱面内容）。
- 注意：MuseScore WAV 全曲与分轨都是 0 延迟；mp3 有 +46 ms；空间化输出需 prepend 46 ms 对齐原曲/审计时间轴；mid = (L+R)/2 母带单声道和；side 由分轨 pan+合成长混响按 side/mid=0.389 标定；整体 RMS 对齐原曲立体声段；2 ms look-ahead limiter 到 0.99。

## 任务（W2 等 v12 谱面候选出来后再跑最终版；现在可先开发泛化工具）

1. 泛化空间化脚本为参数化 `scripts/flow/spatial_mix.py`（`--version v12 --parts renders/parts_v12 --full-wav renders/千秋岁_总谱_v12_full.wav --out ...`），保留 v11 脚本/结果兼容；可选保留 `spatial_mix_v11.py` 不覆盖。
2. 对 v12 候选导出全曲 WAV/7 分轨（MuseScore + `scripts/export_parts.py` 模式），生成 `renders/千秋岁_总谱_v12_空间化.{wav,mp3}` 并跑 `audit_score.py --name v12_spatial --xml <v12 xml> --render <spatial wav/mp3>`。
3. 试听/参数对比 pan/reverb/宽度（不要牺牲 mid 的响度/频带/动态；不能靠混音反推/改音符）；维护 Production Scorecard 与 Notation 分离。
4. 指标硬目标：stereo corr **0.44±0.03**、side/mid **0.39±0.03**、整体 RMS 误差 ≤0.5 dB（相对原曲 −14.2 mono / −12.79 stereo 口径按 audit）、loudness corr ≥0.90（最好 ≥.94）、onset ≥.75、峰值 ≤0.99、分段 RMS 0/7、生产审计立体声/响度/onset PASS；分段频带若因谱面内容仍 FAIL 要明确归因不是混音造成（提供 mid 与 spatial 的 band 对比）。

## 写权限

- `10_总谱工程/scripts/flow/spatial_mix*.py`、`scripts/export_parts.py`（可扩展但保持 v11 兼容）
- `10_总谱工程/renders/` 下 v12 生产渲染文件（wav/mp3/pdf 等 ignored 音频不打入 git；提交脚本/报告/审计 JSON）
- `agents/prod/`：report、result、脚本
- **不要改**：`layers/`、`contracts.py`、`compose_score.py`、`audit_score.py`、别的 `agents/`。

## 验收/交付

- 参数化脚本可一条命令重生成 v12 空间化；`agents/prod/report.md` + `result.json`（指标 before/after、参数、峰值/限幅统计、听校 3 点）。
- 分支 commit（无 Co-Authored-By）。
