"""
千秋岁 (Qiānqiū Suì) - 音频分析脚本
分析调性、速度、段落结构，为管弦乐改编做准备
"""
import numpy as np
import soundfile as sf
import librosa
import json

FLAC_PATH = r"C:\Users\didhf\Desktop\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"

print("=" * 60)
print("加载音频文件...")
y, sr = sf.read(FLAC_PATH, dtype='float32')
# Convert to mono for analysis
if y.ndim > 1:
    y_mono = np.mean(y, axis=1)
else:
    y_mono = y

duration = len(y_mono) / sr
print(f"采样率: {sr} Hz")
print(f"时长: {duration:.2f} 秒 ({int(duration // 60)}:{int(duration % 60):02d})")

# ============================================================
# 1. TEMPO DETECTION
# ============================================================
print("\n" + "=" * 60)
print("1. 速度检测 (Tempo Detection)")

# Use librosa's beat tracker - onset-based
onset_env = librosa.onset.onset_strength(y=y_mono, sr=sr)
tempo, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr)

# Dynamic tempo: check tempo variations across segments
hop_length = 512
tempo_dynamic = librosa.feature.tempo(
    onset_envelope=onset_env, sr=sr, hop_length=hop_length
)

print(f"全局 BPM: {tempo.item():.1f}")
print(f"BPM 范围: {np.min(tempo_dynamic):.1f} - {np.max(tempo_dynamic):.1f}")
print(f"检测到节拍数: {len(beats)}")
print(f"节拍位置 (前20个): {beats[:20].tolist()}")

# Time signature estimation
# Count beats in 4-bar chunks to guess time signature
beat_frames = librosa.frames_to_time(beats, sr=sr)
beat_intervals = np.diff(beat_frames)
print(f"平均节拍间隔: {np.mean(beat_intervals):.3f}s")

# ============================================================
# 2. KEY DETECTION
# ============================================================
print("\n" + "=" * 60)
print("2. 调性检测 (Key Detection)")

# Compute chroma using CQT (better for music with harmonics)
chroma = librosa.feature.chroma_cqt(y=y_mono, sr=sr, hop_length=hop_length)
chroma_mean = np.mean(chroma, axis=1)

# Krumhansl-Kessler key profiles
# Major keys
major_profile = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
# Minor keys
minor_profile = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

note_names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

def key_correlation(chroma_vec, profile):
    correlations = []
    for shift in range(12):
        rolled = np.roll(profile, shift)
        corr = np.corrcoef(chroma_vec, rolled)[0, 1]
        correlations.append(corr)
    return correlations

major_corrs = key_correlation(chroma_mean, major_profile)
minor_corrs = key_correlation(chroma_mean, minor_profile)

best_major = np.argmax(major_corrs)
best_minor = np.argmax(minor_corrs)

# Also try librosa's key estimator if available
try:
    # More robust: use tonnetz features
    tonnetz = librosa.feature.tonnetz(y=y_mono, sr=sr)
    # Estimate key from tonnetz centroid
    tonnetz_mean = np.mean(tonnetz, axis=1)
    print(f"Tonnetz 特征均值: {tonnetz_mean.tolist()}")
except Exception:
    pass

print(f"\n大调可能性排名:")
major_ranking = sorted(zip(note_names, major_corrs), key=lambda x: x[1], reverse=True)
for note, corr in major_ranking[:5]:
    print(f"  {note} 大调: {corr:.4f}")

print(f"\n小调可能性排名:")
minor_ranking = sorted(zip(note_names, minor_corrs), key=lambda x: x[1], reverse=True)
for note, corr in minor_ranking[:5]:
    print(f"  {note} 小调: {corr:.4f}")

# Check chroma distribution for modal keys
print(f"\n半音级分布 (chroma):")
for i, (note, val) in enumerate(sorted(zip(note_names, chroma_mean.tolist()), key=lambda x: x[1], reverse=True)):
    if i < 8:
        print(f"  {note}: {'█' * int(val * 50)} {val:.3f}")

# ============================================================
# 3. STRUCTURE ANALYSIS
# ============================================================
print("\n" + "=" * 60)
print("3. 段落结构分析 (Structure Analysis)")

# Compute MFCC for structure analysis
n_fft = 2048
mfcc = librosa.feature.mfcc(y=y_mono, sr=sr, n_mfcc=13, n_fft=n_fft, hop_length=hop_length)

# Self-similarity matrix
from librosa.segment import cross_similarity
ssm = cross_similarity(mfcc, mfcc, metric='cosine')

# Segment detection
try:
    # Laplacian segmentation
    from librosa.segment import agglomerative
    n_segments = 12  # initial guess
    bounds_frames = agglomerative(mfcc, n_segments)
    bounds_times = librosa.frames_to_time(bounds_frames, sr=sr, hop_length=hop_length)

    # Filter bounds too close together
    min_gap = 4.0  # minimum 4 seconds between segments
    filtered_bounds = [0.0]
    for t in bounds_times:
        if t - filtered_bounds[-1] >= min_gap:
            filtered_bounds.append(float(t))
    if filtered_bounds[-1] < duration - min_gap:
        filtered_bounds.append(duration)

    print(f"\n段落分界点:")
    for i in range(len(filtered_bounds) - 1):
        start = filtered_bounds[i]
        end = filtered_bounds[i + 1]
        seg_dur = end - start
        print(f"  段落 {i+1}: {start:.1f}s - {end:.1f}s (长度: {seg_dur:.1f}s)")
except Exception as e:
    print(f"段落检测出错: {e}")
    filtered_bounds = [0.0, duration]

