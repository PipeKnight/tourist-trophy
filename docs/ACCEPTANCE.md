# Tourist Trophy acceptance

Status on 2026-12-23. Scope: SCUS-97502 v1.00, NTSC, locally supplied USA
DVD. The [baseline](STATUS.md) uses `ps2-web-recomp` at `1b480879`.
The desktop candidate uses `ps2-native-recomp` at `157e1781` plus
[`patches/order.txt`](../patches/order.txt). A result on one backend or
platform does not certify the other. These are development results.

| Required area | Evidence so far | Next check for acceptance |
| --- | --- | --- |
| Disc | USA loader, CNF, TT.VOL, ELF and IOP inventory validated. `tools/check_disc.py`: relocated CNF, changed version, two custom loaders, truncated disc, foreign ID and changed PADMAN with identical EE. SLUS-20721 rejected. | Only one retail edition available. Synthetic 1.01 is a metadata test. |
| Setup | Cache key includes reconstructed EE, boot and IOP code, backend, compiler and translation scripts. Linux interruption and both repair tests passed below. Concurrent Windows installers downloaded four archives once. VU drain completed a 122.6 s batch. | Verify Windows resume after interruption and repeat on release packages. |
| Graphics | Windows Vulkan viewport, pause menu, recovery, resolution and matched-image checks below. | Movie sync, mirrors, glass and distant detail in motion. Recheck on packaged build. |
| Timing and sound | Original limiter, mixed and device WAV, frame distribution and display progress measured below. | Isolated cold/warm trials, Standard vs SDL, VSync, first present, audio content and sync. Target ≥40 FPS on UHD 770 at 1×. |
| Classic | Windows and Linux: 78/78 pad checks including keyboard fallback, simultaneous presses and focus loss. | Confirm physical hotplug and menus on release. |
| Racing triggers | Both: 89/89 protocol checks, 0/64/127/255 pressure, digital priority and both Back + LB/RB release orders. Laguna: RT 127 → 255, LT 255 → release. Honda accelerated from 49 to 56 mph and stopped; idle control slowed. | Repeat with packaged build. |
| Wheels | Both: 22/22 protocol checks. Windows: eight virtual SDL layouts, 185 checks. Laguna: 11/11 transitions including both locks, gas, braking, unplug and reconnect. | Physical F6 calibration unverified. Combined axes cannot report independent simultaneous pressure. |
| Feedback | Windows: 42 USB protocol and 38 mock motor checks. Driving Force connection logged during wheel route through pause; no signed racing commands. Motor disabled. | Input-only fallback. No physical force claim. |
| Saves | Windows 87/87, Linux 85/85 card checks. Earlier backend card opened read-only. N-1 gold, two-lap Motegi result, replay and photo saved with matching backups; see STATUS. | Test settings and mods through package update. |
| Distribution | [Actions 51198696805](https://github.com/PipeKnight/tourist-trophy/actions/runs/51198696805) on `05ae30d`: five checksums and entry points passed. Local Windows and Linux qualification below. | Repeat on release commit with provenance. macOS real-disc preparation and gameplay untested. |
| RecompLauncher | 2026-12-23: profile passed published schema. No submitted version; score and missing features unknown. | Test each integration in the client against the release. Record the matching Developer Hub version, date, missing features and score ≥5/6. |

## Windows 11 x64, i7-12700, 32 GB

`tools/check_install.py`, local pre-`05ae30d` Windows EXE and matching ZIP,
Vulkan, 3 jobs, gold card copy in a path containing spaces and brackets.
Cold setup took 5,113.5 seconds under load, warm verification 32.2 s, direct
play 21.4 s. With a corrupt EE unit and missing VU library and runner, direct
play refused in 8.4 s and cleared the receipt. Repair took 747.3 s, relaunch
20.5 s. Both runs loaded 66 programs from 12 libraries, reached 600 frames,
594 pictures and 2,949,134,438 cycles, and read 391 card pages without writes.
9.86 seconds of sound in 9.79 and 9.87 seconds, no underruns or drops. The
card, key settings and unrelated mod retained their hashes throughout.

RTX 4070, driver 621.47, Vulkan. A 2560×1440 window at 4:3 used
1920×1440. 3840×2160 filled at 16:9. 3440×1440 and 5120×1440 both
centered 2560×1440 at 16:9. 5120×1440 at 4:3 centered 1920×1440.
Desktop fullscreen used 2560×1440 at 16:9. These are guest aspect requests
and measured viewports, not a native ultrawide camera.

`tools/check_video.py` uses a frame-4050 Laguna state. F1 switched 1× to 2×
and reset picture filters without changing scale or button bindings. Allocation
and shader failures at startup and on a live switch all yielded the same three
1× frames. A missing Vulkan ICD selected DX12; the next launch reused it, a
manual Vulkan launch took priority, and auto kept DX12. SDL Direct3D reported
VSync flags 1 and 0, WebGPU Fifo and Immediate. The four sets of three captures
were identical. 3×, 4×, 6× and 8× reached the requested resolution; the last
two reserved 576 and 1024 MiB. No real-time claim for high scales.

The donor HUD coordinate refinement caused yellow stripes on indexed sprites.
Removing it reduced the worst per-channel mean absolute error from 58–63
blue levels to 4.699 or less on 18 downsampled 2× comparisons (`tools/check_scale.py`).
The worst over the three 3×–8× samples per scale was 5.006. This comparison
detects the specific colour failure, not every local rendering defect.

F1 → Mix headroom: `tools/check_video.py --only audio` used the same
390 refreshes on each run. All five runs preserved bindings and the look
setting, and produced 312,000 stereo frames. The first 10,000 stereo frames
matched exactly. Final-second SPU2 RMS attenuation relative to 0 dB measured
3.000, 6.000, 9.000 and 12.000 dB. The two synthetic picture cadence tests
passed. The SPU2 test across 120 setups yielded 1,873,728 samples and
fingerprint `64EFDF5544AA83C0` including sound memory.

Shared cadence and injected-stall tests: 104 and 136 cases, zero failures.
At 40 FPS with 512-frame blocks the 50/60 Hz simulations measured mean
tempos 0.8022/0.6661, queues 79/72 ms, zero underruns and drops. Only NTSC
gameplay has been tested. In a loaded RTX 4070 boot with extra shader
prewarming disabled, `tools/check_movie.py` found 36 exact PCM matches
from frame 600 to 2700, with 4.450 ms relative device/frame drift range.
This run **failed** overall: a 3,384.86 ms stall at frame 44 drained the
queue before audible music. The measurement does not establish absolute
screen-to-speaker latency.

### Preliminary integrated GPU timing

UHD 770, driver 101.7092. Concurrent compilation; unsuitable for choosing
defaults. 1280×720, 1×, Standard, virtual triggers, warm guest code, no
screen captures. Start at 4050, stop at 4590. Nine seconds of guest sound.
Use the 539 measured frame intervals for FPS. The audio device has its
own clock and excludes some of the initial presentation cost.

| API / present | Wall s | Device s | FPS | 1% low | Worst ms | >50 / >100 ms | Underruns / drops |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Vulkan Immediate | 15.49 | 15.40 | 34.81 | 15.80 | 169.61 | 2 / 1 | 0 / 0 |
| DX12 Immediate | 12.32 | 12.27 | 43.75 | 27.91 | 38.54 | 0 / 0 | 0 / 0 |
| DX12 Fifo | 24.41 | 23.83 | 22.08 | 2.83 | 514.81 | 98 / 52 | 2 / 0 |

Both DX12 traces recorded 540 pictures, 540 display dispatches and 118,037
raster dispatches. Fifo spent 11.59 s waiting for the window vs 3.97 s
with Immediate. In 42 of 52 Fifo stalls the window wait exceeded 90 ms.
This localizes most stalls to presentation under load. Zero underruns does
not imply original playback speed.

### Matched input and end of presentation

A threaded SDL input script sometimes reported both pedals at frame 4250
instead of changing directly from gas to brake. `tools/check_timing.py` now
replays the latched controller data from the single-threaded capture using
`tests/laguna-pressure.inputs`. Use the 4050 state with SHA-256
`a20d4d9dd45e8216ad5ee84e3a738987044d624010c0d270b1811e09ed0a1800`.
The threaded replay matched all 36 chained checks and all 432,000 stereo
SPU2 frames from the capture. The SDL virtual-input tests remain separate.

The window could exit with up to two pictures still queued (539 display
dispatches for 540 new pictures observed). `final-present.patch` drains
both queues before collecting final statistics. On UHD 770 DX12, one
loaded diagnostic round with `--single-scale` gave 540 display dispatches
and 36 equal checkpoints in all four cases, identical guest PCM and no
interpreted VU calls. Standard Immediate/Fifo: 46.30/35.52 FPS, 1/3 stalls
over 100 ms and 0/1 underruns. SDL Immediate/Fifo: 60.01/59.95 FPS, no
stalls over 50 ms, underruns or drops. Dispatches are not scan-out counts.
Repeat without concurrent builds before choosing a default.

## Linux x64, Ubuntu 24.04 WSL2

CI `ffcb61f` AppImage and extracted tarball, Clang 18, CPU GS, path with
spaces and brackets. `tools/check_install.py --interrupt --api software
--jobs 2` stopped Ninja after the first EE unit. Direct play refused the
partial install. Resuming took 1,945.9 s under load; warm setup took 0.7 s.
Removed one warmed VU library and the runner, damaged one generated unit.
Direct launch failed closed, then preparation rebuilt the unit, relinked,
rewarmed and verified the installation in 583.5 s. Both direct runs loaded
69 programs from 21 libraries, produced 594 pictures in 600 frames and
2,949,134,438 cycles, and read 391 pages without writes. No underruns or
drops. Card, key settings and unrelated mod file retained their hashes.

Pre-bundling development packages, Clang 18, CPU GS. AppImage cold preparation
in `Player [QA]` reached 4500 frames, 22,118,473,697 cycles and 4494 pictures.
The extracted tarball reused the installation on both setup and direct play,
loading 69 VU programs from 21 libraries. SDL OpenGL window 960×720,
200 frames, 983,046,156 cycles, 71 card reads, no writes or erases. Both card
hash checks passed. Device audio 3.19 s in 3.19 s, no underruns or drops.
Only llvmpipe was available to Vulkan. Hardware Linux gameplay remains open.

The same Linux installation loaded the N-1 gold card from boot through
Rankings. The 91-seed packaged runner matched the Windows development
runner's 4,620 frames and 22,708,306,573 cycles. Both displayed 0:28.032.
At frame 4620 the 640×448 CPU GS and Windows Vulkan images differed by
0.00131 / 0.00010 / 0.00142 levels per channel on average. The card did
not change.

## Package and Apple Silicon checks

`05ae30d` (0.1.0-dev): all five downloaded SHA-256 values matched Actions.
The EXE inside Easy Setup matched the portable EXE. Windows EXE, Linux
AppImage and AppRun recognized the USA disc. Of 242 embedded runtime files,
42 differed only in line endings across Windows and Linux. The updated
packager normalizes text before archiving; local rebuilds matched all 242
files exactly. The Linux PNG icon and AppStream metadata passed appimagetool.

On macOS 15 arm64, job `158145667652`, sdl2-compat 2.32.76 passed the
previously failing virtual motor stop. Classic 78/78, triggers 89/89,
wheel 22/22, saves 87/87, EI and both pace tests passed. SPU2 fingerprint
matched Windows. The synthetic EE program reached 9,830,403 cycles in
two frames and wrote the expected word. The mounted DMG reported the
version and rejected the invalid disc. No retail data was used in CI.

## PCSX2 comparison: loading the same result

On 2026-12-23, Windows x64, RTX 4070, Vulkan, 1×. PCSX2 2.8.2 portable Qt
(`pcsx2-v2.8.2-windows-x64-Qt.7z`, SHA-256
`7dfc829ca1994cc1045ac49f05e39b6cf968b72e6a374c40e05c2a2b4ac200b4`),
fast boot, standard speed, VSync off, basic blending, USA BIOS 2.00.
Boot the same DVD and a copy of the N-1 card in slot 1. In TT World open
License School → Novice → N-1, then move right twice to Rankings.
Compare with `tools/routes.py RUNNER ISO GAME --desktop --route rankings
--card GOLD --every 60`. Neither run used a quick state.

Both showed a gold cup, zero on the initial Best display, and first place
at 0:28.032 on the ranking page. The two cards after shutdown and the
input all hashed to `693ef54523839b56147e05b8c7de4b21a9f3559141685b6aa93082057872c00c`.
The port needs one fewer input: repeating PCSX2 in a separate portable
directory with the same configuration, card and DVD but no BIOS stopped
before boot with `PCSX2 requires a PlayStation 2 BIOS in order to run`.
The port reached Rankings with the DVD and card alone. The tradeoff is
the initial tool download, local compilation and warm-up. Captures used
different output heights (448 vs 480); this compares the game result,
not pixels, graphics quality or performance.

Optional high scales, additional field of view,
lighting, temporal reconstruction and physical effects require separate
evidence. Do not mix capture runs with real-time benchmarks. Keep local
game data, generated source, logs, images, states and cards out of Git.
