# v12 候选对比模板（Agent E 提供；集成者/任意层候选复用）

> 原则：**同口径**对比 v11 基线；Notation 看音符，Production 看混音，两者不互相替代；银标 F1 不是真值，必须同时看 `trusted` 子集与 review 清单。

## 1. 一键命令（在 worktree 根目录运行）

```bash
# 1) 契约 + 结构 + 全量审计 + 基线门禁 delta + 回归测试（写入临时/实验目录，勿覆盖正式 audits）
D:\Python\python.exe 10_总谱工程/scripts/flow/run_gates.py \
  --xml 10_总谱工程/千秋岁_总谱_v12.musicxml --name v12_candidate \
  --render 10_总谱工程/renders/千秋岁_总谱_v12.mp3 \
  --stems-dir 10_总谱工程/renders/parts_v12 \
  --layers layers --version v12 \
  --baseline 10_总谱工程/audits/v11_audit.json \
  --out-dir 10_总谱工程/audits/experiments \
  --regression-test 10_总谱工程/scripts/flow/test_audit_checks.py \
  --regression-test 10_总谱工程/scripts/flow/test_audit_gate_v2.py \
  --regression-test 10_总谱工程/scripts/flow/test_run_gates.py \
  --regression-test 10_总谱工程/scripts/flow/test_eval_golden.py
# 说明：v11 基线含 1 个既有 FAIL（分段频带）；本地实验可加 --allow-baseline-fails，v12 验收目标 0 FAIL。

# 2) 银标 F1 + 与 v11 基线 delta（同一 golden/、同一参数）
D:\Python\python.exe 10_总谱工程/scripts/flow/eval_golden.py \
  --xml 10_总谱工程/千秋岁_总谱_v12.musicxml --golden-dir golden --label all \
  --name v12_candidate --baseline agents/eval/v11_baseline_score.json \
  --out-json agents/eval/v12_candidate_score.json --out-md agents/eval/v12_candidate_silver_f1.md

# 3) 对抗/负对照（可选，若改了音符层需重跑）
D:\Python\python.exe 10_总谱工程/scripts/flow/run_adversarial.py \
  --xml 10_总谱工程/千秋岁_总谱_v12.musicxml --render 10_总谱工程/renders/千秋岁_总谱_v12.mp3 \
  --name adversarial_v12 --work-dir <临时目录> --out-dir agents/eval --report-md agents/eval/adversarial_v12_report.md

# 4) 全部测试
D:\Python\python.exe 10_总谱工程/scripts/flow/test_audit_checks.py      # 26
D:\Python\python.exe 10_总谱工程/scripts/flow/test_audit_gate_v2.py    # 24
D:\Python\python.exe 10_总谱工程/scripts/flow/test_run_gates.py        # 10
D:\Python\python.exe 10_总谱工程/scripts/flow/test_eval_golden.py      # 8
```

## 2. 需要填写的对比表

### 2.1 门禁 delta（来自 `<name>_gates.json`）

| 项 | v11 基线 | v12 候选 | Δ/状态 |
|---|---|---|---|
| PASS / WARN / FAIL 数（原 19 项） | 16 / 2 / 1 | | |
| 回归门禁（regressions） | — | | 必须为 0 |
| 新 FAIL（new_fails_vs_baseline） | — | | 必须为 0 |
| 既有 FAIL 是否保留（分段频带） | 1 | | v12 目标 0 |
| 和声逐拍余弦（非空拍） | 0.701 | | 目标 ≥0.75 |
| 分段频带不合格段数 | 3 | | 目标 0 |
| 主旋律 top1 / 叠奏 / 空小节 / ≥9 大跳 | 69.4% / 0% / 2 / 14 | | 不退化；大跳 ≤10 |
| 弱证据 rel<0.25 | 13.4% | | ≤15% |
| 冗余 p90 / P×G | 12.0 / 0 | | 不变坏 |
| 分段 RMS 不合格 / 最差窗口 MAE | 0 / 2.79 dB | | 最差 ≤4 dB |
| 响度包络 / onset / 立体声 corr_LR | 0.95 / 0.791 / 0.761 | | 生产轨另评 |
| 新诊断门禁：鼓分段落活跃槽密度 | PASS | | 不退化/不删鼓段 |

### 2.2 银标 F1 delta（来自 `eval_golden.py --baseline`）

| 段 | 指标 | v11 | v12 | Δ |
|---|---|---|---|---|
| A | 主旋律 F1（exact / 同音级） | 0.157 / 0.383 | | |
| A | Bass F1（exact / 同音级） | 0.138 / 0.414 | | |
| A | 和弦根音 Acc / 性质 Acc | 1.000 / 0.313 | | |
| A | 鼓 key-slot F1 | 0.946 | | |
| E | 主旋律 F1（exact / 同音级） | 0.225 / 0.375 | | |
| E | Bass F1（exact / 同音级） | 0.673 / 0.712 | | |
| E | 和弦根音 Acc / 性质 Acc | 0.875 / 0.594 | | |
| E | 鼓 key-slot F1 | 0.829 | | |
| 合计 | 主旋律 / Bass / 根音 / 鼓 | .185 / .556 / .938 / .879 | | |

另填 `trusted` 子集（review=false & conf≥0.5）同名表，确认改善不是由争议标签驱动。

## 3. 验收裁定规则（建议）

1. 任一原 19 项门禁状态从 PASS 退化到 WARN/FAIL → **拒绝**（允许 ±0.3 dB / ±0.02 数值抖动但状态不得变差；`run_gates` 已把 regression 作为阻塞 exit 2）。
2. 主旋律/和声改动必须同时给出 Notation + 银标 F1 双向变化，且说明哪些变化落在 review 子集；若 F1 下降但声称更准，必须在听校点给出原曲时间与理由。
3. 只改混音/力度（Production）不得声称 Notation/F1 改善；只改音符不得用 Production 指标背书。
4. 所有新增/修改音需要 source/confidence/evidence；低置信列 reports。
5. 阈值/口径任何变更 → 写 `audits/audit_changelog.md` 并重跑 v8/v9/v10/v11 对照，否则拒收。