# ============================================================
# 4. SPECTRAL CONTENT / INSTRUMENTATION HINTS
# ============================================================
print("\n" + "=" * 60)
print("4. 频谱特征 (用于判断配器)")

# Spectral centroid (brightness)
spec_centroid = librosa.feature.spectral_centroid(y=y_mono, sr=sr, n_fft=n_fft, hop_length=hop_length)[0]
print(f"频谱质心范围: {np.min(spec_centroid):.0f} - {np.max(spec_centroid):.0f} Hz")
print(f"频谱质心中位数: {np.median(spec_centroid):.0f} Hz")

# Spectral bandwidth
spec_bw = librosa.feature.spectral_bandwidth(y=y_mono, sr=sr, n_fft=n_fft, hop_length=hop_length)[0]
print(f"频谱带宽中位数: {np.median(spec_bw):.0f} Hz")

# RMS energy over time - helps identify dynamics
rms = librosa.feature.rms(y=y_mono, hop_length=hop_length)[0]
rms_db = librosa.amplitude_to_db(rms, ref=np.max)
print(f"动态范围: {np.max(rms_db) - np.min(rms_db):.1f} dB")

# Zero-crossing rate - helps distinguish percussive vs harmonic
zcr = librosa.feature.zero_crossing_rate(y_mono, hop_length=hop_length)[0]
print(f"过零率均值: {np.mean(zcr):.4f} (低=持续音, 高=打击/噪音)")

# Harmonic-percussive source separation for better analysis
y_harm, y_perc = librosa.effects.hpss(y_mono)
hp_ratio = np.sum(y_harm**2) / (np.sum(y_perc**2) + 1e-10)
print(f"和声/打击能量比: {hp_ratio:.1f} (>1=和声为主, <1=打击为主)")

# ============================================================
# 5. HARMONIC ANALYSIS PER SEGMENT
# ============================================================
print("\n" + "=" * 60)
print("5. 各段落和声特征")

for i in range(len(filtered_bounds) - 1):
    start = filtered_bounds[i]
    end = filtered_bounds[i + 1]
    start_sample = int(start * sr)
    end_sample = int(end * sr)

    seg = y_mono[start_sample:end_sample]
    if len(seg) < sr * 2:  # skip very short segments
        continue

    chroma_seg = librosa.feature.chroma_cqt(y=seg, sr=sr, hop_length=hop_length)
    chroma_seg_mean = np.mean(chroma_seg, axis=1)

    # Key per segment
    seg_major = key_correlation(chroma_seg_mean, major_profile)
    seg_minor = key_correlation(chroma_seg_mean, minor_profile)
    best_key = note_names[np.argmax(seg_major)]
    best_key_minor = note_names[np.argmax(seg_minor)]

    max_major_corr = np.max(seg_major)
    max_minor_corr = np.max(seg_minor)
    key_label = f"{best_key}大调" if max_major_corr > max_minor_corr else f"{best_key_minor}小调"

    # Energy
    seg_rms = np.sqrt(np.mean(seg**2))
    seg_rms_db = 20 * np.log10(seg_rms / np.max(np.abs(y_mono)) + 1e-10)

    # Brightness
    seg_centroid = np.mean(spec_centroid[int(start * sr / hop_length):int(end * sr / hop_length)])

    print(f"  段落 {i+1} ({start:.0f}s-{end:.0f}s): {key_label} | 响度: {seg_rms_db:.1f} dB | 亮度: {seg_centroid:.0f} Hz")

# ============================================================
# 6. SUMMARY & ORCHESTRATION SUGGESTIONS
# ============================================================
print("\n" + "=" * 60)
print("6. 管弦乐改编建议摘要")

print(f"""
原曲信息:
  曲名: 千秋岁
  来源: 辞岁行OST (明日方舟)
  时长: {int(duration // 60)}分{int(duration % 60)}秒
  音质: 48kHz / 24bit / 立体声

关键参数:
  速度: {tempo.item():.0f} BPM
  可能调性: {major_ranking[0][0]}大调 或 {minor_ranking[0][0]}小调
  段落数: {len(filtered_bounds)-1} 段
  和声/打击比: {hp_ratio:.1f}
  动态范围: {np.max(rms_db) - np.min(rms_db):.1f} dB

管弦乐改编建议:
  - 根据频谱分析判断原曲配器构成
  - 中式风格需保留民族乐器特色(二胡/笛子/古筝等音色)
  - 弦乐组适合承载原曲的旋律线
  - 木管组可补充色彩性段落
  - 铜管组用于高潮推进
  - 打击乐组保留原曲节奏骨架
""")

# Save analysis results for later steps
results = {
    "title": "千秋岁",
    "album": "辞岁行OST",
    "artist": "塞壬唱片-MSR/Erik Couttolenc/VISION SOUND/Vapestor",
    "duration_seconds": float(duration),
    "sample_rate": sr,
    "tempo_bpm": float(tempo.item()),
    "tempo_range": [float(np.min(tempo_dynamic)), float(np.max(tempo_dynamic))],
    "key_major_candidates": [(n, float(c)) for n, c in major_ranking],
    "key_minor_candidates": [(n, float(c)) for n, c in minor_ranking],
    "best_key": f"{major_ranking[0][0]}大调" if major_ranking[0][1] > minor_ranking[0][1] else f"{minor_ranking[0][0]}小调",
    "segments": filtered_bounds,
    "hp_ratio": float(hp_ratio),
    "dynamic_range_db": float(np.max(rms_db) - np.min(rms_db)),
    "beat_positions": beats.tolist(),
}

with open("analysis_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)

print("\n分析结果已保存到 analysis_results.json")
