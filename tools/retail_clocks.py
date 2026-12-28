"""Separate unqualified ps2nr observations from the clocks of the public v12 runner."""
import hashlib
import json

from field_audio import stopped


# Key by disc and workload: synthetic frame counts do not predict retail stop cycles.
# Add a reference only after separate retail captures agree.
V13_CYCLES = {}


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


def check_cycles(log, program, route, frames, *, legacy_cycles=None, observations=None):
    observed = stopped(log, frames)
    if observations is not None:
        if legacy_cycles is not None:
            raise ValueError("Cannot record a legacy stop as a v13 observation")
        observations.record(log, program, route, frames, observed)
        if (program, route, frames) not in V13_CYCLES:
            return observed
    if legacy_cycles is not None:
        expected = legacy_cycles
    else:
        expected = V13_CYCLES.get((program, route, frames))
        if expected is None:
            raise RuntimeError(f"Unverified v13 {program} {route}: {frames} frames, {observed} cycles")
    if observed != expected:
        raise RuntimeError(f"Unexpected {program} {route} stop: {observed} cycles, expected {expected}")
    return observed
