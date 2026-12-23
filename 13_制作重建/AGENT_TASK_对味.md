# 新 Agent 任务：让成品「听第一遍就对味」

> 这是给 compact 后新开的 agent 的任务入口。目标不是再刷指标，而是解决用户反复指出的核心问题：**听感不对味**。
> 工作区建议：新建 worktree `../worktrees/agent-taste`，分支 `agent/taste`（基于当前 main），不要改正式 v12 谱面层；实验放 `13_制作重建/` 或 `14_对味实验/`，音频/视频产物可忽略。

## 0. 已知事实与用户反馈（必须读）

1. **v12 总谱**（`10_总谱工程/千秋岁_总谱_v12.musicxml`）审计 PASS 19/WARN 1/FAIL 0，但用户听后反馈：“只是从原来的方向上进一步填充了，并没有质变”。原因是 MuseScore GM 回放 + 模型候选填充（开头 0–15s v12 有 145 个伴奏音，而原曲模型共识只有 4 个持续和弦音 + 1 lead + G1 bass + 几个鼓点）。
2. **16s 纯合成样张**（`13_制作重建/out/intro15_prod.*`）用户听后反馈“连听着是不是像都很难说”——失败案例，不要沿用其音色/做法。
3. 用户目标形态：**B 站 full cover / 音MAD 制作展示工程风格**——DAW/多轨编曲、时间轴播放录屏素材、最好同时有五线谱。用户说“这个样本我连听着是不是像都很难说”（针对上面的 16s 合成样张）。
4. **当前最新样品（E 段 bars 51–59，9 小节）**：`13_制作重建/hook_E/`，见其 `README.md`：
   - `build_hook_audio.py`：用 `MuseScore_General.sf3`（真实采样 SF3，非 MS Basic、非手搓波形）分 7 轨渲染（Lead Synth GM81、Synth Bass GM38+sub、Drums GM Standard Kit、Distortion Guitar GM30、Strings GM48、Piano GM0、Warm Pad GM89），多轨混音（侧链/混响/delay/自动化/EQ/展宽/限幅）。
   - `build_hook_sheet.py`：同一份 `project.json` 导出五线谱 MusicXML/PDF + MIDI。
   - `render_timeline.py`：生成 DAW 风格多轨时间轴展示视频 `hook_E_timeline.mp4`。
   - 对比原曲 E 段：RMS −12.1 vs −12.1；5 频带差 +0.4/−0.4/−0.5/−0.0/−0.3 dB；响度包络 .943；onset .706；chroma .862；立体声 corr .464 / side-mid .366（原 .501/.332）；质心 491 vs 504 Hz。
   - **用户尚未听这一版**；下一步先让用户听它，拿到“哪里不对味”的具体反馈。
5. 用户偏好：保留原始乐器类型（总谱语境）；不要在 git 提交中加 AI Co-Authored-By；评测指标不能代替听感；助手听不到音频，必须用 A/B 和用户反馈闭环。
6. 当前可用音源：`E:/musescore4/sound/MS Basic.sf3`（差）、`D:/transcribe_work/soundfonts/MuseScore_General.sf3`（39MB，已下载）；`13_制作重建/vendor/tinysoundfont`（Python3.9 兼容本地副本）；MuseScore 4 CLI `E:/musescore4/bin/MuseScore4.exe`；D:\Python 有 librosa/soundfile/numpy/scipy/cv2/imageio_ffmpeg/PIL（可生成视频）；D:\MinerU\venv + D:\transcribe_work\pkgs 有 music21/pretty_midi；网络：Tsinghua PyPI 镜像可用，ftp.osuosl.org 可用，GitHub 直连失败。

## 1. 要回答的核心问题

**为什么我们的 full cover/总谱听第一遍就不对味，而 B 站 full cover/音MAD 工程听感成立？怎样做出“听第一遍就觉得对味”的版本？**

