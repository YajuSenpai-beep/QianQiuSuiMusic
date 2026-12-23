# 千秋岁 · E 段 Hook 多轨制作样品（bars 51–59）

> 这次不是 MuseScore 总谱回放，也不是纯手搓波形，而是按 **DAW 多轨工程 / full cover / 时间轴展示** 做的 9 小节样品：
> 多轨 MIDI 编排 → 真实采样音源（MuseScore_General.sf3）分轨渲染 → 多轨混音 → 同一份 MIDI/工程导出五线谱与时间轴展示视频。
> 原曲只用于分析（和弦/旋律/响度/频带）与对齐对比，没有复制原曲音频。

## 试听/查看文件（都在 `out/`）

| 文件 | 内容 |
|---|---|
| `hook_E_cover.mp3` / `.wav` | **主听**：E 段 bars 51–59（23.23s）多轨制作混音 |
| `hook_E_original.wav` | 原曲对应片段（132.100s 起 23.23s）A/B 参考 |
| `hook_E_timeline.mp4` | **时间轴工程展示视频**（1280×720，多轨/播放头/波形/电平，带成品音轨） |
| `hook_E_timeline_preview.png` | 时间轴视频预览帧 |
| `hook_E_五线谱.pdf` | 同一编配的**五线谱**（3 页，7 声部，bars 51–59） |
| `hook_E_五线谱.musicxml` | 可编辑 MusicXML |
| `hook_E_project.mid` | 多轨 MIDI 工程（可在 DAW 打开） |
| `stems/*.wav` | 7 条分轨（lead/bass/drums/guitar/strings/piano/pad） |
| `project.json` | 工程事件数据（音轨、音符、音色、时间） |

## 工程结构（7 轨，全部是同一份编配）

| 轨道 | 音源 (SF3) | 内容 |
|---|---|---|
| Lead Synth | GM 81 Saw Lead | v12 主旋律 bars 51–59 + 高八度叠层；侧链/延迟/混响 |
| Synth Bass | GM 38 Synth Bass 1 + sub sine 层 | 逐拍和弦根音八分音型 |
| Drums (SF3 Kit) | Standard Kit (bank 128) | v12 鼓层事件 162 击（kick/snare/hat/ride/crash） |
| Distortion Guitar | GM 30 Distortion Guitar | 逐拍和弦 root+fifth+octave 八分扫弦（324 音） |
| Strings | GM 48 Strings Fast | 逐拍三声部长音（108 音） |
| Piano | GM 0 Grand Piano | 分解和弦八分音型（144 音） |
| Warm Pad | GM 89 Warm Pad | 逐拍和弦长垫（116 音） |

混音：kick 侧链（bass/pad/strings/piano/guitar/lead）、hall/room 卷积混响、lead ping-pong delay、总线饱和、按原曲 E 段做粗粒度 fader automation、5 频带 70% 校正、RMS 对齐、M/S 立体声展宽（120 Hz 以下保持单声道）、look-ahead limiter。

## 与原曲 E 段（bars 51–59，原曲 132.100s 起 23.226s）的对比

| 指标 | 原曲 | 本样张 |
|---|---|---|
| RMS (dBFS) | −12.1 | **−12.1** |
| 5 频带差 low/lowmid/mid/high/air (dB) | 0 | **+0.4 / −0.4 / −0.5 / −0.0 / −0.3** |
| 0.5s 响度包络相关 | — | **.943** |
| onset 包络相关 | — | **.706** |
| 整段 chroma 余弦 | — | **.862** |
| 立体声 corr / side-mid | .501 / .332 | **.464 / .366** |
| 谱质心 / 平坦度 | 504 Hz / .0018 | 491 Hz / .0005 |

## 生成方式（可复现）

```bash
# 1) 多轨 SF3 渲染 + 混音（D:\Python）
D:/Python/python.exe 13_制作重建/hook_E/build_hook_audio.py
# 2) 同一工程导出五线谱（MusicXML/PDF）与 MIDI（D:\MinerU\venv）
D:/MinerU/venv/Scripts/python.exe 13_制作重建/hook_E/build_hook_sheet.py
# 3) 时间轴展示视频（D:\Python）
D:/Python/python.exe 13_制作重建/hook_E/render_timeline.py
```
依赖：`D:/transcribe_work/soundfonts/MuseScore_General.sf3`（39 MB，MuseScore 官方通用音源）；`13_制作重建/vendor/tinysoundfont` 为 Python 3.9 兼容的本地副本（改了两行 typing/移除未用的 sequencer 导入，未改系统 site-packages）；MuseScore 4 CLI 用于 PDF。

## 这一版仍然的局限（要诚实看）

1. 音源仍是 General MIDI 音色库（MuseScore_General.sf3），不是 B 站 full cover 常用的商业采样/合成器 VST（Serum/Kontakt/真实吉他 amp sim/鼓采样）；比手搓波形和 MS Basic 好，但合成器/失真吉他的质感仍只是“像”而不是同级制作。
2. 音符来源仍是 v12 主旋律/鼓 + `facts/chords_v12.json`（仍可能有个别八度/和弦/旋律错误）；不是人工精修谱。
3. 节奏全部量化到 12/8 八分网格，没有真人演奏的微时值/人性化（仅靠力度与音色分层）。
4. 我无法听，混音平衡/音色选择是按指标和经验做的；需要你听完指出“哪条轨最假/哪里不像”。
5. 这是 **E 段 9 小节样品**，不是全曲；方向确认后再决定扩全曲/换音源。

## 建议试听顺序

1. `hook_E_cover.mp3` 单独听 → 能不能认出是千秋岁、哪里最出戏；
2. 对照 `hook_E_original.wav` 听同一段；
3. 看 `hook_E_timeline.mp4` / `hook_E_五线谱.pdf` 检查工程展示与谱面形态是否符合你要的“工程时间轴播放/五线谱”参考；
4. 如需单轨排查：`out/stems/` 7 条分轨可单独播放（lead/bass/drums/guitar/strings/piano/pad）。
