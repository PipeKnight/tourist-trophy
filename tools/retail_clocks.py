"""Separate unqualified ps2nr observations from the clocks of the public v12 runner."""
from field_audio import stopped


# Key by disc and workload: synthetic frame counts do not predict retail stop cycles.
# Add a reference only after separate retail captures agree.
V13_CYCLES = {}


def check_cycles(log, program, route, frames, *, legacy_cycles=None):
    observed = stopped(log, frames)
    if legacy_cycles is not None:
        expected = legacy_cycles
    else:
        expected = V13_CYCLES.get((program, route, frames))
        if expected is None:
            raise RuntimeError(f"Unverified v13 {program} {route}: {frames} frames, {observed} cycles")
    if observed != expected:
        raise RuntimeError(f"Unexpected {program} {route} stop: {observed} cycles, expected {expected}")
    return observed
