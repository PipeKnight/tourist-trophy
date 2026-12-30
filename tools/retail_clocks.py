"""Separate unqualified ps2nr observations from the clocks of the released versions with the old engine."""
import hashlib
import json

from field_audio import stopped
from translate import EUROPE, USA


# Key by disc and workload: synthetic frame counts do not predict retail stop cycles.
# Add a reference only after separate retail captures agree.
V13_CYCLES = {}

# The same routes in the versions with the old engine (quick saves up to v12). 1.0.0 corrected the rounding of the EE.
# "movie" is the untouched opening film. A quick save keeps the clock of the build that made it.
RELEASED = {
    "0.1": {(USA, "warm.log", 4500): 22118473697, (EUROPE, "warm.log", 5100): 30081093167,
            (USA, "motegi.log", 6900): 33914983086, (EUROPE, "motegi.log", 6900): 40697980254,
            (USA, "reload.log", 1): 4915201, (EUROPE, "reload.log", 1): 5898243,
            (USA, "card", 600): 2949134438, (EUROPE, "card", 600): 3538960588,
            (USA, "movie", 2760): 13565977489, (EUROPE, "movie", 2300): 13565979382,
            (USA, "resume-input", 4290): 21086281697, (EUROPE, "resume-input", 4530): 26719096367},
    "1.0": {(USA, "warm.log", 4500): 22118474075, (EUROPE, "warm.log", 5100): 30081093938,
            (USA, "motegi.log", 6900): 33914983671, (EUROPE, "motegi.log", 6900): 40697981110,
            (USA, "programs.log", 1): 4915201, (EUROPE, "programs.log", 1): 5898243,
            (USA, "reload.log", 1): 4915201, (EUROPE, "reload.log", 1): 5898243,
            (USA, "card", 600): 2949134780, (EUROPE, "card", 600): 3538960546,
            (USA, "movie", 2760): 13565977831, (EUROPE, "movie", 2300): 13565979340,
            (USA, "resume-input", 4290): 21086282075, (EUROPE, "resume-input", 4530): 26719097138},
}


class Observations:
    """Collect stops during one QA run. Never change the reference table."""

    def __init__(self):
        self.rows = []

    def record(self, log, program, route, frames, cycles):
        row = dict(program=program, route=route, frames=frames, cycles=cycles,
                   log_sha256=hashlib.sha256(log.encode("utf-8")).hexdigest())
        self.rows.append(row)
        print("Unverified v13 observation:", json.dumps(row, sort_keys=True), flush=True)

    def finish(self, program, expected):
        seen = {}
        for row in self.rows:
            if row["program"] != program:
                raise RuntimeError("Mixed editions in clock observations")
            key = row["route"], row["frames"]
            values = seen.setdefault(key, [])
            result = row["cycles"], row.get("compiled"), row.get("loaded")
            if values and values[0] != result:
                raise RuntimeError(f"Inconsistent clock or VU observations: {key}: {values[0]} vs {result}")
            values.append(result)
        if not expected or {k: len(v) for k,v in seen.items()} != expected:
            raise RuntimeError("Incomplete or unexpected clock observations")
        print("Observations only. Independent retail references are still required.", flush=True)
        raise SystemExit(3)


def check_cycles(log, program, route, frames, *, release=None, observations=None):
    """release: None for a build with ps2nr, else a key of RELEASED."""
    observed = stopped(log, frames)
    if observations is not None:
        if release is not None:
            raise ValueError("Cannot record the stop of a released version as a v13 observation")
        observations.record(log, program, route, frames, observed)
        if (program, route, frames) not in V13_CYCLES:
            return observed
    if release is not None:
        expected = RELEASED[release][program, route, frames]
    else:
        expected = V13_CYCLES.get((program, route, frames))
        if expected is None:
            raise RuntimeError(f"Unverified v13 {program} {route}: {frames} frames, {observed} cycles")
    if observed != expected:
        raise RuntimeError(f"Unexpected {program} {route} stop: {observed} cycles, expected {expected}")
    return observed
