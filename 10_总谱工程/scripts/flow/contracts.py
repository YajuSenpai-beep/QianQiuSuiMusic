#!/usr/bin/env python3
"""Frozen data contracts for 千秋岁 layered score engineering (stdlib only).

All layers exchange JSON through these schemas:
  facts/chords_*.json        -> ChordFact dicts (optional top-level list)
  layers/melody_*.json       -> LayerOutput(layer="melody", notes=[NoteEvent])
  layers/harmony_bass_*.json -> LayerOutput(layer="harmony_bass", notes=[NoteEvent], chords=[ChordFact])
  layers/accompaniment_*.json-> LayerOutput(layer="accompaniment", notes=[NoteEvent])
  layers/drums_*.json        -> LayerOutput(layer="drums", notes=[NoteEvent] with midi=GM drum key)
  layers/expression_*.json   -> Expression dict (dynamics/directives/note_marks; never changes notes)

Grid: 72 bars x 12 eighth slots = 864 slots; a slot is an eighth note (E8=0.21506 s).
Part ownership is exclusive:
  1 Lead Melody -> melody
  2 Strings / 3 Piano / 4 Guitar / 5 Banjo Pluck -> accompaniment
  6 Bass -> harmony_bass
  7 Drums -> drums
Expression is a post-process layer owned by nobody's notes.

Change policy: schema changes require integrator approval; see 12_挑刺审查/多Agent工程实施方案.md.
CLI: python contracts.py validate <file.json> [<file.json> ...]
"""
import json
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

N_BARS = 72
SLOTS_PER_BAR = 12
N_SLOTS = N_BARS * SLOTS_PER_BAR  # 864

PART_LAYER = {
    "1 Lead Melody": "melody",
    "2 Strings": "accompaniment",
    "3 Piano": "accompaniment",
    "4 Guitar": "accompaniment",
    "5 Banjo Pluck": "accompaniment",
    "6 Bass": "harmony_bass",
    "7 Drums": "drums",
}
PITCHED_PARTS = ["1 Lead Melody", "2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck", "6 Bass"]
ACCOMPANIMENT_PARTS = ["2 Strings", "3 Piano", "4 Guitar", "5 Banjo Pluck"]
DRUM_PART = "7 Drums"
LAYER_PARTS = {
    "melody": ["1 Lead Melody"],
    "harmony_bass": ["6 Bass"],
    "accompaniment": ACCOMPANIMENT_PARTS,
    "drums": [DRUM_PART],
}
NOTE_LAYERS = ["melody", "harmony_bass", "accompaniment", "drums"]
EXPRESSION_LAYER = "expression"
DEFAULT_EXPRESSION_SOUND = {"ppp": 16, "pp": 33, "p": 44, "mp": 57, "mf": 69, "f": 88, "ff": 107, "fff": 120}
VALID_DYNAMICS = set(DEFAULT_EXPRESSION_SOUND)


class ContractError(ValueError):
    """Raised when a layer file violates the frozen contract."""


def _as_int(x, name):
    if isinstance(x, bool) or not isinstance(x, int):
        raise ContractError(f"{name} must be an int, got {type(x).__name__}: {x!r}")
    return x


def _as_str_list(x, name):
    if not isinstance(x, list) or not all(isinstance(v, str) for v in x):
        raise ContractError(f"{name} must be a list of strings")
    return x


