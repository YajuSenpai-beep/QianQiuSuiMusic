"""
MusicGen Melody Conditioning: original audio -> orchestral generation
facebook/musicgen-melody model - follows input melody, generates in target style
"""
import os
# Fix Windows symlink issue - force copy mode for HF cache
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

import torch
import soundfile as sf
import numpy as np
from transformers import AutoProcessor, MusicgenMelodyForConditionalGeneration

MODEL_NAME = "facebook/musicgen-melody"
FLAC = r"C:\Users\didhf\Desktop\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
OUT = r"C:\Users\didhf\Desktop\musicgen_orchestral.wav"

print("Loading model... (downloading ~2GB, one time only)")
processor = AutoProcessor.from_pretrained(MODEL_NAME)
model = MusicgenMelodyForConditionalGeneration.from_pretrained(MODEL_NAME)
model = model.to("cpu")

print("Loading audio as melody reference...")
audio, sr = sf.read(FLAC)
if audio.ndim > 1:
    audio = np.mean(audio, axis=1)

# Resample to model's expected sample rate (32000)
target_sr = 32000
if sr != target_sr:
    import librosa
    audio = librosa.resample(audio, orig_sr=sr, target_sr=target_sr)
    sr = target_sr

# Model max input ~30 seconds
MAX_INPUT = 30 * sr
if len(audio) > MAX_INPUT:
    print(f"Warning: input is {len(audio)/sr:.0f}s, using first 30s for melody conditioning")
    audio = audio[:MAX_INPUT]

duration_sec = len(audio) / sr

# Orchestral style prompts (try different ones)
prompts = [
    "epic cinematic orchestral film score with sweeping strings, powerful brass, and dramatic percussion",
    "symphonic orchestra with delicate woodwinds, warm strings, and majestic brass fanfare",
    "orchestral arrangement in D minor, Chinese folk influence, strings and bamboo flute"
]

for i, prompt in enumerate(prompts):
    print(f"\n{'='*50}")
    print(f"Generation {i+1}: {prompt[:60]}...")
    print(f"Melody reference: {duration_sec:.0f}s")
    print(f"CPU mode - this will take 10-20 min per generation...")

    inputs = processor(
        audio=audio,
        sampling_rate=sr,
        text=[prompt],
        padding=True,
        return_tensors="pt",
    ).to("cpu")

    with torch.no_grad():
        generation = model.generate(
            **inputs,
            do_sample=True,
            guidance_scale=3.0,
            max_new_tokens=500,  # ~30 seconds of audio
        )

    output = generation[0].cpu().numpy()

    out_file = OUT.replace(".wav", f"_v{i+1}.wav")
    sf.write(out_file, output.T, sr)
    print(f"Saved: {out_file}")

print("\nDone! All outputs at: C:\\Users\\didhf\\Desktop\\")
print("Listen and see which orchestral version sounds best.")
