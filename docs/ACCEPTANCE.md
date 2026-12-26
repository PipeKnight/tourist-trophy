# Tourist Trophy acceptance

Status on 2026-12-26. Results concern SCUS-97502 v1.00 (USA, NTSC)
unless explicitly marked SCES-53372 (Europe, PAL).
The [baseline](STATUS.md) uses `ps2-web-recomp` at `1b480879`.
The [v0.1.0 release](https://github.com/PipeKnight/tourist-trophy/releases/tag/v0.1.0)
uses `ps2-native-recomp` at `157e1781` plus
[`patches/order.txt`](https://github.com/PipeKnight/tourist-trophy/blob/v0.1.0/patches/order.txt). A result on one backend or
platform does not certify the other. These are development results.

## What remains before the two-region release

**The two-region release is live; acceptance remains open.**
[v0.1.1](https://github.com/PipeKnight/tourist-trophy/releases/tag/v0.1.1)
shipped on December 24 from `451f705`. The heading above preserves the
original checklist link. Results below identify the build tested.

- [x] **Two discs in one profile:** Windows and Linux passed PAL install,
  interruption, repair, USA preparation and four alternating regional
  launches on `b9599c6`.
- [x] **Updates:** Windows (both editions) and Linux (USA) passed upgrade,
  rollback and forward to `0c5cc23`. The installed Windows builds passed
  all ten [regional quick-save cases](#regional-quick-saves). Both Windows
  editions and Linux PAL passed upgrade, rollback and forward between
  `0c5cc23` and v0.1.1.
- [x] **Full race, sound and replay:** both editions passed the strict
  [Motegi check](#two-lap-motegi-timing) on RTX 4070 DX12 Fifo at 1×.
  The latest US run reached 59.99 FPS with a 74.527 ms worst return gap.
  PAL reached 50.00 FPS. Both matched device audio without losses.
- [x] **Race checkpoints:** [both regions](#reproducing-the-hardware-check)
  matched all 34 images and all guest audio after a v12 restore on
  Windows `0c5cc23`. Linux also matched both US input recordings.
- [ ] **Remaining timing and audio checks:** isolate sporadic long stalls
  and retest both GPU vendors with the final packaged runtime. The [speech
  control](#replay-narration) passed on Windows and Linux. No spoken
  commentary was identified in the sampled gameplay.
- [ ] **Platform coverage:** run the retail setup, race and reload on
  Apple Silicon. Two GPUs rendered Tsukuba in a diagnostic WSL build;
  verify the packaged runtime on a Linux desktop with a conformant driver.
- [x] **Distribution:** all six v0.1.1 package digests match the
  [attested build](https://github.com/PipeKnight/tourist-trophy/actions/runs/51566694805).
  Developer Hub lists Windows, Linux and macOS.
- [ ] **Graphics recovery:** three December 26 DX12 launches crashed in the
  NVIDIA driver. A fourth crash occurred during the `b607a75` tests.
  The [adapter-only test](#windows-adapter-selection) reproduced the
  same module offset. Automatic recovery passed with the recorded
  failures. The DX12 fault and full race stability remain open.
- [ ] **[RecompLauncher](#recomplauncher):** v0.1.1 is live with **3/4**
  on the new scale. Verify Straight to Game after the next update.
  The Hub no longer displays the six-feature score required for 5/6.
- [x] **Development packages `b607a75`:** all six attestations, icons,
  profiles and synthetic CI tests passed. See [package checks](#packaged-quick-load-checks).
- [x] **Local controller fix `95a38f4`:** [startup load and live F8](#input-after-state-restoration)
  matched released controls on Windows USA/PAL and Linux PAL. The previous
  runners reproduced the stuck throttle on the same saved bytes.
- [x] **Development packages `419b494`:** [all six packages](#packaged-quick-load-checks)
  verified against the same Actions run. They contain the `95a38f4`
  runtime and the updated launcher.
- [x] **Windows USA `95a38f4`, RTX Vulkan:** retail preparation, throttle
  release, Laguna, movie and the complete Motegi save/reload passed.
- [x] **Linux package updates:** both regions passed preparation, four
  alternating starts and rollback/forward on `95a38f4` and `419b494`.
  The second set used the WSLg PulseAudio sink.
- [x] **Windows `419b494`:** both discs reused the installed `95a38f4`
  builds across four alternating starts and two update cycles.
- [ ] **Remaining package tests:** Windows PAL and UHD 770, Linux
  CPU GS race checkpoints and quick saves, Windows USA update retest
  from `f04b0f3`. Keep failed timings alongside repeats.

**Known limitations:** [PCSX2 replay exchange](#replay-interoperability)
fails both ways. Suzuki mirrors show blurred bands; Circle gives a clear
rear view. Wheel testing used virtual devices; physical motor output is
disabled. The [PCSX2 comparison](#pcsx2-comparison-loading-the-same-result)
establishes BIOS-free startup, not a speed advantage.

## Required checks by area

| Required area | Evidence so far | Next check for acceptance |
| --- | --- | --- |
| Disc | Both retail discs: CNF, respective loader, TT.VOL, ELF and IOP inventory validated. `tools/check_disc.py`: relocated CNF, changed version, wrong video mode, two custom loaders, truncated disc, foreign ID and changed PADMAN with identical EE. | Both retail copies are v1.00. Synthetic 1.01 is a metadata test. |
| Setup | Cache key includes reconstructed EE, boot and IOP code, backend, compiler and translation scripts. Interruption and repair passed on Windows `46e9672`, Linux `ffcb61f` and both on `b9599c6`. Concurrent Windows installers downloaded four archives once. | No real-disc Mac test. |
| Graphics | Windows Vulkan viewport, [saved 16:9 projection](STATUS.md), pause menu, recovery, matched 1×/2× Motegi windscreen, distant scenery, Suzuki mirrors and full-screen rear view at Laguna. UHD 770 DX12 automatic 2× → 1× tested below. | The mirror surfaces show blurred bands. Use Circle for a clear rear view. |
| Timing and sound | NTSC and PAL movie sync, Music Theater, acceleration, braking, pause and menu effects tested. UHD 770 at 1× exceeded 40 FPS on both APIs in warm Laguna trials. Steering matched with VSync on/off. | Occasional long presentation stalls with audio loss, empty-cache slowdown and any spoken material on release packages. |
| Classic | All three CI builds: 78/78 pad checks including keyboard fallback, simultaneous presses and focus loss. Windows `46e9672`: virtual pad hotplug, pause navigation, resume and braking matched direct guest input. | No physical gamepad connected. |
| Racing triggers | All three CI builds: 89/89 protocol checks, 0/64/127/255 pressure, digital priority and both Back + LB/RB release orders. Laguna: RT 127 → 255, LT 255 → release. Honda accelerated from 49 to 56 mph and stopped; idle control slowed. | Reproduced on `46e9672` with virtual SDL input on Windows. |
| Wheels | Three CI platforms: 22/22 protocol checks. Windows: eight virtual SDL layouts, 185 checks. Laguna: 11/11 transitions including both locks, gas, braking, unplug and reconnect. | Physical F6 calibration unverified. Combined axes cannot report independent simultaneous pressure. |
| Feedback | Windows: 42 USB protocol and 38 mock motor checks. Driving Force connection logged during wheel route through pause; no signed racing commands. Motor disabled. | Input-only fallback. No physical force claim. |
| Saves | Three CI platforms: 87/87 card checks. N-1 gold, two-lap Motegi result, replay and photo saved with matching backups; see STATUS. Update and rollback preserved settings, card, backup and mod. Both regional quick states reloaded with exact PCM after the reverb fix. | Replay exchange with PCSX2 fails both ways. |
| Distribution | [Actions 51566694805](https://github.com/PipeKnight/tourist-trophy/actions/runs/51566694805) on `451f705`: six published files with verified checksums and provenance. Local Windows and Linux qualification below. | macOS real-disc preparation and gameplay untested. |
| RecompLauncher | 2026-12-26: v0.1.1 live on all three platforms. My Games and SDK show 3 of 4. | Missing Straight to Game. The former 5/6 threshold cannot be verified from this display. |

## Europe, SCES-53372 v1.00

The 3,173,779,456-byte PAL image has SHA-256
`9e58879c74f42bb8e8126c1212bf549e20b3e328fb6ed9fb09424650da6f1655`.
`TT.VOL` is 2,954,696,704 bytes. The loader and `PDISTR.IRX` differ
from the US inventory. The 5,377,404-byte EE ELF has SHA-256
`bddcd74b764208fbaf701fb72186fc177c34344f2946a50aa5b59ee8e2beeb2e`.
Neither hash is a disc allowlist. The Windows desktop translation recovered
90 additional entries, with 1,135,798 instructions, 14,949 functions,
288 units, 132,335 dispatch labels and no rejected seeds or unsupported
instructions. Re-translating the US disc produced the same 289 generated
files as the clean `46e9672` install. Use separate build directories.

On RTX 4070 DX12 at 1×, an untouched `--route idle --frames 1000
--every 50 --capture-audio` reached the five-language menu. Guest
`SetGsCrt` requested mode 3. Measured 5,898,259,934 cycles, 995 pictures,
640×512 raw captures and 955,424 stereo frames at 48 kHz. This is a
headless capture, not a paced window test. Windows software GS gave the
same PCM and cycles; maximum mean channel error vs DX12 was 0.000324.
Linux x64 under WSL, CPU GS, matched the Windows CPU GS translation,
20/20 boot images and complete WAV byte for byte. Linux also replayed
the PAL Windows card in 5,220 refreshes with exactly the same cycles,
433 page reads, zero writes and identical WAV as Windows Vulkan.
Maximum mean channel difference across 43 images: 0.000635 out of 255.
This tests the software renderer, not Linux GPU performance.

The Windows Vulkan create route selected English and confirmed the rider
name and height. “Save successful” appeared by 4140. The game read 6,185
pages, wrote 5,600 and erased 423 blocks. `mcformat.py check` reported
3,056 good pages, no ECC errors and four files under `BESCES-53372GAMEDATA`.
On a new DX12 boot the stored language took effect without another prompt,
with 391 reads, no writes and the same card hash. The 5,100-frame cardless
Tsukuba setup ran 30,081,093,167 cycles. Its verification process loaded
all 68 VU programs from eight libraries. The 600-frame window test loaded
the same cache, produced 595 pictures and 3,538,960,588 cycles, queued
11.86 seconds without loss and left both cards, keys and calibration intact.

RTX 4070, DX12 Immediate, `--route reload --frames 2300 --timed`:
2,295 pictures and returns, 50.01 FPS, 1% low 48.40, worst 23.81 ms.
`check_movie.py` matched 36 PCM anchors, 500–2250, drift range 3.470 ms
against a 20 ms limit. No underruns or drops. The untimed Vulkan reference
produced the same 2,201,472 stereo frames and 13,565,979,382 cycles.

Tsukuba from 4290 to 5090 at 1×, RTX DX12 Immediate/Fifo: 49.86/49.94
FPS, worst 28.64/44.62 ms. Both produced 800 pictures and returns,
52,181,959 primitives, 185,390 raster and 15,153 decode dispatches and
768,000 stereo frames. No VU interpretation, audio loss or gaps over
100 ms. Vulkan 1× and 2× produced identical guest PCM to DX12. All 16
matched captures at 4300–5050 passed `check_scale.py`, maximum mean
channel error 4.005. The timer advanced from 0:04.380 to 0:19.380. The
rider accelerated, hit the barrier and respawned. This run alone cannot
show that braking caused the stop.

Separate control from the same 4290 state: `--route idle --resume STATE
--frames 4640 --every 25 --capture-audio --press 4340:cross:120`. On
three DX12 runs the first seven pictures and 163,200 stereo frames before
the 4460 input agreed byte for byte. All read 44 mph at 4450. With
`--press 4460:square:180` the speed fell to 32, 13 and 0 mph at
4500/4550/4625 before the corner. Coasting gave 44/41/35 mph; holding
`--press 4460:cross:180` instead gave 48/52/58 mph. The three runs
finished at 27,367,902,767 cycles with 350 pictures and 7 seconds of PCM.

The final cardless Tsukuba route from boot matched all 25 overlapping
captures from the checkpoint route. Restoring its new frame-4290 state
matched all 16 Vulkan frames and PCM. Repeating create from boot matched
30/30 screens. Freshly formatted cards need not be byte-identical.

Windows DX12, quick startup, 1× at 1280×720, paired Immediate/Fifo
while other QA tasks were running. One round, same 800 guest frames:

| Adapter / presentation | FPS | 1% low | Worst frame (ms) | Present returns |
| --- | --- | --- | --- | --- |
| RTX 4070 Standard | 49.94 / 49.90 | 48.83 / 36.23 | 20.63 / 57.12 | 800 / 800 |
| RTX 4070 SDL | 49.91 / 49.90 | 43.28 / 47.74 | 26.10 / 23.16 | 792 / 735 |
| UHD 770 Standard | 44.00 / 44.06 | 24.69 / 19.62 | 73.27 / 148.10 | 800 / 800 |
| UHD 770 SDL | 49.93 / 49.94 | 39.59 / 35.47 | 27.05 / 44.46 | 798 / 797 |

No interpretation or audio loss. Strict continuity **failed** on UHD
Standard Fifo at 4293 (140.27 ms waiting for the window). Both Intel
Standard runs stretched 16 seconds of guest audio to about 18 seconds.
The same third-refresh wait also occurred after restoring US Laguna.

**PAL follow-up, 1×, quick startup, parallel QA load.** The eight Vulkan
trials passed continuity and reproduced the reference GS and PCM. RTX
Standard 49.89/49.94 FPS, SDL 49.88/49.89. UHD Standard 32.14/31.75,
SDL 37.09/37.16. Intel stretched 16 s of sound to 21.59–25.17 s.
An empty Tsukuba cache built 56 programs on both APIs and both GPUs.
Cold → repeat FPS (DX12, Vulkan): RTX 31.64 → 49.92, 32.85 → 49.88;
UHD 32.43 → 43.44, 27.05 → 32.29. The repeats needed no interpretation.

Three alternating Intel DX12 rounds: all six Standard runs stalled at
4293 (116–432 ms). SDL Fifo passed all three at 49.87–49.91 FPS. SDL
Immediate failed twice (267 ms frame, 108 ms gap between returns).
On one Standard run the window also blocked at 4394: submit 1.1 ms,
present 5,200 ms, no SPU2 pushes for 5.200 s, 5.12 s of device silence.
An independent DwmFlush blocked for 5,165 ms, ending within 1 ms of
the next audio push. Available memory was 618–826 MiB in that interval.
The host also had a 9,829 ms DwmFlush after the last push. This is
evidence of a shared stall, not proof of its cause.

The RTX DX12 Fifo intro returned 2,295 times, 49.94 FPS, worst frame
53.29 ms. All 36 PCM anchors matched, drift 2.801 ms, no audio loss.
A 108.829 ms return gap near refresh 46 failed strict continuity.

On the `0c5cc23` audio changes with lighter background load (median
CPU 14.3%, minimum available memory 7,932 MiB), the same intro passed:
50.01 FPS, 1% low 49.30, worst 21.28 ms, all 2,295 returns, worst gap
31.443 ms, 36 exact anchors and 2.800 ms drift. No interpreted VU calls,
underruns or drops. This repeat does not establish a fix for host stalls.

`check_video.py` passed presenter/VSync comparisons, API fallback and
device-loss retry, F1 reset and 1×→2×, boot and live allocation/pipeline
failures, fixed 3×/4×/6×/8× and five mix levels. Maximum mean channel
error over twelve high-scale captures: 3.455. The deliberate F1 pause
lasted about 1.89 s. All 390 pictures returned, with the expected 7.8 s
of guest sound and no underruns or drops. This does not measure sustained
speed at high scales.

Virtual controls on Tsukuba: 11 steering/pedal, four trigger and twelve
classic transitions matched. For both the wheel and triggers, paired
Immediate/Fifo runs agreed on all 18 captures and the entire 10.8 s of
guest PCM per pair. The trigger run rose from 36 to 47 mph and
stopped before the corner. Classic unplug/reconnect let the player open
Pause, move from Continue to Exit and back, resume and brake. Music
Theatre selected Jagger '67 (Eraserhead Mix) by The Infadels. Twelve
one-second stereo windows measured RMS 3248.9–3707.0 between quiet
windows. Both US and PAL checks rejected the other region's clock.

Motegi Super Speedway, two laps: Yamaha TW225E '05 won in 2:31.202,
Honda FTR '05 +13.686. The result and “Save successful” appeared.
Restoring from frame 12450, saving and exiting produced a matching
pre-save backup, 1,526 page writes and 133 erases. `mcformat.py check`:
3,104 good ECC pages, zero errors, 1,499 clusters and eight files.
Cold Vulkan playback showed the 22 KB, 2:44.888 ride with moving bikes
and camera changes. 5,220 frames, 30,788,864,651 cycles, 433 page reads,
no writes or erases. `check_motegi.py` checks the card, 15 race pictures
and all 5,004,704 stereo frames.

The separate power-on DX12 run through frame 16650 reproduced FINISH,
Results and the save confirmation with 98,205,783,550 cycles, 16,645
pictures, 277,865,403 primitives, 15,977,504 stereo frames and 733 page
reads. The write and erase counts, normalized card and backup matched.
The new card passed ECC and reproduced all 43 Vulkan captures and PCM
after a full restart. `--captures` checks native 120-refresh samples from
4440 through Results at 12960 (US: through 14640). Substituting a stale
picture or playing the wrong card failed for both regions.

**Paced PAL Motegi, Windows, RTX 4070 DX12 Fifo, 1×, quick startup.**
`check_motegi.py RACE --warm --playback PLAYBACK` passed with the
76-program two-track cache. No new compilations or interpreted calls.
16,649 intervals in 333.005 s: 50.00 FPS, 1% low 48.79, worst 37.15 ms.
16,645 WebGPU returns, two gaps above 50 ms, worst 55.633 ms. The ride
itself (4440–12480) took 160.80 s for 160.80 guest seconds, 1% low
49.34, worst frame 20.63 ms, longest return gap 32.577 ms. Mixed and
device PCM matched; 0.17 s stretched, no underruns, drops or discards.
The card passed ECC (3,104 good pages), backup and read-only playback.
Host median CPU 31.0%, minimum available memory 5,831 MiB during other
builds. This used the local desktop build, not a packaged installation.

### Replay narration

`python tools/check_narration.py GAME` compares each retail v1.00 ELF to
its generated desktop code. At `0x36da04` (US) / `0x26f6e4` (Europe),
the guest calls a function at `0x42b9c8` / `0x2cbfd0` that always returns
zero. The next branch skips the `ReplayHelpNarration` lookup in both
the original and the translation. All four replay callers of that
function matched, including the inverted branch. Changing any of the four
guest branches or removing its translated caller failed the check in
both editions. Neither the localized label
nor a non-silent license demonstration establishes spoken commentary.
The same check now follows four more calls behind the second and fourth
branches. Three distinct handlers are empty on both discs: two return
immediately, one adjusts the stack pointer down and back by 112 bytes.
Both the translated direct calls (unit and switch index) and fallback PCs
matched the retail handlers. Per edition, 24 mutations of branch, call,
handler or translated target were rejected. These replay controls do not
provide a spoken track to restore. This does not rule out recorded vocals
in a movie, music or other audio.

US Practice → Laguna Seca → Free Run → Exit → Replay showed the Yamaha
moving, the BGM overlay and a return to the track menu. The run from
12300 to 14640 produced 39 seconds of PCM, 20 captures and 390 SPU2
trace windows. The PAL N-1 start used the UK `tt_license_start` stream.
Neither run wrote an ADMA dump. Activity on SPU2 voices alone does not
identify speech.

On the PAL N-1 Demonstration route (Right at 3600, Cross at 3780), the
Yamaha rode through the 500 m braking zone and the menu returned by 6120.
`--trace-voices --voice-bus 1:22-23` recorded 1,246 windows of 100 ms.
That pair faded out by window 849 and measured zero in both channels
through 1133 while other voices continued. It resumed at 1134. The run
produced 5,983,904 stereo frames and 52 captures, with 391 card reads and
no writes. The silence concerns this pair only.

On the US gold profile the same Right / Cross sequence after `SCHOOL`
gave 55 captures, 5,273,152 stereo frames and 1,098 windows. The pair
measured zero at 722–1010 and resumed at 1011. All 26 pictures shared
with the earlier run from a frame-3540 v11 state matched. Of the 51 s
of overlapping PCM, only one byte in the first stereo sample differed.
The continuous run made 391 card reads without writes.

**Speech control, 2026-12-23.** A private test sent two synthesized
English sentences through the actual SPU2 mixer. The 48 kHz mono input
was encoded as 12,291 28-sample ADPCM blocks (filter 0, per-block shift).
Voice 22 of core 0 fed only the left output; voice 22 of core 1 fed only
the right, both at pitch `0x1000`. The Windows `0c5cc23` setup library
and Linux source build gave identical channels and identical eight-second
output (384,000 stereo frames). The correlation with the uncompressed
source was 0.99614. Restoring a v12 state at stereo frame 136,000
reproduced the rest byte for byte. Clearing the two dry sends gave
digital silence. An offline English recognizer (Whisper base.en) recovered
both sentences before encoding and after playback.

The same recognizer found no intelligible English dialogue in either
46-second opening, the two N-1 demonstrations (US 66–104 s, PAL 78–119 s),
the 39-second Practice replay or the short Music Theater samples. This
screening cannot exclude masked vocals or dialogue elsewhere. The positive
control covers decoding, routing and state restoration, not a retail line.

## Additional setup coverage (development)

Laguna alone warmed 69 VU programs, Motegi alone 73. Both orders
produced 75 distinct programs together. The second cardless route
uses the Laguna entry sequence followed by the Motegi track choices
and throttle through 6900. The repeat loaded 75 programs without
compilation and matched all 23 pictures, PCM and 33,914,983,086 cycles.
The set of VU keys matched a complete race and save starting with the
Laguna cache. Setup checks the first cache before accepting additional
batches, then reloads the combined set in a third process. Missing
libraries, short load counts and incomplete final reports were rejected.
The Windows US installer test loaded 75 programs from twelve libraries.
PAL Tsukuba and Motegi warmed 68 and 73 individually. The second PAL
route added eight to the first 68. Repeating it loaded all 76 from ten
libraries, with no compilation. Both passes produced 6,895 pictures over
6,900 refreshes, 40,697,980,254 cycles and identical 23 captures and PCM.
The PAL Honda reached 0:46.640 on the race clock.
An independent Windows PAL installer warm-up ran 5100 → 6900 → 1
refreshes. The last process loaded 76 programs from 11 libraries and
ran 5,898,243 cycles. The installation verified and no card was created.

### Regional quick saves

`tools/check_quick_saves.py USA_SLOT USA_ISO USA_CARD PAL_SLOT PAL_ISO PAL_CARD WORK --api software`
uses disposable copies of both cards and both caches. On Windows, the
virtual controller opened the quick menu and saved at frame 300 (US) or
360 (Europe). In one profile the US state was in `states`, the European
one in `SCES_533.72/states`. Two new processes loaded `newest` after
both saves existed. All five US and four European pictures through 600
matched the continuous runs. The two states, both snapshot cards, both
active cards and shared key file kept their hashes.

For GPU qualification replace `--api software` with e.g. `--api vulkan
--adapter 4070` or `--api metal --adapter Apple` on macOS. Set `CXX` to
the setup compiler and add `--require-menu-hold` for the corrected
runtime. The adapter check accepted all ten earlier RTX Vulkan logs
and rejected 30 altered logs with fallback, another adapter or another API.

Before the fix, only the first stereo sample after load differed in each
edition. State format 12 includes the preceding reverb step for each SPU2
core (16 more bytes). The local patched runners reproduced all 240,000 US
and 230,400 PAL stereo frames byte for byte, including sample zero. PCM
before reloading was unchanged. Loading both original v11 states on the
patched runners also reproduced their original v11 pictures and audio.
Older states lack this history; loading one clears it instead of using
the previous session's reverb.

The initial in-session load still ran the device dry once per region
(0.24 s US, 0.20 s PAL) despite correct guest PCM. Saving and loading
now hold the device queue through serialization. Only a successful load
discards the previous timeline, before the next game sample. The device
gets up to 120 ms to refill; a longer outage still counts as a failure.

Windows software renderer, ten processes: save via Guide, fresh `newest`,
Guide → Quick load, threaded F8 and a damaged state per region. Rewinding
from frame 480 matched all 617,152 US and 684,672 PAL guest stereo frames.
The two menu rewinds and both failed loads each matched 10/10 pictures.
Damaging the IOP marker after the EE and GS sections triggered rollback;
the original audio continued and the cards, states and keys stayed intact.
All eight window runs passed the device check, including the complete
active mix, fade and intentional pause. The four successful in-session
loads primed for 43–64 ms. No underruns or drops. Altering the beginning,
middle or end of either device recording or deleting the load duration
failed verification. `Test-AudioResume.cpp` also checks late callbacks,
timeouts and failed rewinds at both rates with stretching on and off.
On the menu, threaded and rollback runs in each region, changing the mix,
dropping the first active block after a hold or adding eight silent blocks
also failed verification (18 negative controls).

In the synthetic mixer test the old runtime failed rewind and the patched
one passed. Both produced `64EFDF5544AA83C0` across 120 uninterrupted
setups. A fresh Linux build passed rewind, both synthetic boot rates,
threaded VU reuse and the controller checks. Under WSL root the unreadable
card test was skipped (85/85); dropping DAC override and read-search
capabilities exercised it too (87/87).

**December 26, Intel UHD 770 DX12, menu load at frame 480.** The
development runner with the `f04b0f3` GPU changes reproduced a second
problem. All ten captures and 617,152 US guest stereo frames matched,
but the device ran dry. A diagnostic build measured 422.969 ms (USA)
and 423.306 ms (PAL) inside the frame capture between closing the
menu and starting the load. The audio callback resumed in that gap,
playing out the previous queue and then 0.36 / 0.33 s of silence.
Submitting and waiting for VRAM uploads inside the load did not fix it.

`menu-hold.patch` keeps the device paused until the emulation thread
handles the requested save or load. A cancelled request releases at
the next pacing step. The checker accounts for the measured wait and
requires a single continuous fade. The 120 ms refill deadline and the
checks for missing sound during gameplay are unchanged.

With the patch, ordinary captures took 439.750 / 443.241 ms. Both
loads and two more with a 400 ms delay injected before loading matched
10/10 images per run, 617,152 / 684,672 guest stereo frames, and every
active device block with no underruns or drops. Moving the same delay
to frame 480 **after** the rewind caused one detected underrun per
region. All 12 missing, duplicated or misattributed wait markers in
the four passing logs failed verification. The extra timing and
delay code was local to the diagnostic builds.

Linux x64 under WSL: the patched source passed synthetic menu save and
missing-state load through a virtual SDL controller, threaded quick
load and partial rollback, exact GIF output on CPU and llvmpipe at
both rates, 78/89/22 controller checks, 87/87 save checks, and
sample-exact SPU2 rewind. The Python suite passed 22/22 on Windows
and Linux.

The Windows `b607a75` test relinked the two local runners with the
production window object. All 242 packaged source inputs matched
that tree after line-ending normalization. Only `host/window.cpp`
changed from the `f04b0f3` runtime. Both Guide saves passed with
3.423 / 3.904 ms between menu and key service. The US `newest` load
matched all five captures. The PAL process selected Intel UHD 770
DX12 and logged nine compiled shaders before the same NVIDIA
`0xc0000005` at `nvwgf2umx.dll+0x80EC56`, before loading the state.

Using this fourth real fault log, manual DX12 left the preference
alone. Auto selected Vulkan on UHD 770 and retained it after success.
Two new processes loaded the same PAL save from frame 360 through 600
with all four pictures identical to the DX12 save run, 76 VU programs,
3,538,960,588 cycles, 230,400 exact stereo frames and seven unchanged
files. Linux v0.1.1 CPU GS independently loaded that same Windows state,
matching all four pictures, the cycles and the full audio tail. These
headless tests establish state compatibility and recovery. They exclude
speaker timing.

The DX12 repeat used copies of the original two saves and both card
snapshots. The PAL startup load passed. Both menu rewinds, threaded F8
loads and damaged-state rollbacks also passed. All ten cases now have a
passing result, with one additional failed PAL attempt. The eight window
tests matched every active audio block, with zero underruns and drops.
Menu-to-service waits during rewind were 446.158 / 438.207 ms (US / PAL).
Both resumed after 64 ms of device priming. The two intentionally
damaged states and all seven original files retained their hashes.
Use `--require-menu-hold` to require the pause marker even on a fast save.

### Input after state restoration

On Linux x64, PAL v0.1.1 CPU GS, save a Tsukuba ride at 4410 while
holding Cross from 4340. Reload to 4530 with neutral controls, first
with `--record`, then with `--no-record`. Compare both to a third
process holding Cross from 4411. Use the same RTC and capture every
15 frames. With recording off, an idle pad matched the full throttle
control in 8/8 pictures and all 115,200 stereo frames. It differed
from the released control in 8/8 pictures and in sound. The recorder
normally sends both current pads on the first frame, masking the bug.

`resume-input.patch` requests a fresh sample of both host ports after
the last state section loads. The replay still controls its own input.
No new fields are written to the state. `tools/check_runtime.py` inspects
the SIO2 state after releasing Cross and left steering, after F8 and
after a new brake and right steering input. The original build failed
on the released input on both Windows and Linux. The Linux candidate
passed all three cases and the existing audio, graphics and save tests.

On the same PAL state (`5d621350f47f3e2bc867e302f710a4f297a77fdd6f4696ac0621838065e2ef80`),
the relinked Linux runner matched the released control in 8/8 pictures
and all 115,200 stereo frames with recording off. Holding Cross matched
the original full-throttle run instead. All runs reached 26,719,096,367
cycles without a dispatch miss and reused 76 VU programs.

Windows 11 x64, RTX 4070 Vulkan 621.47, 1×. Repeated the comparison
with local `b607a75` and `95a38f4` runners. The state was byte-identical
between builds for each region. In Laguna, press Cross from frame 4100,
save at 4170 and compare through 4290. In Tsukuba repeat the Linux route.
Before the fix, neutral input with recording off matched held Cross on
both discs. With the fix it matched the released reference on both:
8/8 captures each and exactly 96,000 US and 115,200 European stereo
frames. Holding Cross still matched the old throttle control in both
cases. An initial US CPU GS trial timed out under memory pressure before
reaching the save frame; it contributes no result to this comparison.

The corrected local Linux PAL runner also completed the standard
4290 → 5090 route with 16 captures, 76 VU programs, 30,022,110,767
cycles and all 768,000 stereo frames matching the reference.

On the local Windows `95a38f4` build, the RTX 4070 Vulkan suite
passed all ten regional quick-save processes in a single run with
`--require-menu-hold`. The eight windowed cases passed guest PCM,
device output and queue checks. The final rollback protected nine files.
Menu-to-service waits for save and rewind were 4.753 / 5.151 ms US,
3.830 / 5.720 ms PAL. Median system CPU usage was 73.54%, minimum
available RAM 1,826 MiB, peak commit 86.43%, longest independent
`DwmFlush` 15.287 ms. This is a passing run under load; the previous
long DWM stalls remain unexplained.

The in-race F8 test starts at 4050 US or 4290 PAL. Hold Cross from
4100 or 4340 for 71 frames, request F5 on the last held frame, then
F8 sixty frames after the save. Run without recording. The actual
F5 files matched the startup test's state bytes for each platform and
region. On RTX 4070 Vulkan (both discs) and Linux CPU GS (PAL), every
old runner matched the held reference for the next 120 frames after F8.
Every corrected runner matched the neutral reference: eight pictures
per test and all 96,000 or 115,200 stereo frames. None of the eight
pictures matched the opposite control in any process.

To repeat with a prepared slot and the cardless v12 checkpoint from
`check_hardware.py`, use a private directory outside the installation:

```text
python tools/check_resume_input.py SLOT DISC CHECKPOINT WORK --api vulkan --adapter 4070
```

Use `--api software` alone for CPU GS. The F5 file supplies all three
new processes. The test checks the actual neutral pad packet in the
recording, separates held and released by picture and audio, and checks
the input state, receipt and F5 file for changes. Keep the output private.

Four local RTX 4070 Vulkan Standard steering runs on the US checkpoint
matched 36/36 input checks, 540/540 returns and the reference PCM
each. At 1×, Immediate predecode/direct gave 59.97/59.96 FPS and Fifo
59.98/59.97. Slowest 1%: 49.93/56.82 and 48.10/59.14 FPS. Worst frame
23.47 ms, worst return gap 29.912 ms. No audio underruns or drops.

## Windows 11 x64, i7-12700, 32 GB

**Actions `0c5cc23`, DX12, three jobs.** Both updates used the Windows
package entry points in existing multi-installation test profiles. Each
step checked the old receipts, cards, key settings and mod. After setup
the new receipt was also protected. All runs used the intended cache.

| Disc / previous package | Before (s) | Prepare (s) | After (s) | Rollback (s) | Forward (s) | Protected hashes after setup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| USA `46e9672` | 22.1 | 1018.0 | 17.7 | 17.5 | 20.7 | 6 |
| PAL `b9599c6` | 19.9 | 716.7 | 19.8 | 19.7 | 19.6 | 7 |

Each USA launch produced 594 pictures and consumed 9.81 s of sound;
each PAL launch produced 595 and consumed 11.82 s. No underruns or
drops. Both builds passed the two-track warm-up, independent reload
(75 USA, 76 PAL) and narration handler checks. The local runner SHA-256s
were `2e000fe08094b61e415c7712fb8aab07531e76f8f882e14fd46a7112e4b49d34`
and `481e3c94eec380055e8e4ec87283dabff928276218244060e8963383d48b3448`
respectively. These identify local builds, not files in the downloads.

On these two installed builds the ten-process quick-save check passed
again: save, fresh newest, menu rewind, threaded F8 and rollback after
partial restore. Menu/F8 waits were 168/164 ms USA and 178/169 ms PAL.
Priming took 64/43 ms respectively; each successful rewind discarded
56–77 ms of pre-load sound. All captures and guest audio matched. The
eight window runs passed the device comparison, with no underruns or
drops. All nine protected files retained their hashes.

**Clean PAL install, Actions `b9599c6`, DX12, three jobs.** The standalone
EXE and extracted Easy Setup both identified both discs. Concurrent first
launches downloaded the four tool archives once. After interruption a
direct launch refused in 1.0 s. Resume 470.8 s, warm prepare 3.5 s, direct
16.9 s, damaged-cache refusal 1.4 s, repair 190.9 s, relaunch 21.0 s.
Both sessions produced 595 pictures and consumed 11.82 of 11.86 s of
game audio without drops or underruns. Card, bindings and mod retained
their hashes. The repaired cache passed the 68 + 8 → 76 VU check and
all four narration call sites matched the translated program.

`tools/check_regions.py` added the US disc to that PAL profile. Direct
launch refused the unprepared disc. A separate setup warmed 69 + 6 US
programs. Four launches (PAL → US → PAL → US) each loaded the correct
11 libraries, 76 / 75 programs, card and quick-save path. All six hashes
(two receipts, two cards, bindings and mod) survived. PAL produced 595
pictures each time, US 594. The device consumed 11.82 / 9.81 / 11.80 /
9.81 seconds of game sound with no drops or underruns.

**Windows upgrade, `46e9672` → `b9599c6`.** `tools/check_upgrade.py`
used the public EXE, the two-disc Actions EXE and the existing US gold
profile. DX12 with two build jobs: baseline 21.8 s, preparation 751.9 s,
candidate 22.4 s, rollback 20.4 s, forward 21.6 s. The new translation
used a separate slot and passed the 69 + 6 setup check. Both receipts,
card, controls and mod survived. Each play session loaded the intended
slot, produced 594 pictures, queued 9.86 s of audio and read the card
without writes, audio underruns or drops.

**Clean Actions installation, `46e9672`.** `tools/check_install.py
--interrupt --concurrent --api vulkan --jobs 3` with the portable EXE,
Easy Setup ZIP and an N-1 gold card copy in a new path containing spaces
and brackets. Both processes started the four tools with one download per
archive. Direct launch refused the interrupted build in 2.4 s. Resume took
952.2 s, verification 5.6 s and direct launch 13.8 s. After corrupting an
EE unit and removing one VU library and the runner, refusal took 1.4 s,
repair 115.2 s and relaunch 14.1 s. Each run loaded 69 vector programs
from nine libraries, read 391 pages without writes, produced 594 pictures
and consumed 9.80 s of sound without underruns or drops. The card, key
bindings and mod retained their hashes. Other QA jobs ran concurrently.
The clean and upgraded slots had identical generated translation units.

**Package-only upgrade.** On the clean profile, `tools/check_upgrade.py
PREVIOUS CANDIDATE ISO PROFILE --api vulkan --reuse` tested the Actions
EXEs at `46e9672` and `40f9316`. Baseline 13.8 s, setup 3.7 s, update
13.1 s, rollback 13.2 s, second update 13.1 s. All four launches used
the same slot and produced 594 pictures, with 9.80–9.82 s of guest
audio consumed, no underruns or drops. The only receipt, card, key
bindings and test mod were byte-identical throughout.

**Setup verification in `09a48df`.** Warm-up now checks one complete
compiler report per library and reloads them in a separate CPU GS process
before publishing a new installation. With a private copy of the clean
runner and generated game, 4,500 refreshes yielded 4,494 pictures and
22,118,473,697 cycles. All 69 compiled programs in eight libraries loaded
in the one-refresh check; neither run created a card. In a separate
nine-library fixture, truncating a DLL left a process that exited normally
with only 67 of 69 programs loaded. The new check rejected it.

Local 0.1.0 upgrade from the previous development installer: baseline
15.5 s, prepare 1,095.2 s, candidate 15.7 s, rollback 16.6 s, forward
16.6 s. The two receipts, card, key bindings and mod retained their hashes.
All four sessions passed the 600-refresh and audio checks. The installer
finished its last warm-up batch at 114.5 s, with 4,494 new pictures in
4,500 refreshes, 22,118,473,697 cycles.

The Actions ZIP and portable EXE at `46e9672` reused the upgraded slot.
Both loaded 69 vector programs from eight libraries. The ZIP profile with
1440p, 16:9, 1×, quick startup, Fifo and racing triggers applied on Vulkan.
The portable EXE used classic controls and SDL with VSync off on DX12.
Both retained all five hashes, with 594 pictures and 9.81 s of guest audio
played without drops or underruns. The first 1440p attempt alongside other
graphics tests and compilation had one underrun at frame 68 (0.61 s of
silence). The repeated pair passed after the other graphics work ended.

Local Windows package after `8f2efab` (EXE `73b83609…`, Easy Setup
`60bdd23d…`), `tools/check_install.py --interrupt --concurrent --api vulkan
--jobs 3`. Two first launches installed the four tools with one download per
archive. Direct launch rejected the interrupted setup in 4.6 s. Resume took
1,268.7 s, warm verification 6.3 s, direct play 15.1 s. Damage to one EE
unit plus missing runner and VU library: refusal 1.9 s, repair 157.2 s,
relaunch 15.3 s. Both runs passed with 594 pictures and 9.81 s played
in 9.79 s without drops or underruns. Card, bindings and mod retained their
hashes. This test and the SDL benchmarks below overlapped.

The repaired runner used a **copy of the installer's own warm-up cache**
for the frame-4050 Laguna pressure replay. On RTX 4070 Vulkan, default
960×720 Mailbox, 1×, quick startup: 69 programs in nine libraries, no new
builds, zero interpreted VU calls, 540 WebGPU returns, 59.90 FPS, 1% low
55.32, worst frame 18.42 ms. All 36 checkpoints, GS counts and guest
PCM matched. No underruns, drops or discarded samples.

`tools/check_install.py`, local pre-`05ae30d` Windows EXE and matching ZIP,
Vulkan, 3 jobs, gold card copy in a path containing spaces and brackets.
Cold setup took 5,113.5 seconds under load, warm verification 32.2 s, direct
play 21.4 s. With a corrupt EE unit and missing VU library and runner, direct
play refused in 8.4 s and cleared the receipt. Repair took 747.3 s, relaunch
20.5 s. Both runs loaded 66 programs from 12 libraries, reached 600 frames,
594 pictures and 2,949,134,438 cycles, and read 391 card pages without writes.
9.86 seconds of sound in 9.79 and 9.87 seconds, no underruns or drops. The
card, key settings and unrelated mod retained their hashes throughout.

A separate Windows install was interrupted after the first EE object.
Direct launch refused the partial install. Resuming produced a working
slot with 52 VU programs from four libraries, the same 600-frame result
and 9.86 s of audio in 9.79 s without drops or underruns.

`tools/check_upgrade.py`, previous local EXE → Actions `05ae30d`, Windows
Vulkan: baseline 25.5 s, new preparation 2,445.9 s, candidate 15.6 s,
rollback 16.2 s, forward 19.2 s. The two ready receipts, card, existing
backup, key bindings, wheel settings and unrelated mod retained their hashes.
All four sessions passed `verify_session`: 594 pictures, read-only card,
9.86 s of sound in 9.83 / 9.79 / 9.79 / 9.81 s with no drops or underruns.

RTX 4070, driver 621.47, Vulkan. A 2560×1440 window at 4:3 used
1920×1440. 3840×2160 filled at 16:9. 3440×1440 and 5120×1440 both
centered 2560×1440 at 16:9. 5120×1440 at 4:3 centered 1920×1440.
Desktop fullscreen used 2560×1440 at 16:9. These are guest aspect requests
and measured viewports, not a native ultrawide camera.

The Windows runner prepared by Actions package `05ae30d` repeated the
Laguna trigger route with Immediate and the virtual wheel route with Fifo.
All four trigger and eleven wheel events passed in pressure mode. Both
produced 540 new pictures, 18 captures and 22,560,841,697 final cycles.
The wheel trace showed a connection with motor output disabled.

On `46e9672` the same two tests loaded 69 vector programs from a copy
of the new slot. All 18 trigger captures and all 18 wheel captures matched
their respective earlier routes byte for byte. The pressure traces, picture
counts, cycles and input-only wheel behavior also matched. Restoring Tsukuba
at 12000 with Start at 12960 and Cross at 13140 matched all 22 fixed-build
captures through 13320, including pause and resume (65,470,524,873 cycles).

**Classic controller, Windows Vulkan.** Restore Laguna 4050 with
`--desktop --classic --frames 5040 --every 60 --capture-audio` and
`PS2_PRESENT_MODE=immediate`. Unplugging at 4160 released Cross 20
frames before the requested hold ended. The replacement pad navigated
Continue → Exit → Continue without leaving the race, resumed and braked
to 0 mph. All 12 input transitions passed. For the Fifo control replace
`--classic` with `--route idle --window`, then add `--press` for each of
`4101:cross:60 4201:start:12 4321:down:12 4441:up:12 4561:cross:12
4681:square:300` (the game reads SDL state on the following frame).
Both produced 24,772,681,697 cycles, 17 identical captures and 792,000
identical stereo frames of guest PCM, SHA-256
`0345ff898f322648a2004579d23d81b0b31e5a47ff07f0bfeb251a220675e9ac`.

`tools/check_video.py` uses a frame-4050 Laguna state. F1 switched 1× to 2×
and reset picture filters without changing scale or button bindings. Allocation
and shader failures at startup and on a live switch all yielded the same three
1× frames. A missing Vulkan ICD selected DX12; the next launch reused it, a
manual Vulkan launch took priority, and auto kept DX12. SDL Direct3D reported
VSync flags 1 and 0, WebGPU Fifo and Immediate. The four sets of three captures
were identical. 3×, 4×, 6× and 8× reached the requested resolution; the last
two reserved 576 and 1024 MiB. No real-time claim for high scales.

`46e9672`, RTX 4070, 1280×720 window: repeated the 19 VSync, API recovery,
F1, fault and gain cases with a copy of the eight-library cache. All passed,
including three distinct guest pictures identical across both VSync choices
and both presenters. `tools/check_race_audio.py` also passed on four new
9-second captures: coast, throttle and upshift, braking to idle, pause,
navigation effects and resume.
On the clean install, all 12 additional 3×–8× comparisons passed (worst
channel mean error 5.006). F1 1× → 2× produced 390 pictures, 391 display
dispatches and 390 returns with the expected guest PCM. No underruns,
drops or discards during the 3.87 s menu interval.

`tools/check_video.py --only switch-audio menu faults`, warm Laguna,
Vulkan Immediate, quick startup. Previously the first 1× → 2× build ran
**after** closing F1, leaving 1.39 s of silence and an underrun at 4073.
`menu-scale.patch` runs the change on the window thread while F1 still
holds the guest and its audio queue. The menu now stayed open for 4.1 s
including the 2.23 s shader build. Both runs reached 4440 with 390 pictures,
390 WebGPU returns, 21,823,561,697 cycles and identical 6.50 s guest PCM.
The new run consumed 6.44 s, played as 6.53 s without underruns, drops
or discards. Menu time is included in the 4,114.93 ms longest interval.
The separate capture run saved 2×, and both rejected live switches kept
the previous saved setting. All four failure paths had identical 1×
captures at 4080, 4140 and 4200.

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
tempos 0.8022/0.6661, queues 79/72 ms, zero underruns and drops. In a
loaded RTX 4070 NTSC boot with extra shader
prewarming disabled, `tools/check_movie.py` found 36 exact PCM matches
from frame 600 to 2700, with 4.450 ms relative device/frame drift range.
This run **failed** overall: a 3,384.86 ms stall at frame 44 drained the
queue before audible music. The measurement does not establish absolute
screen-to-speaker latency.

### Short clock delays and movie playback

`46e9672`, RTX 4070 Vulkan Immediate, 1280×720, native scale and 69
precompiled programs from the clean setup. Full shader preparation passed
at 60.00 FPS (1% low 56.51, worst 28.52 ms, 36 anchors, 1.340 ms drift
range). The first quick-start attempt **failed** at 2674: a 14,921 ms
present following a 0.5 ms submit, one underrun and 14.667 s of silence.
The 36th anchor moved outside tolerance (21.482 ms range). Both boots
produced all 2,754 pictures, dispatches and returns with identical guest
PCM and zero interpreted VU calls. These counts alone do not prove sync.

Three consecutive quick-start repeats met the one-frame drift limit
with 36 anchors apiece and no audio underruns, drops or stalls over
100 ms. The second enabled diagnostic hitch logging at 40 ms.

| Vulkan | FPS | 1% low | Worst frame (ms) | Drift range (ms) |
| --- | ---: | ---: | ---: | ---: |
| Immediate | 59.99 | 47.94 | 32.08 | 16.620 |
| Immediate, diagnostic | 59.94 | 47.67 | 58.69 | 4.354 |
| Fifo | 59.99 | 56.50 | 21.88 | 1.020 |

The long pause did not recur here. Its root cause remains open.

`12c3ebd` plus present trace, audio recovery and `audio-jitter.patch`
(local Windows runner `d756a9b5…`). A late 1,815-sample interval followed
by 392 and 193 samples reproduces a real 37.81 ms wake-up delay. Previously
30 of 32 callback size/phase combinations unnecessarily stretched sound.
Starting WSOLA is now deferred for a short delay only if cadence is healthy
and a full callback plus the search window remains buffered. The first
attempt regressed 46 FPS at 50 Hz, 1024 samples (RMS 0.0560 vs 0.055 limit).
The final guard also checks the recent frame gap. All 32 cases preserved
the exact stereo sequence after startup. These, four restart cases, 104
cadence and 136 stall scenarios passed on Windows and Linux.

Three consecutive timed `idle` boots with the formatted card, warm VU,
RTX 4070 Vulkan Immediate, 1280×720, 1×, other work on the host. Each ran
2,760 frames with 2,754 pictures, display dispatches and WebGPU returns,
zero interpreted VU calls, underruns, drops or queue resets. All 36 unique
PCM anchors matched from frame 600 to 2700. All runs met the one-frame
drift bound and the 100 ms limit on both interval series.

| Shader preparation | First return s | FPS | 1% low | Worst frame / return gap ms | Drift range ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard | 7.475 | 60.00 | 55.98 | 24.91 / 30.410 | 0.680 |
| Quick | 1.794 | 60.00 | 56.94 | 33.47 / 29.004 | 1.120 |
| Standard | 2.356 | 59.98 | 53.91 | 47.13 / 62.479 | 5.672 |

With the same guard and a deliberate callback outage, `check_audio_resume.py`
passed both pacing modes again. Clock / audio: longest hold 92.28 / 263.10 ms,
final four-second median queue 66 / 69 ms, one dry event at 4261 each,
0.501 s discarded each and 52,832 / 51,808 stereo frames dropped during
the outage. This tests recovery, not uninterrupted sound while unplugged.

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

### Reproducing the hardware check

Use the source checkout matching the package. Prepare one retail v1.00
disc normally. Set `CXX` to the compiler used by the installer and point
`slot` at its fresh `cache/setup/<id>` folder containing `ready.json`.
Choose a private, writable `work` directory outside the installation.

```sh
python3 tools/check_hardware.py "$slot" "$iso" "$work" --api vulkan --adapter Radeon
```

Replace the last four arguments with `--api metal --adapter Apple` on
macOS or `--api dx12 --adapter 4070` for the tested Windows configuration.
Use `--api dx12 --low-power --adapter 770` to request the integrated
GPU on the dual-GPU test PC. The adapter string checks the device
actually used in every run. Use `--modes fifo` if the display does not support
Immediate and record the missing mode. Review the saved pictures for
motion, speed, braking and the timer. The tool uses a private copy of
the VU cache, no player card, a fresh race and a direct-sampling reload
before timing both presenters. Keep the output private.
For USA, add `--wheel` to use the virtual wheel and independent pedal
axes on the continuous ride and the matching steering recording on
reload and in the timed matrix. The PAL route has no wheel recording.

The USA run sets `--rtc 1797969482` on fresh boot. At guest second 67
the time is part of the RAM slice checked at 4110. With a different
clock all 153 sampled pictures and the PCM matched, but the recording
correctly failed at 4110. With the original clock all 36 checks matched.
The legacy v11 state and v12 state have different expected first stereo
samples. Each version is checked against its own full PCM digest.

**December 26, Laguna checkpoint selection.** With identical clocks,
inputs and frame counts, the Intel UHD 770 and RTX 4070 DX12 boots
left 221 and 41 differing bytes in EE RAM slices 51 and 62 respectively.
They enter the replay check at 4083 and 4094. Using the RTX recording
on the Intel state failed at 4095 on both `0c5cc23` and the candidate,
before the first accelerator input. In throwaway copies, substituting
either slice alone still failed at 4095; replacing both reproduced
all 36 original checkpoints. No modified state is used for acceptance.

The test selects the Intel recording by the two slices **at boot**.
The GPU used to replay a state can differ. The Intel recordings contain
the same controller inputs and timestamps as the original pressure and
steering recordings. Only the chained checks from 4095 onward differ.
Unknown states still have to pass the original checks. This selection
is confined to the benchmark and never affects disc identification.
Both recordings passed all 36 checks on Intel Vulkan, RTX Vulkan and
the previous Intel DX12 runner. Both matched GS totals and 432,000
stereo frames. Intel Vulkan direct sampling matched its own predecoded
images 18/18 for each input. Across APIs, 3/18 pressure images differed
from Intel DX12, by at most 24 channel values per image (maximum
absolute channel error 16/255). Cross-API comparisons are reported
separately from exact same-API comparisons.

**Windows `0c5cc23`, RTX 4070 DX12 1×, quick startup, 1280×720.**
US Laguna (virtual triggers) and PAL Tsukuba (scripted throttle and
brake) reached 4590 and 5090 from boot. Direct sampling from 4050/4290
matched 18/18 and 16/16 predecoded images and all 432,000/768,000
stereo frames of continuous play. Seven negative controls per disc
rejected a card argument, card traffic, a stray card, disabled predecode,
a missing save event, a v11 header and a flipped bit at the first audio
sample after the checkpoint. The PAL route can be silent about the
absence of a card; the test checks the command, card activity and files.

| Route / presenter | FPS off / on | 1% low off / on | Worst frame ms off / on | Returns off / on | Worst return gap ms off / on |
| --- | ---: | ---: | ---: | ---: | ---: |
| USA Standard | 60.03 / 59.91 | 58.68 / 58.86 | 18.05 / 17.51 | 540 / 540 | 18.509 / 20.369 |
| USA SDL | 60.01 / 59.90 | 56.94 / 58.14 | 18.82 / 18.05 | 538 / 539 | 33.131 / 21.208 |
| PAL Standard | 49.90 / 49.94 | 48.45 / 48.28 | 21.52 / 21.51 | 800 / 800 | 28.086 / 23.455 |
| PAL SDL | 49.92 / 49.89 | 48.42 / 48.77 | 21.42 / 21.51 | 798 / 798 | 34.627 / 23.356 |

All eight matched the guest workload, full PCM and device mix. No
interpreted calls, new compilation, stalls over 50 ms or audio loss.
USA/PAL system CPU medians 14.1/13.5%, minimum available memory
13,438/13,946 MiB. On Linux `0c5cc23`, CPU GS, both the pressure and
steering recordings matched 36/36 checks, 22,560,841,697 cycles and
their distinct v12 PCM digests. The 18 pressure images differed from
Windows DX12 by at most 0.099 mean absolute byte levels per image.

### Matched input and end of presentation

**Steering, Windows `46e9672`.** To repeat the timed comparison use
`tools/check_timing.py RUNNER ISO GAME STATE CACHE --input wheel
--single-scale --devices high --presenters standard --rounds 1
--require-continuity`. The input file records the values the guest saw,
including five refreshes at each steering lock, not the physical wheel.
The live virtual-wheel capture matched all 11 transitions. With the
installer cache and 1280×720 window, all four RTX 4070 runs matched
36 checkpoints, 22,560,841,697 cycles, 49,859,933 primitives, 118,026
raster and 9,603 decode dispatches, 540 pictures and WebGPU returns, and
432,000 stereo PCM frames. Zero interpreted calls, stalls over 50 ms,
underruns, queue resets or drops.

| API | FPS off / on | 1% low | Worst interval (ms) |
| --- | ---: | ---: | ---: |
| Vulkan | 59.89 / 59.92 | 58.84 / 58.67 | 17.17 / 17.36 |
| DX12 | 59.89 / 59.96 | 56.08 / 51.18 | 20.49 / 25.80 |

Separate `--window --every 30 --capture-audio` runs matched all 18
screens byte for byte between VSync settings on each API. Across APIs
12 screens matched exactly; six differed by 2–8 pixels out of 286,720
each (worst mean absolute channel error 0.000314 on a 0–255 scale).
The strict cross-API hash comparison failed. Guest PCM was identical.

Low Spec on UHD 770 DX12, Immediate, 640×480 window, 1×, warm VU,
`ps2run-menu` (`6d26206a…`). With a separate render thread: 53.00 FPS,
1% low 16.77, one 184.47 ms frame, maximum return gap 40.109 ms.
Single-threaded emulation: 54.30 FPS, 1% low 40.20, worst 26.00 ms,
maximum return gap 29.355 ms. Both matched all 36 checks, 540 pictures,
540 API returns, 118,037 raster and 9,615 decode dispatches and the guest
PCM below. Zero dry events or drops, 8.96 s of sound played as 9.98 and
9.83 s respectively. These are short trials, not full-speed guarantees.

Using `--auto-scale --timed` with the recorded input below, UHD 770 DX12
Immediate returned from 2× to 1× under load. The shared `check_auto_capture.py`
passed with `--expect 1 --require-spans --require-native-buffers
--require-clean-audio --max-frame-ms 100` (copy `boot.log` and `frames.txt`
to `runner.log` and `frames.csv`). The GPU retained the old programs, reused
the prepared native ones and resolved VRAM on device. 540 pictures and
returns, 541 display dispatches including the switch, one resolve. The
36 guest checkpoints, PCM and cycles matched. 45.07 FPS, 1% low 11.69,
worst 90.46 ms, nine frames over 50 ms, last 100 at 48.51 FPS. No drops
or dry events, but 8.97 s of sound played as 11.86 s.

Earlier, `--compare-startup` on the same adapter with DX12 Fifo alternated
standard and quick startup for three pairs. First guest return in seconds:
40.70 / 8.90, 24.04 / 7.29, 44.72 / 8.50. All six matched the guest
workload. Concurrent compilation makes these unsuitable for comparing
game speed; the second standard run had two underruns and 54 frames over
100 ms. Quick startup remains opt-in.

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

### Cold VU and the final picture

**Release `46e9672`, clean Windows installation.** Laguna 4050–4590,
1280×720, 1×, quick startup, Standard Immediate. Four separate empty VU
caches each built **55 programs in four DLLs**, with a complete compiler
report for every DLL. Every repeat loaded all 55, without interpretation
or new compilation. All 16 runs below matched the 36 checkpoints, guest
PCM, GS counts, 540 pictures, display dispatches and WebGPU returns.
Fifteen logs confirmed use of the Windows high-resolution timer. The
cold UHD DX12 run requested it but did not log creation. The timer is
created lazily only for a suitable remaining wait.
No audio underruns, drops or queue discards, but 8.96–8.98 s of guest
audio stretched to 27.37–36.69 s with the empty cache. These are stress
tests, not the normal installation path.

| Adapter / API | FPS cold → repeat | 1% low | Worst ms | >100 ms | Cold interpreted | Last build / process s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| UHD 770 DX12 | 14.54 → 48.30 | 7.79 → 30.14 | 170.00 → 33.99 | 9 → 0 | 805,796 | 59.2 / 60.02 |
| UHD 770 Vulkan | 15.07 → 41.64 | 8.11 → 36.16 | 190.64 → 27.95 | 7 → 0 | 805,796 | 83.0 / 83.95 |
| RTX 4070 DX12 | 19.53 → 59.95 | 10.60 → 58.77 | 149.39 → 17.34 | 1 → 0 | 725,293 | 110.7 / 111.44 |
| RTX 4070 Vulkan | 19.49 → 59.96 | 11.25 → 59.01 | 115.61 → 17.08 | 1 → 0 | 726,046 | 39.4 / 40.89 |

With the installer's own 69 programs, zero interpreted VU calls throughout.
Both Intel DX12 stalls occurred on refresh 4053 during startup. Return
gaps after the first present peaked at 37.55 and 47.18 ms respectively.

| Adapter / API | FPS off / on | 1% low | Worst ms | >100 ms | Guest audio played as (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| UHD 770 DX12 | 47.27 / 47.55 | 15.10 / 10.88 | 219.32 / 375.35 | 1 / 1 | 11.20 / 10.97 |
| UHD 770 Vulkan | 41.82 / 41.21 | 36.52 / 35.28 | 27.51 / 29.06 | 0 / 0 | 12.89 / 13.08 |
| RTX 4070 DX12 | 60.02 / 59.95 | 58.34 / 58.53 | 18.27 / 17.42 | 0 / 0 | 8.96 / 8.94 |
| RTX 4070 Vulkan | 59.89 / 59.90 | 57.51 / 58.23 | 19.37 / 18.23 | 0 / 0 | 8.94 / 8.94 |

In the matched 420-interval interior (4111–4530), Intel DX12 averaged
48.09/49.08 FPS and Vulkan 41.76/41.05, with no >100 ms stalls. RTX
averaged 59.89–60.00 FPS across both APIs and modes over this interval.

On the RTX 4070, `--latency 1`, `2`, `3` with Vulkan returned 540 times
per run. FPS off/on: 59.90/56.20, 58.32/59.98, 59.95/59.96. No underruns,
drops, discards or >100 ms frames. One round cannot establish a preferred
latency. With `--timer-off` on DX12 Immediate, both logs confirmed no high
resolution timer: Intel 47.86 FPS (1% low 13.29, worst 275.10 ms),
NVIDIA 59.99 (59.20, 17.07 ms). Separate `--hitch-ms 40` diagnostics
traced the Intel frame-4053 wait to the first picture: 2.9 ms submission
and 440.7 ms presentation. This test changes submission timing.

DX12 Immediate with predecode versus direct sampling: RTX 59.94/59.91 FPS.
Intel 47.00/25.29 FPS: direct sampling **failed** audio continuity at
4456 with a 9,250.5 ms present after a 1.6 ms submit. This is a second
long present stall on a different API and adapter from the opening movie.
Guest audio and geometry matched; the device produced 9.15 s of silence.

Three more alternating DX12 Immediate pairs on Intel, same inputs:
median FPS 47.10 predecoded / 45.28 direct. All six had one long
startup frame at 4053 (314.51–501.35 ms), followed by 540 returns
with gaps no longer than 40.008 ms. No audio loss. 8.95–8.97 s of sound
played as 10.92–11.56 s. The nine-second stall did not recur. During
these pairs and the six RTX retries below, system-wide CPU use sampled
every 0.5 s was 40% median, 76.1% peak; 6,162–9,766 MiB RAM available.

**Earlier builds and regression controls.**

On an empty cache a completed replay could report only 49,777,860
primitives despite matching every input checkpoint, frame and audio sample.
`quick::replay_end` and the frame cap now let VU finish before halting.
The last render fence precedes the GS counters. The benchmark checks
49,841,318 primitives **and** every register write count against the
single-threaded interpreter and compiled runs. Threaded exit also waits
for pending builds when requested. Interpreter warm-up records indirect
targets so the first compiled caller does not need another build.

`tools/check_timing.py --single-scale --rounds 1 --devices high low
--apis vulkan dx12 --cold --presenters standard`, 1280×720, 1×, under
load. Standard Immediate with an empty VU folder → immediate reuse of
that folder, before the SDL ring and final diagnostic ordering changes.
Each pair matched 540 pictures and display dispatches, 118,037 raster
and 9,615 decode dispatches, 36 checkpoints and guest PCM. All four
repeats had zero new builds, interpreted calls, underruns or drops.

| Adapter / API | FPS cold → repeat | 1% low | Worst ms | >100 ms | Cold interpreted | Cold underruns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| RTX 4070 Vulkan | 19.61 → 59.97 | 5.75 → 58.15 | 251.15 → 18.03 | 28 → 0 | 369,066 | 2 |
| RTX 4070 DX12 | 15.26 → 59.94 | 6.56 → 58.67 | 207.32 → 17.13 | 44 → 0 | 537,465 | 7 |
| UHD 770 Vulkan | 18.16 → 38.33 | 9.31 → 32.49 | 120.46 → 31.50 | 4 → 0 | 496,423 | 0 |
| UHD 770 DX12 | 13.82 → 47.61 | 7.19 → 12.62 | 150.42 → 298.09 | 165 → 1 | 468,018 | 23 |

Cold means restoring directly into a race without setup. The cold Intel
DX12 process took 596.8 s end-to-end despite a 39.0 s timed segment;
its final compiler message cut off at +73.3 s. Cause of that exit
delay unconfirmed. All four historical cold logs end partway through
the fourth compiler message. `check_timing.py` now requires one complete
report per cold DLL and matching library and program counts on reload. It rejected
those four logs and accepted all four repeat logs. The compiler now
finishes logging before notifying
the waiter. The synthetic window test on Windows and Linux checks both
the complete build report and a second process loading the two programs
without interpreting either. Six additional Windows cold/repeat pairs
passed. The previous Windows build truncated five of six final reports
and once timed out at 180 s. Logs are retained separately for both runs.

### SDL copy queue

`46e9672`, same nine-second Laguna route and 69-program setup cache as
above. Every run matched guest work and audio, with 540 pictures and
display dispatches. SDL returns count calls, not physical refreshes.

| Adapter / API | FPS off / on | 1% low | Worst ms | >100 ms | Returns | Underruns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| UHD 770 DX12 | 59.90 / 60.02 | 54.19 / 52.34 | 19.85 / 24.00 | 0 / 0 | 538 / 538 | 0 / 0 |
| UHD 770 Vulkan | 50.74 / 50.57 | 40.63 / 37.76 | 29.04 / 39.46 | 0 / 0 | 537 / 537 | 0 / 0 |
| RTX 4070 DX12 | 59.89 / 51.06 | 37.01 / 6.68 | 39.85 / 260.72 | 0 / 5 | 538 / 534 | 0 / 2 |
| RTX 4070 Vulkan | 59.95 / 58.52 | 56.23 / 23.68 | 19.58 / 45.46 | 0 / 0 | 539 / 535 | 0 / 0 |

RTX DX12 Fifo **failed** continuity. Five stalls between 4245 and 4260
included waits on both the window and sound threads and 0.31 s of
silence. No dropped or discarded samples in any of these eight runs.
Three more alternating RTX DX12 SDL pairs gave 59.94/59.96 median FPS,
58.84/58.67 median 1% low, worst frame 17.50 ms, worst return gap
35.499 ms, 527–539 returns, no stretching, underruns or drops. These
retries do not establish that the earlier interruption is fixed.

On RTX 4070 a full three-slot ring could skip copies, e.g. 536 display
dispatches for 540 pictures. Wait for the oldest submitted copy when
full even at 1×. `--single-scale --rounds 3 --devices high --apis vulkan
dx12 --presenters sdl`, local `f4e66595…`, alternating order. Five runs
logged the wait. All twelve matched 540 display dispatches, guest work
and sound, zero interpreted calls, >100 ms stalls, drops and underruns.
Medians except ranges and worst intervals:

| API / VSync | FPS | 1% low | Returns/s | Returns | Worst frame / return gap ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Vulkan off | 58.91 | 25.46 | 55.25 | 495–515 | 62.18 / 74.34 |
| Vulkan on | 59.90 | 54.40 | 57.53 | 485–523 | 67.27 / 83.18 |
| DX12 off | 59.94 | 47.27 | 57.23 | 492–517 | 26.27 / 38.05 |
| DX12 on | 59.90 | 54.17 | 57.66 | 506–519 | 34.81 / 35.88 |

SDL can combine pictures after readback. One Vulkan Fifo run averaged
47.91 FPS. Do not equate complete dispatch counts with display refresh.

On Intel UHD 770 DX12 at 1×, a warm Immediate run returned only 423
times for 540 display dispatches, below the 432-return check. When two
copies finish together, consume the older one first and retain the other
for the next refresh. The ring still holds at most three copies. Retest:
`--single-scale --rounds 3 --devices low --apis dx12 --presenters sdl`,
local `978c792b…`, driver 101.7092, 1280×720, concurrent compilation.
All six matched the guest workload, PCM and 540 display dispatches, with
537–538 returns, no interpreted calls, dropped or discarded samples or
underruns. Median Immediate/Fifo FPS 59.91/59.80, 1% lows 45.24/45.62.
The third pair had one frame over 100 ms each (156.91/413.83 ms).
Six control runs (`f4e66595…`, same state, input and 92-program cache)
returned 457–506 times. The control and candidate batches had different
background loads. The gain is in picture retention; stalls remain.

### Two-lap Motegi timing

Use the USA initial profile, `tools/routes.py RUNNER ISO GAME --desktop
--route save-replay --card INITIAL --cache PRIVATE_VU --timed`, then
`tools/check_motegi.py OUTPUT --warm` with a cache that has seen this race.
The check requires the whole ride from power-on, matching buttons, GS
register counts, guest PCM, cycles, card operations and pre-save backup.
The saved image is compared to the known playable result, normalizing
only the dates of nine directory entries and their first ECC triplets.
Three independent saves matched; a one-byte change in the replay failed.
Check ECC separately with `mcformat.py check`. The race window is bounded
by the first and last 120-refresh captures showing a running timer.

Windows `46e9672`, 1×, quick startup, 1280×720, RTX 4070 Vulkan Fifo:
81 programs loaded from 13 DLLs, zero interpreted calls. Refreshes
4440–14160 took 162.37 s for 162 guest seconds (59.86 FPS, 1% low
44.63, worst 131.92 ms). **Failed continuity** over the complete run:
18,834 WebGPU returns, 57.40 FPS, 1% low 10.68, five frame intervals
and five return gaps over 100 ms. Audio ran dry at 796, 1029 and 15738;
the device capture included 13.259 s more than the mixed audio.
All three gaps occurred between sound chip pushes within a refresh
(6.482, 6.843 and 0.458 s), with no corresponding long window wait
reported on those frames. No host telemetry was collected on this run.
The replay still matched and the card had 3,104 valid ECC pages, zero
errors. A saved result alone does not establish smooth playback.

UHD 770 DX12, SDL `direct3d` VSync on, `--hitch-ms 40`, same build,
settings and cache. **Failed continuity**: the race took 176.07 s
(55.20 FPS, 1% low 6.22); overall 57.39 FPS, 1% low 10.75, three
intervals above 100 ms. 18,831 SDL returns for 18,834 pictures. At
14042 the guest waited 13,154 ms for the window. The window measured
0.2 ms upload, 0.0 ms draw and 13,182.9 ms present. One underrun,
13.06 s silence, no drops. Concurrent builds; Windows performance
counters sampled about every 220 ms showed 229–3,741 MiB available
RAM and 48.7% median system CPU. During the long wait, 904–994 MiB
were available, median system CPU 25.9%, no game reads recorded.
These measurements locate the wait, not its cause.

Both rides matched every GS counter, 92,602,467,789 cycles, all 15,065,184
stereo samples and the same 6,912-byte replay file. The Intel card failed
the initial exact Vulkan image check. The difference beyond timestamps
was isolated to `icon0.ico` (11,220 vs 11,210 bytes), its directory
length and associated ECC. Decoding the 128×128 run-length encoded
icon showed 224 pixels changed by at most one level per 5-bit channel,
no alpha changes. The test pins the two normalized whole-card digests
separately. A one-byte replay mutation failed on each. Both cards passed
the filesystem and ECC checks.

`--playback DIR` additionally requires a fresh `play-replay` boot from
the exact card written by the run, with `--every 120 --capture-audio`
at 1× Vulkan. Both cards produced 435 reads without writes, 25,657,393,046
cycles, identical PCM (4,169,152 stereo frames) and 15 identical race
pictures at 3480–5160. The only visible differences were in the Intel
card's menu thumbnail. Substituting the other card failed both checks.

RTX 4070 DX12 Fifo with **only the installer cache**: 69 programs loaded,
six more compiled in three batches by +108.4 s. 42,565 interpreted calls
between frames 3970 and 6329, including 2,809 during the timed race.
The race took 163.17 s (59.57 FPS, 1% low 33.90). Overall 59.76 FPS,
1% low 41.22, 18,834 returns. **Failed continuity**: 646.44, 224.70
and 102.41 ms at 11745, 13240 and 16642, respectively, all after
compilation. The first stall interrupted SPU2 pushes for 640 ms with
9.3 GB of RAM available, no game reads sampled and one audio underrun
(0.448 s extra output). An independent `DwmFlush` observer stayed below
9 ms around each stall. The last stall coincided with <60 MiB available.
The same GS, PCM, cycles, card operations and normalized replay matched.

With the same US runner and DX12 Fifo settings, the two-track cache
loaded 75 programs from 12 libraries with **zero** interpreted calls or
new compilations. Full run: 314.05 s, 59.99 FPS, 1% low 57.40, worst
80.96 ms, 18,834 WebGPU returns. Race: 162.06 s, 59.98 FPS, 1% low
56.88. The mix and device PCM matched byte for byte with no underruns,
drops or discards. ECC and read-only replay passed. **Failed continuity**
on one 122.680 ms return gap at refresh 6709, followed by 74.15 ms of
window wait at 6711. System CPU median 17.2%, minimum available memory
12,426 MiB. The process read about 10 MB in the surrounding sample;
the same event was absent from the earlier test. There was no matching
compositor stall. The VU improvement alone does not explain the timing
difference under different host loads.

The same runner and 75-program cache also completed an ordinary window
run without frame, WAV or present tracing. It matched the GS counters,
92,602,467,789 cycles, 18,834 pictures, card operations, backup and
normalized replay. The device received 313.86 s in 313.98 s without
underruns or drops; 1.22 s stretched. Median system CPU 62.0%, minimum
available RAM 3,386 MiB, worst sampled `DwmFlush` 32.45 ms. This checks
normal playback under load but does not measure individual present gaps.

**Strict US retest passed** with the `0c5cc23` sound changes on RTX 4070
DX12 Fifo 1×. All 75 programs loaded from 12 libraries with no interpreted
calls or compilation. 18,839 intervals in 314.05 s: 59.99 FPS, 1% low
56.68, worst 75.94 ms. All 18,834 WebGPU returns recorded, worst gap
74.527 ms at refresh 13366. The earlier gap at 6709 did not recur.
Race 4440–14160 took 162.05 s (59.98 FPS, 1% low 56.19). All 313.877 s
of mixed and device audio matched, with 0.49 s stretched and no underruns,
drops or discards. Backup and 3,104 ECC pages passed; a fresh process
replayed 2:42.930 read-only with 43 captures and matching guest PCM.
System CPU median 18.2%, minimum available memory 5,349 MiB, worst sampled
`DwmFlush` 9.153 ms. This qualifies the run, not a general stall fix.

On a second warm Vulkan Fifo attempt with `--hitch-ms 40`, the last
flushed frame was 9960. `wgpuSurfaceGetCurrentTexture` aborted with
`Parent device is lost`. An independent `DwmFlush` call took 7.465 s
around the failure; the input card retained its hash. The cause remains
open. Replaying that diagnostic through the new Auto selector chose DX12
on the next launch and kept it for a second launch. Both showed 594
pictures and read 391 pages without writes. The first had an underrun
at 541, the second none. The reverse injected loss and manual overrides
passed `tools/check_video.py --only api` on the real Laguna checkpoint.
The recovery applies on a new launch, not mid-race.

### Return timestamps and audio recovery

The continuity checks compare the complete device PCM to the mix,
including its length. The only permitted extension is explicitly logged
post-halt callbacks matching the 96-sample fade and silence. Three otherwise
clean trials had 1,024 or 8,192 extra stereo frames. Mutating the mix,
fade or silent tail, or removing the shutdown record, failed the check.

Priming the UHD 770 DX12 swap chain with a black presentation before
boot did not resolve the startup stall. In three alternating pairs,
both builds exceeded 100 ms once: control 426.27 ms at 4053, candidate
486.57 ms at 4055. All six trials returned 540 times without audio loss.
The experimental change is excluded.

Three additional pairs used the actual blit shader for three pre-boot
presentations. Every run failed continuity: controls stalled for
335–405 ms at 4053, candidates for 445–464 ms at 4055. The latter also
produced 480–499 ms gaps **between** guest returns. All six matched
input, geometry, PCM and 540 returns without audio loss. This variant
is also excluded.

Three further pairs separated queue completion from the swap itself.
Waiting for the first DX12 submission on UHD 770 took 401–480 ms;
the following flip took 14–17 ms. On the next nine frames, waits were
18–25 ms and flips below 2 ms. All six runs stalled on 4053 with exact
guest workload and no audio loss. The first stall is already observable
before the flip. The diagnostic fence is not a fix.

Also primed the two split-raster variants in a private Intel DX12 build.
In three alternating pairs the wait at 4053 varied even on the control
(327 / 34 / 17 ms versus 136 / 27 / 17 ms with the change). All six
matched the workload, PCM and 540 returns. Both builds still exceeded
100 ms at least once. Available RAM fell as low as 266 MiB. No default
or shader change was made from this comparison.

Separately fencing the startup work on Intel DX12 cost 102–160 ms for
the initial draw and uploads, 0.23–0.88 ms each for split raster with
and without mipmaps, upload, palette, display, snapshot and decode, and
1.09–1.14 ms for state upload. In three pairs, frame 4053 still took
188 / 171 / 234 ms versus 165 / 220 / 212 ms on the controls. Both
sets passed the input, GS, PCM and 540-return checks without audio loss.
Median system CPU 61.5%, minimum available memory 663 MiB. The trace
also showed growth from 4 to 8 MiB of draw data and from 64 to 300 KiB
of parameters after startup.

Reserving 8 MiB and 512 KiB at initialization avoided both reallocations.
It did not remove the stall: three alternating pairs measured 357 / 390 /
459 ms on the control and 385 / 382 / 427 ms with the reservation, always
at 4053. Every run matched guest work and all 540 returns, with no audio
loss. Median CPU 43.2%, minimum free memory 3,443 MiB, longest independent
compositor wait 10.2 ms. The allocation change was rejected.

Three more pairs split the first queue submission into pending uploads,
compute and the final blit. A zero-command submission followed by a
device wait took **472.6 / 438.0 / 402.3 ms** before encoding the 600
compute commands. The first compute fence took 15.6–15.8 ms and the
blit fence 2.7–2.8 ms. The device reported **52.0833 ns per timestamp
tick**; multiplying the compute timestamp differences by this period
gave 15.0–15.1 ms. The independent compositor wait peaked at 8.754 ms,
median CPU was 38.5% and free memory stayed above 5,400 MiB. All six
runs matched the guest workload, PCM and 540 returns. These extra
fences are diagnostic only.

Nine separate submit-and-wait probes isolated the long wait to the end of
state upload: 1.02 / 468.73 / 344.83 ms. The other eight probes, including
acquiring the surface and writing the draw data and parameters, each
waited under 1 ms. The control peaked at 97 / 514 / 352 ms at 4053, the
instrumented runs at 36 / 36 / 58 ms elsewhere. A second test submitted
only the pending state writes before the existing idle wait. It measured
1.19 / 1.18 / 490.69 ms there, before play. All six runs in that second
test, including the controls, passed continuity. Median CPU 31.3%,
minimum free RAM 9,269 MiB and maximum compositor wait 9.808 ms. The
delay is intermittent; moving it into startup does not remove its cost.

**Conditional upload test.** On locally relinked `0c5cc23` with
`intel-state-upload.patch` and `gpu-timestamp-period.patch`, the startup
submission ran exactly once on each candidate and never on the installed
control. UHD 770 DX12 Standard 1×, three alternating pairs per region,
Immediate/Fifo/Immediate, v12 states above. All 12 passed continuity,
with 540 or 800 returns and no audio loss. The candidate reported
52.083332 ns per tick. CPU median 16.3%, available RAM ≥13,579 MiB,
longest `DwmFlush` 9.508 ms.

| Route / build | First return s | Median FPS | Median 1% low | Worst frame ms | Worst gap ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| USA control | 3.85–3.89 | 49.63 | 28.20 | 38.52 | 39.228 |
| USA candidate | 3.89–4.09 | 49.57 | 28.45 | 43.49 | 38.301 |
| PAL control | 3.89–4.11 | 44.80 | 25.08 | 42.53 | 45.492 |
| PAL candidate | 3.96–4.07 | 44.72 | 24.47 | 45.61 | 45.888 |

Frame 4053 took 16.50–16.52 ms and 4293 took 19.86–19.87 ms even on
the controls. This comparison checks scope and correctness; it cannot
establish that the hitch is fixed. US and PAL playback still stretched
to roughly 10.9 and 17.9 s respectively.

**Additional controls, same local candidate.** All 24 timed runs
matched the reference GS and PCM, passed continuity, and reported
52.083332 ns per tick on UHD 770 or 1.000000 on RTX 4070. Only Intel
DX12 submitted the extra initial upload. System CPU median 12.93%,
minimum available memory 12,058 MiB, longest `DwmFlush` 50.498 ms.
Values are FPS, Immediate / Fifo. The US controls use steering.

| Adapter / API / presentation | USA Laguna | PAL Tsukuba |
| --- | ---: | ---: |
| RTX DX12 Standard | 59.87 / 59.93 | 49.96 / 49.94 |
| UHD DX12 SDL | 59.95 / 59.96 | 49.90 / 49.04 |
| UHD Vulkan Standard | 42.79 / 41.94 | 32.50 / 30.91 |
| RTX Vulkan SDL | 59.96 / 60.00 | 49.93 / 49.89 |

Eight DX12 Standard Fifo sampling controls (predecoded / direct,
US pressure recording and PAL scripted input): UHD 49.49 / 46.98
and 44.91 / 42.93 FPS; RTX 59.94 / 59.93 and 49.94 / 49.94 FPS.
US and PAL had 540 and 800 returns respectively. On UHD Vulkan
Standard the 16-second PAL segment took 24.60–25.86 seconds of device
audio. Continuity alone does not establish real-time speed.

Earlier Windows process counters used the first `ps2run` instance.
When several runners were present those process samples are ambiguous.
The system counters and independent compositor measurements remain
usable. On December 26 the observer followed child PIDs and reset the
rate history when PID or creation time changed. The US boot and reload
gave distinct PIDs with peak sampled working sets of 787 and 186 MB.

**December 26, Intel DX12 1×.** Fresh local candidate runs reached
4,590 / 5,090 refreshes with 153 / 101 captures and four US trigger
transitions. The continuous audio tails matched 432,000 / 768,000
stereo frames. Both first direct-sampling replays failed with
`0xc0000005` at `nvwgf2umx.dll+0x80EC56`. The US process had not
reported an adapter; PAL logged Intel UHD 770, submitted the initial
upload once, loaded frame 4290 and crashed at 4844. The faulting module
alone does not identify the cause. Both actual logs selected Vulkan
for the next Auto launch in the new launcher test. A manual selection
left the saved preference untouched.

On the US fault log, Auto started the same Intel checkpoint twice on
Vulkan. The first successful run committed the preference and removed
the retry marker. Both runs matched all 36 checkpoints, GS counts,
75 VU programs and 432,000 stereo frames. Each captured 18 images.

Loading the newest PAL quick save in a separate process also faulted
in the same module before adapter selection. Both menu saves and the
US reload had already passed. The pre-start crash gives no evidence
of a bad card or state. Keep the failed attempt in the stability record.

#### Windows adapter selection

December 26, Windows 11, RTX 4070 621.47 and UHD 770 101.7092. A
standalone program created a wgpu-native v29.0.1.1 instance, requested
one adapter, read the adapter description and released the handles.
There was no game, SDL window, surface, shader or command submission.
One DX12 high-performance request reached selection and then failed
with `0xc0000005` at `nvwgf2umx.dll+0x80EC56`, the exact offset in
the four game logs. A low-power DX12 request returned the Intel
adapter with the NVIDIA module also loaded.

A separate executable used only DXGI and `D3D12CreateDevice`. It
enumerated two logical RTX 4070 adapters with distinct LUIDs, one Intel
adapter and one software adapter. Creating and releasing a device on
each hardware adapter reproduced an access violation at `+0x80EC74`
in the same module. This is a different offset. One further native
process timed out after 90 s. These results isolate a failure outside
the game. They do not establish which driver operation is responsible
or whether the separate Windows presentation stalls share this cause.

The development launcher allows one Vulkan retry in Auto after a
confirmed NVIDIA access violation **only** if the crash report says the
game has not started and there is no evidence of card access, state
load or guest progress. It retains the first log. Manual choices and
interrupted races never restart automatically.

Injected the four saved crash logs and exit codes at the first process
boundary in `desktop.play`. For each of the three pre-boot failures,
the next process and a subsequent Auto launch used real local `95a38f4`
runners on RTX 4070 Vulkan. All six sessions passed 600 refreshes with
594/595 pictures, 75/76 compiled VU programs, one card open each,
unchanged settings and card, and no audio losses. Each first log was
preserved byte for byte. The PAL frame-4844 input launched no second
process and left a suggestion for the next start. An initial test
directory collision stopped the harness before the last PAL case;
the last case ran in a separate directory.

Cold setup control: injected the saved pre-boot USA failure at the
first process boundary in `desktop.warm`. With no prepared VU cache,
the real `95a38f4` runner used RTX Vulkan for Laguna and Motegi and
reloaded all 69 + 6 programs with CPU GS. The original log survived
byte for byte. The preference was Vulkan, with no pending retry, card
or premature receipt. This tests launcher recovery with a recorded
failure; it does not reproduce a driver crash in the new package.

#### Further December 26 timing controls

At 18:48:37 the independent `DwmFlush()` probe stalled for 6,740.189 ms
while the Windows USA `95a38f4` installer was compiling. That install's
first runner started at 18:56:49. An older installation was running
its headless software GS warm-up in parallel. Across 22 samples the
minimum free memory was 5,263 MiB, median system CPU 32.13%, median
DWM CPU zero (48.82% and 47.11% of one core in the adjacent 40 s
windows). Dedicated RTX memory changed by 256 KiB. Page reads peaked
at 16,444 pages/s during the pause and 60,248 pages/s afterwards.
This confirms the stall can occur before this installer opens any
window. These counters do not identify the blocking operation.

All six further Tsukuba cases matched 76 loaded VU programs, GS totals,
768,000 stereo frames and the callback mix. Immediate / Fifo FPS:
RTX DX12 SDL 49.92 / 49.91, Intel Vulkan SDL 37.02 / 37.13 and RTX
Vulkan Standard 49.89 / 49.77. Worst gap 77.415 ms. One SDL run used
the old v11-only checker during a checkout change; the original WAV
and log passed an independent v12 recheck. Subsequent runs use the
separate public checkout.

The corresponding six US runs passed under concurrent builds. Immediate /
Fifo FPS: RTX DX12 SDL 59.97 / 59.98, Intel Vulkan SDL 49.97 / 49.35
and RTX Vulkan Standard 59.96 / 59.96. Worst return gap 62.820 ms.
Profiling individual passes separately caused a different result.
At 4053 the Intel DX12 frame took 1,405.90 ms, including 1,392.16 ms
waiting for the window. GPU passes totalled 20.55 ms. Intel Vulkan and
RTX DX12 also exceeded 100 ms. Only Intel DX12 logged a state upload
submission. Keep these instrumented failures separate from paced runs.

On December 26 at 17:35 local time two independent `DwmFlush()` probes
blocked for 9,747.804 and 9,747.953 ms. In that interval a PAL Intel
DX12 diagnostic rewind stopped pushing audio for 9.336 s at frame 362.
The concurrent Windows US Vulkan rollback to `0c5cc23` ran dry at 299
with 9.54 s of silence. Both processes had a median CPU usage of zero
in the interval; system CPU was about 33%, available RAM at least
2,184 MiB. Seven protected hashes survived all upgrade steps. The
rollback failed the sound check. The simultaneous stall across APIs
points to a shared presentation problem; its trigger remains unknown.

The Intel DX12 F1 test started at 1× and switched to 2× before
closing the menu. Both editions produced 390 pictures and 390 returns,
with zero interpreted calls, underruns or drops. The full v12 PCM
matched, including the first sample. Each switch, reset and audio test
logged a single initial submission. The menu paused for 6.3 / 4.9 s.
Audio playback stretched from 6.48 to 22.95 s in Laguna and from 7.78
to 32.38 s in Tsukuba. Use 1× on UHD 770; this 2× result only verifies
the transition and preservation of audio.

`present-trace.patch` logs API returns with `PS2_PRESENT_TRACE`. These
are neither guest frames nor physical scan-out measurements. Three warm
rounds in alternating order on UHD 770 DX12 under concurrent load, driver
101.7092, 1280×720, 1×, normal shader preparation. `12c3ebd` plus trace
and device-recovery patches, before separate reset accounting. All 12
runs matched the 36 checkpoints, 540 pictures and display dispatches,
118,037 raster and 9,615 decode dispatches and the same nine seconds of
guest PCM. No interpreted VU calls. Values are per-run medians except the
maximum interval and counts, which cover all three trials.

| Output | FPS | 1% low | Returns/s | First return s | Worst ms | >100 ms | Underruns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard Immediate | 45.59 | 17.70 | 46.28 | 22.40 | 205.03 | 2 | 0 |
| Standard Fifo | 47.58 | 26.88 | 47.55 | 23.73 | 79.04 | 0 | 0 |
| SDL Immediate | 56.96 | 10.48 | 51.57 | 23.58 | 3276.03 | 3 | 1 |
| SDL Fifo | 59.93 | 52.50 | 55.34 | 20.59 | 43.94 | 0 | 0 |

Standard returned all 540 pictures. SDL returned 462–523. Read the
per-trial `timing.json` files: a diagnostic field was added during this
run, shifting the original CSV columns. The benchmark now rejects a changed
schema. A separate DX12 direct-sampling run removed all 9,615 decodes
and matched all 18 predecoded captures. No change to default sampling.

With `tests/pause-consumer.patch` only in the two fault builds, suspend
SDL callbacks at 4170 and resume at 4260. Compare with
`tools/check_audio_resume.py CONTROL CANDIDATE`. RTX 4070, Vulkan Immediate,
1×, 1280×720, single-scale shader preparation, same input and PCM as above.
Under clock pacing the longest hold fell from 1,017.92 to 92.00 ms;
under audio pacing from 1,009.53 to 258.06 ms. The final 240 frames had
median queues of 74.0 and 69.5 ms respectively, down from 477 ms on both
controls. Each discarded 0.501 s of stale audio on resume and had one dry
event at 4261. The producer lost 53,088 / 52,000 stereo frames during the
outage. The last second was audible in both captures. A separate run
with a 3,309 ms present stall correctly failed this check.

Without injection, clock pacing gave 59.96 FPS, 1% low 58.89, worst
17.05 ms, no underruns or drops. An audio-paced trial stalled 3,932 ms
inside present and ran dry. A separate UHD 770 DX12 SDL startup check
held the sixth return for 480 ms. Delaying device start reduced two dry
events and 0.75 s silence to zero at equal cycles and all 36 checkpoints.
The virtual consumer test checks actual old/new sample polarity, discarded
versus played counts and recovery at both 50 and 60 Hz with stretching on
and off. The shared 104 cadence and 136 stall scenarios still passed.

## Linux x64, Ubuntu 24.04 WSL2

**PAL AppImage and extracted AppRun, `b9599c6`, Clang 18, CPU GS.**
Interrupted setup resumed successfully. Direct launch refused the damaged
cache. Repair regenerated the damaged unit and relinked, then warmed
68 + 8 programs without a card. Direct play before and after repair
loaded 76 programs from 16 and 15 libraries respectively. Both runs
produced 595 pictures, 3,538,960,588 cycles, queued 11.86 s and consumed
11.75 s of audio without underruns or drops. The PAL card, keys and mod
kept their hashes. The repaired translation passed the replay handler check.

**Shared Linux profile, same build.** Direct USA play refused the absent
slot without creating a session. AppRun then prepared 69 + 6 US programs.
The first PAL launch exposed a test error: POSIX rewrites the card lock
file with each new owner's PID. Both cards still matched their sources.
`check_regions.py --prepared-first SCES_533.72` continued from the two
verified installations. PAL → USA → PAL → USA loaded 76/75/76/75 programs
from 15/14/15/14 libraries, with the correct card and quick-save path.
Each launch made 391 reads and no writes or erases. The four runs produced
595/594/595/594 pictures and consumed 11.75/9.80/11.78/9.79 s without
underruns or drops. All six hashes (two receipts, two cards, keys and mod)
matched after each launch. Both setup trees passed the native-path check.
Only the two root card PID files are exempt from the player-file comparison;
mutations in other lock files, including one in a mod directory, failed.

**US AppImage update `46e9672` → `0c5cc23`, Clang 18, CPU GS, two jobs.**
Baseline 11.1 s, preparation 1,697.1 s, updated 10.8 s, rollback 10.8 s,
forward 10.7 s. The new slot warmed 69 + 6 programs and independently
reloaded all 75. All seven hashes remained intact. All four runs used
the intended slot, produced 594 pictures and consumed 9.75–9.81 s
without underruns or drops. Both translations passed the narration check.

Actions `40f9316`, CPU GS: both the AppImage and extracted AppRun reported
0.1.1-dev and recognized the USA disc with the same reconstructed ELF.
`tools/check_upgrade.py --reuse` from `46e9672` on a copy of the previous
profile: 11.2 s baseline, 0.5 s prepare, 10.6 s updated, 10.5 s rollback,
10.8 s forward. All six protected hashes matched throughout. All four
sessions loaded the same installation, produced 594 pictures and consumed
9.60–9.66 s of sound without underruns or drops. The first stretched
9.60 s to 9.92 s. With the new `09a48df` warm-up code and a private copy
of that runner, all 69 programs in ten libraries reloaded after 4,500
refreshes and 22,118,473,697 cycles. No test card was created.

**Release AppImage `ffcb61f` → `46e9672`, Clang 18, CPU GS, three jobs.**
Baseline 33.9 s, preparation 1,715.7 s, candidate 10.6 s, rollback 10.8 s,
forward 10.7 s. Both receipts, card, backup, keys, wheel settings and mod
kept their hashes. The four sessions produced 594 pictures each with no
underruns or drops. Under parallel load the baseline stretched 9.76 s of
sound to 28.10 s; candidate, rollback and forward played 9.60, 9.62 and
9.60 s in 10.22, 9.91 and 9.93 s. Extracted `AppRun` reused the AppImage
setup with 69 programs in ten libraries. Direct play with racing triggers
read 391 pages without writes, produced 594 pictures, and played 9.60 s
in 10.14 s without underruns or drops. Card and backup still matched.

For the launcher path, extracted the actual AppImage with
`--appimage-extract`. Its `AppRun` and support files matched the tarball.
Both pinned launcher revisions have identical `to_apprun` code. Compiled
it in isolation and resolved both profile commands to the unpacked
`AppRun`. Ran prepare and start with the profile arguments, adding
`--api software` and a 600-frame limit for play. Native scale, quick
startup, SDL, VSync off and racing triggers reached the runner. All seven
hashes were unchanged; 594 pictures, 9.60 s played in 9.94 s without
underruns or drops.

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

Upgrade `ffcb61f` → `05ae30d`, then rollback and forward: both setups
remained usable and all seven hashes survived. Baseline 11.1 s, prepare
1,303.0 s, candidate 16.0 s, rollback 16.1 s and forward 11.5 s. The
first upgraded session reached the right frame and cycle totals but
the WSL PulseAudio RDP sink stopped consuming: 1.80 s of sound in
10.11 s, 386,656 dropped samples. The stricter smoke test rejects it.
Three direct retries (PulseAudio, dummy, PulseAudio) delivered 9.86 s
in 10.85 / 9.86 / 9.88 s, no underruns or drops. This does not certify
recovery on the affected Linux device.

Pre-bundling development packages, Clang 18, CPU GS. AppImage cold preparation
in `Player [QA]` reached 4500 frames, 22,118,473,697 cycles and 4494 pictures.
The extracted tarball reused the installation on both setup and direct play,
loading 69 VU programs from 21 libraries. SDL OpenGL window 960×720,
200 frames, 983,046,156 cycles, 71 card reads, no writes or erases. Both card
hash checks passed. Device audio 3.19 s in 3.19 s, no underruns or drops.
The installed Vulkan driver exposed only llvmpipe. A private Mesa
25.2.8 Dozen build exposed the RTX 4070 and UHD 770 via WSL's D3D12
bridge. Stock WebGPU rejected the nonconformant adapter and fell back to
CPU GS. In a separate diagnostic runner, enabling the WebGPU flag for
nonconformant adapters reproduced the PAL Tsukuba drive on both GPUs:
4290 → 5090, 30,022,110,767 cycles, 52,181,959 primitives, 185,390 raster
and 15,153 decode dispatches. Both matched all 768,000 stereo frames.
Against native Windows RTX Vulkan, RTX matched 16/16 pictures byte for
byte; Intel's maximum mean channel error was 0.000208 on a 0–255 scale.
This tests GPU execution through WSL, not a Linux desktop release.

Timed Dozen with SDL, Immediate / Fifo: RTX 49.78 / 49.53 FPS, 1% lows
33.21 / 38.23, worst 66.42 / 50.08 ms. Both produced 800 displays and
788 / 792 returns, no interpretation or audio loss. UHD Immediate failed
despite exact guest PCM, GS primitives and 800 pictures: 34 display
dispatches, 31 returns, 4,762 ms worst gap and five underruns. Guest
24.89 FPS, 1% low 2.69, worst frame 564 ms. This configuration is not
suitable for play.

On the same diagnostic Intel path, two further controls dispatched
31 / 29 of 800 displays and returned 28 / 26 times, with 10 / 3 underruns.
Waiting for the oldest submission when all three copies were busy gave
800 dispatches and 797 returns in all four trials, with no underruns or
drops. Returning ready copies in order had no additional benefit here.
All four still failed continuity: 18.88–18.92 FPS, 113.56–267.48 ms
worst frame, 15.97–15.98 seconds of game sound stretched to 42.09–42.26 s.

Disabling the Linux submission thread independently of the copy limit
still produced just 39 displays and 35 / 36 returns with 13 / 10 underruns
on Intel. With the limit, both modes gave 800 displays and 797 returns,
zero underruns and 18.69 / 18.66 FPS. The thread switch did not restore
real-time speed. No nonconformant adapter flag or new Linux default ships.

The RTX control and bounded pairs all dispatched 800 pictures and
returned 792–798 times at 49.41–49.99 FPS. The ring never filled.
One control failed the audio clock check (15.82 s elapsed for 15.936 s
of identical mix and device output). With Standard presentation all four
Dozen runs returned 800 pictures. RTX ran at 49.42 / 49.67 FPS but
stalled for 106 / 111 ms near startup. UHD 770 ran at 16.49 / 16.39 FPS,
with 152 / 143 ms return gaps. All four failed strict continuity.

The conformant **software** Vulkan device (Mesa llvmpipe 25.2.8, three
workers) also ran the unmodified Linux backend on Tsukuba. In a short
CPU GS / Auto / Auto / CPU GS comparison from 4290 through 4310 with SDL
Fifo, all four matched 25,421,483,567 cycles and 20 guest pictures but
had three underruns each. Auto selected llvmpipe: 2.80 / 4.45 FPS versus
4.09 / 4.11 on CPU GS. Neither is a real-time hardware result.

The same Linux installation loaded the N-1 gold card from boot through
Rankings. The 91-seed packaged runner matched the Windows development
runner's 4,620 frames and 22,708,306,573 cycles. Both displayed 0:28.032.
At frame 4620 the 640×448 CPU GS and Windows Vulkan images differed by
0.00131 / 0.00010 / 0.00142 levels per channel on average. The card did
not change.

## Package and Apple Silicon checks

For a private Mac install test, mount the DMG read-only and unpack the
matching ZIP with `unzip`. Set `CMAKE_PREFIX_PATH="$(brew --prefix sdl2)"`
in the environment. Pass the two executable paths, not the bundle folders:

```sh
export CXX=clang++ CMAKE_PREFIX_PATH="$(brew --prefix sdl2)"
entry=TouristTrophy.app/Contents/MacOS/TouristTrophy
python3 tools/check_install.py "/Volumes/TouristTrophy/$entry" "$unpacked/$entry" \
  "$iso" "$gold_card" "$work" --interrupt
```

Use the same N-1 card fixture as the Windows and Linux test. A subsequent
retail race with its result and reload is a separate check.

From the exact source checkout, download one successful Desktop packages
run into an empty directory, then run `python tools/check_artifacts.py DIR
--commit FULL_SHA`. This checks the manifests, embedded sources and profile
and requires GitHub-hosted provenance for each package from the `main`
workflow at that revision. The launcher score and retail gameplay require
separate checks.

`46e9672`, 0.1.0: verified the five signed build attestations against the
same public workflow run, the embedded profile, EXE and 242 runtime inputs.
Windows job `158385157292` built the EXE payload, Linux `158385157620`
compared the AppImage and tarball support trees and built the former,
macOS `158385157662` verified the mounted app and built its resources.
All three ran a synthetic two-frame EE test (9,830,404 cycles), reused both
VU programs without interpretation, passed 78 classic, 89 trigger, 22 wheel
and 87 save checks, and matched SPU2 fingerprint `64EFDF5544AA83C0`.
Both Windows and both Linux entry points recognized SCUS-97502 v1.00.
The DMG passed version, help and invalid-disc checks.

On 2026-12-23, GitHub Latest and tag `v0.1.0` resolved to `46e9672`.
Downloaded `SHA256SUMS` and all five assets anonymously and compared
the sizes and SHA-256 values with the attested packages.

**Development `40f9316`, 0.1.1-dev.** [Run 51282460384](https://github.com/PipeKnight/tourist-trophy/actions/runs/51282460384)
passed Windows `158413220830`, Linux `158413221228`, macOS `158413221267`
and verification `158415553665`. Local verification matched all six
hashes and attestations, both ZIP profiles and 242 runtime inputs. The
Windows runtime archive was byte-identical to 0.1.0; the new EXE read
the USA disc. On macOS 15 the mounted DMG and unzipped bundle matched,
passed strict ad-hoc signature checks and started, reporting their
version and rejecting an invalid disc. The synthetic runtime test
passed including EI, VU reuse and the same SPU2 fingerprint as 0.1.0.
No retail gameplay on a Mac has been verified.

**Development `c657f2c`.** [Run 51288086067](https://github.com/PipeKnight/tourist-trophy/actions/runs/51288086067)
passed Windows `158432044880`, Linux `158432045452`, macOS `158432045447`
and verification `158434905989`. Local verification against the exact
checkout passed all six checksums and provenance records, both ZIP
profiles and 242 common runtime files. The preceding run on `09a48df`
failed to acquire a hosted macOS runner. Neither build contains PAL.

**Two-region development `b9599c6`.** [Run 51293950765](https://github.com/PipeKnight/tourist-trophy/actions/runs/51293950765)
passed Windows `158451906590`, Linux `158451906058`, macOS `158451906607`
and verification `158460634093`. All three tested the packaged setup
scripts on a synthetic program: two-pass translation, race warm-up,
independent VU reload, receipt and failure on a missing seed file.
macOS also passed the 78/89/22 controller checks, 87 save checks,
pending interrupts and SPU2 fingerprint `64EFDF5544AA83C0`.
Local verification against the exact `b9599c6` source archive passed
all six checksums and provenance records, both ZIP profiles and all 242
common runtime inputs. The extracted Windows disc helper also passed
the altered-disc tests for both editions. [Run 51298013527](https://github.com/PipeKnight/tourist-trophy/actions/runs/51298013527)
on `eb44b83` passed all three platforms and package verification.

Using `macos.rs` from both launcher revisions below in isolation on Linux,
the ZIP's `TouristTrophy.app` resolved to `Contents/MacOS/TouristTrophy`
for arm64. Both rejected x64, a shell script as native entry and a copy
without execute permission. Both recognized the arm64 disc helper.

### Packaged quick-load checks

**Release `451f705`, December 26 review.** Rechecked all six download
digests and SHA256SUMS against the published assets and recorded
attestations. The 242 Windows and macOS runtime files match after
extraction; ZIP compression differs. The AppImage and unpacked Linux
AppRun both identified both discs and their respective EE programs.
The Linux runtime archive matches `0c5cc23`. Windows v0.1.1 uses an
absolute path to the verified compiler. Its `clang++.exe` spelling
differs from the previous tool search result `clang++.EXE`. On this
Windows installation that alone changed the setup key, despite identical
disc dependencies, compiler version, translation scripts and generated
US units. Allow a new setup on update and keep the older build for rollback.

The Windows US upgrade repeat used both existing installations and
preserved all seven protected hashes through the update, rollback and
return. Four Vulkan launches produced 594 pictures each. The device
queued 9.86 s and consumed 9.80–9.81 s per launch without underruns or
drops. Startup was slow with only 727 MiB of available RAM at the low
point. The earlier failed rollback during a desktop stall remains
recorded separately.

The PAL repeat preserved eight hashes. Four launches each displayed
595 pictures and consumed 11.82 s without underruns or drops. All 290
generated files matched between the two installed PAL versions, with
only `eerecomp.exe` differing in the recorded translation inputs. The
initial `--reuse` expectation failed for both regions; the passing
upgrade checks used the actual separate installations.

On Linux x64 the PAL v0.1.1 AppImage prepared both tracks on the software
renderer (5,100 and 6,900 refreshes) and reloaded 68 + 8 VU programs.
`0c5cc23` AppRun and the v0.1.1 AppImage both selected the same build.
Preparation on update took 0.4 s. The four sessions before, after, on
rollback and on return took 12.5 / 12.4 / 12.8 / 12.6 s. Each read the
card without changes, produced 595 pictures, queued 11.86 s of audio
and consumed 11.61 s without underruns or drops. All four protected
hashes matched. This check covers cache reuse and the device smoke test.

**Development `f04b0f3`.** The Windows and Linux packages passed local
SHA-256 and provenance checks against [run 51965988836](https://github.com/PipeKnight/tourist-trophy/actions/runs/51965988836).
The portable Windows launcher and the copy in the ZIP match. All seven
ICO payloads match the official cover. The AppImage and tarball match
in their support tree, AppRun, PNG and launcher profile. Both Linux
entry points identified both discs. All 242 uncompressed runtime files
match the local GPU test source after line-ending normalization.

Both packaged disc readers passed the regional metadata and dependency
tests on both images. Jobs `160669749815` and `160669749576` passed
78/89/22 controller checks, 87/87 save checks, threaded quick load and
partial rollback, and sample-exact SPU2 rewind (`64EFDF5544AA83C0`).
Windows used the Microsoft Basic Render Driver for the DX12 sprites;
Linux fell back to the CPU. The Linux synthetic AppImage prepare and
archive start passed. Repeating locally with arguments expanded from
the installed profile passed all 21 Python tests, both rates on CPU GS
and llvmpipe Vulkan, and 85/85 available root save checks. Both macOS
26 attempts expired without a runner. In [run 51969777217](https://github.com/PipeKnight/tourist-trophy/actions/runs/51969777217)
the macOS 15 job also expired without a runner. No Mac artifact was
produced for `f04b0f3`.

The Linux AppImage prepared both retail discs in one profile, including
Motegi and independent reloads of 75 and 76 programs. The extracted
AppRun then alternated USA → PAL → USA → PAL. Each process checked
the selected card, quick directory, VU cache and six protected files.
The four device runs lasted 9.99 / 12.06 / 9.98 / 12.09 s with 594 or
595 pictures and no underruns or drops on WSL CPU GS.

The Windows portable EXE prepared the US and European discs using the
profile's setup arguments. The extracted ZIP launched USA → PAL → PAL
→ USA on RTX 4070 Vulkan. All six protected hashes matched. All four
launches selected the correct card, state directory and 75/76 compiled
programs. The device played 9.81 / 12.01 / 11.82 / 9.81 s with zero
underruns or drops. These 600-refresh boots measure startup only.
Intel DX12 direct sampling after reload matched 18/18 Laguna and 16/16
Tsukuba images and both audio tails. After the PAL race fault, both
UHD 770 Auto launches selected Vulkan, matched all 16 Tsukuba pictures,
GS counts, sound and VU coverage, and retained the working preference.

**Development `b607a75`, [run 51971270717](https://github.com/PipeKnight/tourist-trophy/actions/runs/51971270717).**
Windows x64, Linux x64 and macOS 26 arm64 all ran. Local verification
matched the six SHA-256 digests and attestations to this single run,
both ZIP profiles, Windows ICO, AppDir PNG and macOS ICNS. All 242
runtime inputs matched each other and the local test source. Both Windows
and Linux disc helpers passed all nine checks for each disc.

All three jobs passed 22 Python tests, 78/89/22 controller checks, 87/87
save checks, threaded rollback, menu save and missing-state load, and
sample-exact SPU2 rewind (`64EFDF5544AA83C0`). Both GIF sizes matched
on CPU GS. Automatic rendering used Microsoft Basic Render Driver on
DX12, CPU fallback on Linux and Apple Paravirtual on Metal. Synthetic
preparation and direct launch passed with AppImage/AppRun and the signed
DMG/ZIP apps. These checks do not include a retail disc on macOS.
Separately, a Windows local automatic graphics test under load timed
out after 300 s on the two-frame NTSC fixture following both CPU passes.

On Linux PAL, both entry points identified both discs. Upgrading from
v0.1.1 to this AppImage took 2,062.2 s with two build jobs and CPU GS.
Both warm-up routes and the independent 76-program reload passed.
Before, after, rollback and forward launches each displayed 595 pictures
and consumed 11.61–11.63 s without audio loss. Four protected files
survived setup and all five hashes, including the new receipt, survived
the rest of the test.

**Development `95a38f4`, [run 51974749946](https://github.com/PipeKnight/tourist-trophy/actions/runs/51974749946).**
Windows and Linux passed the 23 Python tests, 78/89/22 controller
checks, 87/87 save checks, restored SIO2 input and sample-exact SPU2
rewind (`64EFDF5544AA83C0`). Both macOS attempts expired without a
hosted runner. The four Windows/Linux files passed local digest and provenance
checks. All 242 runtime inputs agreed; only `runtime/src/system.cpp`
changed from `b607a75`. Both packaged disc helpers passed both regional
mutation suites.

USA Windows and Linux prepared 69 + 6 VU programs and reloaded all
75 without a card. Both retained the 289 generated files from `f04b0f3`
byte for byte while producing a different runner. The first Linux
test sequence stopped after USA preparation. Rechecked its receipt,
translation, narration gates and boot logs before resuming with PAL.
Windows and Linux PAL prepared 68 + 8 programs, reloaded all 76 and retained all
290 generated files. The USA and PAL narration checks passed again.
Windows Easy Setup ran USA → PAL → USA → PAL on Vulkan with 594/595
pictures, the correct card, quick directory and VU cache, no audio
loss and eight unchanged hashes.

The upgrade test now checks the actual regional card, quick-save
directory, VU directory, number of libraries and number of loaded
programs at each step. The USA-only v0.1.0 warm-up has 69 programs.
Rechecking 38 earlier Windows sessions accepted 37 and again rejected
the December 26 17:34:56 session with the known audio interruption.
Four earlier Linux sessions passed. Synthetic tests reject a second
card argument, swapped paths, duplicate cache log and incomplete load.

Windows RTX 4070 Vulkan, `f04b0f3` → `95a38f4`: PAL passed before,
after, rollback and forward with 595 pictures per run and eight hashes
intact. The first US attempt **failed** before the update: frame 269,
one underrun, 1.19 s silence. All eight hashes survived and the other
three US sessions passed separately. The independent compositor probe
recorded 297 calls with a maximum of 10.424 ms between 19:25:43 and
19:26:15. Four consecutive host samples near the gap showed zero game
CPU while DWM remained active. A system-wide compositor stall cannot
explain every interruption observed here.

On Linux CPU GS, `f04b0f3` → `95a38f4`, four alternating launches and
eight before/after/rollback/forward launches passed, 594/595 pictures
per start, all eight hashes intact. These twelve used SDL dummy audio.
On the installed Linux runners, startup load and live F8 each matched
8/8 neutral images and the entire PCM tail (96,000 US or 115,200 PAL
stereo frames). A separate PulseAudio quick-save test passed save and
newest in both regions but **failed** US menu rewind. The game dropped
263 ms of the old timeline at the reset, above the 250 ms test limit.
All 617,152 guest stereo frames and the callback comparison matched.
The device had no underruns or dropped samples.

The same US menu save and load request reproduced the 263 ms discard
on all three clock-paced PulseAudio runs, once on SDL dummy audio
and once each with `PULSE_LATENCY_MSEC=40` and `80`. The final
120-frame median queue before the request was 259 ms in all three
default runs. With `PS2_PACE=audio` the two controls discarded 71 ms
and stayed at a 69–70 ms median. The pictures, chip PCM and callback
comparisons passed in all eight cases. Changing the pacing source
also changed frame times. The 250 ms queue limit remains in force.

**Windows USA `95a38f4`, RTX 4070 621.47 Vulkan, 1×, 1280×720.**
The installed runner (`b635174c…`) matched the neutral control after
both startup load and F8: 8/8 pictures and 96,000 stereo frames each.
Laguna reached 4590 with four virtual trigger transitions. The reload
matched all 36 checkpoints, 18 direct-sampling images and 432,000
stereo frames. All four timed passes and the movie had zero underruns,
drops and frames over 50 ms. Median host CPU was 35.03%, minimum
available memory 3,983 MiB. The movie matched 36 PCM anchors, drift
range 16.400 ms.

| Route / presenter | FPS | 1% low | Worst frame ms | Returns | Worst return gap ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Laguna Standard Immediate | 59.87 | 58.97 | 17.22 | 540 | 40.642 |
| Laguna Standard Fifo | 59.97 | 45.39 | 32.03 | 540 | 35.956 |
| Laguna SDL Immediate | 59.93 | 52.18 | 29.00 | 538 | 33.299 |
| Laguna SDL Fifo | 59.92 | 55.08 | 20.18 | 539 | 23.833 |
| Wheel Standard Immediate | 59.98 | 58.35 | 18.47 | 540 | 21.314 |
| Wheel Standard Fifo | 59.99 | 58.17 | 18.05 | 540 | 27.614 |
| Wheel SDL Immediate | 59.92 | 57.15 | 19.98 | 538 | 32.265 |
| Wheel SDL Fifo | 59.97 | 57.31 | 18.22 | 537 | 33.211 |
| Movie Standard Fifo | 60.00 | 56.88 | 33.24 | 2,754 | 47.893 |
| Motegi Standard Fifo | 60.00 | 56.20 | 29.96 | 18,834 | 40.658 |

The separate virtual wheel run verified 11 guest input transitions,
36 checkpoints, 18 direct-sampling images and 432,000 stereo frames.
All four timed passes had zero audio loss and zero frames over 50 ms.
Median system CPU was 36.50%, minimum available memory 2,743 MiB.

Motegi ran 18,840 refreshes with no audio loss, interpreted VU calls
or stalls over 50 ms. The timed race segment took 162.00 s for 162.00
guest seconds, 1% low 58.29 FPS, worst frame 23.95 ms, worst return gap
26.999 ms. Across the run and replay, median host CPU was 50.17%
and minimum available memory 2,502 MiB. A separate boot matched
the 2:42.930 ride, all replay PCM
and 435 read-only card reads. The backup matched the input. The saved
card had 3,104 pages with valid ECC and 13,280 erased pages, zero
correctable or uncorrectable errors. The test now checks the dates and
ECC before excluding those fields from the card digest. It rejected
1,368 single-bit changes across the nine variable directory pages.

**Development `419b494`, [run 51978692803](https://github.com/PipeKnight/tourist-trophy/actions/runs/51978692803).**
All six local SHA-256 checks and provenance attestations passed.
All three platforms matched 242 runtime inputs, the profile and
platform icons. Runtime inputs matched `95a38f4` exactly. Among the
six Python tools only `desktop.py` changed. The 23 different bytes of
Windows `tt-disc.exe` were confined to PE and debug timestamps and the
CodeView GUID. Windows and Linux each passed both nine-case disc
checks. The Linux AppImage and tarball had identical support files,
matching PNG and `.DirIcon`.

All three jobs passed 24 Python tests, 78/89/22 controller checks,
87/87 saves, threaded quick load and partial rollback, SIO2 throttle
release, centered steering and new brake input. SPU2 rewind was
sample-exact with mixer fingerprint `64EFDF5544AA83C0`. Linux and
macOS passed synthetic packaged prepare and direct SDL reuse. Apple
Paravirtual Metal matched NTSC and PAL sprites. Real-disc Apple Silicon
gameplay remains open.

The extended local Linux package test prepared two synthetic programs
via AppImage and rejected a PAL direct launch before PAL setup. AppRun
then launched USA → PAL → USA with the correct video clocks, paths and
two cached VU programs per region. Both receipts survived and no card
was created. The first test incorrectly expected an unquoted profile
name in the log. With the quoted path check, the entire suite passed,
including exact CPU GS and llvmpipe pictures. The fixture reader replaces
only disc extraction and is absent from the packages.

Retail `419b494` on both Windows and Linux reused the `95a38f4`
installations through `--prepare` for both discs and ran USA → PAL →
USA → PAL with the profile arguments. The Windows ZIP used RTX 4070
Vulkan. The Linux tarball used CPU GS. All eight hashes, including four
setup receipts, survived. Both platforms additionally passed both
four-launch update cycles with `--reuse`; Linux preparation took
0.4/0.5 s. All twelve Windows sessions used RTX 4070 Vulkan without
audio loss. Median system CPU was 34.86%, minimum free memory
2,143 MiB. The two compositor waits over 100 ms occurred between
guest processes in this sequence. All twelve Linux sessions used
the WSLg PulseAudio RDP sink (44,100 Hz), with
594/595 pictures, zero underruns and zero drops. This short boot test
does not check the complete audio stream or the end of a race.

**Slow software preparation.** On Windows, `b607a75` completed 4,500
US Laguna frames in about 1,204 s under load but hit the fixed 1,800 s
timeout on Motegi after compiling five more programs. No receipt was
published. The development launcher now allows twice the measured
time per frame for the 6,900-frame route, bounded to 1,800–3,600 s.
The first track and the independent reload retain the original limit.
Simulating the measured Laguna duration and a 2,100 s Motegi run
failed on `99b1466` and passed with the change. The PAL control
uses 2,760 s after a 1,020 s first track. A separate injected timeout
kept the partial log and reported the retry command.
An independent recovery on the original `b607a75` package used RTX
4070 Vulkan, retained the incomplete cache in a separate directory,
prepared both tracks and reloaded all 75 programs without a card.
All five protected hashes survived. This verifies recovery on another
API; it does not exercise the extended software timeout.

`0c5cc23` Windows, Linux and macOS jobs `158483693549` / `158483694458`
/ `158494393639`:
the packaged synthetic installation, VU reload, threaded NTSC and PAL
quick load and partial-state rollback passed. All reported sample-exact
SPU2 rewind and fingerprint `64EFDF5544AA83C0`, 78/89/22 controller
checks and 87/87 save checks. The first Mac job was not assigned a runner;
the retry and `verify-packages` job `158496443667` passed. All six package
checksums and attestations matched run `51303341768`, with both ZIP profiles
and 242 common runtime files verified locally against the exact checkout.
The standalone EXE, extracted Easy Setup EXE,
AppImage and AppRun identified both retail discs. Both packaged disc
tools passed the variant, dependency and rejection tests for each region.

**Additional local graphics check.** The synthetic EE program now writes
the display registers and draws two adjacent sprites via the GIF FIFO.
`tools/check_runtime.py` checks every RGB byte, both primitives, the
two-frame cycle count and dispatch misses at 640×448 NTSC and 640×512 PAL.
Windows CPU GS and RTX 4070 DX12 matched Linux CPU GS and llvmpipe Vulkan.
The test reports the selected adapter or explicit CPU fallback. A fallback
is not hardware coverage.

The movie, race and paired timing checks share one output rule: one
WebGPU return per picture, or 80–100% for SDL, with all display dispatches.
Both original 46-second movie traces passed; deleting or duplicating a
return, retaining zero or one, or inserting an internal guest picture gap
failed in each region. The timing matrix now retains a failed child log
even when it cannot compute a single interval, runs independent controls
and rejects the matrix. An injected cold failure retained its own log,
skipped the dependent repeat and recorded the independent warm control
with 540 returns. The overall command failed even without strict timing.

### RecompLauncher

**December 26, v0.1.1.** The [Developer Hub card](https://recomplauncher.com/dev?view=game&game=tourist-trophy)
showed Live on Windows, Linux and macOS, download matches, and **3 of 4
Launcher Features**: Easy Setup, Game Settings and Cloud Saves.
Straight to Game was missing. The submission was approved. The file
list marked two minor flags on the Windows ZIP (2/74) and 0/74 on both
Linux files and the macOS ZIP. The Hub accepted this release.

SDK → Check My Release read v0.1.1 and returned “Looks good.”

Separately, on `b607a75`, `95a38f4` and `419b494` the parser extracted from each
Windows EXE processed all 4,320 combinations of the ZIP's seven settings
and two regions. The test inspected the runner command and environment,
including card and quick directories, FFB off and static EE. It stubbed
setup and the game process. It does not test the launcher client or
cloud synchronization.

The new schema asks what Play opens after setup. Windows only displays
the picker with zero arguments. The Mac executable forwards the full
argument list to AppRun, where the pickers also require zero arguments.
The development profile adds `start.opens: "game"` alongside the
existing `--direct` command. The rest of the profile matches the
published ZIP. Local validation against the December 26 schema passed.
This change has no effect on the live score until a new package is
listed. There was no repeat client installation or cloud transfer.

The submission form read v0.1.0 from GitHub, found the setup file in the
Windows ZIP and assigned that profile to the Linux AppImage. The service
accepted the submission for Tourist Trophy (2006, PS2). On December 23,
Developer Hub showed **Received** at 10:00 AM and a service-side issue
under **Automatic checks**. At 12:58 PM the same status remained. Tourist
Trophy was absent from My Games and the 11 choices in the SDK's Check My
Release selector. The DMG is a separate GitHub download.

Development profile: the published schema and both isolated launcher
readers below accepted the two-disc configuration. The readers and
updated `tt-disc` agreed on 14 real PS2 images: only SCES-53372 and
SCUS-97502 passed. The PAL card is appended after the three original
save locations to preserve their order. The original submission was
updated to v0.1.1 on December 24.

Both `saves.rs` revisions also passed four isolated cases with the new
profile: both cards, US only, PAL only and restoring a v0.1.0 backup
with a newer PAL card present. The old backup restored the US card and
controls without replacing the new PAL card. Each case checked duplicate
suppression, retention of changed files and unrelated data.

The released-format Windows EXE and the ISO reader from RecompLauncher
Beta 70 (`ba3954c2`) and `32fd7858`, using the actual ZIP's TT.VOL and
SCUS-97502 fields, accepted one disc and rejected twelve other PS2 images.
A local build added to an isolated Windows Beta 70 client exposed seven
settings, rejected SLUS-20721, and reached preparation with SCUS-97502.
The client remembered the native scale, quick startup, VSync and trigger
choices. Preparation was interrupted during tool installation. This
does not establish the catalog status or a Developer Hub score.

In an isolated Ubuntu harness, the unmodified `saves.rs` from each of
these two launcher revisions used the actual Easy Setup profile's three
save paths, with the original path expansion and input exclusions. Both
backed up the N-1 card, key bindings and wheel calibration, skipped an
unchanged duplicate, retained a second copy of the changed card and keys,
then restored all three originals byte for byte including a missing wheel
file. Cache, log, mod and `.bak` controls were untouched. Library and
account context were simulated; no cloud transfer or client reinstall.

`1da8f58`, 0.1.0-dev, [public run 51272729496](https://github.com/PipeKnight/tourist-trophy/actions/runs/51272729496):
all three native jobs, provenance steps and `verify-packages` passed.
Verified all five downloads against the committed source and the public
workflow. The Windows EXE, AppImage and extracted AppRun recognized the
USA DVD and reported the same reconstructed ELF. The Windows job exercised
the embedded runtime with its portable compiler and a synthetic EE program.

`8f2efab`, 0.1.0-dev: all three native jobs and `verify-packages`
(`158188003759`) passed. The five downloaded SHA-256 values matched,
the ZIP contained the identical EXE and profile, and all 242 embedded
runtime inputs agreed across Windows and Linux. The Windows EXE, Linux
AppImage and AppRun recognized the original USA disc.

`12c3ebd`, 0.1.0-dev: after retrying the cancelled macOS job, Actions
`verify-packages` job `158168761384` passed, as did a separate local
`tools/check_artifacts.py` from that commit on all five downloads.
All 242 runtime inputs now match across Windows and Linux. The Windows
EXE and both Linux entry points recognized the USA disc.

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

### Replay interoperability

Using the same original profile and Motegi course, both Windows builds
displayed the other one's 23 KB Single Race entry, motorcycle and total
time. Selecting Play gave **Data is corrupted** in both directions.
PCSX2 played its own 2:43.165 recording after restart. The packaged port
played its own 2:42.930 recording after restart. PCSX2 also rejected a
second port recording from a restored race. Both systems read their
copies without changing the card hash. The PCSX2 card SHA-256 was
`77b144b30bcb0990ecedb264a42d5c8d71d2d5b3a780ee6f30ffd82774125e9d`.
Both card files passed the filesystem check. The PCSX2 card had one
correctable bit reported; the port card had none. Repeating Play on the
second port card with PCSX2's EE recompiler disabled gave the same error.
The test copy still matched its original hash.

The correctable ECC discrepancy was on page 1, outside the replay.
Both port rides produced identical replay files despite different directory
timestamps. The two recording systems wrote identical profile and garage
files and used the same replay folder name and 6,912-byte main file size.
Rebuilt two new cards with `mcformat.make_card` using the same timestamp
and sorted file order. Re-read all eight files per card and compared them
byte for byte with their own originals. Both had 3,067 valid pages, no ECC
errors and 1,500 clusters in use. The Windows package `73b83609…` played
the rebuilt port recording and still rejected the rebuilt PCSX2 recording.
Both boots read 435 pages and changed neither card. This rules out the
original page error and directory layout as sufficient explanations.
These independent rides used different throttle timing and are not a
matched performance comparison.

On `46e9672`, repeat both rebuilt cards with `--desktop --route play-replay
--trace-card --frames 5100 --every 60 --capture-audio` and run
`routes.verify_replay` on each capture set. All 435 (page, frame)
pairs matched, ending with pages 3040–3053 at frames 2942–2943. The
first 3,411 command descriptions matched; the failing run had 204
additional 0x11 probes at the end. Identical read schedules do **not**
mean identical payloads. Captures already differ at 1980 (entry details);
the first differing stereo sample is 2,374,801, around frame 2977.
Both produced 5,094 pictures without writing the card. Only the native
recording passed the motion check. The reason for rejection is open.

Linux CPU GS `95a38f4` reproduced the same result on both rebuilt
cards (5,100 frames, 85 captures each, 75 precompiled VU programs).
The last read was page 3053 at frame 2943 and the first PCM difference
was again stereo frame 2,374,801. At frame 4200 the port recording
showed the moving bike and the PCSX2 recording showed the **Data is
corrupted** dialog. Both cards retained their hashes. The issue also
occurs without a Windows GPU or presentation thread.

Optional high scales, additional field of view,
lighting, temporal reconstruction and physical effects require separate
evidence. Do not mix capture runs with real-time benchmarks. Keep local
game data, generated source, logs, images, states and cards out of Git.