@dataclass
class NoteEvent:
    part: str
    start_e8: int
    end_e8: int
    midi: int
    layer: str
    source: str = ""
    confidence: float = 1.0
    evidence: list = field(default_factory=list)
    flags: list = field(default_factory=list)

    def validate(self):
        if self.part not in PART_LAYER:
            raise ContractError(f"unknown part {self.part!r}")
        if self.layer not in NOTE_LAYERS:
            raise ContractError(f"unknown note layer {self.layer!r}")
        expected = PART_LAYER[self.part]
        if self.layer != expected:
            raise ContractError(f"part {self.part!r} belongs to layer {expected!r}, not {self.layer!r}")
        _as_int(self.start_e8, "start_e8")
        _as_int(self.end_e8, "end_e8")
        _as_int(self.midi, "midi")
        if not (0 <= self.start_e8 < N_SLOTS):
            raise ContractError(f"start_e8 out of range 0..{N_SLOTS - 1}: {self.start_e8}")
        if not (self.start_e8 < self.end_e8 <= N_SLOTS):
            raise ContractError(f"invalid interval [{self.start_e8}, {self.end_e8})")
        if not (0 <= self.midi <= 127):
            raise ContractError(f"midi out of range 0..127: {self.midi}")
        if self.layer == "drums" and self.end_e8 != self.start_e8 + 1:
            raise ContractError(f"drum event must span exactly 1 eighth slot: {self.start_e8}..{self.end_e8}")
        if not isinstance(self.source, str) or not self.source:
            raise ContractError("source must be a non-empty string")
        if isinstance(self.confidence, bool) or not isinstance(self.confidence, (int, float)):
            raise ContractError("confidence must be a number in [0, 1]")
        if not (0.0 <= float(self.confidence) <= 1.0):
            raise ContractError(f"confidence out of range [0, 1]: {self.confidence}")
        _as_str_list(self.evidence, "evidence")
        _as_str_list(self.flags, "flags")
        return self

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict):
            raise ContractError("NoteEvent must be an object")
        required = ["part", "start_e8", "end_e8", "midi", "layer"]
        missing = [k for k in required if k not in d]
        if missing:
            raise ContractError(f"NoteEvent missing fields {missing}")
        allowed = {"part", "start_e8", "end_e8", "midi", "layer", "source", "confidence", "evidence", "flags"}
        extra = sorted(set(d) - allowed)
        if extra:
            raise ContractError(f"NoteEvent unknown fields {extra}")
        ev = cls(part=d["part"], start_e8=d["start_e8"], end_e8=d["end_e8"], midi=d["midi"],
                 layer=d["layer"], source=d.get("source", ""), confidence=d.get("confidence", 1.0),
                 evidence=list(d.get("evidence", [])), flags=list(d.get("flags", [])))
        return ev.validate()


@dataclass
class ChordFact:
    beat: int
    bar: int
    beat_in_bar: int
    root_pc: int
    quality: str
    confidence: float = 0.5
    bass_pc: int = None
    evidence: list = field(default_factory=list)
    flags: list = field(default_factory=list)

    def validate(self):
        _as_int(self.beat, "beat")
        _as_int(self.bar, "bar")
        _as_int(self.beat_in_bar, "beat_in_bar")
        _as_int(self.root_pc, "root_pc")
        if not (0 <= self.beat < N_BARS * 4):
            raise ContractError(f"beat out of range 0..287: {self.beat}")
        if not (0 <= self.bar < N_BARS):
            raise ContractError(f"bar out of range 0..71: {self.bar}")
        if self.beat // 4 != self.bar:
            raise ContractError(f"bar {self.bar} inconsistent with beat {self.beat}")
        if self.beat_in_bar not in (1, 2, 3, 4):
            raise ContractError(f"beat_in_bar must be 1..4: {self.beat_in_bar}")
        if not (0 <= self.root_pc <= 11):
            raise ContractError(f"root_pc out of range 0..11: {self.root_pc}")
        if self.bass_pc is not None and not (0 <= self.bass_pc <= 11):
            raise ContractError(f"bass_pc out of range 0..11: {self.bass_pc}")
        if not isinstance(self.quality, str) or not self.quality:
            raise ContractError("quality must be a non-empty string")
        if isinstance(self.confidence, bool) or not isinstance(self.confidence, (int, float)) \
                or not (0.0 <= float(self.confidence) <= 1.0):
            raise ContractError(f"confidence out of range [0, 1]: {self.confidence}")
        _as_str_list(self.evidence, "evidence")
        _as_str_list(self.flags, "flags")
        return self

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict):
            raise ContractError("ChordFact must be an object")
        required = ["beat", "bar", "beat_in_bar", "root_pc", "quality"]
        missing = [k for k in required if k not in d]
        if missing:
            raise ContractError(f"ChordFact missing fields {missing}")
        allowed = {"beat", "bar", "beat_in_bar", "root_pc", "quality", "confidence", "bass_pc", "evidence", "flags"}
        extra = sorted(set(d) - allowed)
        if extra:
            raise ContractError(f"ChordFact unknown fields {extra}")
        cf = cls(beat=d["beat"], bar=d["bar"], beat_in_bar=d["beat_in_bar"], root_pc=d["root_pc"],
                 quality=d["quality"], confidence=d.get("confidence", 0.5), bass_pc=d.get("bass_pc"),
                 evidence=list(d.get("evidence", [])), flags=list(d.get("flags", [])))
        return cf.validate()


