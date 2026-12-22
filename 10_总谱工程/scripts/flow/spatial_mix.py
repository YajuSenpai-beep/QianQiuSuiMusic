"""S5 spatial mix (parameterized, v11+): mastered MuseScore mono sum as mid + stem-derived spatial side.

Approach (unchanged from spatial_mix_v11.py):
  mid  = (L+R)/2 of the mastered MuseScore full-score WAV (preserves loudness envelope / band balance /
         dynamics / no limiter distortion; mono sum of the output equals mid exactly unless the limiter acts)
  side = stem-derived spatial field: seat panning + synthetic stereo hall reverb sends from the
         7 isolated stems (MuseScore WAV renders are all 0-latency; the MuseScore mp3 latency +46 ms is
         compensated by prepending 46 ms of silence to the output so the timeline matches mp3 / original),
         scaled so the final side/mid energy ratio matches the original (0.389 -> L/R corr ~0.44).
  L = mid + side; R = mid - side; overall stereo RMS calibrated to the original stereo segment.
  look-ahead peak limiter (2 ms) keeps peaks <= 0.99 with a common L/R gain (stereo image preserved).
This is a production/mix stage only; the score is unchanged.

Usage (run from repo root or anywhere; paths may be absolute or relative to the worktree root):
  D:\\Python\\python.exe 10_总谱工程/scripts/flow/spatial_mix.py \\
      --version v12 --parts 10_总谱工程/renders/parts_v12 \\
      --full-wav 10_总谱工程/renders/千秋岁_总谱_v12_full.wav \\
      --out 10_总谱工程/renders/千秋岁_总谱_v12_空间化.wav \\
      --stats-out 10_总谱工程/audits/v12_spatial_mix.json

v11-compatible defaults: `--version v11` (or no --version) with no path overrides reproduces the
spatial_mix_v11.py configuration; spatial_mix_v11.py itself is left untouched.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve, butter, sosfilt
from scipy.ndimage import maximum_filter1d

ROOT = Path(__file__).resolve().parents[3]
SCORE_DIR = ROOT / "10_总谱工程"
ORIG = ROOT / "01_Source" / "塞壬唱片-MSR,Erik Couttolenc,VISION SOUND - 千秋岁.flac"

# name, pan(-1..1), gain, reverb send  (v11 default layout; same as spatial_mix_v11.py)
LAYOUT = [
    ("01_Lead",    -0.18, 1.00, 0.30),
    ("02_Strings", -0.55, 0.92, 0.45),
    ("03_Piano",   +0.28, 0.90, 0.35),
    ("04_Guitar",  +0.50, 0.85, 0.30),
    ("05_Banjo",   +0.38, 0.85, 0.40),
    ("06_Bass",     0.00, 0.95, 0.05),
    ("07_Drums",   +0.04, 0.95, 0.25),
]
TARGET_SIDE_MID = 0.389
MOCK_LAT = 0.046          # MuseScore mp3 latency (s); WAV renders are 0-latency
REV_GAIN = 0.35
REV_DECAY = 0.55
REV_LEN = 2.2
REV_BAND = (150.0, 6000.0)
REV_DIFFUSE = 0.30        # irR = (1-d)*irR + d*irL   (common energy -> realistic correlation)
SEED = 7
BAR0 = 0.0532 + 2 * 0.21506   # 0.48332 s, same as audit_score.py
DUR_SEG = 184.48              # original scored duration used for stereo RMS calibration (s)
LIMIT_CEIL = 0.99
LIMIT_LOOKAHEAD_MS = 2.0


def resolve(p):
    """Resolve a CLI path: absolute as-is, else relative to worktree root, then to score dir / cwd."""
    p = Path(p)
    if p.is_absolute():
        return p
    for base in (ROOT, SCORE_DIR, Path.cwd()):
        cand = base / p
        if cand.exists() or cand.parent.exists():
            return cand.resolve()
    return (ROOT / p).resolve()


def load_layout(pan_json=None, pan_scale=1.0, rev_scale=1.0, rev_gain=None,
                pan_overrides=None, rev_overrides=None):
    """Build layout list; optional global scales and per-stem overrides (name or prefix)."""
    layout = [list(row) for row in LAYOUT]
    if pan_json:
        custom = json.loads(Path(pan_json).read_text(encoding="utf-8"))
        # accept {"01_Lead": {"pan": .., "gain": .., "rev": ..}, ...} or list of [name, pan, gain, rev]
        if isinstance(custom, dict):
            for row in layout:
                if row[0] in custom:
                    c = custom[row[0]]
                    row[1] = float(c.get("pan", row[1]))
                    row[2] = float(c.get("gain", row[2]))
                    row[3] = float(c.get("rev", row[3]))
        else:
            layout = [[str(r[0]), float(r[1]), float(r[2]), float(r[3])] for r in custom]
    if pan_overrides:
        for k, v in pan_overrides.items():
            for row in layout:
                if row[0].startswith(k) or k in row[0]:
                    row[1] = float(v)
    if rev_overrides:
        for k, v in rev_overrides.items():
            for row in layout:
                if row[0].startswith(k) or k in row[0]:
                    row[3] = float(v)
    for row in layout:
        row[1] = max(-1.0, min(1.0, row[1] * pan_scale))
        row[3] = max(0.0, row[3] * rev_scale)
    if rev_gain is not None:
        rev_gain = float(rev_gain)
    return layout, rev_gain


def default_paths(version):
    renders = SCORE_DIR / "renders"
    return {
        "parts": renders / f"parts_{version}",
        "full_wav": renders / f"千秋岁_总谱_{version}_full.wav",
        "out": renders / f"千秋岁_总谱_{version}_空间化.wav",
        "stats_out": SCORE_DIR / "audits" / f"{version}_spatial_mix.json",
    }


def mono_rms_db(x):
    return float(20 * np.log10(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)) + 1e-9))


def stereo_stats(x, prefix=""):
    l, r = x[:, 0].astype(np.float64), x[:, 1].astype(np.float64)
    side_ = l - r; mid_ = l + r
    return {f"{prefix}corr_LR": round(float(np.corrcoef(l, r)[0, 1]), 3),
            f"{prefix}side_over_mid": round(float(np.sum(side_ ** 2) / (np.sum(mid_ ** 2) + 1e-12)), 3),
            f"{prefix}rms_dB_stereo": round(float(20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-9)), 2),
            f"{prefix}peak": round(float(np.abs(x).max()), 3)}


def run(args):
    dp = default_paths(args.version)
    parts = resolve(args.parts) if args.parts else dp["parts"]
    full_wav = resolve(args.full_wav) if args.full_wav else dp["full_wav"]
    out_wav = resolve(args.out) if args.out else dp["out"]
    stats_out = resolve(args.stats_out) if args.stats_out else dp["stats_out"]
    orig_path = resolve(args.orig) if args.orig else ORIG

    layout, rev_gain = load_layout(args.layout_json, args.pan_scale, args.rev_scale, args.rev_gain,
                                   args.pan, args.rev)
    if rev_gain is None:
        rev_gain = REV_GAIN
    target_side_mid = args.target_side_mid
    mock_lat = args.mp3_latency
    sr_expected = args.sr

    y_full, sr = sf.read(str(full_wav), always_2d=True, dtype="float32")
    y_full = y_full.astype(np.float64)
    if sr_expected and sr != sr_expected:
        raise SystemExit(f"sample rate mismatch: {full_wav} sr={sr}, expected {sr_expected}")
    n = len(y_full)
    mid = 0.5 * (y_full[:, 0] + y_full[:, 1])
    side0 = 0.5 * (y_full[:, 0] - y_full[:, 1])

    stems = {}
    for name, *_ in layout:
        p = parts / f"{name}.wav"
        if not p.exists():
            raise FileNotFoundError(f"missing stem: {p}")
        y, s = sf.read(str(p), always_2d=True, dtype="float32")
        assert s == sr, (p, s, sr)
        stems[name] = y.astype(np.float64)
    ns = min(len(v) for v in stems.values())
    # full wav and stems both have 0 MuseScore latency (mp3 has +46 ms); keep them aligned here,
    # then prepend 46 ms silence to the final output to match the mp3/original-aligned timeline.
    Ls = np.zeros(ns, np.float64); Rs = np.zeros(ns, np.float64)
    send = np.zeros(ns, np.float64)
    for name, pan, gain, rev in layout:
        y = stems[name][:ns]
        ang = (pan + 1.0) * np.pi / 4.0
        gl = np.sqrt(2.0) * np.cos(ang); gr = np.sqrt(2.0) * np.sin(ang)
        Ls += gain * gl * y[:, 0]
        Rs += gain * gr * y[:, 1]
        send += gain * rev * 0.5 * (y[:, 0] + y[:, 1])

    rng = np.random.default_rng(args.seed)
    t = np.arange(int(args.rev_len * sr)) / sr
    decay = np.exp(-t / args.rev_decay)
    sos = butter(2, list(args.rev_band), btype="bandpass", fs=sr, output="sos")
    irL = sosfilt(sos, rng.standard_normal(len(t))) * decay
    irR = sosfilt(sos, rng.standard_normal(len(t))) * decay
    irR = (1.0 - args.rev_diffuse) * irR + args.rev_diffuse * irL
    irL /= np.sqrt(np.sum(irL ** 2)); irR /= np.sqrt(np.sum(irR ** 2))
    wetL = fftconvolve(send, irL)[:len(send)] * rev_gain
    wetR = fftconvolve(send, irR)[:len(send)] * rev_gain
    Ls += wetL; Rs += wetR
    side_stems = 0.5 * (Ls - Rs)
    if len(side_stems) < n:
        side_stems = np.pad(side_stems, (0, n - len(side_stems)))
    side_stems = side_stems[:n]
    mid_energy = float(np.sum(mid ** 2))
    side_energy = float(np.sum(side_stems ** 2)) + 1e-12
    side_scale = float(np.sqrt(target_side_mid * mid_energy / side_energy))
    side = side_stems * side_scale
    L = mid + side; R = mid - side

    # RMS calibration to the original stereo segment (same windowing as spatial_mix_v11.py)
    yo, sro = sf.read(str(orig_path), always_2d=True, dtype="float32")
    t0o = int(BAR0 * sro)
    orig_seg = yo[t0o:t0o + int(DUR_SEG * sro)]
    orig_rms = float(20 * np.log10(np.sqrt(np.mean(orig_seg.astype(np.float64) ** 2)) + 1e-9))
    a0 = int(mock_lat * sr); a1 = min(n, int((mock_lat + DUR_SEG) * sr))
    if a1 - a0 < int(DUR_SEG * sr) - sr:
        raise SystemExit(f"full wav too short: {n/sr:.2f}s for calibration window {(mock_lat + DUR_SEG):.2f}s")
    mix_rms = float(20 * np.log10(np.sqrt(np.mean(0.5 * (L[a0:a1] ** 2 + R[a0:a1] ** 2))) + 1e-9))
    target_stereo_rms = orig_rms + args.calib_offset_db
    g_cal = 10 ** ((target_stereo_rms - mix_rms) / 20.0)
    L *= g_cal; R *= g_cal
    mid_after_cal = 0.5 * (L + R)
    stereo_before_limit = stereo_stats(np.stack([L, R], 1))

    peak_before = float(max(np.abs(L).max(), np.abs(R).max()))
    # look-ahead peak limiter to keep peaks <= ceiling without changing the loudness envelope
    la = max(1, int(sr * args.lookahead_ms / 1000.0))
    env0 = maximum_filter1d(np.maximum(np.abs(L), np.abs(R)), size=2 * la + 1)
    glim = np.minimum(1.0, args.ceiling / np.maximum(env0, 1e-9))
    L *= glim; R *= glim
    lim = {
        "lookahead_ms": args.lookahead_ms,
        "ceiling": args.ceiling,
        "peak_before_limit": round(peak_before, 4),
        "peak_after_limit": round(float(max(np.abs(L).max(), np.abs(R).max())), 4),
        "pct_samples_gain_lt_0.999": round(float((glim < 0.999).mean() * 100.0), 2),
        "pct_samples_gain_lt_0.5": round(float((glim < 0.5).mean() * 100.0), 2),
        "min_gain": round(float(glim.min()), 3),
        "pct_samples_gain_lt_0.999_active": round(float((glim[a0:a1] < 0.999).mean() * 100.0), 2),
        "min_gain_active": round(float(glim[a0:a1].min()), 3),
    }
    print(f"calib gain {g_cal:.3f}; peak {peak_before:.3f} -> limited to {lim['peak_after_limit']:.3f} "
          f"(gain<1 on {lim['pct_samples_gain_lt_0.999']}% samples, min gain {lim['min_gain']:.2f}; "
          f"active {lim['pct_samples_gain_lt_0.999_active']}%, min {lim['min_gain_active']:.2f})")

    out_active = np.stack([L, R], 1).astype(np.float32)
    fpad = int(round(mock_lat * sr))
    out = np.vstack([np.zeros((fpad, 2), np.float32), out_active])
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), out, sr, subtype="PCM_24")
    print("wrote", out_wav, f"{out_wav.stat().st_size/1e6:.1f} MB")

    st = {
        "spatial_mix": {
            **stereo_stats(out_active),
            "corr_LR_before_limit": stereo_before_limit["corr_LR"],
            "side_over_mid_before_limit": stereo_before_limit["side_over_mid"],
            "rms_dB_stereo_before_limit": stereo_before_limit["rms_dB_stereo"],
            "mid_from_full_musescore_wav": True,
            "prepended_latency_ms": round(fpad / sr * 1000.0, 2),
            "samples_active": int(n),
            "samples_output": int(len(out)),
            "sr": int(sr),
            "duration_s_active": round(n / sr, 3),
        },
        "limiter": lim,
        "calibration": {
            "orig_stereo_rms_segment": round(orig_rms, 2),
            "calib_offset_db": args.calib_offset_db,
            "target_stereo_rms_segment": round(target_stereo_rms, 2),
            "mix_stereo_rms_before_gain": round(mix_rms, 2),
            "calib_gain": round(g_cal, 4),
            "mid_rms_before_gain_dB": round(mono_rms_db(mid), 2),
            "mid_rms_after_limit_dB": round(mono_rms_db(0.5 * (L + R)), 2),
        },
        "target_side_mid": target_side_mid,
        "mp3_side_over_mid": round(float(np.sum(side0 ** 2) / (np.sum(mid ** 2) + 1e-12)), 3),
        "side_energy_scale": round(side_scale, 3),
        "version": args.version,
        "inputs": {
            "full_wav": str(full_wav),
            "parts": str(parts),
            "orig": str(orig_path),
            "out_wav": str(out_wav),
        },
        "params": {
            "layout": [{"stem": r[0], "pan": r[1], "gain": r[2], "reverb_send": r[3]} for r in layout],
            "rev_gain": rev_gain,
            "rev_decay": args.rev_decay,
            "rev_len": args.rev_len,
            "rev_band_hz": list(args.rev_band),
            "rev_diffuse": args.rev_diffuse,
            "seed": args.seed,
            "target_side_mid": target_side_mid,
            "mp3_latency_s": mock_lat,
            "bar0_s": BAR0,
            "dur_seg_s": DUR_SEG,
            "calib_offset_db": args.calib_offset_db,
            "limiter_lookahead_ms": args.lookahead_ms,
            "limiter_ceiling": args.ceiling,
        },
    }
    stats_out.parent.mkdir(parents=True, exist_ok=True)
    if not args.no_mp3:
        mp3 = Path(args.mp3_out).resolve() if args.mp3_out else out_wav.with_suffix(".mp3")
        try:
            # NOTE: libsndfile's 160 kbps CBR MP3 (compression_level 0.5, used by spatial_mix_v11.py)
            # decodes ~0.45 dB quieter than the source WAV; 320 kbps CBR (compression_level 0.0)
            # preserves the calibrated loudness. Use --mp3-compression-level 0.5 for legacy files.
            sf.write(str(mp3), out, sr, format="MP3", subtype="MPEG_LAYER_III",
                     bitrate_mode="CONSTANT", compression_level=args.mp3_compression_level)
            z, zsr = sf.read(str(mp3), always_2d=True, dtype="float32")
            st["mp3"] = {
                "path": str(mp3),
                "bitrate_mode": "CONSTANT",
                "compression_level": args.mp3_compression_level,
                "size_mb": round(mp3.stat().st_size / 1e6, 2),
                "decoded_frames": int(len(z)),
                "decoded_peak": round(float(np.abs(z).max()), 4),
                "decoded_rms_dB_stereo": round(float(20 * np.log10(np.sqrt(np.mean(z.astype(np.float64) ** 2)) + 1e-9)), 2),
                "note": "lossy codec can overshoot the sample peak slightly; WAV peak is the gated value",
            }
            print("wrote", mp3, f"{st['mp3']['size_mb']} MB, decoded peak {st['mp3']['decoded_peak']}, rms {st['mp3']['decoded_rms_dB_stereo']} dB")
        except Exception as e:
            print("mp3 write skipped:", type(e).__name__, str(e)[:120])
    stats_out.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(st["spatial_mix"], ensure_ascii=False, indent=1))
    print("wrote", stats_out)


def build_parser():
    ap = argparse.ArgumentParser(description="S5 spatial mix (parameterized; v11-compatible defaults)")
    ap.add_argument("--version", default="v11", help="v11/v12; fills default parts/full-wav/out paths")
    ap.add_argument("--parts", default=None, help="stem dir with 01_Lead.wav ... 07_Drums.wav")
    ap.add_argument("--full-wav", default=None, help="mastered full-score WAV (MuseScore, 0 latency)")
    ap.add_argument("--out", default=None, help="output spatial WAV (PCM24)")
    ap.add_argument("--mp3-out", default=None, help="output mp3 path (default: alongside --out)")
    ap.add_argument("--no-mp3", action="store_true", help="do not write mp3")
    ap.add_argument("--mp3-compression-level", type=float, default=0.0,
                    help="libsndfile MP3 CBR level 0.0 (320 kbps, loudness-preserving) .. 1.0 "
                         "(spatial_mix_v11.py used 0.5 = 160 kbps, which decodes ~0.45 dB quiet)")
    ap.add_argument("--stats-out", default=None, help="JSON stats path")
    ap.add_argument("--orig", default=None, help="original FLAC for RMS calibration")
    ap.add_argument("--target-side-mid", type=float, default=TARGET_SIDE_MID)
    ap.add_argument("--rev-gain", type=float, default=None)
    ap.add_argument("--rev-decay", type=float, default=REV_DECAY)
    ap.add_argument("--rev-len", type=float, default=REV_LEN)
    ap.add_argument("--rev-band", type=float, nargs=2, default=list(REV_BAND))
    ap.add_argument("--rev-diffuse", type=float, default=REV_DIFFUSE)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--pan-scale", type=float, default=1.0)
    ap.add_argument("--rev-scale", type=float, default=1.0)
    ap.add_argument("--pan", action="append", default=None, metavar="STEM=PAN",
                    help="override pan for a stem (prefix match), repeatable")
    ap.add_argument("--rev", action="append", default=None, metavar="STEM=SEND",
                    help="override reverb send for a stem (prefix match), repeatable")
    ap.add_argument("--layout-json", default=None, help="JSON layout file overriding pan/gain/rev")
    ap.add_argument("--calib-offset-db", type=float, default=0.0,
                    help="offset (dB) added to the original stereo-segment RMS calibration target; "
                         "0.0 reproduces spatial_mix_v11.py exactly")
    ap.add_argument("--mp3-latency", type=float, default=MOCK_LAT,
                    help="prepended silence in seconds (MuseScore mp3 latency; 0 for mp3-aligned-free output)")
    ap.add_argument("--ceiling", type=float, default=LIMIT_CEIL)
    ap.add_argument("--lookahead-ms", type=float, default=LIMIT_LOOKAHEAD_MS)
    ap.add_argument("--sr", type=int, default=None, help="expected sample rate (sanity check)")
    return ap


def parse_kv(items, cast):
    if not items:
        return None
    out = {}
    for it in items:
        k, v = it.split("=", 1)
        out[k] = cast(v)
    return out


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    args.pan = parse_kv(args.pan, float)
    args.rev = parse_kv(args.rev, float)
    run(args)


if __name__ == "__main__":
    main()
