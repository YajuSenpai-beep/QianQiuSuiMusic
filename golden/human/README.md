# 人工金标覆盖（golden/human/）

- 本目录中的 `*.json`（`label: "human"`）**优先于** `golden/silver/*.json`。
- `template.json` 是空模板，加载时会被忽略；请复制为例如 `A_bars09-16.json` / `E_bars52-59.json` 再填。
- 覆盖粒度：**按小节 × 分量**。
  - 若人工文件在 `targets.melody.notes` 中给出某小节的条目（`bar` 字段），则该小节的银标 melody 条目全部被人工条目替换；
  - 未给出条目、且未列入 `replace_bars` 的小节继续沿用银标；
  - `replace_bars: [10, 11]` 可显式清空这些小节该分量的银标（例如“这些小节确实没有主旋律”）。
  - `chords` / `drums` 同理（drums 用 `hits` 平铺条目或 `slots` 键位集合；`slots` 会展开成 hits）。
- 人工条目字段与银标相同（`golden/schema.json`），`label` 填 `"human"`，`source` 建议填 `"human_listening"`，`confidence` 可填 0.8–1.0。`midi`（旋律/贝斯）、`drum_key`（鼓）、`root_pc`/`quality`（和弦）必填。
- 试听时请用「原曲时间」：`t = 0.48332 + slot × 0.21506`（秒）。常见拍对应槽：`slot = bar*12 + (beat_in_bar-1)*3`。
- 填完后跑评测（`--label all` 会用人工覆盖银标；`--label human` 只看人工条目）：

```
D:\Python\python.exe 10_总谱工程/scripts/flow/eval_golden.py \
  --xml 10_总谱工程/千秋岁_总谱_v12.musicxml --golden-dir golden --label all \
  --name v12 --out-json agents/eval/v12_score.json --out-md agents/eval/v12_silver_f1.md
```