@dataclass
class LayerOutput:
    layer: str
    version: str
    notes: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    chords: list = field(default_factory=list)

    def validate(self, allow_overlap=False):
        if self.layer not in NOTE_LAYERS:
            raise ContractError(f"LayerOutput.layer must be one of {NOTE_LAYERS}, got {self.layer!r}")
        if not isinstance(self.version, str) or not self.version:
            raise ContractError("version must be a non-empty string")
        allowed_parts = LAYER_PARTS[self.layer]
        if not isinstance(self.notes, list) or not self.notes:
            raise ContractError(f"layer {self.layer!r} has no notes")
        seen = set()
        occupied = {}  # (part, midi) -> list[(s,e)]
        for i, ev in enumerate(self.notes):
            if not isinstance(ev, NoteEvent):
                raise ContractError(f"notes[{i}] is not a NoteEvent")
            ev.validate()
            if ev.part not in allowed_parts:
                raise ContractError(f"part {ev.part!r} not owned by layer {self.layer!r} (allowed {allowed_parts})")
            key = (ev.part, ev.start_e8, ev.end_e8, ev.midi)
            if key in seen and not allow_overlap:
                raise ContractError(f"duplicate event {key}")
            seen.add(key)
            occupied.setdefault((ev.part, ev.midi), []).append((ev.start_e8, ev.end_e8))
        # same-pitch intervals in one part must not overlap (different pitches = chords OK).
        # The Lead Melody part must be strictly monophonic (no overlapping intervals at all).
        # allow_overlap=True exists only to export/replay the frozen v11 baseline faithfully; v11 has a
        # known melody audio_fallback overlap bug (bars 41-42 and 68-69, see agents/melody/TASK.md).
        # v12+ layers must pass with allow_overlap=False.
        if not allow_overlap:
            for (part, midi), ivs in occupied.items():
                ivs.sort()
                for (s1, e1), (s2, e2) in zip(ivs, ivs[1:]):
                    if s2 < e1:
                        raise ContractError(f"overlapping same-pitch notes in {part} midi {midi}: "
                                            f"[{s1},{e1}) vs [{s2},{e2})")
            for part in LAYER_PARTS[self.layer]:
                if part in ("1 Lead Melody", "6 Bass"):
                    all_iv = sorted((ev.start_e8, ev.end_e8) for ev in self.notes if ev.part == part)
                    for (s1, e1), (s2, e2) in zip(all_iv, all_iv[1:]):
                        if s2 < e1:
                            raise ContractError(f"{part} must be monophonic: overlap [{s1},{e1}) vs [{s2},{e2})")
        if self.chords:
            if self.layer != "harmony_bass":
                raise ContractError("only harmony_bass layer may carry chords")
            for i, cf in enumerate(self.chords):
                if not isinstance(cf, ChordFact):
                    raise ContractError(f"chords[{i}] is not a ChordFact")
                cf.validate()
        if not isinstance(self.metadata, dict):
            raise ContractError("metadata must be an object")
        return self

    def to_dict(self):
        d = {"layer": self.layer, "version": self.version,
             "notes": [n.to_dict() for n in self.notes],
             "metadata": self.metadata}
        if self.layer == "harmony_bass" or self.chords:
            d["chords"] = [c.to_dict() for c in self.chords]
        return d

    @classmethod
    def from_dict(cls, d, allow_overlap=False):
        if not isinstance(d, dict):
            raise ContractError("LayerOutput must be an object")
        if d.get("layer") == EXPRESSION_LAYER:
            raise ContractError("expression layer is not a LayerOutput; use validate_expression_dict")
        allowed = {"layer", "version", "notes", "metadata", "chords"}
        extra = sorted(set(d) - allowed)
        if extra:
            raise ContractError(f"LayerOutput unknown fields {extra}")
        events = [NoteEvent.from_dict(x) for x in d.get("notes", [])]
        chords = [ChordFact.from_dict(x) for x in d.get("chords", [])]
        out = cls(layer=d.get("layer"), version=d.get("version"), notes=events,
                  metadata=d.get("metadata", {}), chords=chords)
        return out.validate(allow_overlap=allow_overlap)


