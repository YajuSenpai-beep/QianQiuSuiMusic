"""Defensive wrapper around MuScriptor.transcribe (from tool-debug findings).

Problem observed: with greedy decoding (cfg_coef=1.0) and free instruments, some 5 s chunks never
emit EOS and run to the 2000-token cap. MuScriptor then warns
    RuntimeWarning: chunk N (seek=..s) did not emit EOS within 2000 tokens
and the chunk's output is garbage (a 20 s excerpt took 135-170 s instead of ~25 s and produced
unnamed 'program_25' tracks with only a few dozen notes).

Fix: detect the warning (and the 'program_N' symptom), then re-decode with an instrument-conditioned
instrument list; if that still degenerates, retry with CFG=2.0.
"""
from __future__ import annotations

import io
import re
import warnings

import pretty_midi

DEFAULT_INSTRUMENTS = [
    "acoustic_piano", "distorted_electric_guitar", "electric_bass", "string_ensemble",
    "synth_lead", "synth_pad", "synth_strings", "drums",
]


def _degenerate(warn_list, midi_bytes: bytes):
    eos = sum(1 for w in warn_list if "did not emit EOS" in str(w.message))
    pm = pretty_midi.PrettyMIDI(io.BytesIO(midi_bytes))
    unnamed = sum(1 for i in pm.instruments if re.match(r"program_?\d+", i.name or ""))
    return (eos > 0 or unnamed > 0), eos, unnamed


def safe_transcribe(model, audio, cfg_coef: float = 1.0, instruments=None, retry_instruments=None):
    """Transcribe with degeneracy detection + retry.

    audio: path, or (tensor, sample_rate) as accepted by TranscriptionModel.transcribe.
    Returns (midi_bytes, kwargs_used). kwargs_used['degenerate'] is True only if every attempt failed.
    """
    if retry_instruments is None:
        retry_instruments = DEFAULT_INSTRUMENTS
    attempts = []
    for kw in (
        dict(cfg_coef=cfg_coef, instruments=instruments),
        dict(cfg_coef=1.0, instruments=retry_instruments),
        dict(cfg_coef=2.0, instruments=retry_instruments),
    ):
        if kw not in attempts:
            attempts.append(kw)
    last = None
    for kw in attempts:
        with warnings.catch_warnings(record=True) as wl:
            warnings.simplefilter("always")
            events = list(model.transcribe(audio, **kw))
        mb = model.events_to_midi_bytes(iter(events))
        deg, eos, unnamed = _degenerate(wl, mb)
        last = (mb, kw, eos, unnamed)
        if not deg:
            return mb, kw
    mb, kw, eos, unnamed = last
    return mb, dict(kw, degenerate=True, eos_warnings=eos, unnamed_tracks=unnamed)