需要系统化拆解（不要只再跑一遍合成）：
- **音符层是否正确/可识别**：E 段主旋律/和弦/低音到底对不对？现有 v12 旋律是 CQT 中音区 top1 + 模型 Viterbi；E 段银标 review 显示八度冲突（G4/G5、D4/D5），midi07 高八度版本与 v12 完全不同。需要更可靠地抽取/确认 hook 的主旋律与和弦（可用更好的源分离/音高跟踪/模型；检查可否 pip 安装 demucs/torchcrepe/crepe 等；也可用 demucs stems + pyin，或人耳问题清单让用户确认）。**先确认 1 个所有人都能哼出的旋律句**。
- **编配/织体**：B 站 full cover 常见做法是主旋律突出、和弦/低音/鼓干净、不塞满；我们 E 段现在 7 轨是否过密/过假？是否应该少轨、突出 lead、使用更像原曲的乐器组合（电子 synth + 失真吉他 + 鼓）；比较不同编配（极简 4 轨 vs 全 7 轨）。
- **音色/音源**：MuseScore_General.sf3 的合成器/失真吉他/鼓质感仍偏 GM；能否获取/安装更好的免费音色（SoundFont/VST/采样库：如 GeneralUser GS、FluidR3、免费合成器/鼓采样；注意网络只有部分站点可达）；或对 SF3 做音色设计（分层、失真、压缩、EQ）；或对鼓/吉他用分层采样/合成增强。给出 A/B 试听文件。
- **混音/制作**：rock/electronic full cover 的平衡（kick/sub、失真吉他、lead 音量与宽度、压缩/饱和/混响深度）、响度曲线；不要为了让自动指标过线而把音符/混音扭曲到“平/糊”。
- **展示形态**：时间轴工程视频/五线谱是否达到参考；是否还需要 DAW 工程文件（至少 MIDI + 分轨 + project.json；或生成常见 DAW 可导入的工程）。

## 2. 建议实验（并行/分阶段，每步产出可试听文件）

1. **参考研究**（不需找《千秋岁》具体 cover；用户指的是音MAD/full cover 制作展示的通用形态）：收集/分析 2–4 个 B 站高播放 full cover/音MAD 制作展示视频的编排结构（若无法下载视频音频，就研究其简介/曲目特征/常见 DAW 工作流），总结“对味”的 checklist：lead 音量/音色、鼓组、低频、并行压缩、混响、时长、响度、是否简化。
2. **旋律/和弦置信度修复**：针对 E 段（或用户最熟悉的 8–15s hook），用至少 2 种独立方法（原曲 CQT/chroma、stem pyin、现有模型、旧 07 版本、v12）对比，列出冲突音；给出“保守主旋律候选 A/B”和和弦候选；让用户用 5–10 秒判断哪个对。
3. **音源升级实验**：尝试获取更好免费 SF2/SF3/VST/采样（先测网络/许可/可调用性），对比 `MuseScore_General.sf3` 与更好的音源在 lead/guitar/drums/bass 上的渲染；若无法获得 VST，可尝试对 SF3 分层叠加/处理（例如 SF3 Distortion Guitar + 合成器/808 层、采样鼓）。输出至少 2 版同一 MIDI 的 A/B。
4. **编配密度实验**：同一旋律/和弦，做 3 版：极简（lead+chords+bass+drums）、标准 full cover、当前 7 轨；让用户选“第一耳最像”的版本。
5. **制作/混音实验**：只改混音参数/分层，不盯 5 频带硬匹配；尝试让主旋律突出、低频紧实、鼓 punch、空间自然；对比当前 `hook_E_cover.mp3`。
6. **交付**：最佳样张（15–30s）的 mp3/wav + 时间轴视频 + 五线谱片段 + MIDI/工程 + README；报告里明确“哪些假设已验证/哪些还需用户听”。

## 3. 验收标准（用户口述为准）

- 用户听完第一遍能说出“像《千秋岁》/对味”（而非“像填出来的/听不出是什么”）。
- 同一编配同时有可听音频 + 五线谱（PDF/MusicXML）+ 多轨时间轴展示（mp4 或 DAW 工程）。
- 不牺牲已有 v12 正式总谱（v12 作为 playable score 保留；新实验不破坏 `layers/*_v12.json`、v12 audits）。
- 报告诚实：说明用了什么音源/是否 GM、哪些音/和弦不确定、哪些需用户裁决；不要只报指标，要附听校时间点。

## 4. 交付物

- `13_制作重建/` 或新目录下的可重跑脚本 + 样张 + A/B 文件 + `report.md`/`result.json`；
- 对 `HANDOFF.md` 的简短更新（可直接写 `agents/taste/` 或 `13_制作重建/`）；
- 最终回复给主会话：关键发现、用户需试听的文件/时间点、建议下一步。
