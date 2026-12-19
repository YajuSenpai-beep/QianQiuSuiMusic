"""
basic-pitch AI transcription
"""
import sys, os
sys.path.insert(0, r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编\.venv\Lib\site-packages")

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

from basic_pitch.inference import predict_and_save, Model
from basic_pitch import ICASSP_2022_MODEL_PATH
import pathlib

FLAC = r"C:\Users\didhf\Desktop\塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"
OUT = r"C:\Users\didhf\Desktop\千秋岁_管弦乐改编"

print("Loading basic-pitch model...")
model = Model(ICASSP_2022_MODEL_PATH)

print(f"Transcribing: 千秋岁 (3:04, D minor, 141 BPM)")
print("This will take 2-3 minutes...")

predict_and_save(
    [pathlib.Path(FLAC)],      # audio_path_list
    pathlib.Path(OUT),         # output_dir
    True,                      # save_midi
    False,                     # sonify_midi
    False,                     # save_model_outputs
    False,                     # save_note_events
    model,                     # model
    0.5,                       # onset_threshold
    0.3,                       # frame_threshold
    58,                        # minimum_note_length (ms)
    None,                      # minimum_frequency
    None,                      # maximum_frequency
    False,                     # multiple_pitch_bends
    True,                      # melodia_trick
    None,                      # debug_file
    44100,                     # sonification_samplerate
    141,                       # midi_tempo
)

print(f"\nDone! MIDI: {OUT}/千秋岁_basic_pitch.mid")
