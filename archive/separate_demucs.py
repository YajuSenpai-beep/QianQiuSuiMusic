"""
使用 demucs htdemucs 模型进行音源分离，用 soundfile 保存绕过 torchcodec 问题
"""
import numpy as np
import soundfile as sf
import torch
import sys
import os

FLAC_PATH = r"C:\Users\didhf\Desktop\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
OUT_DIR = r"C:\Users\didhf\Desktop\MunkresTopology\.github\separated\htdemucs"

print("加载 demucs 模型...")
from demucs import pretrained
from demucs.apply import apply_model

model = pretrained.get_model('htdemucs')
model.eval()

if torch.cuda.is_available():
    model.cuda()
    print("使用 GPU 加速")

print("加载音频...")
wav, sr = sf.read(FLAC_PATH, dtype='float32')
# demucs expects [batch, channels, samples]
if wav.ndim == 1:
    wav = np.stack([wav, wav], axis=0)
else:
    wav = wav.T  # [channels, samples]

x = torch.from_numpy(wav).unsqueeze(0)  # [1, channels, samples]
print(f"音频形状: {x.shape}, 采样率: {sr}")

# Resample to 44100 if needed (demucs works at 44100)
if sr != 44100:
    print(f"重采样 {sr} -> 44100...")
    from torchaudio.functional import resample
    x = resample(x, sr, 44100)
    sr = 44100

print("执行音源分离 (这需要几分钟)...")
device = 'cuda' if torch.cuda.is_available() else 'cpu'
with torch.no_grad():
    sources = apply_model(model, x, device=device, shifts=1, split=True, overlap=0.25)

# sources shape: [1, 4, channels, samples]
sources = sources[0]  # remove batch dim
print(f"分离完成，sources shape: {sources.shape}")

# demucs htdemucs output: drums, bass, other, vocals
stem_names = ['drums', 'bass', 'other', 'vocals']

os.makedirs(OUT_DIR, exist_ok=True)
track_name = os.path.splitext(os.path.basename(FLAC_PATH))[0]

for i, name in enumerate(stem_names):
    stem = sources[i].cpu().numpy().T  # [samples, channels]
    output_path = os.path.join(OUT_DIR, f"{track_name}_{name}.wav")
    sf.write(output_path, stem, sr)
    print(f"  保存: {name} -> {output_path} ({len(stem)/sr:.1f}s)")

print("\n✅ 音源分离完成!")
print(f"输出目录: {OUT_DIR}")
