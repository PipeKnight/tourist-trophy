# Patches that are not in `order.txt`

[order.txt](order.txt) lists the patches of the last version with the old engine, 1.0.2. Since the move the engine comes from
[ps2nr](https://github.com/PipeKnight/ps2nr), so a fix belongs there. These files are kept until ps2nr has their effect.

| Patch | What it does | State |
| --- | --- | --- |
| `audio-publication.patch` | The mixer reads the time and the position of a write of sound together, so that a delayed callback does not choose its speed from a stamp that belongs to other sound. An empty write no longer counts as new sound. | missing in ps2nr |
| `audio-accounting.patch` | After a delayed callback the counters leave out samples that came too late for the last mix. The queue is never reported below zero. | missing in ps2nr |
| `audio-progress.patch` | The reported totals only go up, and a refill counts at once, even while the device waits for enough sound to start again. Needs the two above. | missing in ps2nr |
| `audio-pacing.patch` | The clock of the pictures keeps its old measure of the queue, independent of the corrected report. Needs the three above. | missing in ps2nr |
| `ps2nr-v13-sound.patch` | For ps2nr itself, written for `ead305f`. A quick save on disk also keeps the end flags of the sound blocks and the history of the reverb filter, 576 bytes after the end mark. Older v13 saves still load. `tools/check_runtime.py` then also checks an old save and a damaged flag. | missing in ps2nr |
| `virtual-unplug.patch` | Only for tests with a scripted controller: unplugging a virtual pad cancels its pending button and axis releases, so they cannot reach the pad that replaces it. `tools/check_runtime.py` checks it as soon as the engine has it. | missing in ps2nr |

The first four apply in this order on top of 1.0.2. `tests/Test-AudioAccounting.cpp` checks them; `tools/check_runtime.py` runs it as soon as the engine has them.