def validate_expression_dict(d):
    """Validate an expression layer. It may only add markings/dynamics, never notes."""
    if not isinstance(d, dict):
        raise ContractError("expression layer must be an object")
    if d.get("layer") != EXPRESSION_LAYER:
        raise ContractError("expression layer must declare layer='expression'")
    for forbidden in ("notes", "chords"):
        if forbidden in d:
            raise ContractError(f"expression layer must not contain {forbidden!r}")
    allowed = {"layer", "version", "dynamics", "directives", "note_marks", "metadata"}
    extra = sorted(set(d) - allowed)
    if extra:
        raise ContractError(f"expression layer unknown fields {extra}")
    if not isinstance(d.get("dynamics", []), list):
        raise ContractError("dynamics must be a list")
    for i, ev in enumerate(d.get("dynamics", [])):
        if not isinstance(ev, dict):
            raise ContractError(f"dynamics[{i}] must be an object")
        part = ev.get("part")
        if part not in PART_LAYER:
            raise ContractError(f"dynamics[{i}] unknown part {part!r}")
        bar = ev.get("bar")
        if isinstance(bar, bool) or not isinstance(bar, int) or not (0 <= bar < N_BARS):
            raise ContractError(f"dynamics[{i}] bad bar {bar!r}")
        name = ev.get("name")
        if name not in VALID_DYNAMICS:
            raise ContractError(f"dynamics[{i}] unknown dynamic {name!r}")
        where = ev.get("where", "start")
        if where not in ("start", "end"):
            raise ContractError(f"dynamics[{i}] bad where {where!r}")
        if ev.get("sound") is not None and (isinstance(ev["sound"], bool) or not isinstance(ev["sound"], (int, float))):
            raise ContractError(f"dynamics[{i}] bad sound {ev['sound']!r}")
    if not isinstance(d.get("directives", []), list):
        raise ContractError("directives must be a list")
    for i, ev in enumerate(d.get("directives", [])):
        if not isinstance(ev, dict):
            raise ContractError(f"directives[{i}] must be an object")
        if ev.get("part") not in PART_LAYER:
            raise ContractError(f"directives[{i}] unknown part {ev.get('part')!r}")
        bar = ev.get("bar")
        if isinstance(bar, bool) or not isinstance(bar, int) or not (0 <= bar < N_BARS):
            raise ContractError(f"directives[{i}] bad bar {bar!r}")
        if ev.get("kind") not in ("pedal", "wedge"):
            raise ContractError(f"directives[{i}] kind must be pedal|wedge, got {ev.get('kind')!r}")
        if ev.get("where", "start") not in ("start", "end"):
            raise ContractError(f"directives[{i}] bad where {ev.get('where')!r}")
    if not isinstance(d.get("note_marks", []), list):
        raise ContractError("note_marks must be a list")
    for i, ev in enumerate(d.get("note_marks", [])):
        if not isinstance(ev, dict):
            raise ContractError(f"note_marks[{i}] must be an object")
        if ev.get("part") not in PITCHED_PARTS:
            raise ContractError(f"note_marks[{i}] bad part {ev.get('part')!r}")
        bar = ev.get("bar")
        if isinstance(bar, bool) or not isinstance(bar, int) or not (0 <= bar < N_BARS):
            raise ContractError(f"note_marks[{i}] bad bar {bar!r}")
        for k in ("slot", "midi"):
            v = ev.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise ContractError(f"note_marks[{i}] bad {k} {v!r}")
        if ev.get("mark") not in ("slur", "articulation"):
            raise ContractError(f"note_marks[{i}] bad mark {ev.get('mark')!r}")
    return d


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def load_layer_file(path, allow_overlap=False):
    """Load and validate either a LayerOutput or an expression layer file."""
    d = load_json(path)
    if isinstance(d, dict) and d.get("layer") == EXPRESSION_LAYER:
        validate_expression_dict(d)
        return d
    return LayerOutput.from_dict(d, allow_overlap=allow_overlap)


def layer_filename(role, version):
    return f"{role}_{version}.json"


def validate_layer_set(layers_dir, version, allow_overlap=False):
    """Validate the four note layers + optional expression layer for a version."""
    layers_dir = Path(layers_dir)
    out = {}
    for role in NOTE_LAYERS:
        p = layers_dir / layer_filename(role, version)
        if not p.exists():
            raise ContractError(f"missing layer file {p}")
        out[role] = load_layer_file(p, allow_overlap=allow_overlap)
    ep = layers_dir / layer_filename("expression", version)
    if ep.exists():
        out["expression"] = load_layer_file(ep)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "validate":
        print("usage: python contracts.py validate <layer.json> [...]", file=sys.stderr)
        sys.exit(2)
    ok = True
    args = [a for a in sys.argv[2:] if not a.startswith("--")]
    allow_overlap = "--allow-overlap" in sys.argv[2:]
    for fn in args:
        try:
            obj = load_layer_file(fn, allow_overlap=allow_overlap)
            if isinstance(obj, dict):
                print(f"OK  {fn}: expression dynamics={len(obj.get('dynamics', []))} "
                      f"directives={len(obj.get('directives', []))} note_marks={len(obj.get('note_marks', []))}")
            else:
                parts = sorted({n.part for n in obj.notes})
                print(f"OK  {fn}: layer={obj.layer} version={obj.version} notes={len(obj.notes)} "
                      f"chords={len(obj.chords)} parts={parts}")
        except Exception as e:  # noqa: BLE001
            ok = False
            print(f"ERR {fn}: {type(e).__name__}: {e}", file=sys.stderr)
    sys.exit(0 if ok else 1)
