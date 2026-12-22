# facts/ — 事实层产物（Agent A 主写，只读给其他层）

| 文件 | 内容 |
|---|---|
| `grid.json` | S0 网格/局部 BPM/细分验证 |
| `chords_v12.json` | 288 拍 ChordFact（root_pc/quality/confidence/evidence/flags） |
| `arrangement_facts.json` | 逐段编排事实（声部/原曲 stem 活动、节奏型、密度、音区） |
| `activity_map.json` | 逐小节声部活动图（供 Agent C 伴奏配平） |

契约见 `10_总谱工程/scripts/flow/contracts.py`（ChordFact）。其他 agent 只读，不要覆盖。
