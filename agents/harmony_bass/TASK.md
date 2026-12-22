# Agent A — 事实层 + 和声/低音重估（harmony_bass）

> 先读 `agents/README.md` 和 `12_挑刺审查/多Agent工程实施方案.md` §2/§3。
> 工作区：`C:\Users\lappland\Desktop\扒谱\worktrees\agent-harmony-bass`，分支 `agent/harmony-bass`。

## 目标（按优先级）

1. **S0 网格/细分验证** — 用原曲音频/缓存证据验证固定网格（E8=0.21506s，12/8，72 小节）是否存在局部 BPM 漂移；评估 16 分/三连音细分是否有依据。产出 `facts/grid.json`（含每段起止、局部偏移估计、结论与置信度；如果证实固定网格足够，也要给数据）。
2. **S2 逐拍和弦重估** — 产出 `facts/chords_v12.json`：288 个拍级 `ChordFact`（schema 见 `contracts.py`，`beat 0..287, bar, beat_in_bar 1..4, root_pc 0..11, quality 非空字符串 (如 maj/min/dim/sus/5/no3), confidence, bass_pc, evidence[], flags[]`）。证据来源：
   - 原曲 beat chroma：`evidence_cache.beat_chroma()`（288×12）、`EC.beat_energy()`；
   - 原曲 CQT 低音/中音区峰：`EC.cqt()`、`EC.cqt_rel(slot,midi)`；
   - 模型轨：`EC.model_tracks("dettato"|"muscriptor"|"muscriptor_condA"|"midi07")`（原始秒 → 槽：`qidx(t)=round((t-BAR0)/E8)`，`BAR0=0.48332`）；
   - 旧 07 beat_chords：`法 `EC.beat_chords_legacy()["beat_chords"]`（只当参考，不当地面真值）。
   - **重点最差区**：Intro（小节 0–4）、A（5–18）、C（35–43），以及 `audits/v11_audit.json` 里 `harmony.worst_beats` / `harmony.worst_bars`。
   - 无把握的拍必须 `flags: ["guessed"]` 且低 confidence，并在报告列出。
3. **低音线重估** — 修改 `layers/harmony_bass_v12.json`（起点为 v11 的 394 音，`6 Bass` 单音，严格契约必须过：`contracts.py validate layers/harmony_bass_v12.json`；不能有重叠）。目标：
   - 低音起音与 `chords_v12.json` 根音/和弦音一致；定义并报告 “bass–root conflict” 指标（建议：每拍首个低音起音或持续低音与 chord root_pc/bass_pc 不匹配的拍数，目标 0，除非该拍有强原曲低音证据支持别的音级）；
   - 保留 v11 补位（bar0 slot6–9 G1）和原有乐器类型 Electric Bass；
   - 不增加弱证据（audit 低音 rel<0.25 当前 7.9%）。
4. **编排事实表（供 Agent C）** — 产出 `facts/arrangement_facts.json` + `facts/activity_map.json`：逐段（Intro/A/B/C/D/E/Outro）逐小节各声部/原曲 stem（`EC.stem("bass"|"drums"|"other"|"vocals")`、`audio_slot` 的 RMS/band/flux/centroid）活动强度、节奏型/密度、音区分布、哪些小节哪种织体/音区缺/过。供 C 做伴奏配平。

## 写权限

- `facts/`（新建）：`grid.json`、`chords_v12.json`、`arrangement_facts.json`、`activity_map.json`
- `10_总谱工程/scripts/flow/harmony_bass.py`（新建，带 CLI 可重生成上面的 facts 与自己的 layer）
- `10_总谱工程/scripts/flow/facts_*.py`（如需）
- `layers/harmony_bass_v12.json`
- `agents/harmony_bass/`：`report.md`、`result.json`、实验脚本/测试数据
- **不要改**：`melody_layer.py`、`cleanup_layer.py`、`expression_layer.py`、其它 `layers/*_v12.json`、`audit_score.py`、`compose_score.py`、`configs/`、别的 `agents/`。

## 验收（硬指标）

- `layers/harmony_bass_v12.json` 通过严格契约（`contracts.py validate`，不用 `--allow-overlap`）。
- 用 v12 初版其它层 + 你的 bass 层合成候选（`compose_score.py` 需加 `--allow-overlap` 因为其他层暂有 v11 重叠；这是 W1 阶段权宜，最终集成时其他层会清干净）→ 渲染 mp3 → 跑 `audit_score.py --name a_bass_v12 ...`：
  - `harmony.mean_cos_nonempty_beats` 相对 v11 的 0.701 提升；**目标 ≥0.75**。若仅改 bass 数学上达不到，要给出你测到的上限、剩余 gap 归因（哪些段/拍、缺什么伴奏音级/音区），以及给 Agent C 的逐拍和弦/伴奏修正建议（写入 `facts/chords_v12.json` 的 evidence 和报告）。
  - 当前 v11 PASS 项不退化：bass weak（7.9%）、redundancy、section RMS 0/7、worst window、loudness/onset 不显著变差（允许 ±0.3 dB / ±0.02 相关）。
  - 低音–根音冲突数（你的定义）目标 0，报告给出算例。
- 至少 3 个听校时间戳（原曲时间 = `0.48332 + slot*0.21506` 秒 + 小节/拍 + 你期望听到的根音/低音）。

## 交付物

- `facts/grid.json`、`facts/chords_v12.json`、`facts/arrangement_facts.json`、`facts/activity_map.json`
- `scripts/flow/harmony_bass.py`（可重跑）
- `layers/harmony_bass_v12.json`
- `agents/harmony_bass/report.md` + `result.json`（字段见 README §4）
- 在你的分支 commit（不加 Co-Authored-By）；最终回复给 commit hash、关键指标 before/after、风险/未解决。
