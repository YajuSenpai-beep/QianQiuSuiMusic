"""
Pipeline: FLAC -> demucs stems -> basic-pitch per stem -> MIDI per stem
Uses only established libraries: demucs v4 + basic-pitch (Spotify)
"""
import subprocess, sys, os, json

VENV_PYTHON = r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\.venv\Scripts\python.exe"
FLAC = r"C:\Users\didhf\Desktop\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
OUT = r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编"

def run(cmd, desc=""):
    print(f"\n{'='*50}")
    print(f">>> {desc}")
    print(f">>> {cmd}")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=OUT, timeout=600)
    if result.stdout:
        # Filter emoji lines that break on Windows
        for line in result.stdout.split('\n'):
            try: line.encode('gbk'); print(line)
            except: pass
    if result.stderr:
        last = result.stderr.strip().split('\n')[-1]
        print(f"[stderr] {last}")
    print(f"Exit: {result.returncode}")
    return result.returncode == 0

# Step 1: Demucs source separation (verified tool)
step1_cmd = f'"{VENV_PYTHON}" -m demucs -o "{OUT}" "{FLAC}"'
code = '"""'
script = f'''
{code}
import sys, os
sys.path.insert(0, r"{OUT}\\.venv\\Lib\\site-packages")
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.chdir(r"{OUT}")

import torch
import numpy as np
import soundfile as sf
from pathlib import Path
from demucs import pretrained
from demucs.apply import apply_model
from basic_pitch.inference import predict_and_save, Model
from basic_pitch import ICASSP_2022_MODEL_PATH

DEMUCS_OUT = r"{OUT}\\separated\\htdemucs"
TRACK = "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁"
FLAC_FILE = r"{FLAC}"

# ===== STEP 1: DEMUCS SEPARATION =====
print("STEP 1: Demucs source separation")
model = pretrained.get_model('htdemucs')
wav, sr = sf.read(FLAC_FILE)
if wav.ndim == 1: wav = np.stack([wav, wav], axis=0)
else: wav = wav.T
x = torch.from_numpy(wav).float().unsqueeze(0)

if sr != 44100:
    from torchaudio.functional import resample
    x = resample(x, sr, 44100)
    sr = 44100

with torch.no_grad():
    sources = apply_model(model, x, device='cpu', shifts=1, split=True, overlap=0.25)

stem_names = ['drums', 'bass', 'other', 'vocals']
sources = sources[0]
Path(DEMUCS_OUT).mkdir(parents=True, exist_ok=True)

stems = {{}}
for i, name in enumerate(stem_names):
    stem = sources[i].cpu().numpy().T
    path = os.path.join(DEMUCS_OUT, f"{{TRACK}}_{{name}}.wav")
    sf.write(path, stem, sr)
    stems[name] = path
    rms = float(np.sqrt(np.mean(stem**2)))
    print(f"  {{name}}: RMS={{rms:.4f}}, saved to {{path}}")

# ===== STEP 2: BASIC-PITCH PER STEM =====
print("\\nSTEP 2: basic-pitch transcription per stem")
bp_model = Model(ICASSP_2022_MODEL_PATH)
bpo = Path(r"{OUT}") / "midi"

for stem_name, stem_path in stems.items():
    print(f"\\n  Transcribing {{stem_name}}...")
    predict_and_save(
        [Path(stem_path)], bpo,
        True, False, False, False,
        bp_model, 0.5, 0.3, 77, None, None,
        False, True, None, 44100, 141
    )
    print(f"  Done: {{stem_name}}")

# ===== VERIFY =====
print("\\n" + "="*50)
print("VERIFICATION")
for stem_name in stem_names:
    midi_path = bpo / f"{{TRACK}}_{{stem_name}}_basic_pitch.mid"
    if midi_path.exists():
        import pretty_midi
        m = pretty_midi.PrettyMIDI(str(midi_path))
        notes = sum(len(i.notes) for i in m.instruments)
        size = midi_path.stat().st_size
        print(f"  {{stem_name}}: {{notes:4d}} notes, {{size:6d}} bytes")
    else:
        print(f"  {{stem_name}}: MISSING!")
print("DONE")
{code}
'''

script_path = os.path.join(OUT, "pipeline.py")
with open(script_path, "w", encoding="utf-8") as f:
    f.write(script)

print(f"Script written to: {script_path}")
run(f'"{VENV_PYTHON}" "{script_path}"', "Running full pipeline...")
