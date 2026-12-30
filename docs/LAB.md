# Sound and setup lab

`.github/workflows/lab.yml` runs slow checks without game data. It starts only by hand (Actions, "Sound and setup lab").

| Check | What it covers |
|---|---|
| `mixer` | Plays synthetic sound through the engine's `host/stretch.cpp` against a virtual clock and device: ordinary PAL playback and pauses (`PalTiming`), two pauses in a row (`DoublePause`), the first refill (`RefillBoundary`), 46 seconds of drift (`LongClock`), recovery after long stalls (`RecoveryClock`), slow and uneven production (`LoadChange`, `SlowPause`, `UnevenLoad`), the limits of the ring buffer (`AudioLimits`), the clock's feedback (`Feedback`), the joins between windows (`Transition`) and statistics read from the device thread (`DeviceSnapshot`, Linux). Most compare the engine's mixer with a changed copy of it and report where the copy is worse. |
| `fields` | Builds the engine with a two-sprite test program and a noise voice, then checks `tools/field_audio.py` against real push logs: field positions, quick loads, rollback and the race and movie checks for both video modes. |
| `windows-setup` | Interrupts a setup and looks for surviving compilers (`InterruptTree`), and starts the game with every combination of the launcher's settings, with setup and game stubbed (`PackageSettings`). With the number of a Desktop packages run it also lets the EXE and the Easy Setup ZIP of that run install their tools at the same time (`Bootstrap`). |

Every script takes the same arguments on your own computer, for example:

```
python tools/backend.py local/runtime --source-only
python tests/DoublePause.py local/runtime/host
```

## Checks that are not here

The branch `qa/virtual-timing` of December 2026 held many more checks, each tied to one engine version or to particular packages:
trials of changed mixers, comparisons of single builds and downloads, and the exchange of quick saves between engine versions.
They check the exact checksums of files that this repository no longer builds. They stay in the history, with their workflows, in commit
[`b809b7a`](https://github.com/PipeKnight/tourist-trophy/tree/b809b7a0f9117364b05ec81df747270b9d403ece). The sound patches that came out of them are in [patches](../patches/NOT-IN-ORDER.md).
