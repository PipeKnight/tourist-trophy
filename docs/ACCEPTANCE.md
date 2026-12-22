# Tourist Trophy acceptance

Status on 2026-12-23. Scope: SCUS-97502 v1.00, NTSC, locally supplied USA
DVD. The [baseline](STATUS.md) uses `ps2-web-recomp` at `1b480879`.
The desktop candidate uses `ps2-native-recomp` at `157e1781` plus
[`patches/order.txt`](../patches/order.txt). A result on one backend or
platform does not certify the other. These are development results.

| Required area | Evidence so far | Next check for acceptance |
| --- | --- | --- |
| Disc | USA loader, CNF, TT.VOL, ELF and IOP inventory validated. `tools/check_disc.py`: relocated CNF, changed version, two custom loaders, truncated disc, foreign ID and changed PADMAN with identical EE. SLUS-20721 rejected. | Only one retail edition available. Synthetic 1.01 is a metadata test. |
| Setup | Cache key includes reconstructed EE, boot and IOP code, backend, compiler and translation scripts. Corruption, missing files, partial publication and process contention tested. VU drain completed a 122.6 s batch. | Run `tools/check_install.py` on final packages and interrupt actual preparation. |
| Graphics | Windows Vulkan viewport, pause menu, recovery, resolution and matched-image checks below. | Movie sync, mirrors, glass and distant detail in motion. Recheck on packaged build. |
| Timing and sound | Original limiter, mixed and device WAV, frame distribution and display progress measured below. | Isolated cold/warm trials, Standard vs SDL, VSync, first present, audio content and sync. Target ≥40 FPS on UHD 770 at 1×. |
| Classic | Windows and Linux: 78/78 pad checks including keyboard fallback, simultaneous presses and focus loss. | Confirm physical hotplug and menus on release. |
| Racing triggers | Both: 89/89 protocol checks, 0/64/127/255 pressure, digital priority and both Back + LB/RB release orders. Laguna: RT 127 → 255, LT 255 → release. Honda accelerated from 49 to 56 mph and stopped; idle control slowed. | Repeat with packaged build. |
| Wheels | Both: 22/22 protocol checks. Windows: eight virtual SDL layouts, 185 checks. Laguna: 11/11 transitions including both locks, gas, braking, unplug and reconnect. | Physical F6 calibration unverified. Combined axes cannot report independent simultaneous pressure. |
| Feedback | Windows: 42 USB protocol and 38 mock motor checks. Driving Force connection logged during wheel route through pause; no signed racing commands. Motor disabled. | Input-only fallback. No physical force claim. |
| Saves | Windows 87/87, Linux 85/85 card checks. Earlier backend card opened read-only. N-1 saved with matching backup and cold ranking recovery; see STATUS. | Record and reload an actual race finish. Test settings and mods through package update. |
| Distribution | [Actions 51161393025](https://github.com/PipeKnight/tourist-trophy/actions/runs/51161393025) on `fa1eae9`: five checksums and entry points passed. Local Linux qualification below. | Repeat on release commit with provenance. macOS real-disc preparation and gameplay untested. |
| RecompLauncher | 2026-12-23: profile passed published schema. No submitted version; score and missing features unknown. | Test each integration in the client against the release. Record the matching Developer Hub version, date, missing features and score ≥5/6. |

## Windows 11 x64, i7-12700, 32 GB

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

### Preliminary integrated GPU timing

UHD 770, driver 101.7092. Concurrent compilation; unsuitable for choosing
defaults. 1280×720, 1×, Standard, virtual triggers, warm guest code, no
screen captures. Start at 4050, stop at 4590. Nine seconds of guest sound.

| API / present | Wall s | FPS | 1% low | Worst ms | >100 ms | Underruns / drops |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Vulkan Immediate | 15.40 | 35.06 | 15.80 | 169.61 | 1 | 0 / 0 |
| DX12 Immediate | 12.27 | 44.01 | 27.91 | 38.54 | 0 | 0 / 0 |
| DX12 Fifo | 23.83 | 22.66 | 2.83 | 514.81 | 52 | 2 / 0 |

Both DX12 traces recorded 540 pictures, 540 display dispatches and 118,037
raster dispatches. Fifo spent 11.59 s waiting for the window vs 3.97 s
with Immediate. In 42 of 52 Fifo stalls the window wait exceeded 90 ms.
This localizes most stalls to presentation under load. Zero underruns does
not imply original playback speed.

## Linux x64, Ubuntu 24.04 WSL2

Pre-bundling development packages, Clang 18, CPU GS. AppImage cold preparation
in `Player [QA]` reached 4500 frames, 22,118,473,697 cycles and 4494 pictures.
The extracted tarball reused the installation on both setup and direct play,
loading 69 VU programs from 21 libraries. SDL OpenGL window 960×720,
200 frames, 983,046,156 cycles, 71 card reads, no writes or erases. Both card
hash checks passed. Device audio 3.19 s in 3.19 s, no underruns or drops.
Only llvmpipe was available to Vulkan. Hardware Linux gameplay remains open.

Keep a matched PCSX2 comparison (version, settings, costs and regressions)
before claiming an advantage. Optional high scales, additional field of view,
lighting, temporal reconstruction and physical effects require separate
evidence. Do not mix capture runs with real-time benchmarks. Keep local
game data, generated source, logs, images, states and cards out of Git.
