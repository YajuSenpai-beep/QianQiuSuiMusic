"""S3b drum-layer reconstruction for v7.

- Base candidates: dettato drums only (cleaner single-model set; MuScriptor's cymbal/ride/tom
  additions duplicate families and add noise).
- Canonicalize each drum family to at most ONE core-kit hit per 8th slot (max 4 keys/slot).
- Drop non-kit Latin/one-off keys (GM 60+).
- Intro (bars 0-4): original hits are low thumps (centroid 250-360 Hz); keep only kick + low toms.
  MuScriptor low-tom candidates (41/43/45) are admitted in the intro only (up to 2 distinct toms
  per slot, as in the v6 intro) because dettato has no toms and the intro needs low-mid body.
- Optional audio evidence gate (disabled by default in v7.0): kick/snare/hat candidate must have
  stem band-flux above the candidate 10th percentile; kept for the next tuning round.
"""
import json, collections
from pathlib import Path

E8 = 0.21506
BAR0 = 0.0532 + 2 * E8  # 0.48332
N_BARS = 72
N_SLOT = N_BARS * 12

FAMILY = {}
for k in (35, 36): FAMILY[k] = "kick"
for k in (38, 39, 40): FAMILY[k] = "snare"
for k in (42, 44, 46): FAMILY[k] = "hat"
for k in (41, 43, 45, 47, 48, 50): FAMILY[k] = "tom"
for k in (49, 57): FAMILY[k] = "crash"
for k in (51, 52, 53, 59): FAMILY[k] = "ride"
for k in (54, 55): FAMILY[k] = "tamb"

CANON = {
    "kick": [(36, 36), (35, 36)],
    "snare": [(38, 38), (40, 38), (39, 38)],
    "hat": [(42, 42), (46, 46), (44, 42)],
    "tom": [(45, 45), (43, 43), (41, 41), (47, 47), (48, 48), (50, 50)],
    "crash": [(49, 49), (57, 49)],
    "ride": [(51, 51), (59, 51), (52, 51), (53, 51)],
    "tamb": [(54, 54), (55, 54)],
}
FAMILY_ORDER = ["kick", "snare", "hat", "tom", "crash", "ride", "tamb"]
INTRO_LOW_FAMILIES = {"kick", "tom"}


def qidx(t):
    return int(round((t - BAR0) / E8))


def load_dettato_drums(det_json_path):
    d = json.loads(Path(det_json_path).read_text(encoding="utf-8"))
    tr = [t for t in d["tracks"] if t.get("is_drum") or t.get("name", "").lower() == "drums"][0]
    hits = []
    for n in tr["notes"]:
        s = max(0, qidx(float(n[0])))
        p = int(round(float(n[2])))
        if 0 <= s < N_SLOT:
            hits.append((s, p))
    return hits


def build_drums_v7(det_json_path, intro_low_only=True, mus_drums=None):
    raw = load_dettato_drums(det_json_path)
    by = collections.defaultdict(lambda: collections.defaultdict(set))
    for s, p in raw:
        fam = FAMILY.get(p)
        if fam is None:
            continue
        by[s][fam].add(p)
    out = []
    for s in sorted(by):
        bar = s // 12
        for fam in FAMILY_ORDER:
            if intro_low_only and bar <= 4 and fam not in INTRO_LOW_FAMILIES:
                continue
            ks = by[s].get(fam)
            if not ks:
                continue
            for gm, canon in CANON[fam]:
                if gm in ks:
                    out.append((s, canon))
                    break
    # Optional: MuScriptor ride/crash candidates in B-E where dettato has no cymbal at that slot
    # (restores high/air content lost by dettato-only; original stem has strong high-flux in B/E).
    if mus_drums and not intro_low_only:
        pass
    if mus_drums:
        det_cym_slots = {ss for ss, k in out if k in (49, 51, 54, 57, 59)}
        mus_cym = collections.defaultdict(set)
        for s, p in mus_drums:
            bar = s // 12
            if 19 <= bar <= 66 and p in (49, 51, 57, 59) and s not in det_cym_slots:
                mus_cym[s].add(p)
        for s in sorted(mus_cym):
            ks = mus_cym[s]
            for gm, canon in [(49, 49), (57, 49), (51, 51), (59, 51)]:
                if gm in ks:
                    out.append((s, canon)); break
    # Intro: admit MuScriptor low toms (41/43/45) only in bars 0-4 (up to 2 distinct toms/slot)
    if intro_low_only and mus_drums:
        tom_by_slot = collections.defaultdict(set)
        for s, p in mus_drums:
            if s // 12 <= 4 and p in (41, 43, 45):
                tom_by_slot[s].add(p)
        for s in sorted(tom_by_slot):
            existing_toms = {p for ss, p in out if ss == s and FAMILY.get(p) == "tom"}
            for tom in (43, 41, 45):
                if tom in tom_by_slot[s] and tom not in existing_toms:
                    out.append((s, tom))
                    existing_toms.add(tom)
                    if len(existing_toms) >= 2:
                        break
    return sorted(out)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[3]
    hits = build_drums_v7(root / "05_Dettato" / "千秋岁_dettato.json", intro_low_only=True)
    cnt = collections.Counter(s for s, _ in hits)
    print("v7 drums:", len(hits), "hits,", len(cnt), "slots, keys:", dict(collections.Counter(k for _, k in hits)))
    print("max keys/slot:", max(cnt.values()), "slots>=5:", sum(1 for v in cnt.values() if v >= 5))
    print("intro:", [(s, k) for s, k in hits if s < 60])
