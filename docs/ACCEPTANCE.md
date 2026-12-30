# Tourist Trophy acceptance

Status on 2026-12-29. Results concern SCUS-97502 v1.00 (USA, NTSC)
unless explicitly marked SCES-53372 (Europe, PAL).
The [baseline](STATUS.md) uses `ps2-web-recomp` at `1b480879`.
The [v0.1.0 release](https://github.com/PipeKnight/tourist-trophy/releases/tag/v0.1.0)
uses `ps2-native-recomp` at `157e1781` plus
[`patches/order.txt`](https://github.com/PipeKnight/tourist-trophy/blob/v0.1.0/patches/order.txt). A result on one backend or
platform does not certify the other. These are development results.

## What remains before the two-region release

**Version 1.0.0 is live for both regions; acceptance remains open.**
[v0.1.1](https://github.com/PipeKnight/tourist-trophy/releases/tag/v0.1.1)
shipped on December 24 from `451f705`. The heading above preserves the
original checklist link. Results below identify the build tested.

- [x] **[Version 1.0.0](https://github.com/PipeKnight/tourist-trophy/releases/tag/v1.0.0) distribution:**
  published December 28 at 16:41 UTC from `9ab1e10`. On December 29
  I matched the six release asset digests and the published `SHA256SUMS`
  to the [attested main run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52297527740/job/161747343803).
  An [independent download check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52418406047/job/162147812977)
  compared all six downloads byte for byte with that run and checked all
  six entries in `SHA256SUMS`. It also rebuilt the later runtime from
  the 82 patches at `b725fd2` and matched all 249 files to the three `9b699e4` packages.
  The only changes to the runtime archive between those two main builds were `CMakeLists.txt`,
  `gpu.cpp`, the new `slow_uploads.hpp` and its test `slow_uploads.cpp`.
  The separate [tag build](https://github.com/PipeKnight/tourist-trophy/actions/runs/52339399026)
  received no Mac runner and skipped combined verification. None of its
  outputs were needed to establish the origin of the release.
  The Linux Vulkan upload fallback in [9b699e4](https://github.com/PipeKnight/tourist-trophy/actions/runs/52387261156/job/162054607426)
  is a later change. That build has 249 runtime files; the release has 247.
- [x] **Linux Vulkan upload images, December 29:** I compared the saved
  1,800-refresh US runs on RTX 4000 SFF Ada. At each scale, the 30 native
  captures from the unmodified run matched all 30 from each of three trials:
  the new upload path, delayed buffer uploads and delayed texture uploads.
  The combined image digests start with `6287f814203e75e7` at 1× and
  `191c3022c5e729e0` at 2×. All eight runs drew 652,940 primitives.
  Delayed buffer uploads switched to ordinary memory after losses of
  264 and 261 ms. Texture delays alone reached 130 and 137 ms of the
  250 ms threshold and did not trigger a switch. The GPU source matched
  `82afb4b`. These captures establish image consistency, not frame pacing.
- [ ] **Retail coverage and setup history:** [the first hosted run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52262124316)
  on `7c0adf0` failed in both packaged installer tests. The synthetic
  readers accepted a blank file, but the new volume comparison could
  not locate `TT.VOL` there. Apple Silicon did not run the test.
  `485a9da` replaces the two earlier arithmetic and SPU2 patches with
  independent implementations. Only builds with the replacements are
  candidates for release. See [source history](STATUS.md).
  The new EE arithmetic, SPU2 voice levels, setup timeout and display
  changes require separate qualification. Earlier game and audio
  references describe earlier runners. The replacement passed the
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52291164676/job/161714829357),
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52291164676/job/161714829021)
  and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52291164676/job/161731225025)
  jobs and the [regional boot comparison](#regional-boot-comparison).
  `9ab1e10` on main includes the same two replacement patches. Its disc
  checks and package tests differ from `485a9da`. The [main verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52297527740/job/161747343803)
  matched all six attestations to `9ab1e10` and run `52297527740`,
  both ZIP profiles and all 247 runtime files. This build still searches
  for a substring in the directory and stores one shared disc comparison.
  For a clean single-disc test of the published files, add
  `--shared-comparison` to `tools/check_install.py`. In v1.0.0 the first
  interrupted translation leaves no comparison. Successful preparation
  must write `disc-contents.json` and subsequent launches and repair must
  preserve its bytes and timestamp. Omit the flag for regional records:
  the comparison is then mandatory even at the first interruption.
  `check_install.py --api vulkan --presentation sdl` requires hardware
  Vulkan with the SDL presenter in both play sessions. Use the default
  presentation for a native WebGPU surface. With an explicit GPU API,
  a switch to software or a different API fails the check. The first
  session must use racing triggers and the second must use Classic.
  The [67-test run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52437195222/job/162211101592)
  rejected software adapters, the wrong presenter, unexpected controls
  and mismatched API reports.
  `check_regions.py --shared-comparison` also tests v1.0.0 by alternating
  the two editions. With `--prepared-first`, name the edition prepared
  first, since the second owns the shared record. Only the first edition
  should report `not compared yet`. `check_upgrade.py` checks the clocks
  of 1.0.x when updating from its single-disc profile (choose another
  previous version with `--previous-build`) and protects the shared record alongside the new regional comparison.
  When testing the first edition in a two-disc v1.0.0 profile, add
  `--previous-shared-other OTHER.iso` to identify the second disc.
  The checker verifies that disc's shared record and expects the first
  edition to lack a comparison only before the update and on rollback.
  When alternating copied installations, pass `--usa-origin` and
  `--europe-origin` with the original slot directories for the copied
  editions. The checker compares them before and after the launches.
  When testing a copy of an already prepared candidate, pass
  `--candidate-slot NAME --candidate-origin ORIGINAL_SLOT_DIRECTORY`.
  The original must remain outside the disposable player profile. The
  checker matches both receipts, all three logs and the installed files.
  It checks the original VU worker path during preparation and the copied
  cache path at each launch. Without an explicit origin, preparation logs
  must refer to the current slot.
  On December 29 the strict path check rejected two relocated Linux
  installations at the first track. The same copies passed with their
  original slots supplied. I checked hashes and modification times of
  614 US and 618 European files across the originals and copies.
  All 16 altered test copies failed: each setup log, receipt, runner,
  two stray card locations and an extra VU library per region.
  [The Python suite](https://github.com/PipeKnight/tourist-trophy/actions/runs/52467016990/job/162309362909)
  also rejected a hard-linked unit. Direct starts and rollback with the
  new translator still need separate retail runs.
  Both tools accept the same `--api` and `--presentation` options as
  `check_install.py`. They check the default Classic layout, renderer
  and presenter in each session. If a rollback uses a different API,
  the upgrade test records the failure and still tests the forward launch.
  The [70-test run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52439288671/job/162218050232)
  caught a simulated API change on the third start of each sequence.
  This distinction also applies under `--reuse`, when both launchers
  run the same installed code. The [65-test run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52435314907/job/162204813874)
  covered this case and rejected a shared record belonging to the wrong edition.
  The [60-test check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52428785190/job/162182781674)
  rejected a rescan on direct launch and deletion of either type of
  record. The real-disc installer check also expects progress from 0 to
  100 percent in ten-point steps, once across interruption and recovery.
  In a concurrent preparation only the owner may scan. The
  [61-test run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52429583821/job/162185443888)
  rejected missing, partial, repeated and out-of-order scans and a scan
  by the waiter.
- [x] **Linux retail cache reuse, v0.1.1 and `2ae6085`:** the two AppRun
  launchers and the candidate AppImage matched both discs in six inspections.
  I independently recomputed the four cache keys using Clang 18, the EE
  program, dependencies, backend and translator inputs before copying
  the verified installations into a disposable profile. All eight
  `--prepare` calls reused compiled code. The candidate compared each
  volume once. Rollback and return to the candidate preserved both
  comparisons, installed receipts, cards, saves, keys and test mod,
  including modification times. No play session started during setup.
- [x] **Linux retail reader checks, December 29:** `9b699e4` and
  `82afb4b` each passed `--version` and both disc inspections via AppImage
  and AppRun. All eight inspections matched the original serial, region,
  volume size, ELF size and ELF digest. A separate application of all 82
  patches reproduced the 249 runtime files in both archives. All six
  bundled Python tools matched `82afb4b` in its package. The main package
  differed from it in `desktop.py`, `probe.py` and `routes.py`.
  The `7846c3d` AppImage and AppRun also identified both retail discs.
  Their 249 source files, six tools, profile and reader matched the
  independently verified package. Installation is a separate check.
- [x] **Linux retail v1.0.0 setup records and cache reuse, December 29:**
  I checked both saved installations against the published AppImage,
  all 247 extracted runtime sources, the installed runners, receipts and
  full volume comparisons. The US warm-ups compiled 69 + 6 VU programs;
  Europe compiled 68 + 8. Separate cardless starts loaded all 75 and 76.
  In a disposable two-disc profile the published AppImage and AppRun
  passed four disc inspections. Across v1.0.0 and `2ae6085`, all eight
  preparation calls reused the two installed slots. Four scans established
  one shared record and two regional records. Rollback and return to the
  candidate preserved all three records, receipts, cards, Quick states,
  keys and the test mod. Vulkan direct play in this profile remains open.
  The Linux AppImage and AppRun for each of `cf2b52a`, `5789995` and
  `5b05db4` passed twelve more retail inspections in total. I compared
  all 22 files in each extracted package. Relative to `5789995`, only
  `build.py`, `desktop.py` and `translate.py` changed in `5b05db4`.
  The 249-file runtime archive is identical. Clang 18 produced two new
  installation keys when I substituted the updated translator.
- [x] **Linux two-disc starts, December 29:** On disposable copies I ran
  US → Europe → US → Europe with the v1.0.0 AppImage, then repeated the
  sequence with `2ae6085` AppRun. Each process reached 600 refreshes
  with 391 card reads and zero writes or erases. Only the two release
  US starts reported “not compared yet”. All eight reused the correct
  cache without scanning. The original 631 and 633 files respectively
  kept their contents and modification times. My first inventory missed
  the four headers written per VU cache on first use. A read-only review
  matched all eight to the original installations in each profile and
  verified the empty setup lock. The [regional checker](https://github.com/PipeKnight/tourist-trophy/actions/runs/52473084866/job/162329207556)
  also checked both copies before and after the launches.
- [ ] **Linux audio during update and rollback:** Separate copies of
  the release profile reused both installed runners in both directions
  with `2ae6085`. All eight starts reached the correct regional stop,
  kept the 631 original files intact and mounted the intended card.
  The US release starts had 5 and 9 underruns; both candidate starts
  had zero. Europe recorded 7, 6, 3 and 1 in launch order. None dropped
  samples. Both these tests and the alternating starts used software
  rendering and SDL dummy devices on a shared server. The alternating
  starts had no underruns. These timings cannot establish a difference
  between launchers or qualify physical audio.
- [x] **Linux direct launch without a compatible installation, December 29:**
  I verified the AppImage and tarball pairs from v1.0.0, `7846c3d`,
  `5789995` and `5b05db4` and computed both retail keys for each pair.
  On an independent copy containing only the two release installations,
  both entry points of each later build refused both discs. None of the
  12 attempts scanned the volume or started a play session. All 631
  protected files retained their contents and modification times.
- [x] **Timed launch settings, December 29:** I replayed selected command,
  environment and progress lines from 22 Windows logs: 16 restored rides,
  both movies, two Motegi finishes and their two read-only playbacks.
  Both checkers accepted the original lines. `f4a0a7f` accepted all 206
  altered examples, including the wrong output files, an uncapped launch
  and injected stalls. [The `1aad664` checker](https://github.com/PipeKnight/tourist-trophy/actions/runs/52470110755/job/162319452829)
  rejected all 206. This check covered log settings only.
  [The speed checks](https://github.com/PipeKnight/tourist-trophy/actions/runs/52472482401/job/162327231309)
  tested both edges of the elapsed-time tolerance and eight archived
  timing measurements.
  I separately compared 20 Windows summaries against decimal elapsed
  times and checked 60 boundary cases. Both methods rejected the PAL
  movie and Motegi and five continuous UHD 770 rides: Laguna Standard
  48.92/49.00 FPS, Tsukuba SDL 48.17 and Standard 44.18/44.09 FPS.
  All five cleared the 40 FPS target. They missed the original speed.
- [ ] **Linux retail setup, `82afb4b`:** each interrupted setup completed
  the disc comparison once. Direct launch refused both partial installations.
  After the first European attempt stopped at the memory check, I retried
  Europe alone. Resuming with one compiler worker produced 289 matching
  generated files for USA and 290 for Europe and linked both runners.
  I stopped each before the first warm-up completed. Neither created a
  ready receipt or a play session. Both regions still require a full
  warm-up, direct launch and repair check.
- [x] **Laguna capture review, December 29:** on Linux I rechecked two
  pressure and two wheel runs on RTX 4000 SFF Ada Vulkan. Each original
  manifest matched 153 native pictures from boot and 18 from a direct
  sampling reload. All 18 matched their continuous counterparts, as did
  the 432,000 stereo frames. The check rejected 24 altered capture
  settings. These are stored `485a9da` rides, with no new timing verdict.
- [ ] **Linux software Laguna, December 29:** the pressure test saved at
  4170, loaded at 4230 and captured 4185 again. The host froze the jobs
  group from 09:57:51 to 10:07:21 (UTC+02). The 600-second process
  deadline expired during that suspension. The run ended without a final
  report; the wheel test had not started. For shared machines use
  `--timeout 2400` on `check_resume_input.py` or `check_quick_saves.py`.
  This changes only the process deadline. Defaults remain 600 and 300
  seconds respectively. Count all stalls and audio losses as before.
- [x] **Linux retail load and engine audio, v1.0.0 captures:** a read-only
  check of four Vulkan runs per region on RTX 4000 SFF Ada matched the
  saved neutral input after startup and F8. Both paths matched all eight
  pictures and the last 96,000 US or 115,200 European stereo frames. The
  held-throttle controls differed in every picture and in the sound.
  The US runs stopped at 4,290 refreshes and 21,086,282,075 cycles;
  Europe stopped at 4,530 and 26,719,097,138. All eight failed the older
  clock check as expected. Four more Laguna captures matched the initial
  audio, acceleration pitch, upshift, idle after braking, pause, two
  menu effects and resumed engine. These checks cover guest output only.
  The [64-test run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52434470149/job/162201940782)
  also checked that live F8 loads the file created by F5 and that each
  startup control uses the intended saved state, recording and throttle.
  A second review of the eight retail controls rejected 20 changes to
  the input scripts, saved state paths and load reports. Four archived
  windowed sessions passed the API, presenter and controller checks and
  rejected twelve altered reports. Their timing was not reassessed.
- [x] **Development packages `5b05db4`, December 29:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52455491404/job/162271577008)
  passed 85 tests. [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52455491404/job/162271577246)
  and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52455491404/job/162303924807)
  passed with three Windows-only tests skipped. GitHub assigned a macOS
  15.8.3 runner on the third attempt. Each platform passed the 16,184
  sound and 4,447,512 EE checks, slow uploads, 82 and 93 pad checks,
  22 wheel checks, both reconnect tests and 87 save checks. All three
  matched `F81CFEAD8F640EF9` and sample-exact rewind.
  The [verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52455491404/job/162307619553)
  matched the three archive digests, six package hashes, two ZIP profiles
  and 249 runtime files. This is a QA build without release attestations.
- [x] **Synthetic recovery `5b05db4`, December 29:**
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52470584237/job/162321018896),
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52470584237/job/162321018888)
  and [Apple Silicon on macOS 15.8.3](https://github.com/PipeKnight/tourist-trophy/actions/runs/52470584237/job/162321018556)
  checked both packages and both sprite images per host. Each interrupted
  preparation scanned the test volume once. The incomplete and later
  damaged installations both refused direct launch. Repair kept the same
  slot, EE, generated unit, regional record, card, bindings and mod.
  All twelve 600-refresh SDL starts used the correct card and two cached
  VU programs. The checker verified the translator hash, the three setup
  logs and one VU worker. On Windows both 275-process jobs had zero active
  processes after interruption. Five compiler locks were released and an
  unrelated process survived. For each region one installer published
  the cache and the other reused it without a second scan.
- [x] **Development packages `5789995`, December 29:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52452290726/job/162261087752),
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52452290726/job/162261087841)
  and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52452290726/job/162261087443)
  each passed 80 Python tests, 16,184 sound checks, 4,447,512 EE checks,
  slow uploads, 87 save checks, both reconnect tests and sample-exact
  rewind. All reported mixer fingerprint `F81CFEAD8F640EF9`.
  The [verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52452290726/job/162276019938)
  matched three archive digests, six package hashes, two ZIP profiles
  and 249 runtime files. This QA run has no release attestations.
- [x] **Setup stop reports, Linux, December 29:**
  [The packaged installer comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52454730345/job/162269046501)
  used v1.0.0 and `5789995` with both sprite discs. After all four
  installations passed, I replayed their warm-up, Motegi and reload logs
  through the bundled installer code in new directories. The disc reader
  ran normally; the test substituted the compiled files and runner logs.
  Both versions published the four clean controls. The release published
  all twelve cases with either a masked missing-code halt or a duplicate
  final stop. The candidate rejected all twelve before writing a ready
  marker, and direct launch refused each incomplete setup. The original
  installations, disc records and player files were unchanged.
  The [Linux comparison with `5b05db4`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52456960032/job/162276397872)
  reproduced the same results. Only successful stages reached the
  candidate's graphics preference handler. Recalculating the four slot
  names from the installed inputs matched each name. Substituting only
  the other version of `translate.py` changed each key.
- [x] **Apple Silicon update from v1.0.0, December 29:**
  [The macOS 15.8.3 run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52466660650/job/162315368027)
  compared the release and `5b05db4` on both synthetic discs. All four
  installations and three disc records survived eight direct starts,
  six startup loads, ten live loads and 16 launcher exit checks.
  Four clean setup controls passed. The release marked all 12 faulty
  preparations ready; the candidate rejected all 12. This covers the
  packaged installers. Retail preparation and racing on a Mac remain open.
- [x] **Windows launch with unusable standard input, December 29:**
  [The portable Python comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52458652470/job/162281931346)
  used both regions, the published v1.0.0 files and the `5b05db4` QA
  package. In an isolated process I set standard input to a handle that
  Windows refused to duplicate. A redirected child reproduced WinError 50
  before each test. Both guest-launch paths (preparation and play with
  a short Python child), real sprite translation and direct lookup of a
  prepared slot failed in the release and passed in the candidate: eight
  failures versus eight successes. Normal input worked before and after
  each case. The fix from `889a9b4` is absent from the published release.
  The candidate also rejected all 12 faulty preparation reports. A separate
  synthetic runner checked 16 interactive exit statuses and graphics
  preferences across both versions. All four installations survived.
- [x] **Main packages `889a9b4`, December 29:** after macOS 26 failed to
  acquire a runner twice, [the macOS 15 run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52477002089)
  completed on Windows x64, Linux x64 and macOS 15.8.3 arm64. All three
  ran 45 tests (three Windows-only skips on Linux and macOS), passed the
  slow upload test and produced mixer fingerprint `F81CFEAD8F640EF9`.
  The [verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52477002089/job/162354797284)
  matched all three archive digests, six package hashes, both ZIP profiles
  and 249 runtime files. All six attestations identify this run. These
  development packages are separate from v1.0.0 and `5b05db4`.
- [x] **Translator change and rollback, December 29:**
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52459027616/job/162283143750),
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52460517944/job/162288039169)
  and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52467239164/job/162310102841)
  compared packaged `5789995` and `5b05db4` with both synthetic discs.
  The runtime revision and generated units matched. On each host changing
  only `translate.py` in the key calculation reproduced the other version's
  slot for each disc in both directions. Each host kept four installations
  and two regional comparisons across eight direct starts, six startup
  loads and ten live loads. Both versions rejected all 24 altered setup
  reports per host. The Windows and macOS checks also preserved the
  contents and modification times of all 16 translation files. On macOS
  15.8.3 the ELF, dependencies, entry seeds and three GT4 scripts matched
  in both directions. On Windows five operations per region, including a
  separate compiler version query, reproduced WinError 50 on `5789995`
  and passed on `5b05db4`.
- [x] **Linux exit and preparation logs, December 29:** I replayed real
  License School and window-close reports through three packaged launchers.
  In 18 checks, only `cf2b52a` rejected the interrupted test 3 at refresh
  6,048 in interactive mode. All three rejected it with a 6,300 limit and
  accepted two complete runs and both window closes. In a separate set of
  144 checks I used six setup and four Laguna logs and altered copies.
  v1.0.0 and `cf2b52a` each accepted 38 and rejected 10. `5789995` accepted
  the ten original controls and rejected all 38 negative cases. All source
  logs remained intact. The launchers consumed recorded output in these
  checks; gameplay was tested separately.
- [x] **Development packages `cf2b52a`, December 29:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52444611561/job/162235743808),
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52444611561/job/162235744216)
  and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52444611561/job/162235744303)
  passed 75 Python tests each, including the interactive and frame-limited
  exit tests. All three passed 16,184 sound and 4,447,512 EE checks, slow
  uploads, both controller reconnects, mixer fingerprint `F81CFEAD8F640EF9`
  and sample-exact rewind. The [verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52444611561/job/162250476559)
  matched all three archive digests, six package hashes, two ZIP profiles
  and 249 runtime files. This is a QA build without release attestations.
  The [Windows installation test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52448652078/job/162249035435)
  interrupted two 275-process setup jobs and left zero active children.
  US and European synthetic installations both passed concurrent recovery,
  refusal after damage, repair and two starts each. With setup and guest
  execution stubbed, the portable Python tested 4,320 settings combinations
  each for v1.0.0 and `cf2b52a`. Both accepted six ordinary exits. The
  release accepted all six simulated fatal stops and saved the pending
  Vulkan preference. `cf2b52a` rejected all six and left the retry pending.
  The [77-test check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52450229302/job/162254283268)
  also rejected a fatal EE halt followed by a normal frame limit in
  setup and session logs, checkpoint tests and Motegi reviews. Timed
  races require one matching adapter, presenter and VSync report, a
  static EE, native scale and the original frame cap.
- [x] **Interactive exit through the installed launchers, December 29:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52449679329/job/162252439023),
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52449679329/job/162252438910)
  and [macOS 15.8.3 arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52449679329/job/162252438505)
  each passed eight direct starts, six startup loads and ten live loads
  across v1.0.0 and `cf2b52a` using the sprite test. Each host kept the
  four original installations, three disc records and both player profiles
  intact. Separate copies used a zero-exit test program to supply 16
  interactive reports per host. For both regions, the release returned
  success after a missing-code halt. The candidate returned 1 and named
  the session log. Both accepted window close, Quick menu exit and guest
  Exit. On Windows the candidate kept the pending Vulkan retry after the
  halt and after a manual DX12 launch. Only the next clean Auto exit
  saved the preference. The test did not require a graphics driver crash.
- [x] **Development packages `7846c3d`, December 29:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52420564133/job/162155160013),
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52420564133/job/162155160493)
  and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52420564133/job/162155160563)
  passed 59 Python tests each. Both Classic and Racing Triggers passed
  two virtual reconnects and eight input transitions while the second
  controller released independently. Each host passed the same sound,
  arithmetic, upload, save and rewind checks as `b725fd2` below.
  The [verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52420564133/job/162171861906)
  matched all six package hashes, both ZIP profiles and all 249 runtime
  files. These are QA packages without release attestations.
  An [independent rebuild](https://github.com/PipeKnight/tourist-trophy/actions/runs/52426160886/job/162174098113)
  matched all 249 files after applying 83 patches. Only `host/window.cpp`
  differed from `b725fd2`; reversing `virtual-unplug.patch` recovered
  the earlier file byte for byte. The installed and rebuilt revisions
  both read `73d5c11de60f7204b046ee3f5c08247201d89ebd4d602e90b459a5b947928ee9`.
- [x] **US Laguna controller recordings, Linux, December 29:** two
  independent starts per layout on `485a9da` with NVIDIA RTX 4000 SFF
  Ada Vulkan reached 4,590 refreshes and 22,560,842,075 cycles. Each
  captured 153 pictures, with a v12 checkpoint at 4,050. Each fresh
  recording and its direct-sampling replay matched the uninterrupted
  ride's last 18 pictures and 432,000 stereo frames. Racing Triggers
  gave four transitions, 118,037 raster and 9,625 predecode dispatches;
  the virtual wheel gave eleven transitions, 118,026 raster and 9,617
  predecode dispatches. Direct sampling gave zero decodes. Both replays
  per layout matched all 36 checkpoints. The pre-1.0.0 pad samples still
  match, but all 36 checks changed. These runs used dummy SDL devices.
  They establish guest output only. The new recordings contain input,
  timing and checkpoint checksums; they omit local paths and recording dates.
  The [69-test run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52438072499/job/162213991608)
  checked all six recordings and kept the v11 and both v12 references separate.
  A separate review matched each pair of checkpoint files and reproduced
  both input files in Git. The checker rejected seven incorrect references
  per ride (28 total). Both Racing Triggers starts also matched all four
  resume controls at 21,086,282,075 cycles, with 96,000 stereo frames each.
- [x] **Published Windows installers, synthetic recovery, December 29:**
  [Run 52442629754](https://github.com/PipeKnight/tourist-trophy/actions/runs/52442629754/job/162229199747)
  tested the v1.0.0 portable EXE and Easy Setup ZIP in separate USA and
  PAL profiles. Each image contained the two-sprite test and a 192 MiB
  zero-filled `TT.VOL`. The interrupted build left no receipt or comparison.
  On retry, one process reported 0–100% in steps of ten. Its competitor
  waited and reused both VU programs without scanning again. Direct launch
  refused both the interrupted installation and the damaged cache.
  Repair restored the same EE unit in the same slot. The shared comparison
  kept its original bytes and timestamp. All four 600-frame sessions used
  software rendering and SDL. Retail media and hardware timing remain open.
- [x] **Published Linux installers, synthetic recovery, December 29:**
  [Ubuntu 24.04](https://github.com/PipeKnight/tourist-trophy/actions/runs/52445125845/job/162237438736)
  matched the v1.0.0 AppImage and tarball to the published digests and
  attestations. In separate US and European profiles, the installer
  recovered from interruption and then restored a deleted runner, missing
  VU library and damaged EE unit. Direct launch refused both incomplete
  states. The initial and repaired installations used the same slot and
  preserved the shared comparison, card, bindings and mod. All four
  600-frame sessions used the two-sprite test, software rendering and SDL.
- [x] **Published macOS installers, synthetic recovery, December 29:**
  [Apple Silicon on macOS 26.7.3](https://github.com/PipeKnight/tourist-trophy/actions/runs/52445125845/job/162248064726)
  verified v1.0.0 provenance, both signatures and the matching DMG and
  ZIP app contents. The bundle and both arm64 binaries target macOS 15.
  Both regions rejected direct launch after interruption and after
  damage. Resume and repair took 42.9 and 21.1 seconds for USA, 35.9
  and 24.5 seconds for Europe. Repair restored the same generated unit
  in the original slot. Each region preserved the shared comparison,
  card, bindings and mod. All four 600-frame sessions used the synthetic
  test and SDL software presentation. Retail setup and Metal remain open.
- [x] **Synthetic installation and repair on `7846c3d`:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52427168112/job/162177431917)
  and [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52427168112/job/162177430798)
  passed both readers, four relocated volumes, twelve rejected inspections,
  two cold installs, two dependency changes, interruption and repair.
  Windows also released five compiler locks, left the unrelated process
  running and stopped both trees of 275 processes. Each region had one
  owner, one waiter and two verified player sessions. Three macOS 15
  attempts received no runner, including [attempt 3](https://github.com/PipeKnight/tourist-trophy/actions/runs/52427168112/job/162207636436).
  The [Apple-only retry](https://github.com/PipeKnight/tourist-trophy/actions/runs/52438847446/job/162216572390)
  ran on macOS 26.7.3 arm64, despite the matrix label `macos-15`.
  The DMG and ZIP contained identical apps and both passed strict signature
  verification. Both readers passed the same four positive and twelve
  negative inspections. Both regions passed interruption, refusal, cold
  install, PADMAN-only rejection and EE, runner and VU repair. All six
  launches used the expected card, loaded two VU programs and completed
  ten SDL refreshes. The app metadata and both executables specify macOS
  15.0. An [independent inspection](https://github.com/PipeKnight/tourist-trophy/actions/runs/52441045554/job/162223904001)
  confirmed this minimum, arm64 and system-only library dependencies for
  the launcher and reader in `9ab1e10`, `9b699e4`, `b725fd2` and `7846c3d`.
- [x] **Synthetic v1.0.0 update and rollback on `7846c3d`:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52426563900/job/162175434575),
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52426563900/job/162175434340)
  and [macOS 15.8.3 arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52426563900/job/162196278116)
  verified the installed `window.cpp`, eight refusals, four slots, eight
  direct starts, six startup loads and ten live loads each. The two
  regional comparisons and the shared European record kept their contents
  and timestamps. Only the US rollback reported `not compared yet`.
  The Apple retry checked the signed apps from both DMG and ZIP.
- [x] **Reader and recovery checks on `b725fd2`:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52425243465/job/162171012241),
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52425243465/job/162171011987)
  and [macOS 15.8.3 arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52425243465/job/162191441172)
  each checked four relocated volumes, twelve rejected inspections, both
  cold installs, PADMAN-only changes, four starts and repair of translated
  EE, runner and VU files. All refused direct launches after interruption.
  On Windows both job trees ended with zero of 275 processes active,
  all five compiler locks were released, the unrelated process survived
  and each waiter reused the owner's cache. The Apple retry verified
  the two app signatures and compared the DMG and ZIP contents. All six
  Apple launches used the expected card and two VU programs for ten SDL
  refreshes each. These checks use synthetic discs.
- [x] **Update from v1.0.0 to `b725fd2` and back, synthetic discs:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52422745836/job/162162500440),
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52422745836/job/162162500800)
  and [macOS 15.8.3 arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52423030647/job/162163494228)
  each verified the release downloads and provenance, eight refusals
  including PADMAN-only changes, four separate installations, eight
  direct launches, six startup loads and ten live loads. Both versions
  opened each other's v12 saves. The cards, settings, mods and installed
  files survived. On rollback the shared v1.0.0 comparison still described
  Europe, so its US launch correctly reported `not compared yet`.
  Returning to the candidate reused both regional results without scanning
  again. These checks use a synthetic program and dummy SDL devices.
- [x] **Development packages `b725fd2`, December 29:**
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52417897894/job/162146089839),
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52417897894/job/162146090292)
  and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52417897894/job/162146090324)
  each used one build worker and passed 58 Python tests, slow uploads,
  16,184 sound checks, 4,447,512 EE checks, 87 save checks and sample-exact
  rewind with mixer fingerprint `F81CFEAD8F640EF9`.
  The [verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52417897894/job/162161676777)
  matched all three archive digests, six package checksums, icons,
  both ZIP profiles and all 249 runtime files. This QA run has no release
  attestations. For the [earlier `82afb4b` run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52416888817)
  both x64 jobs passed 57 Python tests and the same runtime checks.
  GitHub had no Apple runner available, so combined verification was skipped.
- [x] **Development packages `2ae6085`:** [all four jobs](https://github.com/PipeKnight/tourist-trophy/actions/runs/52303923398)
  passed. Each host passed 52 Python tests, 16,184 sound-level checks,
  4,447,512 EE checks and sample-exact rewind with mixer fingerprint
  `F81CFEAD8F640EF9`. The verifier checked six package hashes, both ZIP
  profiles and 247 matching runtime files. The QA run has no release
  attestations. An [independent rebuild](https://github.com/PipeKnight/tourist-trophy/actions/runs/52306616929/job/161766483110)
  applied all 81 patches and matched the runtime files of `9ab1e10`
  and `485a9da`. The packaged Python tools differ between these builds.
- [x] **Development packages `8627541`:** [all four jobs](https://github.com/PipeKnight/tourist-trophy/actions/runs/52322014319)
  passed on December 28. Each host passed 55 Python tests, 16,184
  sound-level checks, 4,447,512 EE checks and 87 save checks, with
  mixer fingerprint `F81CFEAD8F640EF9` and sample-exact rewind.
  The [verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52322014319/job/161837309972)
  matched all three archive digests, six package checksums, icons,
  launcher profiles and 247 runtime files across the three platforms.
  This QA run has no release attestations. The preceding `db049a5`
  [run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52319950310)
  passed on Windows and Linux but received no Mac runner. All six
  packages checked here came from the same `8627541` run.
- [x] **Both packaged disc readers and recovery, `2ae6085`:**
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52310225031/job/161778722137),
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52310225031/job/161778722741)
  and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52310225031/job/161811127835)
  passed four relocated-volume inspections, twelve bad images, both
  interrupted and cold setups, both PADMAN-only changes and repair of
  generated code, runner and VU libraries. Each Windows interruption
  left zero of 275 processes active. Each waiter reused its owner's
  cache. The first Apple job got no runner. The retry on macOS 15.8.3
  verified both signatures, identical DMG and ZIP apps and six direct
  launches of ten SDL refreshes each. These tests use synthetic discs.
- [x] **Synthetic v0.1.1 update and rollback, `2ae6085`:**
  [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52314951306/job/161794699773),
  [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52314951306/job/161794700109)
  and [macOS 15.8.3 arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52314951306/job/161824239368)
  each rejected eight invalid launches and passed four installations,
  eight direct starts, six startup loads and ten live loads. Both versions
  opened the other version's saves in each region. Both disc records
  survived rollback, including modification times. The second entry point
  reused each installation without scanning the volume again.
  The first [Apple job](https://github.com/PipeKnight/tourist-trophy/actions/runs/52314951306/job/161794700170)
  received no runner. The retry passed with synthetic discs. Retail
  gameplay on Apple Silicon remains open.
- [x] **Retail test tools, December 28:** [Ubuntu job 161828726478](https://github.com/PipeKnight/tourist-trophy/actions/runs/52324893123/job/161828726478)
  passed 57 Python tests. The tree comparison against `2ae6085` allowed
  changes only to the report, test files, six QA scripts and the workflow.
  The new controls rejected a second card mount, replacement of all four
  card copies together, altered input, state, image and PCM files, and a
  WAV header claiming a missing stereo frame. Four identical unverified
  stops still exited 3. This job used synthetic data and built no packages.
- [x] **Waiting for Windows setup:** [two real processes](https://github.com/PipeKnight/tourist-trophy/actions/runs/52310225153/job/161778722693)
  exercised the embedded scripts from both EXEs. With an accelerated
  waiter clock, `485a9da` timed out at 1,800 seconds despite a new VU
  object or DLL. `2ae6085` acquired the lock at 1,801 seconds in both
  cases. Activity after publication and unrelated files did not extend
  the wait. The idle and total limits still fired at 5,400 and 10,800
  seconds in the respective tests. A full slow retail installation remains open.
- [x] **Retail F5 exchange on Linux:** the v0.1.1 and replacement
  runners passed twelve startup, live F8 and rollback checks with old
  saves and six more with new saves on the old runner. All 156 captures
  and 9,057,024 stereo frames matched. See the
  [regional comparison](#regional-boot-comparison) for the different clocks.
- [x] **US License School, third test:** from the same frame-5900 state
  and input, v0.1.1 stopped unexpectedly at 6,048. Both Linux
  replacement runs reached the requested 6,300 with identical output.
- [x] **Windows, Linux and Apple Silicon packaged readers `485a9da`:**
  [x64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52295208785)
  and [arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52297451424)
  passed both launchers, synthetic cold setup, direct start, interruption,
  repair and detection of a changed IOP driver. See the [package and movie results](#regional-boot-comparison).
- [x] **Synthetic update and rollback between v0.1.1 and `485a9da`:**
  [all three platforms](https://github.com/PipeKnight/tourist-trophy/actions/runs/52298104059)
  kept both regional disc comparisons, loaded v12 quick saves in both
  directions and preserved the player files. Retail state tests are separate.
- [x] **1.0.0 installer and display tests:** [all three platforms](https://github.com/PipeKnight/tourist-trophy/actions/runs/52286439306)
  passed on `d547c3e`, including the Linux full-screen and software
  display checks. The [package checks](#package-and-apple-silicon-checks)
  distinguish synthetic preparation, original disc scans and retail play.
- [x] **Windows and Linux installation regression:** the packaged
  setup tests that failed on `7c0adf0` passed on `9b309fe`. The
  [runtime comparison](#package-and-apple-silicon-checks) also covers
  the changes to the mixer and window in a separate source tree.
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
- [x] **[RecompLauncher listing](#recomplauncher):** v1.0.0 is live with
  **4/4**, including Straight to Game, on December 29.
- [ ] **Launcher acceptance:** the Hub no longer displays a score out
  of six. The old 5/6 threshold and a full client test remain unverified.
- [x] **Development packages `b607a75`:** all six attestations, icons,
  profiles and synthetic CI tests passed. See [package checks](#packaged-quick-load-checks).
- [x] **Local controller fix `95a38f4`:** [startup load and live F8](#input-after-state-restoration)
  matched released controls on Windows USA/PAL and Linux PAL. The previous
  runners reproduced the stuck throttle on the same saved bytes.
- [x] **Development packages `419b494`:** [all six packages](#packaged-quick-load-checks)
  verified against the same Actions run. They contain the `95a38f4`
  runtime and the updated launcher.
- [x] **Hosted builds `99b1466` and `60aed52`:** Windows, Linux,
  macOS arm64 and the combined six-file check passed on both commits.
  See [development packages](#windows-us-and-development-packages).
- [x] **Hosted `6cbf91b`:** [all four jobs](#package-and-apple-silicon-checks)
  passed on the first attempt. All six packages have matching runtime
  sources and both launcher profiles match. The QA branch has no attestations.
- [x] **Public `main` build `5458df5`:** [all four jobs](https://github.com/PipeKnight/tourist-trophy/actions/runs/52088125857)
  passed on attempt one, including provenance for all six downloads from
  that run. Independent local checks matched all six attestations to
  the same run. Local installation, gameplay and release remain separate.
- [x] **Hosted `68677cd`:** [all four jobs](https://github.com/PipeKnight/tourist-trophy/actions/runs/52195210354)
  passed on attempt one. The six QA files in `ec4c0ad` match `a31b8a0`.
  Each platform passed 40 Python tests, 87 save checks, threaded SDL
  quick load and partial-state rollback in both regions, sample-exact
  SPU2 rewind and mix fingerprint `64EFDF5544AA83C0`. Windows exercised
  concurrent synthetic PAL preparation from the Easy Setup commands.
  Linux and Apple Silicon exercised both synthetic regions, rejected an
  unprepared region and reused USA/PAL/USA. The [package verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52195210354/job/161410616352)
  matched all six attestations to this run, both ZIP profiles and all
  242 runtime inputs. A [separate download](https://github.com/PipeKnight/tourist-trophy/actions/runs/52198279400/job/161413871193)
  matched all three pinned archive hashes and verified all six packages
  against the original run. The Windows runtime, its 242 inputs and the
  support scripts matched `5458df5`, including bundle revision
  `6fb604a36f7d`. Retail qualification remains open.
- [x] **QA packages `9220804`:** [all four jobs](https://github.com/PipeKnight/tourist-trophy/actions/runs/52201088074)
  passed on attempt one. The [independent comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52202557891/job/161427519777)
  checked all six original archive digests across both builds, the six
  `68677cd` attestations and both sets of packages. Applying 77 patches
  to the pinned source reproduced every runtime input in `9220804`.
  Reversing the last patch restored the previous mixer byte for byte.
  The QA branch has no release attestations. See [package results](#package-and-apple-silicon-checks).
- [x] **QA packages `9a3fffb`:** [all four jobs](https://github.com/PipeKnight/tourist-trophy/actions/runs/52232652341)
  passed. The [independent rebuild](https://github.com/PipeKnight/tourist-trophy/actions/runs/52238064396/job/161540911288)
  checked nine archive digests and 18 packages across `68677cd`,
  `9220804` and `9a3fffb`, including the six `main` attestations.
  Both QA builds are unattested. All 78 patches reproduced the 242
  packaged inputs (`f7491aae1178`). Reversing patches 78 and 77 in
  turn reproduced the corresponding earlier mixer files byte for byte.
  This verifies the build. Retail audio and timing remain open.
- [x] **QA builds `3851fd5` and `55c9f29`:** all four jobs passed for
  [the queue counter](https://github.com/PipeKnight/tourist-trophy/actions/runs/52240601198)
  and [the separate pacing calculation](https://github.com/PipeKnight/tourist-trophy/actions/runs/52243641183).
  Only the second preserves the original frame and device timing in the
  window tests. Neither build has release attestations.
- [x] **Packaged readers `9a3fffb`:** [all three platforms](https://github.com/PipeKnight/tourist-trophy/actions/runs/52241770722)
  completed the synthetic USA and PAL interruption and recovery checks.
  Windows also verified concurrent setup for both regions.
- [x] **Packaged readers `3851fd5`:** [all three platforms](https://github.com/PipeKnight/tourist-trophy/actions/runs/52247051839)
  passed both regional checks, including repair and relaunch.
- [x] **Packaged readers `55c9f29`:** Linux and Windows passed, with
  a separate [Windows interruption test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52251981528)
  after a failure in the test harness. The two initial Apple jobs and
  [three further attempts](https://github.com/PipeKnight/tourist-trophy/actions/runs/52286215503)
  did not acquire a runner. [The December 29 retry](https://github.com/PipeKnight/tourist-trophy/actions/runs/52286215503/job/162330920803)
  passed on macOS 15.8.3 arm64. Both packages accepted the four relocated
  volumes, rejected twelve bad inspections and refused each PADMAN-only
  change. Both interrupted installations recovered and both damaged
  installations were repaired. All six synthetic SDL starts passed.
- [x] **Packaged readers `68677cd`:** [all six entry points](https://github.com/PipeKnight/tourist-trophy/actions/runs/52224797081)
  processed two synthetic images with the bundled disc utility. Windows,
  Linux and Apple Silicon completed six cold preparations and 12 direct
  starts in total. See [package checks](#package-and-apple-silicon-checks).
- [x] **Windows, Linux and macOS synthetic updates:** all three passed
  `68677cd` → `9220804` → `68677cd` → `9220804` in one shared profile
  per host. The [package tests](#package-and-apple-silicon-checks)
  checked 12 SDL sessions and two repairs on each host.
- [x] **Independent download checks:** a [separate run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52087071555)
  verified all 12 downloads from `99b1466` and `60aed52` against
  their respective public `main` attestations, including both DMGs and ZIPs.
- [x] **Packaged runtime `6cbf91b`:** [a clean application of all 76 patches](https://github.com/PipeKnight/tourist-trophy/actions/runs/52087888690/job/161059502252)
  matched all 242 inputs from the Windows EXE. Compared with `99b1466`,
  only `host/window.cpp`, `runtime/src/system.cpp` and
  `runtime/src/gs/gpu/gpu.cpp` changed. The embedded revision changed
  from `6813fccd6e56` to `6fb604a36f7d`. Both regions require preparation again.
- [x] **Local source comparison:** reapplying the 76 patches to
  `157e1781` on Windows produced source revision `d389fee4726a`
  and bundle revision `6fb604a36f7d`. Of 242 inputs, 239 including the
  licence matched the earlier installation. The same three files changed.
- [x] **Windows USA `95a38f4`, RTX Vulkan:** retail preparation, throttle
  release, Laguna, movie and the complete Motegi save/reload passed.
- [x] **Linux package updates:** both regions passed preparation, four
  alternating starts and rollback/forward on `95a38f4` and `419b494`.
  The second set used the WSLg PulseAudio sink.
- [x] **Windows `419b494`:** both discs reused the installed `95a38f4`
  builds across four alternating starts and two update cycles.
- [x] **Linux CPU GS `95a38f4`:** Laguna pressure and wheel, Tsukuba
  and both regional input restores passed on the installed builds.
- [x] **Linux CPU GS queue fix:** [ten quick-save cases](#linux-software-audio)
  passed on locally relinked US and PAL runners. Recheck the packages.
- [x] **Windows `95a38f4`:** RTX Vulkan PAL Tsukuba and UHD 770 DX12
  USA/PAL passed, including direct sampling and both presenters.
- [x] **Windows US update retest:** all four launches from `f04b0f3` to
  `95a38f4` and back passed. The earlier audio failure remains recorded.
- [x] **Interrupted PAL setup, before recovery:** both cards, bindings
  and the mod match their original copies. There is no PAL ready marker.
  The unfinished VU cache has three libraries and one pending build.
- [ ] **Remaining package tests:** Windows PAL movie and Motegi timing,
  Windows quick saves, Linux software movie timing, recovery of the
  interrupted PAL setup on `b607a75` and a slow US first track crossing
  1,800 s. Check that recovery preserves all 13 old cache files separately.
  Qualify the downloaded `5458df5` packages on the original discs and
  verify update, rollback and forward with the new runtime cache key.
- [x] **Synthetic Windows setup `6cbf91b`:** [job 161034446496](https://github.com/PipeKnight/tourist-trophy/actions/runs/52080066915/job/161034446496)
  ran `tests/WindowsSetup.py` with portable Python and the support
  files extracted from the EXE. The Easy Setup ZIP contained the same EXE.
  Its `prepare` and `start` arguments used one temporary player folder.
  The synthetic PAL reader held the first process until the second
  reported contention. One build and one waiter produced one receipt.
  Direct play reused two VU programs for ten SDL refreshes and preserved
  the receipt and bindings. The test starts after tool installation.
- [x] **Windows lock contention:** [six cases](https://github.com/PipeKnight/tourist-trophy/actions/runs/52082394415/job/161041993112)
  used actual owners, competing processes and an accelerated waiter clock.
  The new launcher waited through active setup and entered only after release.
- [x] **Windows bootstrap `6cbf91b`:** [two processes](https://github.com/PipeKnight/tourist-trophy/actions/runs/52087888554/job/161059501423)
  invoked `EnsureTools` from the standalone EXE and the identical EXE
  inside Easy Setup. Calls overlapped for 33.867 s. One verified and
  installed four archives; the other reused all four. An unexpected file
  in Ninja prevented direct use. During repair the two calls overlapped
  for 2.724 s. One replaced just Ninja and the other reused all four tools.
  Both verified the result. The backup retained the extra file and the
  bindings were unchanged. This runs the compiled installer method after
  the disc check, separately from the synthetic PAL preparation above.
- [x] **Windows bootstrap `5458df5`:** [job 161067043164](https://github.com/PipeKnight/tourist-trophy/actions/runs/52090228812/job/161067043164)
  verified both attestations. Both EXEs rejected a blank ISO on both
  actions before creating any cache. The compiled installers overlapped
  for 27.639 s on first use and 1.721 s during repair. Only one process
  fetched each archive. The repair replaced Ninja alone and preserved
  the damaged tree and bindings. Portable Python passed 4,320 settings
  combinations with setup and the guest process stubbed.
- [x] **Windows command validation in QA:** [job 161092148094](https://github.com/PipeKnight/tourist-trophy/actions/runs/52098023475/job/161092148094)
  passed 37 tests on `bf5cdd6`. The new retail checker uses both ZIP
  commands for the interrupted install, concurrent setup, direct play
  and repair. It rejected 15 profile changes, an extra ZIP member and
  a different EXE. Both real `5458df5` launchers rejected the blank ISO
  with these resolved commands. Tool installation and repair overlapped
  for 29.274 s and 2.162 s respectively; all 4,320 settings cases passed.
- [x] **Upgrade checker in QA:** [Linux `ed454ce`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52131830716/job/161200267896)
  reproduced a missed error in the checker shared by `6cbf91b` and
  `5458df5`. An extra VU library present during the first launch was
  gone after preparation. The old checker compared all logs against
  the final directory. The revised checker detected the discrepancy
  immediately and still tested rollback and forward before reporting it.
  All 38 unit tests passed with simulated package launches. This is a
  test coverage fix; the fixture says nothing about how often a real
  installation changes between launches.
- [x] **Card actually opened by the guest:** the abbreviated command
  reports a basename. The `[mc]` log identifies the full path, which
  can differ if a damaged card makes the runtime use a fresh file.
  The [old Windows checker](https://github.com/PipeKnight/tourist-trophy/actions/runs/52138890431/job/161222894353)
  accepted 16 invalid logs. The new check requires exactly one mount
  of the expected regional file in the current profile and one report
  of read-only use. Both regional controls passed and all 22 invalid
  logs failed as expected. The same run exposed a DOS alias in the
  rollback test's temporary path. After resolving the path in that
  fixture, [Windows and Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52139099714)
  passed 39/39 tests each, including rejection of the transient VU
  library. The Windows runner used a short path; Linux did not.
- [x] **VU library substitution during rollback:** `8a20ab5` accepted
  three transient changes that kept the file count: a rename, changed
  contents, and both together. `a31b8a0` compares the names and hashes
  to `ready.json` immediately after each direct launch. The
  [upgrade tests](https://github.com/PipeKnight/tourist-trophy/actions/runs/52145682784)
  reproduced all three misses and passed 40/40 tests each on Windows,
  Linux and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52145682784/job/161250842310).
  The first Mac attempt never acquired a runner.
  A local check matched 34 archived Windows sessions to five current
  manifests (9–13 DLLs each) and rejected all 15 same-size substitutions
  in copies. The earlier US audio failure remained visible. This cannot
  recover the original DLL bytes at the time of those archived launches.
  Both [Windows executables](https://github.com/PipeKnight/tourist-trophy/actions/runs/52145682845/job/161244629870)
  rejected blank media before setup. Tool installation overlapped by
  30.513 s and repair by 1.862 s. Both verified the repaired tools and
  preserved bindings. All 4,320 settings combinations passed with setup
  and game execution stubbed.
- [ ] **Concurrent Windows setup with retail discs:** verify bootstrap,
  actual compilation times and cache reuse on both discs.
  Run `check_install.py --concurrent --interrupt --jobs 3` with the updated
  EXE and ZIP. Require a single verified 75/76-program cache, one waiter
  reporting reuse, intact player files and no session during preparation.
  On December 27 an independent check of the source profiles at `99b1466`
  and `60aed52` resolved both Windows commands with spaces and brackets
  in the paths. Both rejected 10/10 mutations to the launch declaration,
  executable list, mode, input and setup arguments. The actual Windows
  client launch with retail media remains open. Developer Hub showed
  4/4 for v1.0.0 on December 29.
- [x] **Cardless window logs:** the offline Windows check accepted all
  four PAL logs with `--memcard` in a usage hint and rejected 20
  mutations. Both the actual Motegi save and the read-only replay were
  rejected with and without the command-line flag. The two downloaded
  ZIPs matched their EXEs and both commands. Ten profile mutations and
  a different EXE were rejected before launch.
- [x] **Synthetic capture timing `6cbf91b`:** [All three hosts](#package-and-apple-silicon-checks)
  passed both opt-in and disabled logging with exact NTSC and PAL sprites.
- [x] **Windows capture plan:** verified the 76-patch revision, short
  paths for CMake and Ninja, host objects, libraries and four DLLs in
  each reference build. The expected capture counts for save, load,
  rewind, threaded load and rollback are 10/5/13/0/10 (USA) and
  10/4/12/0/10 (PAL). The Windows measurements remain open.
- [x] **Linux retail capture timing, December 29:** With the private
  `485a9da` runners, software rendering and `--require-capture-timing`,
  all ten sessions matched the state, picture and guest PCM checks.
  All 74 captures appeared in order, including both visits on rewind.
  The longest capture took 28.096 ms (US startup load, frame 360).
  On the second visit to frame 540 the US run took 3.809 ms to capture
  and 23.519 ms from marker to next audio push. Europe took 3.582 ms
  and 22.823 ms. All eight windowed traces passed. All 612 original
  files retained their hashes and timestamps.
  A read-only audit with [`ae3575b`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52477218836/job/162342798234)
  rechecked ten session logs and all 74 timings. It rejected 130 changes
  to commands, controls, card mounts, state events and progress reports,
  reproduced the eight errors below and preserved all 190 trace files
  and their modification times.
- [ ] **Linux Quick audio under load:** The same run failed eight of
  24 trace and device checks. The US and European saves had 69 and 48
  underruns, starting at frames 24 and 16. The threaded loads had 3 and
  2, starting at 316 and 140 before the frame 480 load. Both the audio
  summary and the device recording failed in each affected process.
  The menu rewinds and damaged-state rollbacks had no underruns. The
  shared CPU and dummy audio results do not resolve the Windows stall.
- [x] **Published Linux v1.0.0 Quick output, December 29:** independent
  copies of both retail installations ran the same ten tests on the
  software renderer. All 69 final pictures and 5,159,296 stereo frames
  from the guest matched `485a9da`. There were 74 capture records,
  including the five overwritten pictures. The longest was 42.720 ms
  (European rollback at 240). On the second visit to 540, capture took
  3.519 ms in the US run and 3.540 ms in Europe. The next audio push
  followed the marker by 21.765 and 24.878 ms respectively. All 1,319
  protected files retained their hashes and timestamps.
- [ ] **Published Linux v1.0.0 Quick audio:** seven of the eight windowed
  runs failed both device checks on shared CPU and dummy SDL audio.
  US/European underrun counts were 4/5 on save, 24/11 on menu load,
  25/3 on threaded load and 0/93 on damaged-state rollback, with zero
  dropped samples. The first warnings during save occurred at 345/453,
  after F5 at 300/360. During menu and threaded loads the first warnings
  came at 400/61 and 404/21 respectively, before F8 at 480.
  The European rollback first ran dry at 111, before the attempt to load
  the damaged state. These counts do not measure a difference between
  versions under equal load.
- [ ] **Retail capture timing:** run the new packages with `--require-capture-timing`
  and compare the US rewind at 540 with the next audio push. Keep the
  earlier `95a38f4` run as a separate control.
- [x] **Windows Python regressions, 27 December:** 36/36 passed in
  2.950 s, no skips. Peak committed memory for the test processes was
  39.98 MiB under a 96 MiB limit. The minimum free RAM sample was
  12.425 GiB. This covers the lock simulation, synthetic capture and
  audio traces, and log validation. Real package checks remain open.
- [x] **Hosted regressions `6cbf91b`:** Windows, Linux and macOS ran all 36 Python tests.
- [x] **Windows offline launch comparison on `5458df5`:** all 32 logs
  matched their original installation and 96 wrong slots were rejected.
  The checker passed 31 sessions and retained the US audio failure on
  the first upgrade attempt. Six real lock tests with accelerated waiter
  clocks reproduced the hosted results.
- [x] **Windows card paths on archived sessions:** all 20 US and 14 PAL
  logs opened the expected regional file, including the two v0.1.0 US
  launches. The checker rejected all 136 substitutions: replacement card,
  wrong folder, wrong edition and a second report showing a write.
  The earlier US upgrade still failed on device audio. Peak job memory
  was 22.68 MiB, with at least 12.696 GiB free at the sample points.
- [x] **Conflicting startup logs, December 28:** the [three-host test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52210557929)
  reproduced 20 false passes per host with the `68677cd` checker.
  The fixtures included a written card paired with read-only totals,
  conflicting launch arguments and duplicate or inconsistent frame and
  sound summaries. The `da13577` checker rejected all 20 on Windows,
  Linux and Apple Silicon. All 40 tests passed on each. The separate
  [Windows test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52210557916/job/161453230059)
  measured 28.808 s of overlap during installation and 2.112 s during
  repair. Bindings survived and both EXEs verified the repaired tools.
  Portable Python passed 4,320 settings combinations with setup and
  guest execution stubbed. Rechecking archived player logs is still open.
- [x] **Windows archive review (`5458df5`):** the two v0.1.0 US boots,
  four regional preparations and all files in 18 receipts passed.
  The interrupted PAL setup retained both cards, bindings and the original
  partial log, with no receipt. Rechecking 20 restored sessions and two
  full Motegi runs preserved the PAL failure: underruns at 8337 and 15764,
  frame and presentation gaps over 100 ms and different device audio.
- [ ] **Linux archive review:** recheck eight quick-save traces including
  the SPU2 batches around frame 480. Preserve both passing and both failing Linux movie
  results when applying the updated diagnostics to the stored runs.
- [x] **Windows audio trace reader:** five offline Python tests covered
  tempo decisions, playback state, active time, queue history and the
  recorded gap. The tests used 17.23 MiB peak commit. Device callback
  timestamps still require a live recording.
- [x] **Virtual PAL retries:** [Linux `25e1b9d`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52085589430/job/161052181497)
  matched 432/432 short retries with both 32 and 64 priming requests.
  The combined `e07eebc` tests passed on Windows x64, Linux x64 and
  macOS arm64, including 684 clock comparisons on each host.
  The experimental copy has no package or retail qualification.
- [x] **Synthetic 46-second PAL test:** [Linux `267f3e4`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52098477462/job/161093614861)
  reproduced drift above 20 ms in 112/144 delayed controls. The trial
  passed all 144 delayed runs and 144 ordinary runs. The separate
  224.632 ms interruption is outside this test.
- [x] **Recovery experiment `fe9235d`:** all 13 virtual-device
  suites passed their comparisons on Linux x64, Windows x64 and macOS
  arm64. The [first-refill measurements](#first-refill-after-a-second-delay)
  still show losses following a 224 ms interruption. The retail default
  remains unchanged.
- [x] **Combined synthetic PAL interruptions:** [two sets of 1,152 runs](#pal-clock-after-two-interruptions)
  checked the effect of the long pause on the same clock. The trial
  still lost audio at 5× and exceeded 20 ms of drift in some runs
  even at 8×. Keep the current release settings.
- [ ] **PAL movie drift:** recheck the first 800–850 interval on the
  saved recording with the updated Python checks. The recorded WSOLA
  crossfade matches both output taps. Measure the actual tempo and the
  wait excluded from each active interval. Check the clock resets against
  the recorded frame deadlines. Compare the current mixer and the
  experimental timing change at 15 phase and cadence combinations, each
  with and without the 48.913 ms gap. Also replay the 4,560 individual
  pushes at 730–881 with synthetic audio and five simulated callback
  phases. Use a distinct stereo signal for the WSOLA correlation search
  and opposite channels as a zero-mono control. Test the 21 and 23 ms
  active intervals at 763 separately on both mixers. Also hold `frame()`
  fixed and vary the end of the wait across the 20 ms boundary at 764.
  Check the trace reader against known decisions on synthetic input
  before using it to attribute the Windows drift to a mixer decision.
  Require exact stereo output, then check sustained load, longer stalls,
  rewind and retail playback.
- [ ] **PAL reserve during a 150 ms pause:** check the [low queue
  cases](#pal-audio-reserve) on the stock mixer and both private variants.
  Count missing stereo frames through the first restart after refill.
  Include uneven device requests, especially the last request at 149,
  150 or 160 ms with refill at 150 ms.
- [ ] **PAL underrun at 1546:** reproduce the 2,560 silent stereo frames
  separately from the earlier splice. Compare the recorded 224.632 ms
  pause with a 150 ms control on both mixers. Check recovery through
  1700 at five emergency stretch limits, including dry events after the
  first refill, exact stereo output at normal speed and residual drift.
  At the original 5× limit check all 365 queue readings on the separate
  nonuniform schedule, then measure actual callback and publication times.
  Separate time in the Windows timer wait, audio tap reads and WAV writes.
  Check all recorded queue depths against the published playback positions.
  Require uninterrupted sound on the retail run.
- [x] **PAL Motegi device recording:** all 15,870 requests accounted for.
  The two gaps contained 242,176 and 8,704 missing stereo frames.
- [x] **PAL Motegi audio accounting:** one modeled sequence matched both
  recordings through the gaps and restarts, including recovery at
  8345–8347 and all 40 steps at the 5× limit. The
  [17 + 23 model](#motegi-recovery) fails under immediate publication
  even with a return to normal speed. See the [five capped slowdowns](#motegi-cap-accounting).
  At 932 only the eight-request example matched both recordings.
  Both taps matched the 829 blocks after the second interruption,
  with the source ambiguity described below.
- [x] **Motegi callback instrumentation, December 28:** [ThreadSanitizer](https://github.com/PipeKnight/tourist-trophy/actions/runs/52214501765/job/161465826505)
  reproduced a race in the proposed diagnostic. `stats()` reads the
  producer's dropped count outside the producer's synchronization.
  The ordinary player calls it from the producer or after audio closes.
  The diagnostic now reads only the locked device counters. With the
  same mixer it passed 4,096 concurrent snapshots, 131,072 intentionally
  rejected frames and playback of all 32,768 accepted frames. This test
  covers the diagnostic reader. It does not explain a prior race stall.
- [ ] **PAL Motegi stalls:** on recurrence, record the producer and device
  clocks and separate the emulation thread's VU, GS, disc and audio
  waits from concurrent rendering. The timed race still fails. The
  initial timer fixture incorrectly expected rejection at the inclusive
  upper bound of a rounded marker. Check the first tick outside that
  bound separately from the reset decision and both period limits.
- [ ] **Windows process exit:** measure [headless shutdown](#windows-process-exit)
  independently of guest timing. Check both the headless quick loads and
  their windowed save controls, plus the two GPU preparation routes and
  the CPU reload. Identify which threads outlive the last output and
  verify the cache and card before treating a run as complete.
- [x] **Windows exit observer:** the worker handle signaled while the main
  thread was still active. The child exited with the expected code 23.
  Names, process and thread IDs, three clock pairs and both exit bounds
  matched. Changing either creation timestamp by one tick was rejected.
- [ ] **Replay exchange:** separate the [recording from its preview](#replay-interoperability)
  using the two existing Linux controls and two new crossed cases. Compare
  the card reads, menu captures, motion after Play and guest audio.

**Known limitations:** [PCSX2 replay exchange](#replay-interoperability)
fails both ways. Suzuki mirrors show blurred bands; Circle gives a clear
rear view. Wheel testing used virtual devices; physical motor output is
disabled. The [PCSX2 comparison](#pcsx2-comparison-loading-the-same-result)
establishes BIOS-free startup, not a speed advantage.

### Double controller reconnect

On December 29 a [Windows test of the v1.0.0 runtime](https://github.com/PipeKnight/tourist-trophy/actions/runs/52419498842/job/162151522448)
ran a synthetic program with virtual SDL pads. The two unplug and two
plug frames took 16.50–16.67 ms with Classic and 16.50 ms each with
Racing Triggers. No frame exceeded 100 ms. Injecting 240 ms before
closing each controller produced 246.19 and 245.93 ms frames. The event
log attributed 240.5 and 240.3 ms to removal. This test uses dummy
video and audio. It does not explain a physical Xbox disconnect or
establish real device continuity.

A separate test reattached a virtual pad before the previous scripted
hold expired. On both layouts the old release cut short the new press at
frames 24 and 60. Cancelling just that pad's pending releases on detach
restored the intended frames 36 and 72 and preserved both controls
without overlapping holds. `virtual-unplug.patch` applies to scripts
only. The existing wheel test releases the new brake at 4563, before
the old hold would expire at 4575.

The [threaded Windows comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52421899161/job/162159664423)
used the release source, a synthetic sprite program and identical virtual
reconnects. The program itself is silent. The test supplied 25 batches of
32 stereo frames per refresh to the normal mixer. Each run lasted 204
refreshes with dummy SDL audio and video. Both controls had no gaps over
100 ms and no audio losses. Each of four other runs delayed a different
operation by 620 ms twice. The diagnostic log identified all eight sites.

| Delayed call | Slow frames | Window waits (ms) | Missing stereo frames |
| --- | --- | --- | ---: |
| SDL event poll | 44, 128 | 591.82, 592.02 | 30,208 |
| Controller close | 44, 128 | 591.06, 591.43 | 30,208 |
| Controller open | 56, 140 | 591.45, 591.09 | 32,768 |
| SDL present | 44, 128 | 591.69, 591.59 | 30,208 |

Each delayed run reported two underruns and zero drops. The mixed and
device WAV lengths account for the reported silence within rounding.
All eight long frames occurred two refreshes after injection. Those
frame numbers and audio counts alone cannot identify which call stalled.

The [next 42 runs](https://github.com/PipeKnight/tourist-trophy/actions/runs/52427450647/job/162178361235)
added a delay in the removal handler outside the close call. With only
`PS2_SDL_TIMING=1`, the release logged the two slow presents. A test build
also identified the eight other delays, distinguishing a slow close from
a slow removal handler. Full hitch tracing stayed off in this comparison.
Across the three logging modes and two builds, all 12 controls had zero
audio losses and no gaps over 100 ms. All 30 delayed runs had two
underruns and no drops. These dummy devices cannot establish the cause of
a stall with a physical controller.

The [60-run comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52428951555/job/162183334650)
added independent delays while reading each controller port and showing
the notice. Full tracing timed all three together. The trial also
identified each call separately, with either full tracing or SDL timing
alone. Each of the 12 controls passed without audio loss or gaps over
100 ms. All 48 delayed runs had two underruns and zero drops. Each
run captured 5,100 mixer input batches. The extra timers are confined
to the experiment.

The [Windows patch test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52433881911/job/162199950177)
repeated all 60 runs on the release and a trial with both the scripted
unplug correction and SDL timers. Reversing the timing patch reproduced
the unplug build byte for byte with Git line ending conversion disabled.
Both controller layouts preserved the expected press durations. Two
120.6 ms close calls appeared in full tracing and stayed below the
250 ms SDL-only threshold. All 12 threaded controls remained clean;
the 48 delayed runs each had two underruns and zero drops. No physical
controller was involved.

The [launcher trial](https://github.com/PipeKnight/tourist-trophy/actions/runs/52434956537/job/162203597650)
ran the Windows argument parser and play path with a prepared sprite.
Only the experimental `--sdl-timing` option reported the two injected
`SDL_PollEvent` delays (620.4 and 620.9 ms). Both the release launcher
and the trial's default path ignored inherited timing variables. Full
frame tracing stayed off in all three sessions. This option is absent
from the published packages.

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
| Distribution | [v1.0.0](https://github.com/PipeKnight/tourist-trophy/actions/runs/52418406047/job/162147812977) on `9ab1e10`: all six downloads matched the attested build. Synthetic installation and recovery on `7846c3d` passed on all three platforms. | macOS real-disc preparation and gameplay untested. |
| RecompLauncher | 2026-12-29: v1.0.0 live on all three platforms. Developer Hub shows 4 of 4, including Straight to Game. | No listed features missing. The former 5/6 threshold cannot be verified from this display. Client integration remains open. |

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

For archived Motegi runs, check the exact power-on command, a single
frame-limit stop and the complete picture cadence on both sides of the
restart. Captured runs require every 120th picture from boot, including
43 captures for playback. The scene digest covers the ride separately.
The [72-test run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52440191833/job/162221081058)
checked both power-on sequences and the capture list. During review,
`check_motegi.py` checks each native picture against the original
`SHA256SUMS` without rewriting it, including pictures outside the race.
The [73-test run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52442034271/job/162227179818)
verified that a successful check and an intentional mismatch both leave
the original manifest intact.
The times and checksums here refer to the pre-1.0.0 runner.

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

**December 28, compatibility between packaged runtimes.** The
[Linux exchange test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52203303757/job/161429874920)
used one synthetic EE program, CPU graphics and dummy SDL. It tried all
nine source/target pairs per video standard, at startup and again at
frame 7 in a running session. The main build `68677cd` and the audio
candidate `9220804` produced identical v12 files within each standard.
All ten compatible cases, including the two migration self-loads,
resumed frame 3 and reached frame 10 after 14 refreshes in the live test.
All eight incompatible cases returned status 1 at startup and continued
to frame 10 after ten refreshes in the live test. The memory probe read
`00005AA5`, and the input files and their copies retained their bytes.
No card was attached.

| Frame 3 state | Bytes | `sio2` offset | `spu2` offset | `sif` offset | `end` offset |
|---|---:|---:|---:|---:|---:|
| Main and audio candidate, v12 | 42,025,740 | 39,912,362 | 39,912,551 | 42,025,008 | 42,025,732 |
| Migration `48a3b99`, v13 | 42,025,760 | 39,912,362 | 39,912,583 | 42,025,024 | 42,025,752 |

The migration reader interprets v12 as having four pads and multitap
state. The public writer saves two pads and includes 16 bytes of SPU2
reverb history. Loading public v12 on `48a3b99` failed at the `spu2`
tag after SIO2 and triggered rollback. In the reverse direction startup
reported `state file from another version`; Quick rejected v13 before
deserialization. Keep migration separate. Use the in-game card for progress.

**December 28, newer upstream importer.** The [full machine test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52212556566/job/161459610187)
used the unmodified Tourist Trophy SDK exported from `PipeKnight/ps2nr`
at `30bb7a8` and the Linux package from `68677cd`. Both SHA-checked v12
files resumed at frame 3 on startup and through F8. Frame 10 took
49,181,508 NTSC cycles: the stored deadline for field 4 still uses the
old clock, then six fields use the fractional clock. PAL took 58,982,420.
Damaging the SPU2 tag, removing the 16 echo bytes or damaging the next
IOP tag failed on startup and rolled back in play for both regions.
All six live failures reached frame 10 in ten refreshes. The new reader
also loaded its own v13 files. The public reader still rejected v13.
This tests a synthetic program and a separate upstream export. Neither
`68677cd` nor the migration packages pinned to `ead305f` include that
importer. It cannot reconstruct missing filter history.

The [layout comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52219778455/job/161482726264)
exposed an exception. An eight-byte `spu2` marker 20 bytes into the saved
sound RAM made `30bb7a8` select the four-pad layout for a valid two-pad
save. The original public reader loaded it in both regions. The importer
reported `invalid SPU2 RAM size` on startup and rolled back on F8. A
temporary reader checked the word count too and loaded both files. It
also loaded the four-pad test record, nonzero legacy echo data and both
v13 variants. This does not distinguish two complete chip headers.

The [structural check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52221459527/job/161488126673)
in `0e3f6a5` tried each position through both bounded DMA lists and
the next `iopio` tag. The temporary reader loaded both regional saves
with duplicate complete headers and with queued transfers, on startup
and F8. It rejected oversized and broken second lists and rolled back
the live loads. All three groups of 120 sound tests matched continuous
PCM and RAM, including both overwritten-block controls. This change
was tested in a temporary SDK export. The pinned SDK is unchanged.

An independent patch rehearsal against `651953e` and SDK `66b4527`
adapted the v13 extension to the new `tag_at` interface. All 40 Python
tests passed. The rehearsal did not compile the runtime or test game audio.

**December 28, Quick retention across incompatible formats.** The
[Linux comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52206786564/job/161441039940)
used the two packaged runtimes (`9220804`, `48a3b99`) and one synthetic
program. Each directory started with 20 names for the same real snapshot
and its card copy, plus four recording files for the oldest name.
With a shared directory, saving in the other build removed the oldest
state and its five companions. Switching back left F8 pointing to an
incompatible state. This happened in both directions in both regions.

With the [isolated launcher](https://github.com/PipeKnight/tourist-trophy/commit/667f7124a13061c12953491902280780342f7648),
the migration build uses `quick-ps2nr-v13-<program>/states`. In all four
cases the first F8 in the empty directory found no state, the 21st save
pruned only that format's oldest set, and both versions loaded their
own states. All 44 files in the original directory kept their contents
and timestamps. Both erased cards and `keys.ini` stayed intact. The test
called `desktop.play()` with dummy SDL and disabled live VU compilation.
The [first attempt](https://github.com/PipeKnight/tourist-trophy/actions/runs/52205439399)
left the compiler drain enabled. The follow-up reproduced exit 1 after
ten frames in that configuration before disabling the drain for these
tests. Packaged setup still requires the live compiler and drain.

All four [migration package jobs](https://github.com/PipeKnight/tourist-trophy/actions/runs/52206592505)
passed on the first attempt at `667f712`. Each host passed 29 unit
tests, 108 classic and 118 trigger pad checks, 22 wheel checks, 87 save
checks and NTSC/PAL threaded load and rollback. The mixer fingerprint
was `7AE6DD1207A1D2E0`. The [package comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52206592505/job/161451056178)
verified six digests, both ZIP profiles and 386 matching runtime files.
The [Linux package test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52208978395/job/161448078295)
used both AppImages and both tarballs from `9220804` and `667f712`,
with live VU enabled and a synthetic disc reader. Four installations
in one profile passed eight direct starts. The prepared runners saved
frame 3, then restored it at startup four times and in play eight times.
Both cards, all four snapshots and card copies, bindings, wheel settings,
mod and installation receipts survived rollback and upgrade.

**December 28, disk audio on the migration backend.** Two loads of
the same file can agree even if both differ from uninterrupted sound.
The [Linux chip test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52209083465/job/161448430108)
used 120 synthetic configurations, each with two cores and 48 voices.
It compared the next 1,024 stereo frames and all 1,048,576 sound RAM
words. In-memory restore matched every time. The v13 disk serializer
changed 3,284 stereo frames in 107 cases, with differences from frame
0 through 646. RAM differed in 77 cases. Two restores always agreed.
Keeping 464 bytes of filter history in a temporary build removed every
difference in this set. The test used internal selectors for the two
extra layouts and wrote no machine files. The [first test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52207738451)
incorrectly restored a one-use in-memory event queue twice. The repeat
now saves that queue again before advancing and checks the same bytes.

[Reusing sound RAM after decode](https://github.com/PipeKnight/tourist-trophy/actions/runs/52209736319/job/161450611574)
exposed a second difference. The test read each voice's current address
and changed the block-end bit through the sound registers before saving.
With only filter history restored, 30 of 120 runs on core 0 and 68 of
120 on core 1 differed in PCM. RAM differed in all 240. The uninterrupted
voice had retained its decoded flag while the disk reader reconstructed
it from the changed RAM. Preserving both the flags and filter history
matched all 360 runs, including both reads and all sound RAM. This
synthetic comparison establishes the state needed for exact playback;
it does not establish how often either case occurs in a race.

**December 28, optional v13 sound record.** The [Linux comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52210134084/job/161451873788)
tested the record after the original `end` tag. Both files retained
the entire 42,025,760-byte original prefix. The new files ended with
`ttspu01`, 96 flag bytes, 464 bytes of history and a second `end` tag
(42,026,336 bytes total). All 360 sound tests matched uninterrupted
output and memory on both reads. Eight startup and eight live loads
passed across both writers, readers and regions. Damaging the tag,
setting a flag to 2, removing a history byte or appending another tag
caused startup rejection and live rollback in both regions. All inputs
remained unchanged. An older reader ignores the record. Removing the
entire extension gives an ordinary legacy file; the reader cannot tell
that a record was lost. This format has no checksum over filter history.

The [first package attempt](https://github.com/PipeKnight/tourist-trophy/actions/runs/52211382353)
failed on Windows and Linux when the patch expected the unmodified
`system.cpp` after the SDK had inserted the pad refresh. The replacement
`041bb96` uses the exported context and checks the four output hashes
against the Linux experiment. This change is confined to `qa/ps2nr-quick`.

All four [package jobs for `041bb96`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52211843066)
passed on the first attempt. Windows x64, Linux x64 and macOS 26 arm64
each passed 29 unit tests, 108 classic, 118 trigger, 22 wheel and 87 save
checks. Both regions loaded an older v13 and rolled back after an invalid
SPU2 flag. In-memory rewind was sample-exact, disk reload was repeatable
and the mixer fingerprint remained `7AE6DD1207A1D2E0`. Linux and macOS
also prepared both synthetic regions, rejected a missing region and
reused the installations in USA/PAL/USA order. The [combined check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52211843066/job/161467999327)
verified three archive digests, six package digests, both ZIP profiles
and 386 matching runtime files. This QA run has no release attestations.

The [Linux package exchange](https://github.com/PipeKnight/tourist-trophy/actions/runs/52213637245/job/161463073183)
compared the AppImages and tarballs from `667f712` and `041bb96`.
Both archives and all four package hashes passed. The four expected
sound files changed, 382 runtime inputs matched and only `backend.py`
and `build.py` changed among the bundled scripts. The two versions
shared one v13 save directory per region. The old version saved frame 3;
the new one read it and saved frame 4. Both readers then resumed the
newer file. Four prepared slots, eight direct starts, six startup loads
and ten live loads passed with the cards, snapshots, settings, mod,
VU libraries and receipts intact. The disc reader and EE workload were
synthetic. Retail sound and timing on this backend remain open.

**December 28, v13 field boundaries.** The [first run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52216863782)
failed before extraction. After creating the output directory, the
[second run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52217064583)
found a 32-frame error in the PAL prediction. An IOP event due exactly
at the slice boundary runs on the next slice. The [corrected test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52217840602/job/161476538290)
used a temporary writer to turn on SPU2 noise at reset. An unmodified
reader built from the `041bb96` Linux package loaded that frame-1 state.
The continuous recording matched the windowed recording byte for byte.
All 599 field boundaries per region matched the independent cycle calculation.

| Synthetic region | Continuous to 600 | Through 480 | Startup to 600 | F8 at 480, then to 600 |
| --- | ---: | ---: | ---: | ---: |
| NTSC, save at 300 | 479,680 | 383,584 | 240,256 | 623,840 |
| PAL, save at 360 | 575,072 | 459,872 | 230,400 | 690,272 |

Counts are 48 kHz stereo frames. Startup matched the continuous suffix;
F8 matched the prefix followed by that suffix. Neither state changed.
Both one-batch shifts, six malformed logs and the opposite region were
rejected for each edition. Assuming 800 samples per NTSC field would
discard 256 frames from the startup comparison. PAL still matched 960.
Retail activates SPU2 later; these counts apply only to this fixture.

A [second synthetic writer](https://github.com/PipeKnight/tourist-trophy/actions/runs/52219983534/job/161483388277)
started the oscillator at field 8. The continuous / startup / F8 counts
were 474,048 / 240,224 / 618,176 for NTSC and 568,320 / 230,400 / 683,520
for PAL. Startup used the unchanged reader. The two windowed F8 paths
with and without capture matched every batch across both visits. A failed
load after partial deserialization matched the uninterrupted recording.
Each region rejected nine trace mutations, including a batch moved across
refresh 480 without changing total length. These are chip measurements;
device continuity and retail timing remain separate checks.

The [headless comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52221826433/job/161489311280)
used separate runs ending exactly at the F8 request. NTSC fields
4050→4230 gave 144,128 stereo frames; 4170→4290 gave 96,096. Their
concatenation matched all 240,224 frames of F8 playback. PAL fields
4290→4470 and 4410→4530 gave 172,800 and 115,200, matching all
288,000. Both splits also matched independent continuous windowed
recordings of 240 fields. Five bad prefixes failed per region.
These routes used synthetic sound on the packaged `041bb96` reader.

On `qa/ps2nr-quick`, `c85ce65` changed four test and validation files
relative to `041bb96`. [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52224015496/job/161496328013)
and [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52224015496/job/161496328286)
each passed 32 unit tests, 108 classic, 118 trigger, 22 wheel and 87
save checks. Both loaded the earlier v13 files, rolled back after a
damaged sound flag, reproduced `7AE6DD1207A1D2E0`, rewound exactly in
memory and reproduced the same sound on repeated disk loads.
The [macOS 26 job](https://github.com/PipeKnight/tourist-trophy/actions/runs/52224015496/job/161496328380)
never acquired a hosted runner. The combined package check was skipped.

The [first long comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52225656393/job/161501547727)
matched all 432,416 NTSC stereo frames after field 4050 on both
headless and threaded reload, and all 18 captures. On PAL, the 768,000
stereo frames after field 4290 matched on headless reload. The test
then requested a nonexistent capture at 4340. The runtime captures
absolute multiples of 50, starting at 4300 here. Both continuous
traces yielded 36 opening-movie offsets. The old constant-rate
calculation missed all 36 NTSC offsets and matched all 36 PAL offsets.
The test uses synthetic sound; these hashes cannot qualify retail rides.

The [corrected capture list](https://github.com/PipeKnight/tourist-trophy/actions/runs/52226825768/job/161505267021)
matched all 18 NTSC pictures (4080–4590) and all 16 PAL pictures
(4300–5050). Both headless and threaded reloads matched the full
continuous tail and final cycle count: 22,583,334,276 at 4590 and
30,022,051,780 at 5090. Both threaded traces matched each field's
batch count. All four loads left the checkpoint bytes unchanged.

The [next migration run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52227823450)
used macOS 15 arm64 for the Apple job. Windows, Linux and macOS each
passed 35 unit tests at `23bdd83`, 108 classic, 118 trigger, 22 wheel
and 87 save checks. Each loaded the earlier v13 files, rolled back a
damaged SPU2 flag, reproduced `7AE6DD1207A1D2E0` and passed in-memory
rewind and repeated disk loads. The [package comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52227823450/job/161517359543)
matched both ZIP profiles and 386 runtime files. The race and movie
checks still need independent retail references for this backend.

The [next check at `6a4bb0a`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52230715919)
included the field timing helper in the packages. All three hosts passed
39 unit tests, the same controller and save checks, threaded Quick load,
legacy v13 import, damaged flag rollback and both SPU2 reload checks.
The [comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52230715919/job/161528548072)
matched the two ZIP profiles and all 386 runtime files. The unit tests
used generated signals for Music Theater, menu gain and Laguna.

The [Windows check at `fb8e548`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52237901328/job/161540389060)
passed 40 tests, including checks of the mounted card and the vector
libraries on direct launch. I cancelled the remaining jobs when the
replacement run started. [The next revision](https://github.com/PipeKnight/tourist-trophy/actions/runs/52239093535)
also checks the earlier 69-program setup and collects stop cycles
separately. With `--observe-clocks`, a complete installation and repair
reports two sets of four stops. The input check reports four final ride
stops. Both commands exit 3 even when all observations agree. The retail
reference table remains empty until independent disc runs agree.
All three hosts passed 41 unit tests at `efe33dc`, 108/118/22 controller
checks, 87 save checks, NTSC and PAL Quick restoration and rollback.
The SPU2 fingerprint was `7AE6DD1207A1D2E0`; in-memory rewind matched
exactly and repeated disk loads agreed. The [package comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52239093535/job/161556928375)
verified six digests, both ZIP profiles and 386 shared runtime files.

The [preparation checks at `58040b7`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52244013030)
require matching temporary directories, routes, compiler flags, VU
registration and library digests across both tracks and the CPU reload.
The tests rejected swapped libraries and inconsistent setup logs.
All three platforms passed 41 unit tests, 108/118/22 controller checks,
87 save checks, Quick load and rollback, in-memory rewind and repeatable
disk reload. The fingerprint remained `7AE6DD1207A1D2E0`.
The [six-package check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52244013030/job/161568648813)
matched both ZIP profiles and 386 runtime files. The generated inputs
cannot establish retail picture counts or stop cycles.

The [next check, `ee51a7a`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52248088894)
passed 43 unit tests per platform, the same controller and save checks,
packaged setup, VU reload, Quick rollback and the two SPU2 reload checks.
The [verifier](https://github.com/PipeKnight/tourist-trophy/actions/runs/52248088894/job/161585959661)
matched six package hashes, two ZIP profiles and 386 runtime files.
The observation tool preserves each preparation's original reports and
receipt before repair. The final observation exit code is 3, even when
all measured stops agree.

[`f880d33`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52281404857)
measures completed VU batches during observation and requires the same
counts in the later loads and repaired installation. Normal acceptance
still requires the reference counts. Windows, Linux and Apple Silicon
each passed 43 tests, 108/118/22 controller checks, 87 save checks,
packaged setup and VU reload. The mix fingerprint was `7AE6DD1207A1D2E0`;
in-memory rewind was sample-exact and disk reload repeatable.
The [package comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52281404857/job/161694679754)
verified six digests, both ZIP profiles and 386 matching runtime files.
The synthetic program cannot establish VU counts for either original disc.

A separate Linux trial used `651953e` with SDK `66b4527`. Its synthetic
sound and state tests included the v13 tail and two v12 pad layouts.
The experimental importer accepted both ambiguous headers and queued
transfers and rolled back the malformed loads in both video modes.
Its retail comparison against v0.1.1 recorded the following results:

| Disc | Translated units | VU programs / libraries | First track / Motegi / reload cycles | Exact pictures | Stereo frame change |
|---|---:|---:|---|---:|---:|
| USA | 289 | 86 / 17 | 22,140,579,928 / 33,948,872,839 / 4,920,122 | 7/7 | +64 |
| Europe | 290 | 87 / 18 | 30,081,077,298 / 40,697,966,633 / 5,898,243 | 5/7 | 0 |

PAL frames 239 and 243 differed by at most one and two channel levels
respectively. Both recordings changed sound. These counts belong to
that SDK alone. Neither `ead305f` nor the current release candidate
inherits its cycle, VU or audio references.

**Public backend, in-session audio.**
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
Add `--trace` to record frame times, audio pushes and presentation
returns in all eight windowed cases. The checker verifies the exact
refresh sequence, including the jump from 480 to 301 or 361 on a
successful load, and checks all 32-frame pushes against the chip WAV.
The reported return gaps include time intentionally spent in the menu.
For hardware runs `--trace` also enables `PS2_READBACK_LOG`. On `95a38f4`
the backend samples synchronous reads taking at least 10 ms through
map completion (first 20, then every hundredth). It starts timing after
draining pending submissions. A missing line cannot rule out a stall.

The development patch `capture-timing.patch` extends that log. The
`[capture]` line gives cumulative microseconds from `main` through
display readback, file open, PPM conversion and write, and file close.
The timestamps use the same origin as `presents.txt`. A slow GPU
display reports preparation, submission and buffer resize separately.
Synchronous read timing includes the pending queue drain and copy,
and reads over 100 ms are always logged. These intervals include time
when the calling thread was off the CPU.

Use `--require-capture-timing` for a runner with the patch. It also
enables `--trace` and checks every capture in order, even when a file
is overwritten after rewind. Five older diagnostic logs per region
confirm the expected sequence: eight captures through 480, then five
from 360 (US) or four from 420 (PAL) through 600. Those logs predate
the new timestamps.

The windowed capture test pairs each PPM except the last with the
interval from its pacing marker to the next SPU2 push. It uses refresh
order: the first 480 precedes a rewind to 301 or 361, the second
precedes 481. The US 540→541 interval starts at refresh 720, PAL at
660. It includes the capture and may include menu time, card flushing
and other work. Compare the two durations separately because the SDL
counter and `steady_clock` have differed under WSL.

For these windowed captures the checker also compares each return with
the PPM timestamps on `steady_clock`. It requires all consecutive
picture gaps, except for the backwards step on a successful rewind.
SDL must return by the start of capture. WebGPU can still have a
submission pending at that point, so a negative “begin minus present
return” is possible. The display readback drains the submit queue.
The current picture must have returned by the end of readback and
the next picture cannot return before the PPM closes. These checks
include the last capture, which has no following picture.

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

Use `--release 0.1` for pre-1.0.0 checkpoints: 21,086,281,697 cycles (US frame
4,290) and 26,719,096,367 (PAL frame 4,530). With `--release 1.0` they are
21,086,282,075 and 26,719,097,138 respectively. Without the option the
checkpoint must come from ps2nr, whose clocks have no reference yet. The saved checkpoint
determines which pair applies. To measure a newly
generated checkpoint, add `--observe-clocks`. This first checks
the corrected setup routes, then writes `observations.json` with the
cycle count and file hashes for each of the four processes. A mismatch
fails. Four agreeing stops exit **3** and still require an independent
repeat before the measured counts can become regression targets.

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

The recordings, PCM and graphics counters for this benchmark describe
pre-1.0.0 installations. A v12 checkpoint alone does not identify which
EE arithmetic produced it. Keep new recordings separate until two
independent boots match on the sampled controls, all 36 checks on Laguna,
guest cycles, restored pictures, audio and graphics counters.
The [restore test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52430127032/job/162187219017)
rejects combined logs, extra card mounts, a second load or stop,
unexpected buttons and incomplete checkpoint comparisons.
The [continuous ride test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52432335300/job/162194735385)
checks the exact input route, save point, controller profile, capture
interval and 1× rendering settings. All 63 tests passed.
The [66-test run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52436791427/job/162209767865)
also rejected duplicate or incomplete GPU dispatch reports, a different
checkpoint filename and scripted quick saves during a race.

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

Timed hardware checks require both continuity and original game speed.
For a separate benchmark use `check_timing.py --require-continuity
--require-speed` with the selected matrix. Each option controls its own
exit criterion. The speed check compares elapsed wall time with the
number of measured intervals divided by 60 (US) or 50 (Europe). I use
a 1% tolerance in either direction, excluding the first refresh that
starts the clock. The timed movie check uses the same limit. Motegi
checks the whole session and the race timer segment separately.
The UHD 770 performance target of 40 FPS remains a separate measurement.
For example, the archived 539 intervals in 11.01738 seconds on Intel
DX12 averaged 48.92 FPS with continuous audio but missed the 60 Hz target.

For a shared GPU, `--captures-only` replaces the timed runs with a second
reload using predecoded textures. Both reloads must match the continuous
ride's native pictures and PCM. The checker reads the original capture
manifests and verifies the sampling flags and dispatch counts. With
`SDL_VIDEODRIVER=dummy`, the US virtual controller boot uses the SDL
presenter and still requires the selected hardware GPU for rendering. Record
frame pacing and device audio separately on a machine reserved for timing.
On December 29 the [90-test suite](https://github.com/PipeKnight/tourist-trophy/actions/runs/52467537477/job/162311084415)
checked the presenter choice. I also rechecked two Linux pressure boots
and two wheel boots on hardware Vulkan with SDL presentation. Each
matched 153 pictures against its manifest and 432,000 stereo frames
against the corresponding continuous race reference. Pressure had four
virtual input transitions and wheel had eleven.

For USA, add `--wheel` to use the virtual wheel and independent pedal
axes on the continuous ride and the matching steering recording on
reload and in the timed matrix. The PAL route has no wheel recording.

The USA run sets `--rtc 1797969482` on fresh boot. At guest second 67
the time is part of the RAM slice checked at 4110. With a different
clock all 153 sampled pictures and the PCM matched, but the recording
correctly failed at 4110. With the original clock all 36 checks matched.
Use `--release 0.1` with `check_hardware.py` for pre-1.0.0 installations
and with `check_timing.py` when the state came from such a build, and
`--release 1.0` for 1.0.x. Without it both expect a build with ps2nr.
The checkpoint format alone cannot distinguish the two generations of
v12 states. `check_timing.py` reads the format from the file. Legacy
v11 states omit one reverb step and require their own full PCM digest.
The current US chains come from the Linux Vulkan captures. A current
Intel boot still needs an independent check.

**December 26, Laguna checkpoint selection.** With identical clocks,
inputs and frame counts, the Intel UHD 770 and RTX 4070 DX12 boots
left 221 and 41 differing bytes in EE RAM slices 51 and 62 respectively.
They enter the replay check at 4083 and 4094. Using the RTX recording
on the Intel state failed at 4095 on both `0c5cc23` and the candidate,
before the first accelerator input. In throwaway copies, substituting
either slice alone still failed at 4095; replacing both reproduced
all 36 original checkpoints. No modified state is used for acceptance.

The legacy test selects the Intel recording by the two slices **at boot**.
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
For timed Motegi and opening movie checks, use the standard `--timed`
traces without `--hitch-ms` or injected presentation stalls. The check
requires the frame cap and matches the requested frame, presentation,
push and audio outputs to the filenames it reads. Run hitch diagnostics
separately. For untimed Motegi captures use `--every 120 --capture-audio`;
the playback must use the same executable and saved card as the race.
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
`tools/check_audio_resume.py CONTROL CANDIDATE --release 0.1 --v11` for these
original v11 samples. For older v12 captures use `--release 0.1` alone; for
1.0.0 v12 captures use `--release 1.0`. RTX 4070, Vulkan Immediate,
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

**December 28, first 1.0.0 installer trials.** On `7c0adf0` the test
reader supplied the two-sprite program but left an empty directory on
the image. Both hosts failed after setup when trying to locate the
volume by substring. The tests on `9b309fe` used a synthetic volume and
checked that preparation warned about the unknown data. The installer
now reads file records across sector padding and remembers one result
per region. [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52280528756/job/161679440200)
verified that only the owner read the volume during concurrent PAL
preparation. [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52280528756/job/161679440098)
checked both preparations and USA/PAL/USA direct starts without another
volume scan. Both used substitute readers with real packaged setup code.
Both hosts passed 42 unit tests, 82/93 pad checks, 22 wheel checks,
87 save checks, 774 voice-start cases and 8,000,019 arithmetic cases.
SPU2 rewind was sample-exact, with mix fingerprint `64EFDF5544AA83C0`.
The Windows NTSC graphics test opted into the Basic Render Driver. The
PAL test used the default policy and fell back to the CPU. I cancelled
the queued Mac job to test the revised setup order in `6363230`.

[Source comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52284567281/job/161692759825)
checked the two archive hashes and four package hashes from `9b309fe`.
Reapplying the 81 patches from `6363230` reproduced the 247 inputs
inside the EXE and Linux tarball, revision
`aef94e5760bddd0f2b49fff6bb589c04663f5e6f5d8f7104aa10735b1a936fd1`.
The 76-patch and 80-patch controls reproduced `68677cd` and `55c9f29`.
Applying the five release changes before or after the four experimental
audio changes gave identical files. Only `stretch.hpp`, `stretch.cpp`
and `window.cpp` changed relative to the 81-patch runtime. The mixer
matched `55c9f29` and reversing the pacing calls restored the window
source exactly. This checks source compatibility only. The 81-patch
packages exclude the four audio changes.

On [Linux `6363230`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52283882089/job/161690472813)
all 43 tests passed, including the comparison error before publication.
The packaged two-region setup and reuse sequence passed. On bare Xvfb,
disabling the full-screen guard gave four clipped views: SDL reported
1600×1200 but X11 measured 960×720. With the guard, SDL and X11 agreed
in all eight checks. The command timed out at 90 seconds after starting
Openbox. No managed-display or fallback-notice result from this run.
Windows and Apple Silicon passed; the package comparison was skipped.

On [`d547c3e`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52286439306)
each platform passed 44 unit tests, including a changed image and an
incomplete read. Each passed 774 sound starts, 8,000,019 arithmetic
cases, 82/93 pad checks, 22 wheel checks and all 87 save checks.
SPU2 matched `64EFDF5544AA83C0` with sample-exact rewind.
[Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52286439306/job/161698980675)
ran two simultaneous PAL preparations, one build and one waiter,
then reloaded two VU programs and presented ten SDL refreshes.
[Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52286439306/job/161698981172)
and [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52286439306/job/161698981078)
prepared both regions, refused the missing slot and reused the slots
in USA/PAL/USA order. These tests substitute the reader.
The [combined check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52286439306/job/161706834079)
verified six digests, both ZIP profiles and 247 matching runtime inputs.
This QA branch does not issue release attestations.

Linux used separate X servers for bare X11 and Openbox. The disabled
guard reproduced all four clipped views. With the guard each server
passed four full-screen checks at 1600×1200 and four windowed checks
at 960×720. With only a software Vulkan adapter available, both Auto
and Vulkan fell back and showed the graphics warning. Selecting CPU
directly showed the F1 hint instead.

**December 28, original discs on Linux.** `76e699a` passed 45 unit
tests. Both whole-image hashes matched the original discs. The v0.1.1
Linux reader identified both programs and reproduced the installed ELF
and dependency data. The Python scanner agreed on both volume sizes
and matched the expected SHA-256 for each complete volume.

| Disc | First sector | TT.VOL bytes | EE ELF bytes |
|---|---:|---:|---:|
| SCUS-97502 v1.00 | 106969 | 2,764,576,768 | 5,359,868 |
| SCES-53372 v1.00 | 106972 | 2,954,696,704 | 5,377,404 |

Both regional results survived two direct and two prepare queries with
further volume reads forbidden. The new route and library checks also
passed on the existing v0.1.1 installations: 69+6 USA and 68+8 PAL
programs, all reloaded without a card. This rechecked the original six
logs and receipts. See the regional boot and License School results
below for subsequent runs on the replacement runtime.

The original AppImage and AppRun from `d547c3e` each reported 1.0.0
and agreed on all four inspections using the same two discs. Their
reader matched the `v0.1.1` Linux reader. In the [separate Linux
test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52289706533/job/161709940480)
both entry points also passed four relocated-volume inspections and
12 negative inspections on synthetic media. Setup refused a blocked
comparison result before compilation. A failed rename left one scratch
file per region. `efa4972` gives each comparison a private temporary
file and removes it on failure. The Linux test also passed two EE
interruptions, two PADMAN-only refusals, both repairs and all direct
launches. I cancelled the remaining jobs, the update checks and the
`efa4972` package run when the replacement patches became available.

**December 28, replacement runtime.** The 81 patches in `485a9da`
produced all 247 files of the independently staged Linux runtime,
revision `01ed8e8c03548f6dc349e92e3c5699a6657a9deb6cb6505e315e8cbedd10fe06`.
All 46 Python tests passed on Linux. An earlier private PAL preparation
with these same files passed receipt and VU library checks. The old
cycle check rejected it at 5100 refreshes, as expected: Tsukuba took
30,081,093,938 cycles (+771), Motegi 40,697,981,110 (+856) and CPU
reload 5,898,243 (unchanged). The first US preparation hit the external
job limit. A separate retry completed after 372 seconds, preserving
the player files. Laguna
took 22,118,474,075 cycles (+378), Motegi 33,914,983,671 (+585) and CPU
reload 4,915,201 (unchanged). The new runner loaded 69, then 75 VU
programs. These private builds establish neither packaged setup nor
real-time performance.

On December 28 a separate Linux preparation loaded the same European
runner with an empty VU cache on an RTX 4000 SFF Ada (Vulkan). It matched
the first PAL run exactly: Tsukuba 5,095 pictures in 5,100 refreshes
at 30,081,093,938 cycles; Motegi 6,895 in 6,900 at 40,697,981,110.
The first track added 68 VU programs in seven files, the second added
eight in three more files and an independent one-frame CPU run loaded
all 76 at 5,898,243 cycles. The installation receipt and library hashes
passed. The two preparations used separate caches.

The independent US warm-up also finished on December 28 with an empty
cache on the same Vulkan adapter. Laguna produced 4,494 pictures in
4,500 refreshes, Motegi 6,894 in 6,900. The two tracks compiled 69 and
six programs respectively. CPU reload found all 75. All three cycle
counts matched the earlier US preparation. A separate cold package
build for `485a9da` was cancelled in the queue before compilation.

The US AppRun preparation with `9ab1e10` produced a second runner and
matched the earlier US cycles above. It showed 4,494 and 6,894 pictures,
then reloaded 75 programs from ten files. The extracted runtime archive
matched the independently rebuilt 247-file archive byte for byte. The
AppImage hash and the packaged `desktop.py`, `probe.py` and `routes.py`
matched the main build. This check supersedes an unsuccessful directory
comparison that had expected an unpacked `patches` folder in the app.

### Regional boot comparison

On December 29 I checked both independent Linux installations per region.
Each pair had different runner and receipt hashes. Both US setups gave
22,118,474,075 / 33,914,983,671 / 4,915,201 cycles on the first track,
Motegi and CPU reload. Europe gave 30,081,093,938 / 40,697,981,110 /
5,898,243. Each old → current → old verification accepted its own clocks
and rejected the opposite generation at every step.

On December 28 I compared the installed Linux `v0.1.1` runners with
private Linux builds of the `485a9da` runtime. Both copies matched the
247 source files, all 289 US and 290 European generated files, the boot
program and the dependency list for their disc. Each 600-refresh boot
used CPU graphics, a separate copy of the regional card, and ten captures
at 60-refresh intervals. Each read 391 pages, wrote and erased none and
left the card unchanged.

| Disc | v0.1.1 cycles | Replacement, both runs | Pictures | Stereo frames |
| --- | ---: | ---: | ---: | ---: |
| USA | 2,949,134,438 | 2,949,134,780 | 594 | 473,152 |
| Europe | 3,538,960,588 | 3,538,960,546 | 595 | 569,472 |

Within each region all three runs had identical capture hashes and
identical chip PCM. The old US runner loaded 75 VU programs, the new
one 69 from Laguna only. Both PAL runners loaded 76. The libraries
were unchanged in all six runs. An earlier US trial with a copy of the
old cache failed the load check: the new runner discarded the old
libraries on startup. I excluded that trial and repeated with caches
from the corresponding builds. These were headless checks; output
device continuity and live quick saves need their own tests.

For the opening movie I then repeated the comparison for 46 guest
seconds per boot. All six CPU runs read 391 pages without changing
the card or VU libraries. Each row covers three boots: the published
version and two independent starts of the replacement. All ten
captures and the complete 48 kHz stereo PCM matched within each row.

| Disc | v0.1.1 cycles | Replacement, both runs | Pictures / refreshes | Stereo frames | IPU command 2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| USA | 13,565,977,489 | 13,565,977,831 | 2,754 / 2,760 | 2,201,152 | 1,166,973 |
| Europe | 13,565,979,382 | 13,565,979,340 | 2,295 / 2,300 | 2,201,472 | 1,158,801 |

`check_movie.py --captures` accepted the six archives and rejected all
six with the other version's cycle count. On December 29 I verified
the original manifests against the native P6 files and the reference
digests. All 84 negative cases failed on temporary copies, including
a changed pixel with a matching replacement manifest and a changed
final audio sample. Original hashes and file times stayed intact.
These are content checks.
They do not measure display latency or device drift. The PAL timing
failure on Windows remains open.

I also copied two v0.1.1 F5 saves into separate Linux profiles and
tested each with both versions. The first attempt to use the replacement
installation stopped before launch during a rebuild. I repeated with
private runners and the verified VU libraries from the CPU comparisons.
Each startup loaded the newest save. Each live F8 request ran at frame
480. For rollback I changed only the first byte of the IOP section tag
in a private copy. Both versions reported `state section mismatch at iop`
and continued to frame 600. The original saves, cards and VU files stayed
intact. The PAL live load reported 522 card reads. The uninterrupted
run reported 391 and a separate startup from the save reported 131.
No case wrote or erased any page.

| Disc and saved frame | Action | Refreshes | Pictures | Captures | Stereo frames | v0.1.1 cycles | Replacement cycles |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| USA 320 | Startup | 280 | 280 | 5 | 224,000 | 2,949,134,438 | 2,949,134,438 |
| USA 320 | Live F8 | 760 | 754 | 10 | 601,152 | 2,949,134,438 | 2,949,134,438 |
| USA 320 | Rollback | 600 | 594 | 10 | 473,152 | 2,949,134,438 | 2,949,134,780 |
| Europe 237 | Startup | 363 | 363 | 7 | 348,480 | 3,538,960,588 | 3,538,960,588 |
| Europe 237 | Live F8 | 843 | 838 | 10 | 802,752 | 3,538,960,588 | 3,538,960,588 |
| Europe 237 | Rollback | 600 | 595 | 10 | 569,472 | 3,538,960,588 | 3,538,960,546 |

Both runners matched the expected PCM and all captured images in each
row. A successful load of the older save retained the old cycle count
at frame 600. Rollback retained each runner's uninterrupted count.
These SDL dummy and CPU capture runs do not establish device continuity.

On December 29 `check_state_exchange.py` rechecked the twelve captures
above and checked the reverse direction using new F5 saves at US frame
320 and European frame 237. On v0.1.1 both startup and live F8 reached
frame 600 with the newer counts: 2,949,134,780 and 3,538,960,546 cycles.
I changed one byte of the IOP tag in each rollback copy (offsets
37,829,305 and 37,827,497). Both loads reported the section mismatch.
The old runner continued to 2,949,134,438 and 3,538,960,588 cycles.
All six reverse checks matched the same image and audio references,
including the live prefix. The original saves, input files and cards
retained their hashes.

All three `485a9da` jobs passed 46 Python tests, 16,184 sound-level
checks, 4,447,512 arithmetic checks, 82 classic pad checks, 93 racing
trigger checks, 22 wheel checks and all 87 save checks. All returned
`F81CFEAD8F640EF9` including register reads and sample-exact SPU2 rewind.
The first Apple job received no runner. The retry passed with the mounted
DMG, including two synthetic preparations, refusal of the missing region
and USA/PAL/USA SDL reuse. The [combined check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52291164676/job/161734152105)
verified six digests, both ZIP profiles and all 247 runtime files. This
QA branch has no release attestations. Linux also passed eight window
size checks each on bare X11 and Openbox. Without the guard SDL claimed
1600×1200 while X reported 960×720. The software adapter warning appeared
with Auto and Vulkan. Selecting CPU explicitly showed the F1 hint.

The separate [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52295208785/job/161728253542),
[Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52295208785/job/161728253877)
and [macOS 15](https://github.com/PipeKnight/tourist-trophy/actions/runs/52297451424/job/161735701109)
checks each accepted four relocated test volumes and rejected twelve
bad inspections. Both synthetic programs installed, rejected a change
to PADMAN alone, ran with changed and pending comparison results, then
recovered from damage to the translation, runner and vector cache.
The tests also blocked comparison publication and checked that setup
left no temporary comparison file. Linux and macOS interrupted EE
compilation for both programs and refused a direct launch before repair.
On Apple Silicon the applications from the DMG and ZIP matched and
both passed strict code signature verification. All six Mac launches
loaded the expected card and two vector programs for ten SDL refreshes
each, including the two launches after repair. Windows
released five compiler locks, left the unrelated process running and
reported zero active processes after each of two 275-process setup
interruptions. Each retry had one owner and one waiting launcher.
Repair took 24.5 s for the US fixture and 24.8 s for Europe. Both
reused their original slot, restored the generated unit and completed
two short SDL sessions. These times are for single-unit fixtures.

I then tested the published v0.1.1 launchers alongside `485a9da` with
two synthetic images in one profile on each of
[Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52298104059/job/161737871746),
[Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52298104059/job/161737872003)
and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52298104059/job/161737872088).
Each host refused eight direct starts: four before preparation and four
after a change to PADMAN alone. Each installed four separate builds,
reused them for eight direct starts, loaded six quick saves at startup
and completed ten live loads. The newer runner opened the v0.1.1 saves
and v0.1.1 opened the newer saves. The test compared the contents and
modification times of both regional disc records after each subsequent
step, including rollback. Both records and all protected files survived.

On the US disc, loading a copy of the frame-5900 state with the original
79 button presses reproduced the third test failure on v0.1.1. The
process returned zero, but the game stopped at frame 6,048, cycle
29,730,200,141 with `missing code at 0x00000000 (ra 0x005048B4)`.
The first two replacement attempts stopped before boot during a rebuild.
Two independent runs on private copies then reached frame 6,300, cycle
30,965,903,776 with 400 new pictures in 400 refreshes and no dispatch
misses. Each started with 69 VU programs and added three in two batches.
Both matched all 14 captures and 320,000 stereo frames. The
capture manifest SHA-256 was `b57297a5eb467ab14aecfe9c3a5699f4e4cd0fa3a047369132b1490574f53bb8`
and the complete WAV SHA-256 was `d87355abbd064cc7726552e031e09d7854f7be9bc8606345a9335dacd8677165`.

The zero exit code exposed a separate launcher issue. In v1.0.0 an
interactive session can report success and save a graphics preference
after a fatal EE halt. `cf2b52a` checks the stop reason before recording
that preference. Its unit tests cover window close, Quick menu exit,
guest Exit, missing code, deadlock and a failed Quick load. They reject
a fatal halt even if a normal stop follows. The launcher change affects
error reporting and leaves the guest code unchanged.

On the US license ride I recounted the guest key-on events from two
Linux logs with the same frame-2600 state, input and frame-4000 stop.
Both produced 1,400 pictures and stopped at 19,660,875,351 cycles.
`v0.1.1` started 15,447 voices, including 746 in the first second.
The replacement started 42, including 30 in the first second, then at
most three per second. Drawing was skipped in this sound test. A separate
v0.1.1 trace with drawing timed out at 1,600 seconds before frame 4,000.

With drawing enabled and a longer timeout, both replacement runs and
the v0.1.1 control reached frame 4,000 with 1,400 new pictures each.
The control reproduced 15,447 starts and its WAV matched the earlier
control without drawing (`c60c16fa5376ca9c681a30afec0201d9cd677d40fb6f3d864ff27b510f2bf7de`).
Both replacement runs reached frame
4,000 at 19,660,875,351 cycles with 1,400 new pictures, 42 starts and
1,120,000 stereo frames. The complete WAV matched the earlier run
without drawing (`a808f1ea2578da73211d4945e44ed0e21d744c05b880b0875e73cf1e31e2238b`).
The 14 captures in each replacement run gave the same manifest SHA-256
`8f0bb711be6f99bb8b6926e90c84fc417f219c177442de8da353be4313e6b317`.
This compares sound generation with and without drawing. Device
playback and frame pacing are separate tests.

**December 28, Windows upgrade and rollback.** [Job 161434781680](https://github.com/PipeKnight/tourist-trophy/actions/runs/52204824007/job/161434781680)
checked both original Windows archives, the four package hashes and
the two `68677cd` attestations. Both EXEs in each pair rejected blank
media on both profile actions before creating the portable tools cache.
The test then used the EXE bootstrap and CMake lookup, portable Python
and a synthetic disc reader. Four cold builds produced four separate
slots. For each region, the two versions generated identical units and
different runners. The candidate rejected changed dependencies and
repaired damage including a corrupted SDL2 library. Eight expected
refusals and 12 SDL launches passed. Every launch used the intended
regional card and VU cache. Erased cards, settings, mod and Quick
markers stayed intact. The test program made no card reads or writes.

**December 28, Linux upgrade and rollback.** [Job 161430972571](https://github.com/PipeKnight/tourist-trophy/actions/runs/52203640131/job/161430972571)
verified both AppImages and tarballs from `68677cd` and `9220804`. The
four cold installations in one profile produced four distinct slots,
identical translated units per region and different runners per revision.
Both launchers rejected missing setup. The candidate rejected changed IOP
dependencies with an unchanged executable, and rejected each damaged
installation. Each repair restored the translated unit, runner and VU
cache. In total, eight starts were refused and 12 ten-refresh SDL
sessions passed with the expected card, Quick directory and two VU
programs. Both erased cards, bindings, mod and state markers stayed intact.
This used a synthetic reader and program with no card I/O.

The macOS 26 job in that workflow failed to acquire a hosted runner
on all three attempts, including [attempt 3](https://github.com/PipeKnight/tourist-trophy/actions/runs/52203640131/job/161451061583).
None of those attempts executed a package.
The [macOS 15 arm64 rerun](https://github.com/PipeKnight/tourist-trophy/actions/runs/52212046123/job/161457982537)
verified both archive hashes and the four package hashes. For both
revisions the app on the mounted DMG matched the unzipped app and both
passed strict signature verification. The same synthetic US/PAL test
passed four cold builds, two repairs, eight expected refusals and 12
SDL sessions, including rollback and forward updates. Both erased cards
remained unchanged. Retail disc preparation, racing and in-game saves
on Apple Silicon remain open.

**December 28, bundled disc utility, `68677cd`.**
[Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52224797081/job/161498806037),
[Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52224797081/job/161498805936)
and [macOS 15 arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52224797081/job/161498805760)
verified the pinned archives, package hashes and main attestations.
Each pair of launchers inspected the same disposable two-sprite images
without a reader override. Both reconstructed 8,208-byte test programs
with SHA-256 `688dee97198b92ade56f4ff6b74ac896dfb4f229da8f6e8cda52fe89b83922a7`
(USA) and `46394290f3e13113a12dd3b4325cd5b612a67de61cf1b4b2be3f7a167e69bfe6`
(Europe). On each platform, both launchers rejected a wrong video
mode and a truncated volume for both regions before cache creation.

Each host used the profile commands for two cold preparations, rejected
two direct launches after changing only PADMAN, then started both
regions through both entry points. Changing just the version text to
1.01 allowed reuse. All four sessions per host loaded two compiled VU
programs, opened the correct card, kept the receipts and player files
intact and completed ten SDL refreshes. The program performs no card
I/O. The images contain no retail files.

The [Windows recovery run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52226623724/job/161504620559)
used fresh profiles per region and the same two `68677cd` EXEs. In
each profile, both launchers started the four tools with one download
per archive. Killing the first preparation during EE compilation left
no receipt. Direct start refused it. Of two simultaneous preparations,
one built both VU programs and one waited and reused them. After a
warm launch the test damaged a generated unit and removed the runner
and a vector library. Direct start refused again and cleared the
receipt. Repair took 24.9 s (USA) and 26.5 s (Europe). The two
600-refresh SDL sessions per region opened the expected cards and
preserved bindings, cards and the test mod. The test substitutes
sprite-specific counts and log expectations in the QA script; both
packages and their readers run unchanged.

**December 28, `9220804` on `qa/audio-publication`.**
[Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52201088074/job/161422794611),
[Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52201088074/job/161422794750)
and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52201088074/job/161422794268)
each passed 42 Python tests, 78 classic, 89 trigger, 22 wheel and 87
save checks. The new route checks require a single launch and mount of
`qa.ps2`, a single usage report and consistent file writes. Both empty
write controls reported tempo 0.200000 and 3,072 played frames. The
SPU2 fingerprint stayed `64EFDF5544AA83C0` with sample-exact rewind.
Both regions passed threaded SDL quick load and partial-state rollback.
The pad check verified released throttle, centered steering and a new
brake input after load. The menu held audio through save and missing-state load.

Windows ran concurrent synthetic PAL preparation from the Easy Setup
commands. One process built the runner and the other waited. The new
process reloaded both VU programs and ran ten SDL refreshes, preserving
the receipt and bindings. Linux and macOS prepared both synthetic regions,
rejected direct play before PAL setup and reused USA/PAL/USA. The
[combined check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52201088074/job/161426712216)
verified all six package checksums, icons, ZIP profiles and 242 runtime
inputs. Compared with `68677cd`, only `host/stretch.hpp` and
`host/stretch.cpp` changed among those inputs. Only `tools/routes.py`
changed among support scripts. The new bundle revision is
`03114b1e87d5100f9b317f0ac40d4c47f052b3b16b382d6f4c290b1e4872cec2`.
The change invalidates both regional build keys.

The [packaged reader test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52227669541)
then used the two sprite discs with the original `9220804` downloads.
All three hosts verified the downloaded checksums. On macOS 15 arm64
both signatures passed and the DMG and ZIP contained identical apps.
Each host rejected eight bad inspections and two PADMAN-only changes,
prepared both regions from scratch and ran each through both launchers.
Linux and macOS also interrupted EE compilation in each region and
confirmed that direct play refused the incomplete installation without
disturbing other slots. All three hosts repaired EE, runner and VU
damage separately for each disc and ran two further sessions. These QA
downloads have no release attestations.

The [Windows interruption and repair test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52230715891/job/161517678414)
used fresh `9220804` profiles and both packaged EXEs. In each region
the launchers downloaded each tool once, refused an interrupted build,
then completed one preparation while the other waited and reused both
VU programs. Damaging EE, runner and VU files led to a second refusal.
Repair took 31.6 s for USA and 25.7 s for Europe. Both retained the
same slot, exact synthetic ELF and single generated EE unit. Each
region completed two 600-refresh SDL sessions with the expected card
mounted. The sprites did not read or write the card.

The [next packaged reader test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52241770722)
used `9a3fffb`. Windows, Linux and Apple Silicon each rejected eight
invalid inspections and two PADMAN-only changes. Both launchers on
each platform ran both regions, mounted the corresponding card and
presented ten SDL refreshes per launch. Repair restored both slots
after damage to the EE, runner and VU files. Linux and macOS refused
both direct starts after interrupting EE compilation. The macOS ZIP
and mounted DMG had identical applications and passed signature checks.

The [Windows job](https://github.com/PipeKnight/tourist-trophy/actions/runs/52241770722/job/161552655348)
also interrupted both preparations, verified one owner and one waiter
per region, and tested direct refusal before repair. Repair took 21.9 s
in each region. Each retained its cache slot, identical synthetic EE
and one generated unit. Each ran two 600-refresh SDL sessions with
the expected card mounted. These tests use sprites and erased cards.

The [same checks on `3851fd5`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52247051839)
passed on Windows, Linux and Apple Silicon. Windows repaired USA in
24.2 s and Europe in 25.9 s. The Apple job verified both app signatures,
compared the installed contents and ran both readers and repairs.

On [`55c9f29`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52248371144)
Linux passed both regions. Windows completed the two reader tests and
repairs, then `taskkill` returned 255 in the separate interruption test.
Clang still held a tool file open. The hosted runner cleaned up two
orphan processes. Two Apple jobs were cancelled without acquiring a host.

The [Windows rerun on the same packages](https://github.com/PipeKnight/tourist-trophy/actions/runs/52251981528/job/161585153453)
assigned the launcher to a Job Object before allowing it to start.
Five simulated compiler locks were released, the independent process
survived and a missing EE compile marker failed the test. Both real
setup jobs counted 275 processes over their lifetime and zero active
after termination. Direct start failed after interruption and after
damage. Each region had one owner and one waiter, two VU programs,
the expected installed mixer and window sources, the same slot and
generated unit after repair, and two verified 600-refresh SDL sessions.
Both repairs took 20.4 s. The [three host tests](https://github.com/PipeKnight/tourist-trophy/actions/runs/52251981436)
and [Windows bootstrap](https://github.com/PipeKnight/tourist-trophy/actions/runs/52251981446)
also passed with the updated test harness.

The [v0.1.1 update and rollback check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52253219817)
matched the published downloads and provenance to run `51566694805`.
Linux and Apple Silicon each prepared four slots, launched eight times
through the packaged commands, and completed six startup loads and ten
in-session loads of v12 Quick files with the same profile. The original
Linux tarball omitted the profile, so this check used its release commit's
arguments. The new profile adds only `start.opens`. Windows stopped on
the initial direct refusal: the launcher reported the missing compiler
before it could check the missing slot. This run gives no Windows update
result. These tests use the synthetic two-sprite program.

On the [Windows rerun](https://github.com/PipeKnight/tourist-trophy/actions/runs/52279905809/job/161677351896)
the first direct launch correctly refused the missing portable tools.
The [Linux rerun](https://github.com/PipeKnight/tourist-trophy/actions/runs/52279905809/job/161677351767)
and [Apple Silicon reruns](https://github.com/PipeKnight/tourist-trophy/actions/runs/52279905809/job/161677352080)
reported the missing setup slot. Each platform refused all four
unprepared slots and each of four PADMAN-only changes. All three passed
four preparations, eight direct starts, six startup loads and ten live
loads, including rollback to v0.1.1. The cards, bindings, wheel
calibration, mods and preserved Quick files were unchanged.

All four synthetic pictures matched on each host. Capture timing was
enabled for NTSC CPU and PAL Auto only. The PAL Auto frame 2 timings
below are microseconds for one cold readback. The Windows delay occurred
inside display on the software adapter. These tests do not measure
retail gameplay or diagnose the earlier RTX Vulkan stalls.

| PAL Auto adapter | Display | Open | Write | Close |
|---|---:|---:|---:|---:|
| Microsoft Basic Render Driver, DX12 | 6,995,264 | 190 | 1,124 | 53 |
| Linux CPU fallback | 1,043 | 26 | 708 | 6 |
| Apple Paravirtual, Metal | 77,091 | 173 | 1,393 | 99 |

**December 27, `6cbf91b` on `qa/desktop-76`.** In
[run 52080066915](https://github.com/PipeKnight/tourist-trophy/actions/runs/52080066915),
Windows `161034446496` and Linux `161034446861` passed 36 Python tests
in 1.060 and 1.058 s respectively. Both built and ran the packaged
runtime with all 76 patches. Each passed 78 classic, 89 trigger, 22
wheel and 87 save checks, matched the 1,873,728-sample fingerprint
`64EFDF5544AA83C0` and reported `SPU2 rewind: sample-exact`. Linux
passed profile schema validation, synthetic USA/PAL preparation,
missing-region rejection and USA/PAL/USA reuse. Windows passed
concurrent PAL preparation with the synthetic disc reader.

All four pictures per host matched the 640×448 NTSC and 640×512 PAL
fixtures. NTSC CPU and PAL Auto logged one capture each. PAL CPU
and NTSC Auto logged none. The PAL Auto display call took 4,751,759 µs
on the Windows **Microsoft Basic Render Driver** (DX12), followed by
185/852/53 µs to open, write and close the PPM. Linux Auto fell back
to CPU and took 1,642/29/923/7 µs respectively. This tests where time
is spent on the synthetic boot. It does not establish the cause of the
retail Vulkan pause.

The [Apple Silicon job](https://github.com/PipeKnight/tourist-trophy/actions/runs/52080066915/job/161034446791)
passed the 36 Python tests in 0.793 s. The mounted read-only DMG and
the ZIP contained identical apps and both passed strict signature
verification. Synthetic USA/PAL preparation, missing-region rejection,
USA/PAL/USA SDL reuse, threaded quick load and partial-state rollback
passed. The same 78/89/22 controller checks, 87 save checks, SPU2
fingerprint and exact rewind passed. CPU and Apple Paravirtual Metal
matched all four images with the same logging controls. PAL Auto took
18,513/115/1,132/107 µs for display/open/write/close. Retail disc
preparation and a race on Apple Silicon remain open.

The [combined check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52080066915/job/161039210088)
verified all three downloaded archive digests, six package digests,
icons, both ZIP profiles and 242 matching runtime files on the first
attempt. Only public `main` builds issue release attestations.

**December 27, `5458df5` on `main`.** The runtime, packaging code,
tests, setup scripts and profile matched `6cbf91b`. The hosted build
limited Windows to three compiler workers and each other host to two,
with at most two hosts compiling concurrently.
[Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52088125857/job/161060275970),
[Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52088125857/job/161060275934)
and [macOS arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52088125857/job/161060275703)
each passed all 36 Python tests, 78/89/22 controller checks, 87 save
checks, threaded NTSC/PAL quick load and partial-state rollback.
The SPU2 fingerprint was `64EFDF5544AA83C0` with sample-exact rewind
on all three. Windows repeated the concurrent synthetic PAL preparation.
Linux and macOS repeated synthetic USA/PAL preparation, rejected a
direct launch of the unprepared region and reused USA/PAL/USA. The
signed Mac apps matched between the mounted DMG and unzipped copy.
The [verification job](https://github.com/PipeKnight/tourist-trophy/actions/runs/52088125857/job/161065038658)
verified all six checksums, icons, ZIP profiles, 242 shared runtime
inputs and the public `main` attestations against the full commit
`5458df5aea04fa9312e35c1e5cb7e55e823f163b` and run `52088125857`.

The independent local check verified archives `17967911909`,
`17967807391` and `17967719422` and the six package checksums. The
profiles and 242 runtime inputs matched across the packages. The
embedded revision was `6fb604a36f7d`. All six provenance records
identified the same commit and run as the hosted verifier. The local
Windows profile test exercised both regions and all seven options in
4,320 combinations with the setup and game processes stubbed.
The Linux retail test will use AppRun and the AppImage to inspect each
disc, compare the serial, version, video standard and extracted ELF
digest, then exercise clean setup and a separate copy of the `419b494`
profile. The original installations and saves stay outside the test
profile. Retail setup and rollback on these packages are still pending.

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
The checker now requires the completed 4,500-frame US warm-up and a
successful batch report per library for this older installation.
A missing Motegi or reload log alone fails the regional check.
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
explain every interruption observed here. A second full US sequence
passed before, after, rollback and forward with 594 pictures per launch,
zero underruns or drops and eight unchanged hashes. Preparation checked
69 + 6 vector programs and reloaded all 75 without a card.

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

On the same installed builds, both Laguna restores reached 4590
(22,560,841,697 cycles) with 36/36 checkpoints, 18 captures and
432,000 exact stereo frames each. Tsukuba reached 5090
(30,022,110,767 cycles), 16 captures and 768,000 exact stereo frames.
All three used CPU GS with 75 US or 76 PAL vector programs.

### Linux software audio

The same US menu save and load request reproduced the 263 ms discard
on all three clock-paced PulseAudio runs, once on SDL dummy audio
and once each with `PULSE_LATENCY_MSEC=40` and `80`. The final
120-frame median queue before the request was 259 ms in all three
default runs. With `PS2_PACE=audio` the two controls discarded 71 ms
and stayed at a 69–70 ms median. The pictures, chip PCM and callback
comparisons passed in all eight cases. Changing the pacing source
also changed frame times. The 250 ms queue limit remains in force.

`linux-clock-lead.patch` keeps clock pacing and the 90 ms target.
Only Linux desktop `PS2_GS=cpu` starts waiting at 135 ms, the existing
startup release point. Both the wait and stalled-device test use this
limit. Windows, macOS, Android and hardware rendering retain 270 ms.
On the same US input, the final patch discarded 135 and 113 ms with
PulseAudio and 135 ms with dummy audio. The two locally relinked
`95a38f4` runners passed all ten regional quick-save processes with
WSLg PulseAudio, SDL dummy video, `--require-menu-hold --trace`.
Eight complete frame traces peaked at 135 ms. The two menu and two
threaded loads discarded 113–135 ms and primed for 43–85 ms.
All eight device comparisons passed, both damaged loads rolled back,
and nine protected hashes survived. The clean Linux build reproduced
the patched source and passed the synthetic checks. Root could still
read a mode-000 card, so the first run covered 85 checks. Dropping
the two DAC override capabilities for the test process gave 87/87.

The updated `--trace` check verifies each 32-frame SPU2 batch against
the guest refresh that produced it. The first 600 refreshes of the
saved Windows movies give these v1.00 reference counts:

| Region | First sound | Batches per full refresh | Stereo frames through 480 | Through 600 |
| --- | --- | ---: | ---: | ---: |
| US | 11 batches at 9 | 25 | 377,152 | 473,152 |
| PAL | 6 batches at 7 | 30 | 454,272 | 569,472 |

After marker 480, a successful load should produce batches labelled
300 (US) or 360 (PAL), then marker 301 or 361. A rollback should keep
label 480 and proceed to 481. Moving a batch across the load while
preserving the total is a negative control. The stricter per-refresh
check still needs to run against all eight Linux traces.

**Movie timing remains open.** Use `tools/check_movie.py DIR --software`
for explicit CPU GS. It requires one SDL return per guest picture,
no hardware fallback and the same audio, timing and drift limits.
On the WSLg RDP sink (44.1 kHz), all four 46-second tests matched
36 guest PCM anchors and had zero underruns and drops. The preliminary
135 ms ceiling reduced the unplayed US tail from 268 to 119 ms and
the PAL tail from 253 to 125 ms. US drift was 1,669/1,541 ms before/after,
PAL 1,374/1,240 ms. All four failed. An independent SDL 2.30.0 program
requesting 48 kHz stereo in 1,024-frame blocks measured 46,032 and
45,995 frames/s over two runs with no game. A private PulseAudio 16.1
null sink at 48 kHz also ran slow. With the sink already running, the
final patch matched all anchors, with zero losses, but US/PAL drift
was 1,338/1,343 ms. Cold null-sink startup also stopped callbacks long
enough to drop samples on both builds. These virtual sinks do not
establish physical Linux audio performance.

**Timing controls.** An independent 50.463 s Windows interval measured
50.463 s with Linux `CLOCK_MONOTONIC_RAW` and 48.254 s with
`CLOCK_MONOTONIC`. On the earlier US and PAL runs with the 135 ms
ceiling, comparing device samples with presentation returns instead
of frame times gave 37.021 and 34.540 ms of drift. Both still exceeded
one refresh. `check_movie.py` reports this second comparison when every
picture has a corresponding return. The original frame test still applies.

In a later four-run comparison, the Linux clocks agreed to within
1 ms per process. Keeping the 135 ms limit, the original SDL timer
passed US playback at 60.02 FPS (36 anchors, 9.590 ms drift) and
failed PAL at 37.27 FPS (31 anchors, 47.988 ms drift, four frames
over 100 ms). An experimental `steady_clock` timer passed PAL at
50.01 FPS (36 anchors, 4.940 ms drift) and failed US at 49.97 FPS
(34 anchors, 210.688 ms drift). All four chip hashes matched with
zero underruns and drops. Load varied and the earlier clock discrepancy
did not recur. Keep the existing timer pending a controlled comparison.

### Windows retail runs under load

On `95a38f4`, RTX 4070 Vulkan, the PAL startup and F8 controls each
matched eight neutral images and 115,200 stereo frames. Tsukuba
reached 5090 with 101 captures. Reload with direct sampling matched
16/16 pictures and all 768,000 stereo frames. Standard Immediate/Fifo
returned 800/800 pictures at 49.89/49.76 FPS, SDL 799/797 at
49.94/49.83. Worst frame 61.09 ms, worst return gap 74.465 ms,
zero underruns and drops.

Failures retained from that sequence:

- US menu rewind matched all ten pictures and 617,152 stereo frames.
  Device audio ran dry four times (13.57 s). After the load the main
  thread spent 11.75 s waiting with no CPU time recorded. Two independent
  `DwmFlush()` series stayed below 13 ms during that wait.
  The first underrun at 317 preceded the menu. The fourth was reported
  at 541, directly after a scheduled capture. The last writes of the
  480 and 540 PPM files were 12.802 s apart. The new file for 540
  took 3.024 ms from creation to last write. The next 60 refreshes
  took 1.004 s between last writes. GPU readback precedes file creation
  and follows the frame marker. Check the frame 540 readback and the
  540→541 audio push interval on a repeat. These timestamps cannot
  distinguish GPU work, the file open or another wait before creation.
  An offline comparison accounted for all 1,381 device blocks of 1,024
  stereo frames: 643 active blocks, 102 held during the menu, load and
  priming, and four interruptions of 10, 31, 50 and 545 blocks. Including
  the short fades, the last interruption occupied 11.627 of the 13.568 s
  without new mixed audio. Moving it one block earlier failed at block
  789 (zero-based). The first block after the menu matched the chip at
  stereo frame 377,152 after applying the 96-frame fade-in.

  The last two 512-frame WSOLA windows before the long interruption
  started at chip positions 568,128 and 568,070. The first selection
  was at the upper search boundary: the next position scored higher
  on the fine grid, and the coarse grid also favoured advancing if the
  fine search ended there. The nominal position plus 640 was already
  beyond that boundary. The limiting input length was therefore
  568,128 + 1,024 = 569,152 stereo frames, exactly the audio through
  the second visit to frame 540. The first 2,048 stereo frames on
  restart matched the continuation from 568,582 with the fade-in.
  This places the interruption relative to game audio. The old run
  recorded neither callback timestamps nor per-stage capture times.
- The PAL movie had one underrun at 1546, worst frame 341.45 ms,
  worst return gap 232.595 ms and drift 41.483 ms.
  The drift exceeded one PAL frame well before the underrun. At anchor
  850 the range since 500 was already 34.196 ms. Between anchors 800
  and 850, the game produced 1,000 ms of sound in 1,002.860 ms of wall
  time. The same two snippets in both the mix and the device recording
  were 1,034.896 ms apart: a change of 32.036 ms relative to wall time.
  In both recordings the first difference from the chip in that interval
  was at stereo frame 790,022 (zero based). From 790,526 the samples
  matched again with a 1,675-frame delay. This places the shift in the
  mix before any silence added at the device.
- PAL Motegi reached 16,650 with 16,645 returns, 49.15 FPS and two
  underruns. At 8337, the frame took 5,245.38 ms and the return gap
  was 5,256.663 ms. Two `DwmFlush()` series peaked at 10.744/9.711 ms
  around that interval. At 15764, 337.82 of 339.86 ms were attributed
  to the sound wait. No vector calls were interpreted. The saved card,
  directory dates, ECC and backup passed. Read-only playback matched
  2:44.888, 43 captures and all 5,004,704 stereo frames in 5,220 refreshes,
  with 433 page reads and no writes. The timing check failed.

The saved `pushes.txt` traces split these stalls into different parts
of a refresh. Each interval below contained 30 pushes of 32 stereo
frames. A push carries the preceding refresh number. Marker `100000`
ends the interval. Times are milliseconds.

| PAL run and refresh | Marker to first push | Largest gap between pushes | Last push to marker | `wait_sound_ms` | Return gap at this refresh / next |
| --- | ---: | ---: | ---: | ---: | ---: |
| Movie 832 | 0.763 | 0.238 | 48.154 | 48.15 | 11.886 / 56.707 |
| Movie 1327 | 99.789 | 1.840 | 0.072 | 0.06 | 124.709 / 6.070 |
| Movie 1353 | 0.786 | 1.682 | 127.655 | 127.65 | 26.596 / 129.133 |
| Movie 1357 | 0.948 | 138.211 | 46.480 | 46.45 | 145.925 / 108.343 |
| Movie 1391 | 0.880 | 118.447 | 15.080 | 15.07 | 126.860 / 16.123 |
| Movie 1416 | 0.660 | 0.259 | 196.411 | 196.41 | 12.468 / 203.592 |
| Movie 1424 | 0.683 | 80.956 | 39.266 | 39.26 | 94.448 / 47.016 |
| Movie 1441 | 0.698 | 89.748 | 0.079 | 0.04 | 115.051 / 6.044 |
| Movie 1546 | 0.883 | 115.122 | 224.632 | 224.92 | 116.580 / 232.595 |
| Motegi 8337 | 1.857 | 5,236.104 | 2.176 | 2.45 | 5,256.663 / 9.039 |
| Motegi 15764 | 0.791 | 0.400 | 337.376 | 337.82 | 20.243 / 339.537 |

At the first drift crossing, `check_movie.py` records the preceding
matched anchor, elapsed wall, mixed and heard times, and the slowest
refresh between the matches in `movie.json` under `first_drift`.
For 800–850 that refresh was 832 (49.48 ms), followed by two short
refreshes (8.42 and 2.10 ms). The gap between the last push at 832 and
the first at 833 was 48.913 ms. The queue went from 78.7 ms at 831
to 64.8 ms at 832 and 104.8 ms at 834. The trace lacks per-callback
tempo and timestamps. Check the mixer's response to this gap separately
from the later interruptions. The full-run drift and stall limits apply.

`FrameLog` rounds every frame interval to 0.01 ms. As a cross-check,
`marker_range_ms` uses absolute `PushLog` timestamps, recorded to 1 µs
on the same SDL counter just before the frame measurements. For the
saved Windows PAL movie the 35 matched anchors gave 41.407 ms against
these markers, compared with 41.483 ms against the frame clock. The
first crossing was still 800–850 (1,002.839 ms elapsed, 32.057 ms
relative shift). The marker result is diagnostic; the frame clock still
determines acceptance.

For the one-frame limit, `drift_metrics()` uses six ticks per microsecond
and 125 ticks per 48 kHz stereo frame. A range of exactly 120,000 ticks
at 50 Hz or 100,000 at 60 Hz passes. The previous subtraction of
floating-point timestamps could reject an exact PAL frame as
20.00000000000182 ms. Regression cases cover both drift directions,
including one tick above and below each limit. An independent calculation
on the stored anchors gave 248,900 ticks for PAL and 98,400 for NTSC
against the frame clock. The original failure and pass remain unchanged.

`routes.presentation()` now subtracts the recorded return timestamps
in nanoseconds. For example, 4,050.000200 to 4,150.000200 ms is exactly
100 ms. Only a longer gap fails continuity. Recounting 21,694 returns
independently preserved the counts above 50 and 100 ms respectively:
20 and 9 for the PAL movie, 0 and 0 for the US movie, and 8 and 2 for
PAL Motegi. The longest gaps were 232.5947, 47.8928 and 5,256.6634 ms.
Restricting the count to the two timed race segments gives 26.9989 ms
at 7644 in the US run (no gap over 100 ms) and 5,256.6634 ms at 8337
in the PAL run (one gap over 100 ms). The PAL gap at 15765 came later.

An independent pass over both movies and both Motegi runs checked the
order of 1,107,666 SPU2 pushes and 40,550 markers. All pushes carried
the preceding refresh number. For the movies the cumulative number of
stereo frames matched the chip length minus the remaining guest time,
clamped to zero, at all 5,060 markers. The movie checker now verifies
this before using the anchors. It also checks for submissions after the
final marker. The presentation clock gave ranges of 16.4694 ms (US)
and 41.7460 ms (PAL) over the same anchors. The races each have one
extra 32-frame batch, at 16615 (US) and 2340 (PAL). Keep the full
reference PCM digest for each race rather than applying the movie
batch schedule to it.

For the 20 Windows `95a38f4` checkpoint runs I separately counted
354,000 pushes and 12,880 refresh markers. The eight US pressure runs
and four US wheel runs each had 13,500 pushes from 4050 to 4590. The
eight PAL runs each had 24,000 from 4290 to 5090. All labels and clocks
were in order. Each total agreed with the stereo frame count from the
WAV file size (432,000 US, 768,000 PAL).

Previously a smooth run could skip the push log entirely, and a slow
run could stop reading after its last long gap. `routes.py --timed`
now checks the requested log through the final marker, including the
first push after a restore. It checks queue values, marker order and
the total against the chip WAV. Quick loads within a run use the
separate check for repeated refresh numbers.

The saved input to the mixer test contains 4,560 pushes in 152 refreshes
(730–881), all in order. Through the last push at 832, 3,192 recorded
queue depths agree with 32-frame pushes and 95 device callbacks of 1,024
stereo frames. The largest rounding difference was 1.6 stereo frames.
Starting with 3,136 at marker 729 leaves 4,736 just before the pause.
Subtracting the estimated pacing waits gives only 595.771 ms of active
history for the mixer's 600 ms window. Include the 30 pushes at 729 as
warm-up to reach 608.164 ms. Compare the recorded 64.8 ms at the frame
marker separately from the queue just before refill. A simulated callback
at 48.667 ms falls between those observations. Including the warm-up,
96 interpolated callbacks fit in order, 63 between the final push and
the marker. The last was 15.9195 ms before the last push at 832.
These are possible callback times. The C++ mixer comparison is pending.

For the Windows comparison, use a copy of the `stretch.cpp.obj` linked
into the installed `95a38f4` PAL runner. Both regional Ninja logs show
the same compile command hash (`bcd8766001344f8c`). The two 31,329-byte
objects differ only at offsets 4 and 5 in the COFF timestamp. Build
the experimental mixer with the same compiler and release flags
(`-ffp-contract=off -O3 -DNDEBUG -std=gnu++20`). Link each test object
against both mixers so the input generator stays identical.

The installed executables were also checked against their respective
objects. In each, all 12,724 code bytes outside the relocation fields
matched. The 219 relative references resolved to 91 matching symbol
targets and 128 references to a single constant table. All 711 bytes
of that table matched in each executable.

The original synthetic signal used opposite channels, so the mono
reference energy was zero and WSOLA skipped its correlation search.
Keep that signal as a control. For the new signal, an independent
calculation over all 31,001 starting offsets found a minimum sum of
squared mono samples of 22,627,386,767.25 per 512-frame window. The
search threshold is 512. Test both signals with the same timing and
compare each output with its own input, including both channels.

The 93 queue readings from marker 832 through the last push before
marker 835 constrain the depth at 832 to 3,111.2–3,112.8 stereo frames,
assuming no intervening consumption. Subtract the cumulative pushes
from each reading and intersect the intervals allowed by rounding to
0.1 ms. The recorded wait estimates yield a peak active gap of 16.407 ms.
With that gap, three 1,024-frame requests spaced 21.333 ms apart and
starting 2–6 ms after the last push predict 51.733 or 56.000 ms at the
marker. None explains the observed 64.8 ms. A sensitivity check using
21 ms as the peak gap predicts 64.818 ms for four phases. The 21 ms
value is hypothetical. Measure the actual gap, callback times and tempo
before drawing conclusions about the recorded failure.

The output samples identify the splice independently of queue rounding.
At zero-based stereo frame 790,016, the mix crossfades over 512 frames
from the original continuation to chip position 788,341, a shift of
1,675 frames. The normalized mono correlation is 0.7506776. Applying
the mixer's raised cosine and correlation weights to those two input
windows matched all 1,024 channel values in **each** of `mixed.wav` and
`heard.wav`. Using only the continuation gave 1,010 mismatches per tap;
using only the shifted samples gave 1,018.

An independent calculation started at position 787,456 with 4,736
frames queued. It compared three possible sequences of full 1,024-frame
requests, holding the first tempo at 1 and the third at 0.2. The table
shows the search for the sixth 512-frame output block and the remaining
queue after the third request.

| Second tempo | Search bounds | Selected chip position | Stereo frames left |
| ---: | ---: | ---: | ---: |
| 1 | 788,966–790,246 | 790,016 | 2,483.200 |
| 0.2 | 788,147–789,427 | 789,317 | 3,302.400 |
| 0.386667 | 788,338–789,618 | 788,341 | 3,111.253 |

Only the last of these three sequences matched both the splice and the
queue. At the second request, 3,712 frames remain. The stock late-push
calculation gives `(3712 / 48 - (1664 / 48 + 4)) / 100 = 0.386667`.
For a healthy producer and this queue, that path requires a recent
active gap above 20 ms and a push age greater than that gap plus 2 ms
but below 32 ms. The saved frame log cannot establish those conditions:
`wait_sound_ms` includes the audio dumps, while `note_wait()` excludes
only the pacing wait from the mixer's active clock. Record the latter
separately and check the preceding 600 ms of active time at each onset.
The calculation does not establish a unique schedule or a passing fix.

**Bounds on the PAL frame deadlines.** The next clock target advances by
one period, or by at least two periods if the clock restarts. On this
uninterrupted boot there was no menu, load or stopped device that could
clear the previous target. Use 19.799–20.200 ms per period, allowing
1 µs for tick truncation. Each marker follows its target. Work backwards
from each subsequent marker, subtracting at least 19.799 ms per refresh.
Allow 1 µs for the combined rounding of two markers or pushes.

At 832 the next two intervals totalled only 10.518 ms. Marker 834
therefore puts the target for 832 at most 20.396 ms after marker 831.
The last push at 833 already came 57.831 ms after marker 831. A restart
at 833 would set the target no earlier than that push and leave too
little time for 834. Without a restart the decision at 833 had to fall
within two periods of the target at 832. This gives a lower bound of
17.430 ms for that target, relative to marker 831.

Marker 832 was **at least 29.079 ms past its target**. The analogous
lower bound at 763 was 19.019 ms, using marker 765. Neither value
measures time inside the Windows wait. Across the 2,294 PAL refreshes
with pushes, the final push alone forced a restart in 14 cases (first
1327). A later marker ruled one out in 14 others, including 764 and
833. The bounds leave the decision at 832 open.

**Sensitivity to the 22 ms experimental cutoff.** At refresh 763,
39.357 ms elapsed between markers. The final push preceded the marker
by 30.771 ms. The frame log charged 30.740 ms to `wait_sound_ms`.
The queue lost one 1,024-frame block after the last push. Interpolating
that callback halfway places it 23.9715 ms after marker 762.

Keep all recorded push and marker times. As two hypothetical cases,
place `frame()` 21 or 23 ms after marker 762 and subtract only 0.010 ms
of pacing in each case. Both calls precede the interpolated callback.
The next active interval becomes 19.611 or 17.611 ms respectively.
Both histories total 638.894 ms through the call at 832, with the
interval at 763 still inside the 600 ms lookback. The measured log
does not identify the actual division of the wait.

At a simulated 4 ms callback phase, the second request arrives
25.333 ms after the last push at 832. Both histories predict the same
stock tempos (1, 0.386667, 0.2), queue (3,111.253 stereo frames) and
search window. The proposed 22 ms cutoff keeps all three requests at
unity in the 21 ms case but misses the 23 ms case. Across the five
phases the model predicts unity through refill in 5/5 versus 0/5 cases.
These are arithmetic predictions. Run both C++ mixers and measure
the actual wait before deciding on a change to the playback code.

**Where a gap over 20 ms could come from.** I bounded the active
history before the splice using the original PAL pushes and frame log.
The last push of each refresh follows the previous marker and precedes
the call to `SoundPipe::frame()`. Summing just those intervals from 729
through 831 gives at least 601.165 ms, or 602.485 ms through 832.
The largest gap between pushes through the first refill was at most
48.914 ms, below the 250 ms cutoff for a hold. Whether the callback
saw the update at 831 or 832, only transitions ending at 730–832 can
contribute to its 600 ms history.

For each transition I bounded the time from the previous marker to
the end of `post_present()`. The frame counter is sampled after the
logged sound wait. I used the next push and adjacent frame durations
to bound that counter, then subtracted the minimum sound wait. The
limits include 6 µs per rounded duration and 1 µs per timestamp pair.

| Transition ending at | Marker to end of post, at most | Additional time needed to reach 20 ms |
| ---: | ---: | ---: |
| 763 | 9.294 ms | 10.706 ms |
| 764 | 1.275 ms | 18.725 ms |
| 777 | 17.089 ms | 2.911 ms |
| 832 | 2.050 ms | 17.950 ms |

777 had the largest upper bound among all 103 transitions. If the
active gap exceeded 20 ms, at least 2.911 ms fell outside that part
of the interval. This leaves three places to check: the previous call
to `frame()` up to the start of pacing, the end of that wait to the
previous marker (including both WAV writes), and the end of the current
post to the call to `frame()`. A thread can be descheduled in any of
them. The old logs cannot attribute this time to a particular write.
On the next instrumented run, reconstruct the rate and maximum gap from
the last 512 marks and check that the measured parts add up to the
active interval after subtracting the recorded wait.

There is a second way to cross the cutoff without moving the call to
`frame()` at 763. The last push at 764 was 19.324 ms before marker 765.
The clock target at 763 had to precede that marker by at least two
periods (39.598 ms). Allowing 1 µs for timestamp rounding, ending the
wait less than 0.273 ms after the target would leave **over 20 ms**
of active time to the next call. This holds even with a clock restart.

I kept the estimated calls at 8.617 and 40.621 ms after marker 762.
Counting the whole interval to marker 763 as a wait yields a peak of
16.407 ms at 777. Ending the wait at 19.950 ms instead leaves 19.407 ms
to the marker and a peak of 20.671 ms at 764. In the model the latter
matches the recorded 64.8 ms queue at 832 in four of five phases. Test
wait ends at 20.611 and 20.631 ms as well: the next active interval is
20.010 or 19.990 ms with identical push, marker and device times. These
are sensitivity checks; the recording does not contain the wait end.

`movie.json` now separates the changes between successive PCM matches
under `audio_alignment`. `mix_extra_frames` compares the mix with guest
time, `device_extra_frames` compares the device with the mix, and
`wall_extra_ms` compares the frame clock with guest time. For the saved
PAL movie the 800–850 interval added 1,675 stereo frames in the mix,
zero at the device and 2.860 ms on the frame clock. At 1500–1550 the
changes were 11,522, 2,560 and 317.240 ms respectively. The device
added 53.333 ms in this later interval. These values come from the
stored anchor positions. Check them against the new report on a copy.

<a id="pal-audio-reserve"></a>

**PAL audio reserve.** An arithmetic check found a risk with the
experimental 22 ms cutoff. A 32-frame push can arrive just before a
device request, with the other 29 pushes in the refresh delayed by
150 ms. In this example the producer had supplied 600 ms of sound
in 514 ms of active time. The longest active interval was 21 ms.
With 2,688 stereo frames queued and the first callback 0.25 ms after
the push, the stock tempo is 0.825397. The proposed change would copy
a whole 1,024-frame block and leave 1,664 frames. By the last step of
the eighth request at 149.583 ms only 332.8 frames would remain. The
search window would fall short by 51 frames. The model predicts 512
missing stereo frames, then 1,024 more while waiting for the restart
threshold after refill.

I checked 1,024 initial phases at each of three queue depths (2,688,
2,720 and 2,752 frames), processing a refill first on a tie. The
stock rule predicted no underruns. The proposed rule predicted 62 in
3,072 cases: the first 31 phases at the two smaller depths. A second
private variant spends this reserve only once the next push is overdue
and allows up to 25 ms of historical gap. It predicted no underruns in
this sweep and full speed for the first three requests in all five
modeled phases at 832 with either a 21 or a 23 ms gap. The sweep
checks the nominal search bounds, without running the C++ mixer or
comparing output samples. Both changes remain experimental.

**Uneven requests during a 150 ms pause.** The second variant also
has a potential regression. I checked the first 769 PAL and 1,719 US
block advances before the first departure from plain copying in the
queue readings. For each change, bound publication between the last
timestamp with the old position and the timestamp *after* the first
reading with the new position. Allow 1 µs for endpoint rounding.
Under the 1,024-frame block model, 51 PAL and 43 US spans of six
intervals were definitely shorter than 127 ms. For seven intervals
the bounds allow this in 144 PAL and 46 US spans but require it in
none. For eight intervals every lower bound exceeded 127 ms.

At PAL 480–488, three schedules each matched all 249 queue readings
when treating reads as immediate. Relative to SDL time 870868.946250 s
they place blocks 441–449 at 1, 30, 50, 70, 90, 110, 130, 141 and
either 149, 150 or 160 ms. These are possible publication times.
The original movie did not stop producing audio for 150 ms here.

For a separate stress test use those times as device requests, with
3,712 frames queued after one push. Delay the other 29 pushes until
150 ms, processing refill first on a tie. After the first request
2,688 frames remain. At 30 ms, the stock rule asks for tempo 0.2.
Both experiments would copy another 1,024 frames. With the last
request at 149 ms and the ordinary 5× limit, the model then leaves
332.8 frames before the last step. Its search falls short by 51
frames. Starting with 3,744 instead leaves a 19-frame deficit.
The model predicts 512 missing frames plus two full silent blocks
before restart at 209 ms. Neither later schedule predicts a loss.
Check both stereo signals at all three starting depths, including
3,776 as a control, and compare the existing emergency recovery at
5.25× and 5.5×. The 162 C++ cases remain pending.

I also modeled keeping a second full block in reserve until the previous
device request was at least one block period after the last push. This
avoided the deficits above, but a faster burst still exhausts the queue.
Start with 4,736 frames, a 21 ms active gap and requests at 1, 22.5, 44,
59, 74, 89, 104, 119, 134 and 149 ms. The modified rule plays the first
three blocks at full speed. Thirteen subsequent 512-frame steps at
tempo 0.2 leave 332.8 frames, again short by 51. The stock rule plays
two full-speed blocks, then all 16 slower steps with 1,049.6 frames
left. This is a deliberately compressed stress case: the last eight
intervals span 126.5 ms, below both movies' observed publication bounds.
I kept the stock mixer.

**Testing short pauses against starvation.** On December 27 the
[isolated C++ test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52082394415/job/161041993313)
ran 392 cases on Linux. It built the stock mixer and three disposable
variants from the same 76-patch source tree. No game inputs or audio
recordings were used. Sixty-four device requests primed the estimator:
the first trial with 32 requests at 10 ms active per field had less
than the required half second of history. Each row below is for **one**
signal. Distinct stereo and opposite channels gave the same counts.
All 15 undelayed controls per signal and variant matched exactly.

| Mixer | Changed audio or final position, 48.917 ms pause / 15 | Dry, low reserve / 9 | Dry, uneven requests / 9 | Dry, compressed requests / 1 |
| --- | ---: | ---: | ---: | ---: |
| Stock | 15 | 0 | 0 | 0 |
| 22 ms cutoff | 5 | 4 | 2 | 1 |
| Overdue only | 0 | 0 | 2 | 1 |
| Continue from the current sample while retaining the slower search position | 0 | 0 | 0 | 0 |

The short pause uses 2,348 ticks at 48 kHz, the nearest tick to the
recorded 48.913 ms. At phase 192 with a 21 ms active interval the
stock stereo output first differed at stereo frame 2,100 and ended
2,204 frames behind. The continuation experiment kept the nominal
WSOLA cursor advancing at the requested tempo while copying consecutive
samples. If new input arrived in time it resumed at the next sample.
It also passed the existing resume, quick-load, outage and NTSC jitter
test. The queue still reports the nominal position during this interval.
The early and overdue rules both produced starvation on the compressed
schedule. None of these trials changed the packaged runtime.

**Partial refill and a second interruption.** The first continuation
trial failed a [second comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52082669857/job/161042873791).
Across 1,800 identical schedules it increased starvation or silence in
60 cases. After a partial refill of 928 frames, another 150 ms pause
could lose 4,096 frames with 18 ms requests. The stock mixer lost none
in that case. Requiring an extra device block and at least 20 ms of
input before resuming removed the differences in this suite: both had
244 underruns and 1,148,928 missing frames in total.

The [next test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52082928292/job/161043680547)
delayed the remainder of the third catch-up field. Releasing the reserve
early lost 1,032,192 frames across 270 of the 432 schedules with a second
pause of 224 ms. The stock mixer had no underruns. I rejected both
early releases.

With the [stock recovery clock](https://github.com/PipeKnight/tourist-trophy/actions/runs/52083059929/job/161044095740),
the nominal position and smoothing still followed the stock policy.
The experimental mixer continued copying contiguous input while it had
at least a block plus the search window available. Neither mixer ran
dry in any of the 2,160 schedules. With a 12 ms second pause the
experimental output matched the original samples in 362 of 432 cases
and stock matched in zero. At 60, 100, 150 and 224 ms both changed the
samples. These tests compare synthetic output, with one second of
recovery. They do not measure PAL movie drift.

I tested the same inputs with [only one hop held back](https://github.com/PipeKnight/tourist-trophy/actions/runs/52083253749/job/161044713927)
for the outgoing source after the initial copy. This gave the same
70 mismatches and slower recovery in 59 cases. Both mixers passed
30 holds and rewinds each, including the first audio after rewind.

One short retry failed well after the initial interruption. With
opposite channels, phase 192, 32 frames of partial input and an 18 ms
device interval during the pause, the first different stereo frame was
80,387, including the 65,536-frame prelude. At tick 14,368, 2,880
frames were still available. There had been a 1,076-tick active interval
between the second and third catch-up fields. The historical gap guard
therefore requested `(2880 − 1856) / 1076 = 0.951673` even though the
latest push was on time. With a zero mono sum the second step selected
its nominal position and the samples diverged.

I [kept the full search window and allowed consecutive input during this
later slowdown](https://github.com/PipeKnight/tourist-trophy/actions/runs/52083497687/job/161045485295).
The measured tempo at tick 14,368 was 0.951673 and the samples matched.
All 432 short retries were exact. Neither repeated-pause suite added
underruns. Three of the original 1,800 schedules still ended with
slower playback. All three began with 5,120 queued frames, a 23 ms
active gap and only 960 new frames before another delay. I rejected
this version as well.

I next [required a full 1,024 frames of new input](https://github.com/PipeKnight/tourist-trophy/actions/runs/52083692102/job/161046111332)
after a pause. This removed all three slower results. Both mixers still
had 244 underruns on the first suite and zero on the second. The job
logged **35 sample mismatches** on short retries. Its exit status
covered the starvation and recovery comparisons and the original movie
cases. It did not require all 432 short retries to match.

The schedule at phase 288 and spacing 864 exposes the distinction. At
tick 12,416 the queue has 3,008 frames. A previous 1,172-tick active
interval limits tempo to 1,152 / 1,172. The latest push is only 800
ticks old. The next two calls each see another 960 frames, the ordinary
PAL production per refresh. Requiring 1,024 new frames here breaks the
copy even when the producer is on time.

[Trial `998254d`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52084126681/job/161047519357)
required the additional input only if the producer was late when the
slowdown began. The test required 432 distinct schedules at each delay
and checked every stereo sample after the startup block. All 432 short
retries matched, up from 397. At tick 14,368 tempo reached 0.951673
without changing the samples. The original 30 short pauses and all
30 mid-stretch rewinds passed. There was no increase in underruns,
silence or slower final tempo on either suite. Both mixers recorded
244 underruns and 1,148,928 missing frames in the 1,800 first-refill
cases and zero in the 2,160 third-field cases. This closes the synthetic
short-retry discrepancy. The runtime on the package branch is unchanged.

[Trial `7a5102b`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52084672704/job/161049304271)
checked both versions with the same virtual device. Each passed 104
steady rates, eight startup controls, 136 stall scenarios and 24
changes from 1,024 to 256, 480, 512 or 960 frames followed by a flush.
In 260 runs per version the input crossed the ring boundary twice.
The retained window stayed inside the ring and the last 8,192 stereo
frames matched the source at the reported cursor. With 64 priming
requests, ten short pauses at each of 5×, 5.25×, 5.5×, 6× and 8×
were exact on the trial and none on stock. Neither starvation counts
nor silence increased in the longer cases. With only 32 priming
requests, both versions changed the audio in **10/10** short pauses.
The half-second estimate was still unavailable.

The [next experiment](https://github.com/PipeKnight/tourist-trophy/actions/runs/52084876280/job/161049975293)
used a quarter-second measurement only to authorize copying while
the normal half-second estimate was unavailable. The early measurement
had to exceed 1.1 times normal production. At 10 ms active per field,
16, 24 and 25 priming requests left both versions unchanged. At 26, 32,
48, 49, 50 and 51 requests all ten short pauses matched the source on
the trial. At 32 requests the 432 short retries also matched. Four
longer retries ended slower than stock, so this trial failed. Requiring
new input on every callback after catch-up increased that count to
eight, despite zero additional underruns.

**Separating the two read positions.** In [trial `9845e7e`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52085380755/job/161051530660)
the device could copy consecutive samples while the original search
continued independently. If the pause lasted longer, the next step
crossfaded from the last audible position to the original search result.
Both sets of third-field retries recovered. Two first-refill schedules
per priming length still ended at tempo 0.941. Both had received only
960 frames after the initial delay.

[Trial `25e1b9d`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52085589430/job/161052181497)
kept the separate positions and reinstated the full-block requirement
after a late push. At **both 32 and 64 requests** every one of the
432 short retries matched, as did the 30 original short pauses. Across
the 1,800 and 2,160 schedules per priming length there were no additional
underruns, silent frames or slower recoveries. Both mixers still lost
1,148,928 frames over the first suite at each priming length.
The 104 steady rates, eight startup controls, 136 stalls, 24 size
changes and flushes, 340 ring tests, 70 paired pauses and both sets
of 30 rewinds passed. The two shorter history controls at 16 and 24
requests and the 25-request boundary still changed the samples.
During consecutive output the tempo and queue counters follow the
nominal search position. Check both the audible and nominal positions
on the archived PAL pushes before considering any package change.

The [Windows check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52085988325/job/161053442142)
repeated this comparison with the installer's LLVM-MinGW compiler.
The workflow verified both the archive and `clang++.exe`, then reported
Clang 23.1.1 targeting `x86_64-w64-windows-gnu`. The startup boundary,
single and paired pauses, ring tests, 32- and 64-request results and
all starvation totals agreed with Linux. It compiled fresh objects.
The installed PAL object and the original recordings remain local.

[Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52085988325/job/161053441842)
passed the same tests with Apple Clang 21.0.0, `arm64-apple-darwin25.6.0`.
Both priming lengths had 432/432 short matches and no regressions in the
1,800 or 2,160 schedules. The fixed callback schedules alone missed
a problem in the interaction with the frame timer.

**Why the clock must respond to the audio queue.** At 850 and 1300,
the archived device anchors were 16,898.896 and 25,898.896 ms. The
device advanced exactly nine seconds. The frame clock advanced
9,027.200 ms and the absolute audio markers advanced 9,027.163 ms.
This interval exceeds the 20 ms limit independently of the earlier
splice. Subtracting a constant 1,675 stereo frames from all anchors
starting at 850 leaves that interval unchanged. It would move the
first failing prefix from 850 to 1050, with a 30.060 ms range through
1300. Such an edit cannot predict the outcome of a new run: the
original clock changes the next period by up to 1% in response to
the current queue.

The [first paired experiment](https://github.com/PipeKnight/tourist-trophy/actions/runs/52086494780/job/161055056816)
varied the two signals, three previous gaps, five callback phases and
four active times per field. Each of the 120 pairs compared on-time
input with the 48.917 ms delay. After two catch-up fields both clocks
used the same 90 ms target and ±1% steering formula, evaluated on their
own queues. Ten 512-frame stereo anchors per run measured the offset
from the generated input. The stock mixer exceeded 20 ms of paired
drift in 92 pairs. The trial failed in 24, with a worst span of 26.973 ms.

In the [21 ms history, phase 96, 10 ms active case](https://github.com/PipeKnight/tourist-trophy/actions/runs/52086692233/job/161055669931),
the control changed the sound first. At tick 4,192 it had waited
1,312 ticks (27.333 ms) since the last push. At 5,216 all 960 new
frames of one PAL field had arrived. There were 3,456 frames available.
Requiring 1,024 *new* frames forced an unnecessary transition into
WSOLA. The first changed sample was stereo frame 70,703 including
the 65,536-frame prelude.

[Experiment `8da7ee5`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52086840084/job/161056144467)
required a full new block only after reaching the existing 32 ms stall
threshold. All 120 pairs passed. Both runs in every pair matched the
source at all ten anchors. The largest paired span was 1.513 ms.
This is the difference between two synthetic trajectories. The 20 ms
limit for the full range of the retail movie remains unchanged.

A [separate calculation](https://github.com/PipeKnight/tourist-trophy/actions/runs/52087279286/job/161057545540)
checked 150 returns to WSOLA with both channels, five device phases,
three gap histories and five amounts of fresh input. It reconstructed
the search from generated samples and compared both 512-frame output
windows, the next search position, nominal consumption and queue depth.
In 115 cases the audible and search positions differed. Using the old
correlation changed 40 outputs. Moving the selected window by one
frame failed 300/300 comparisons. The test ran under AddressSanitizer
and UndefinedBehaviorSanitizer on Linux.

**Device phase boundaries.** The [wider sweep](https://github.com/PipeKnight/tourist-trophy/actions/runs/52088922925/job/161062800501)
kept the 120 original pairs and added 564, including device requests
one sample before, at and one sample after both a refill and the
32 ms stall boundary. It excluded phases that put a prelude request
after the next simulated push. The 32 ms version failed 84 of the
new pairs: 64 exceeded 20 ms of paired drift, and 104 of 1,128
individual streams changed samples. Checking only the difference
between a pair misses the cases where both streams shift equally.

The [40 ms trial](https://github.com/PipeKnight/tourist-trophy/actions/runs/52089167887/job/161063592848)
changed when the copy path requires a whole new 1,024-frame block.
The slowdown threshold stayed at 32 ms. All 684 pairs matched the
entire generated stereo input at both output taps, including 13,680
anchors. On all 732 returns from consecutive copying to normal
speed, the nominal position resumed at the audible position. The
worst paired span was 1.513 ms. In individual runs, the largest
range between the first and last of ten anchors was 16.846 ms.
All 150 transition checks passed again. These 480-field simulations
do not establish full-length movie sync or the safety of a second
interruption. Neither trial is in the packaged mixer.

**Second interruption after a 49 ms pause.** The [first refill sweep](https://github.com/PipeKnight/tourist-trophy/actions/runs/52089426727/job/161064456208)
tested 2,816 schedules on each mixer, varying stereo polarity, gap
history, request phase, queue depth, refill size, second delay and
request spacing. All three produced 86 underruns and 279,552 missing
stereo frames. The 32 ms trial ended slower than stock in 37 cases;
the 40 ms trial did so in 39. Both failed. The [detailed trace](https://github.com/PipeKnight/tourist-trophy/actions/runs/52089626048/job/161065091989)
placed every slower result in the 20 ms second-delay group. In 24 of
the 39 cases the entire audio still matched the input. In the 4,736
frame, phase 511, 960-frame refill example the nominal tempo at tick
50,495 was 0.992569 and the audible offset was zero. In the 3,712
frame example with 928 new frames, both stock and trial had already
changed the output at stereo frame 67,604. The nominal position and
the samples need separate checks even after one second of recovery.

**Recovery with a full queue.** [Skipping smoothing](https://github.com/PipeKnight/tourist-trophy/actions/runs/52089814459/job/161065701871)
when the audible queue recovered reduced the 39 slower results to 12.
[Ignoring old gaps](https://github.com/PipeKnight/tourist-trophy/actions/runs/52090026033)
with only a block plus the search reserve cleared those 12 but failed
60 of the earlier 1,800 cases. Underruns rose from 244 to 256 and
missing stereo frames from 1,148,928 to 1,233,920. Reject that change.

[`9a0d8fb`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52090228797/job/161067043309)
also required the mixer's 60 ms target (2,880 frames) before bypassing
the historical gap guard. The separate frame clock still steers to
90 ms. All 2,816 cases had no additional losses or slower final tempo.
The stock and trial totals were both 86 underruns and 279,552 missing
frames. The exact streams increased from 89 to 180.

`e07eebc` used one generator for the entire virtual suite.
[Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52097349111/job/161089995040),
[Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52097349111/job/161089995292)
and [macOS arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52097349111/job/161184262702)
passed the 1,800 and 2,160 schedules after both 32 and 64 priming
requests, including 432/432 short retries with exact PCM. All three passed
30 rewinds per mixer per warm-up, 104 steady runs, eight startup cases,
136 stalls, 24 size changes and flushes, 340 double ring wraps, 70
paired interruptions and 2,816 first-refill schedules. The 684 pairs
had zero changed anchors, sample mismatches or shifted final positions.
The largest paired span was 0.759 ms and the largest individual span
was 16.372 ms. The first Mac job expired waiting for a runner. The
retry used Apple Clang 17.0.0. All 150 transitions passed and
300 shifted windows were rejected. The paired interruptions still
include the known loss at 5×. This remains an experiment.

**46-second virtual clock.** The [long test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52098477462/job/161093614861)
ran 2,300 fields at 50 Hz with 30 synthetic pushes per field, a
48 MHz clock and one 512-frame anchor each second from fields 500
through 2,250. It varied the stereo signal, initial device phase,
producer work and a longer active interval at 763. The delayed runs
held field 832 for 2,312 sample ticks after production (48.167 ms).
The following fields used the original clock deadlines. The test
measured the full range of the difference between device and frame
clocks within each run. It checked the rest of the samples too.

| Mixer | Delayed wake | Exact streams | Shifted anchors | Runs above 20 ms | Worst range |
| --- | --- | ---: | ---: | ---: | ---: |
| Packaged policy | No | 144/144 | 0 | 0 | 3.231 ms |
| Trial | No | 144/144 | 0 | 0 | 3.231 ms |
| Packaged policy | Yes | 32/144 | 3,248 | 112 | 47.918 ms |
| Trial | Yes | 144/144 | 0 | 0 | 3.433 ms |

Neither mixer lost an anchor or ran dry in this experiment. The
trial matched all 10,368 anchors and ended each stream at the correct
source position. The test uses a simulated wake and regular device
requests. It cannot establish the Windows driver's actual callback
times. Check the original PAL recording and a new pair of retail boots
before adopting the trial.

**Separate PAL underrun at 1546.** A streaming comparison of the two
Windows WAV files found an identical prefix of 1,551,872 stereo frames,
then 2,560 zero frames in `heard.wav`. From device frame 1,554,432 all
722,944 remaining frames matched the mix exactly. Positions are zero
based. The insertion spans the last half of one 1,024-frame callback
and two complete callbacks. `check_movie.py` now reports this pattern
under `audio_alignment.device_silence` only for an unambiguous single
internal insertion with matching data on both sides. The underrun
still fails acceptance.

Between anchors 1500 and 1550 the device advanced by 1,293.375 ms
against 1,317.240 ms on the frame clock, a change of −23.865 ms.
This interval exceeds the 20 ms limit even in isolation. The shifts
before anchor 1500 cancel in this comparison. At refresh 1545 the
last push was already 26.457 ms after marker 1544. That interval
exceeds the proposed 22 ms cutoff before the long pause begins.

The private replay uses the 150 recorded pushes and five markers
for refreshes 1545–1549. A possible schedule with 1–5 ms callback
phases starts with 4,365 frames queued after push six at 1546.
Two full-speed requests and four at tempo 0.2 leave 1,497.8 frames
before push seven. The remaining 24 pushes add 768 frames. With
the 40 ms historical reserve and 150 ms recovery time constant,
the next tempo rises to about 0.201781 before returning to 0.2.
After 19 steps of 512 output frames, 318.376 input frames remain.
The next step needs at least 384 frames between the integer nominal
position and the head (`2 × 512 − 640`). Its search window is empty.
The next two refreshes add 1,920 frames, still below the 2,400-frame
restart threshold when combined with the remainder.

This model agrees with 33, 24 and 93 consecutive queue observations
before, between and after the two pauses. It predicts 512 + 2,048
silent frames and recovery on the next callback. Actual callback
times were not logged. The full Windows replay of the archived pushes
is pending.

The [grouped C++ replay](https://github.com/PipeKnight/tourist-trophy/actions/runs/52085145076/job/161050785332)
passed 70 paired pauses on each mixer, including ten 150 ms controls.
The enclosing job failed the separate 32-request recovery comparison
above. This replay used synthetic samples, grouped input between
requests, five regular phases and the irregular schedule below.
The latter matched the 11 rounded marker levels from 1546 through 1556
at 5×. The missing 2,560 frames began halfway through a block. At
5.25× the mixer reached the end of the pause but lost 2,048 frames
starting on request 17. At 5.5×, 6× and 8× the same request produced
all 1,024 frames and no silence followed through request 25. This
check covers the restart. It does not establish a safe new default
or prove synchronization through the rest of the movie.

**Checking the recovery against the saved samples.** Starting at
zero-based mix frame 1,536,000, I checked 45 consecutive steps of
512 stereo frames. Four were plain copies. For the other 41, I
located the input window that matched both recorded channels after
the crossfade. I included the 96-frame fades on either side of the
gap and skipped the 2,560 silent frames only in the device tap.
Each step had one match in its search range. All 46,080 channel
values matched on each tap. The last two steps before the gap both
selected input frame 1,476,584. The next search would start at
1,476,673 and end at 1,476,608, leaving no valid candidate.

I also predicted the source windows from the chip samples using the
coarse and fine correlation searches. The schedule below reproduced
41/41 choices. Removing the distance penalty changed two of them.
A constant 0.2 tempo after the first two requests made the same
choices up to the gap, but its final input position of 1,477,311.8
falls outside the 1,477,312.8–1,477,314.4 range inferred from the
rounded queue depths. Both checks are needed.

The five evenly spaced schedules cannot explain the whole recovery.
For example, the 21st position change falls between 414.704 and
427.063 ms after push six. The earliest of those five predictions
is 427.667 ms. At full requested speed with the 30 ms recovery
constant, the queue readings around requests 22–24 imply successive
render intervals of 19.182–20.254, 28.952–31.594 and 15.325–20.794 ms.

One fit to the queue uses the following times in milliseconds after
push six: 2, 22, 42, 62, 82, 102, 122, 142, 162, 192, 212, 232,
252, 272, 292, 322, 342, 362, 386, 406, 425.9, 445.6, 475.5,
495.5 and 515.5. It agrees with **365/365** queue readings from
push seven through the last push before marker 1557. These times
were fitted to the readings. They do not establish when the device
actually called the mixer or when the new position became visible.

For the instrumented run, match each callback's produced frames to
the corresponding prefix of the device block. Track missing frames
until playback resumes even if WSOLA stays active. Keep the final
shutdown fade separate. An independent check of the stored capture
matched all 2,224 device blocks and consumed both files exactly.
Moving the same gap one callback earlier left both totals unchanged
but failed the comparison at block 1,518 (one-based).

**First callback after the long pause.** The installed mixer already
has an emergency reserve for Auto Scale and fixed 4× rendering. Its
ordinary limit is 5×. With a healthy producer it can stretch up to 8×
when pushes are overdue, at least 32 ms late and the queue is below
the pacing threshold. The 1× trace above used the ordinary limit.
The private comparison enables the same recovery path without changing
the installed runner or simulating a scale switch.

On the measured push schedule, callback 17 in the delay model sees
1, 2, 4, 7 or 9 new pushes at phases 1 through 5 ms, respectively.
Each request needs two 512-frame steps. The nominal position and
search bounds give these predictions:

| Emergency limit | Frames left at marker 1546 | Steps available at callback 17 (up to two) |
| ---: | ---: | --- |
| 5× | 318.376 | Already ran dry in callback 16 |
| 5.25× | 342.069 | 0, 1, 1, 2, 2 |
| 5.5× | 458.137 | 2, 2, 2, 2, 2 |
| 6× | 661.257 | 2, 2, 2, 2, 2 |
| 8× | 1,207.727 | 2, 2, 2, 2, 2 |

At 5.25×, stopping at marker 1546 would miss three predicted failures.
The longer test covers 4,680 pushes and 156 markers at 1545–1700,
including 3.024 s after marker 1549. Check both synthetic signals on
each mixer. Require normal tempo and compare the final 8,192 stereo
frames of both taps against the input at the reported cursor. Record
the device offset change since 1545, including inserted silence.
This endpoint comparison uses fixed push times. Only a timed run can
check the full drift range with the frame timer responding to the queue.
No new default follows from the model.

#### PAL clock after two interruptions

The [first comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52129189224/job/161191776652)
used 2,300 fields and one device clock throughout. It varied the wake
at 832 and split production at 1546 with 115.122 ms between pushes
six and seven. The last push was followed by another 150 or 224.632 ms
pause. With the longer pause, the trial at 5.5× lost sound in all 128
cases. The shorter grouped test above did not predict these losses.
The comparison also exposed a duplicate 512-frame antiphase sample
at field 1050. Unsigned multiplication wrapped and produced the same
snippet 7,461 frames later. The checker rejected both matches.

The [second comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52130107457/job/161194693835)
reduced the sample index modulo 31,001 before multiplication. It kept
both clock resets fixed at 1546 and 1547 and varied how much of the
second pause `note_wait()` excluded from the producer's running time.
Each group of 64 used eight device phases, two producer workloads,
two stereo signals and either an ordinary or a delayed wake at 832.
Both taps matched the last 8,192 stereo frames at the reported cursor
in every run. Only anchor 1550 could be missing, during stretching.
The clock range uses all 35 or 36 unique matches on both taps.

| Mixer, 224.632 ms pause | Excluded fraction | Underruns / 64 | Above 20 ms / 64 | Worst drift |
|---|---:|---:|---:|---:|
| Stock 5× | None | 56 | 48 | 124.065 ms |
| Trial 5× | None | 64 | 32 | 81.788 ms |
| Trial 6× | None | 0 | 32 | 125.478 ms |
| Trial 8× | None | 0 | 32 | 132.653 ms |
| Stock 5× | Half or all, each | 56 | 32 | 54.444 ms |
| Trial 5× | Half or all, each | 64 | 0 | 15.721 ms |
| Trial 6× | Half or all, each | 0 | 0 | 13.071 ms |
| Trial 8× | Half or all, each | 0 | 0 | 8.533 ms |

At 5× the trial lost 163,840 stereo frames per group, compared with
135,168 on stock. All 576 shorter controls on the trial avoided both
underruns and drift above 20 ms. The longest range was 18.845 ms.
Every injected long frame still violates the separate 100 ms limit.
These synthetic inputs do not identify the actual Windows wait.

**Longer rate estimate.** [Two further trials](https://github.com/PipeKnight/tourist-trophy/actions/runs/52130859488/job/161197139276)
checked one second of production when the half-second rate fell below
0.98 after an active interval of at least 100 ms. The second trial
also delayed use of the extra stretch reserve until 75 ms after the
last push. At 6×, both avoided silence and kept drift within 20 ms in
384/384 cases each. With the delay the worst ranges were 12.792 ms
for the shorter pause and 4.370 ms for the longer one. Both trials
still lost 2,560 frames per long pause at 5×.

**Sustained load rejected the delayed reserve.** [The next test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52131279738/job/161198496634)
fed four seconds at 25, 40, 46 or full regional FPS, then five seconds
at full speed. It held production times fixed, without frame clock
feedback. Each mixer saw 1,536 schedules across PAL and NTSC.

| Policy | Underruns | Missing stereo frames | Largest queue after two seconds |
|---|---:|---:|---:|
| Stock 5× | 64 | 276,480 | 248.958 ms |
| Trial 6× | 32 | 118,784 | 252.271 ms |
| Longer estimate 6× | 32 | 118,784 | 171.583 ms |
| Longer estimate and 75 ms delay, 6× | 32 | 135,168 | 170.688 ms |

The delay added 16,384 silent frames in 32 schedules relative to the
longer estimate alone. Against stock, 208 schedules worsened on at
least one measure: 182 final queue readings, 26 tempo RMS errors,
one mean tempo error and one peak queue reading. Counts overlap.
All runs ended at normal tempo. Fixed production at real time does
not drain an excess queue once playback reaches normal speed. The
final queue test still failed. Neither change is in a package.

**Recovery with frame steering.** A [separate comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52131941271/job/161200621524)
kept the same four seconds of load and then used the 90 ms target
and ±1% clock adjustment for 15 seconds. The stock and delayed-reserve
peak queues fell from 198.833 and 171.750 ms at five seconds to 106.500
and 97.188 ms at 15 seconds. No end queue exceeded 120 ms. Against
stock, 26 delayed-reserve cases and 23 longer-estimate cases still
worsened during the load. For example, at 46 FPS on PAL with an
initial queue of 4,352 frames, device phase 192 and a 150 ms pause,
the delayed reserve raised RMS tempo error from 0.060314 to 0.063922.
The delayed reserve also retained the 32 additional half-block losses
compared with the longer estimate. The regression check failed.

**Two causes at 46 FPS.** [The instrumented comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52132696794/job/161203036178)
placed all 26 regressions in PAL at 46 FPS. In 25 of those schedules
the gap guard limited tempo on both mixers. The 960-frame bursts
arrive every 1,043 audio ticks, while the device requests 1,024.
For phase 192 and a 150 ms pause, two requests in the measured two
seconds had no intervening burst. At tick 185,536 the next burst was
17 ticks away. The delayed reserve still budgeted the full 1,043.
With 51.906 ms queued, that lowered requested tempo from about 0.929
to 0.609289. The next request was 0.927495, but smoothing held the
actual tempo to 0.651474.

The next trial removed the 75 ms delay and reserved the remaining
interval, with a minimum of one 512-frame hop, during slow production
with short gaps and an on-time producer. A [separate check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52132998434/job/161203997084)
reconstructed 94 requests on each of four mixers and rejected ten
mutations per mixer. RMS tempo error for that schedule fell to
0.014171. The mean advance of the selected source windows was
0.930332 per output frame. Individual WSOLA windows can overlap;
their advance differs from the smoothed tempo.

The two remaining failures against stock both had 3,712 frames
queued initially, phase 1 and a 225 ms pause. Neither used the gap
guard during the measurement. In the paired case the producer
estimate was still 0.400932 after six regular intervals at 0.920422.
The [next experiment](https://github.com/PipeKnight/tourist-trophy/actions/runs/52133265613/job/161204864727)
used those six intervals when their durations agreed within 5% and
the sample counts matched. After two seconds of load the paired
case's peak queue fell from 164.146 to 77.147 ms. No measure worsened
against stock in the 1,536 schedules. The 32 underruns and 118,784
silent frames in the stress inputs remain.

**Pause during slow production.** A [second workload](https://github.com/PipeKnight/tourist-trophy/actions/runs/52133472959/job/161205536062)
started at 40 or 46 FPS, paused after three seconds and resumed at
full speed for five seconds. It covered both regions, four device
block sizes, four phases, both signals and delays of 0–150 ms.
All 640 schedules on each mixer played without underruns or drops.
The six-interval trial still failed 32 cases: the end queue exceeded
both 120 ms and the stock result. The failure was excess latency.

**Returning to full speed.** When six regular production intervals
showed more than 1.1 times normal speed, the next trial let playback
return to normal despite a low half-second estimate. The two
comparisons on `688b1a1` used the same reference mixer and criteria:

| Linux virtual device workload | Schedules | Worse than stock | Largest end queue |
|---|---:|---:|---:|
| [Slow before pause, five seconds to recover](https://github.com/PipeKnight/tourist-trophy/actions/runs/52133735735/job/161206376335) | 640 | 0 | 97.354 ms |
| [Pause before load, 15 seconds to recover](https://github.com/PipeKnight/tourist-trophy/actions/runs/52133735606/job/161206375981) | 1,536 | 0 | 85.604 ms |
| [Fixed production, five seconds to recover](https://github.com/PipeKnight/tourist-trophy/actions/runs/52134214050/job/161207901701) | 1,536 | 0 | 138.250 ms |

With steering, the peak after five seconds in the second row fell
from 170.146 to 98.354 ms. Fixed production could still leave over
120 ms queued. Both 1,536-case tests recorded 32 underruns and
118,784 silent stereo frames on the trial, compared with 64 and
276,480 on stock. Worst RMS tempo error during sustained load fell
from 0.067165 to 0.022076.

[Linux `84243e5`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52134214050)
also ran the existing tests on the same temporary mixer. Both warm-ups
passed 432/432 short retries with exact PCM. The 1,800, 2,160 and
2,816 refill schedules found no new losses or slower recoveries.
All 684 paired trajectories retained the intended samples and positions.
The worst individual clock range was 16.372 ms. The two-interruption
test matched both 8,192-frame tails in all 1,152 cases. At 6×, all
384 avoided silence and drift above 20 ms (worst 18.416 ms). At 5×,
only 192 did. The artificial stalls themselves still exceed the
100 ms limit. No change has been applied to the distributed mixer.

[Windows `ffe9800`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52134842088/job/161209872341)
used LLVM-MinGW 23.1.1. The generated header and source matched Linux.
The same tests passed, including 150 transitions with 300 negative
controls, both sets of 432 exact short retries and all 384 clock
trajectories at 6×. The fixed and steered load tests reproduced the
same queue peaks and missing samples.

[Apple Silicon `ffe9800`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52134842088/job/161222614619)
passed all eleven workloads on macOS 15 with Apple Clang 17.0.0
targeting arm64. The generated source digest matched Linux and Windows.
Both sets of 432 retries were sample-exact. The same 32 low-queue
failures occurred with 118,784 missing stereo frames per load suite.
The runner tested synthetic audio only. Retail setup and gameplay
on this platform remain open.

**Uneven production.** [Varying the intervals](https://github.com/PipeKnight/tourist-trophy/actions/runs/52135480672/job/161211936864)
by ±2 ms exposed four new regressions. Alternating the sample count
by ±32 stereo frames alone exposed none. Varying both exposed three.
All seven were larger mean tempo errors at 46 FPS in PAL. The test
kept the duration and sample count per pair constant. A six-field
check requiring nearly identical individual intervals could miss
that steady average.

[Three pairs of fields](https://github.com/PipeKnight/tourist-trophy/actions/runs/52136214093/job/161214307865)
instead gave zero regressions against stock in all 4,608 schedules.
Each pair had to agree with the six-field average within 5% for time
and 2.5% for sample count. Individual fields still had limits of 25%
and 12.5% respectively. The worst RMS tempo error was 0.053717.
Each group of 1,536 still had 32 underruns and 118,784 missing stereo
frames. This variant needs the other workloads and real recordings.

**When the virtual device runs out of samples.** In the first
[paired-field comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52137813488/job/161219471943),
the estimate incorrectly assumed that every phase had two plain
requests before slowdown and omitted the extra field between pauses.
The source passed the short retries, 684 clock pairs, the long
clock and all 384 two-pause trajectories at 6×. The load model failed.

The [corrected calculation](https://github.com/PipeKnight/tourist-trophy/actions/runs/52139017281/job/161223310201)
matched all 32 underruns and all 118,784 missing stereo frames at 6×,
both with and without clock steering. All had 3,712 frames queued,
a 225 ms pause and the first request one sample tick after production.
The second request arrives at tick 1,025, before the 22 ms late-push
threshold. The two plain requests leave 1,664 frames. The lower search
bound must stay at or below `head − 1024`, leaving 1,280 frames of
nominal progress before the last step can start. At 6×, 16 steps fit;
the single pause needs 18. For the double pause, one field at tick
5,526 raises the minimum tempo for two requests. Applying the existing
150 ms smoothing reproduces the partial final block. In both cases
the calculation includes the wait for a 2,400-frame refill.

The same source at **7× during stalls** avoided all missing frames in
both sets of 1,536 schedules. The largest end queue was 85.604 ms
with steering and 135.917 ms with fixed deadlines. All fixed cases
above 120 ms followed a 25 FPS load. No comparison regressed against
stock, including the 640 pauses after slow production. The separate
[uneven production step](https://github.com/PipeKnight/tourist-trophy/actions/runs/52139371373/job/161224449182)
found no losses or regressions in 4,608 cases at 7×; the largest RMS
tempo error was 0.053799. The clock step in that job failed during
test generation, before the compiler ran.

The [corrected clock test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52139950675/job/161226316209)
ran 384 trajectories at each limit. No run exhausted the queue or
exceeded 20 ms of drift. The worst measured ranges were 14.623 ms at
6.75×, 10.767 ms at 7× and 12.170 ms at 7.25×. Every run matched both
8,192-frame tails. The only unmatched anchors were at field 1550,
during recovery (624 of 1,152 runs, including 192 at 7×). These
results measure synthetic audio under forced stalls. They cannot
establish real-time playback or explain why the host stopped.

**Rechecking short interruptions with the actual playback limit.**
The default `Test` constructor in the earlier short tests still used
5×. With the paired mixer at 7× and scale recovery enabled,
[Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52140918438/job/161229438509),
[Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52140918438/job/161229438579)
and [macOS arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52140918438/job/161229438198)
each found **31 slower endings among 1,800 first refills and 24 among
2,160 subsequent refills** after 32 warm-up blocks. There was no
additional silence. All 432 short retries still matched exactly.
All 684 clock pairs retained the correct samples and the 288 long
trajectories passed. The first failure stopped the 64-block comparison.

A [separate comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52141876323/job/161232494039)
reproduced both counts, then found 26 and 30 slower endings respectively
after 64 blocks. A trace of the 4,096-frame case with a 32-frame first
refill and a 60 ms pause showed a second slowdown 1,047.667 ms into
the test. The latest push was only 18.667 ms old and the producer rate
estimate was 1.804×. A historical 61 ms interval still selected the
40 ms reserve. Subtracting the 38.667 ms floor from the 77.333 ms
queue gave a requested tempo of 0.966667. In the other trace, the
same calculation gave 0.963750 for a 77.217 ms queue.

The next experiment keeps the full history. With a healthy producer,
a historical gap of at least 40 ms, a push less than 22 ms old and
at least 60 ms queued, it caps the historical reserve at the larger
of one callback and 20 ms. All four comparisons against stock then
had zero slower endings and zero new losses. No case lost more samples
than the previous 7× trial. This comparison checks recovery one second
after refill. It does not certify playback on a real device.

**A second pause during recovery.** In a [separate Linux comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52142928784/job/161235844528),
the producer paused for 60 ms, supplied 1, 3, 6, 12, 24 or 48 fields,
then supplied 0, 32, 480 or 928 frames before another delay of 0, 100,
150 or 225 ms. The two signals, three starting depths and six device
phases gave 3,456 schedules per mixer. Stock lost 41,984 stereo frames
in 16 underruns, all at 225 ms. Both 7× trials had zero losses. The
earlier trial still finished below the stock tempo twice after a 100 ms
delay. The fresh-input rule resolved both cases.

That rule [failed a separate test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52142251235/job/161233687427).
With the explicit 5× limit and the irregular callback schedule, the
queue no longer matched the recorded recovery after the long outage.
The short retries passed twice (432/432 each), as did the 2,816
boundary cases, 684 clock pairs, 288 long trajectories and 4,608
irregular workloads. The 7× recovery clock passed all 384 cases
with worst drift 16.003 ms. Fixed production reached a final queue of
141.333 ms, compared with 85.563 ms with timing feedback.

The [diagnostic run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52143220689/job/161236781007)
showed why a check on the previous tempo alone failed. At 386 ms in
the model, the queue held 66.635 ms, the last push was 11.202 ms old
and the tempo was 1.0. The stretcher still had an active WSOLA search.
While waiting for enough audio to restart, the device publishes 1.0
without pulling any samples. Releasing the reserve at tempo ≥0.90
left 49.333 ms at the fourth marker instead of 51.719 ms and
61.333 ms at the last instead of 79.963 ms. That variant failed.
Waiting for plain playback preserved all 70 paired results and passed
both sets of 1,800 and 2,160 refills. These times describe the model;
no callback timestamps were recorded during the original outage.

**Plain playback before releasing the reserve.** All 13 suites passed on
[Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52143478238/job/161237616223),
[Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52144640354/job/161241274600)
and [macOS arm64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52144640354/job/161241274264).
The Windows and Mac workflow at `fc49610` used the same `fe9235d` mixer digest
`d2589191e52c6dba8d39acf5436f63aeaabf80de4623dc49ffb85ee3bd6c576f`.
It checked the active WSOLA search directly. All 70 paired results matched
the control, including the 5× queue fit. Repeated interruptions caused
no losses or slower endings in 3,456 cases. The 2,816 boundary cases
had zero losses, and all 432 short retries matched the input at each
priming length. Both priming lengths passed 30 rewinds on each mixer.

The 684 feedback pairs had no changed anchors or final offsets. The
largest paired span was 0.948125 ms. The 288 long runs matched every
anchor, with a worst delayed drift of 3.662 ms. All 150 crossfade
transitions passed, and the checker rejected all 300 shifted windows.
The 104 steady rates, eight startups, 136 stalls, 24 size changes and
flushes, and 340 double ring wraps passed. Both sets of 1,536 load
changes, the 640 slow-pause cases and 4,608 uneven schedules showed
no regression. Final queue peaks were 135.917 ms at fixed cadence
and 85.604 ms with feedback.

All 384 two-interruption trajectories at each limit passed the audio
and drift bounds. Worst drift was 14.623, 10.767 and 12.170 ms at
6.75×, 7× and 7.25×. Both 8,192-frame tails matched in each run.
624 missing anchors were all at field 1550. The injected delays still
fail the frame-time criterion. The earlier fresh-input variant failed
on Linux; its pending Windows and Mac jobs were cancelled.

#### First refill after a second delay

The [independent check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52145138890/job/161242904359)
compared the predicted first silent callback, first missing 512-frame
hop, total silence and first resumed callback with the C++ mixer.
All 7,200 outcomes matched: two mixers, two priming lengths and 1,800
schedules. Each schedule started with a 49 ms pause. Results per
priming length were identical:

| Mixer | Underruns after a second pause of 100 / 150 / 224 ms | Missing stereo frames | Outages starting at or after the second refill |
| --- | ---: | ---: | ---: |
| Stock 5× | 2 / 32 / 210 | 1,148,928 | 14 |
| Trial 7× | 0 / 0 / 56 | 244,736 | 2 |

Neither mixer lost samples at 20 or 60 ms. For the trial, starting
depths of 3,712, 4,096, 4,736 and 5,120 stereo frames accounted for
34, 12, 0 and 10 failures respectively. Queue depth alone cannot
predict survival: a deeper queue can spend another full block at
normal speed before slowing down. The first-refill check measures an
improvement, with a residual failure in 56 of 1,800 schedules. The
separate 2,160-case refill suite had no losses on the trial.

**Could an earlier slowdown avoid those 56 losses?** An additional
3,456 schedules varied the queue, phase, producer gap, callback
spacing, signal and delay before a single field. Each continued
with regular production for a second. The `fe9235d` control played
1,976 streams without changing any samples. A new mismatch means
that a stream that used to match the input changed. Counts below
use 64 priming blocks. All variants were private test copies.

| Policy | First refill: dry / missing frames | First refill regressions | New mismatches on short delays | Slower endings on short delays |
|---|---:|---:|---:|---:|
| Plain-playback guard, `fe9235d` | 56 / 244,736 | — | — | — |
| Earlier slowdown to 1/5 | 2 / 5,120 | 0 | 22 | 0 |
| Earlier slowdown to 1/7 | 0 / 0 | 0 | 22 | 3 |
| Cancel at the historical gap plus search reserve | 18 / 79,872 | 12 | 1 | 3 |
| Cancel with one search window available | 102 / 657,408 | 96 | 6 | 23 |

Both [early slowdowns](https://github.com/PipeKnight/tourist-trophy/actions/runs/52147310388)
changed two streams with no added field delay. At a starting depth
of 3,712, the next request came just 18 ms after the first. The first
sample difference with the 7× limit was at stereo frame 67,621.
The [cancellation tests](https://github.com/PipeKnight/tourist-trophy/actions/runs/52147619915)
also show why a total count alone is insufficient: the first rule
matched 1,976 streams overall but lost a previously exact stream with
a 20 ms delay. All four policies failed the comparison.

The [next comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52148091155)
remembered the last push and queue head when the slowdown started.
Triggering only between 18 and 24 ms preserved all previously exact
streams and added one. Ten underruns remained, totaling 54,272 missing
frames. Allowing a second opportunity after 32 ms prevented all ten
but again lost an exact stream. Requiring at least 512 new frames
gave the same result. The failed case started with 5,120 queued frames,
an 18 ms request interval and a 20 ms field delay. Its first changed
stereo frame was 68,655.

[Releasing the reserve on a full block](https://github.com/PipeKnight/tourist-trophy/actions/runs/52148360167)
avoided losses in the 1,800 refill cases and preserved every previously
exact stream in the original 3,456 short-delay cases. One or two runs,
depending on the guard, still ended with a lower reported tempo.

[A wider test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52148637165)
added 4,608 combinations of nearby phases, spacing, delays and depths.
Each row covers 8,064 schedules. A slower ending means the last
reported tempo was below both 0.999 and the stock result. The sample
comparison covers the entire output after priming.

| Mixer | Priming blocks | Exact streams | Previously exact stock streams lost | Slower endings vs stock |
|---|---:|---:|---:|---:|
| Stock | 64 | 3,994 | — | — |
| Plain-playback guard | 64 | 4,431 | 0 | 203 |
| Earlier reserve, `3d080af` | 64 | 4,424 | 7 | 198 |
| Stock | 32 | 3,957 | — | — |
| Plain-playback guard | 32 | 4,399 | 0 | 192 |
| Earlier reserve, `3d080af` | 32 | 4,394 | 5 | 192 |

The earlier reserve avoided every first-refill loss at both priming
lengths. All 12 new mismatches occurred in the additional schedules:
two at 128 ticks of delay and ten at 384 ticks (8 ms). Some slower
endings still had exact samples. A final tempo reading alone cannot
establish that a splice was audible.

The [next comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52149180508)
used 2,688 frames (one request plus the search window) as the threshold
for cancelling a provisional slowdown, returning to plain playback,
or both. All three avoided dry requests in the 1,800 refill cases
after each warm-up. They lost respectively 42/41, 22/22 and 57/58
previously exact streams over the 8,064 short-delay cases (64/32
priming blocks). The first also had 198/192 slower endings than stock.
The other two had none.

[Six consecutive fast fields](https://github.com/PipeKnight/tourist-trophy/actions/runs/52149860878)
also avoided losses at refill and slower endings. The three variants
still lost 22/22, 20/22 and 20/22 previously exact streams. Both
comparisons gave the same new mismatch counts against stock and the
plain-playback guard. None of these variants passed.

[One hop of reserve](https://github.com/PipeKnight/tourist-trophy/actions/runs/52150391626/job/161259714755)
keeps 2,176 stereo frames available before a plain read after six
regular fields. It tied two smaller reserves on both warm-ups: zero
losses in 1,800 first-refill schedules and no new PCM mismatches or
slower endings against either stock or `unity` in 8,064 jitter tests.
With 64 priming blocks, 2,041/3,456 and 2,625/4,608 streams matched
the input exactly. With 32, the counts were 2,041 and 2,621. The
largest of the three reserves went forward for further tests.

The [extended check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52151648139/job/161263723987)
varied the time of the second request by one sample tick and repeated
the comparison eight requests after the original endpoint. Of 7,776
schedules, 3,645 were sample-exact at both endpoints with `hop`.
Stock went from 2,944 to 2,924 and `unity` from 3,617 to 3,605.
No formerly exact stream regressed and neither comparison showed a
slower ending. Peak queue at the two checkpoints was 101.104 ms.
An earlier build used the wrong include path and failed to compile.

The [first full run](https://github.com/PipeKnight/tourist-trophy/actions/runs/52150968068/job/161261549911)
passed 12 of 14 Linux suites. Fixed and steered load both stopped
before comparison because the test generator called its own replacement.
The [retry](https://github.com/PipeKnight/tourist-trophy/actions/runs/52152541028/job/161266589825)
supplied the already verified header and source together. All 14
suites passed. Peak ending queues were 135.917 ms with fixed pacing
and 85.604 ms with steering.

**Pause inside a field.** A [separate comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52152837662/job/161267527953)
stopped production after the first 32 stereo frames of the next field.
All 5,832 schedules reached the intended queue depth. `hop` ran dry
in 144 of 972 cases at 150 ms. At 2,176 queued frames, after six fast
fields, a full-speed request left only 1,152 frames. With 32 priming
requests, a 21 ms historical gap and phase 1, this caused 3,072
missing stereo frames where both controls had uninterrupted sound.
Reject `hop`. The additional loss affected 200 schedules against
stock and 312 against `unity` across the 150 and 224 ms pauses.

The [completed-field trial](https://github.com/PipeKnight/tourist-trophy/actions/runs/52153155504/job/161268569461)
recorded the sample count at the last regular field boundary. New
samples invalidated that estimate until the next complete field.
At 150 ms it had zero dry requests, compared with 72 on stock and
zero on `unity`. At 224 ms, 144 cases still ran dry, losing 454,656
frames in total, the same as `unity`. Across all pauses, 1,018
streams were sample-exact, compared with 861 on stock and 928 on
`unity`. Neither comparison lost a formerly exact stream or showed
a slower ending.

**Pause after a complete field.** Moving the next request to either
side of 18, 22, 32, 40 and 50 ms exposed another failure in
[`field`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52153661548/job/161270200645).
The device had already consumed a block since the last write. For
240 of the 4,860 schedules with a 150 ms pause, `field` ran dry
where `unity` did not. Across 19,440 schedules the trial lost more
samples than stock in 320 cases and more than `unity` in 624.
All regressions occurred at ages of 863–865 or 1,055–1,056 sample
ticks. Reject `field`.

[`arrival`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52154073719/job/161271543349)
required a new write since the last device request. It passed the
5,832 partial-field and 19,440 complete-field comparisons. On the
latter it ran dry 300 times, all at 224 ms, with 1,136,640 missing
stereo frames and 4,326 exact streams.

**Shrinking queue.** A producer that supplies 960 samples every
1,024 ticks falls behind by 64 samples per device request. Its
active time excludes the pacing wait. A [further 6,912 schedules](https://github.com/PipeKnight/tourist-trophy/actions/runs/52154534672/job/161273030163)
stopped after 128, 480, 928 or 960 stereo frames. `arrival` lost
more samples than stock in 224 cases and more than `unity` in 500.
After 20 fields, with 3,712 initial frames and a 21 ms historical
gap, one 480-frame refill left 1,952 queued frames on `arrival`
and 2,321.46 on `unity`. With phase 1 and a 224 ms pause this
produced 3,072 silent frames on `arrival` and none on `unity`.
Reject `arrival`. The earlier [16 Linux tests of `field`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52153387995/job/161269313936)
also completed successfully. They did not cover pauses after a full field.

**Supply measured in elapsed time.** [`supply`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52154837150/job/161273997440)
included pacing waits when checking the six latest intervals. The
generated source pair had SHA-256
`434c172ece4f8ee039c5553794aad07554f20e64fe6dde3cec25eb5a01826d71`.
On the 6,912 declining queues it matched `unity` for dry events
(44 at 150 ms, 672 at 224 ms) and missing stereo frames (2,414,592).
It preserved exact output on 848 schedules, up from 720. The partial
and complete field tests recorded 144 and 300 dry events respectively,
all at 224 ms. Neither control lost a previously exact stream to the trial.
The [state checks](https://github.com/PipeKnight/tourist-trophy/actions/runs/52155254625/job/161275325193)
covered 24 thresholds and partial writes plus 24 flush and rewind
cases including the first audio after reset.

With the same generated source, [Linux](https://github.com/PipeKnight/tourist-trophy/actions/runs/52156082242/job/161277980190)
completed the other 12 suites. [Windows](https://github.com/PipeKnight/tourist-trophy/actions/runs/52156082242/job/161277980212)
and [Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52156082242/job/161277979822)
each passed all 19, including 432/432 exact short retries per warm-up.
The worst clock ranges at 6.75×, 7× and 7.25× were 14.623, 10.767 and
12.170 ms. These measurements use synthetic clocks.

**Reject `supply` on small rate changes.** [25,920 additional schedules](https://github.com/PipeKnight/tourist-trophy/actions/runs/52156284571/job/161278637032)
kept the device period fixed at 1,024 ticks. With 960 samples every
979 ticks, the incoming rate exceeds 98% while the queue still shrinks.
The trial lost more samples on 31 schedules against stock and 84 against
`unity`. At 980 ticks there were no regressions. After slower production
and six real-time fields, one case lost 2,560 frames against stock.
After seven fields there were 40 additional losses against `unity` and
four previously exact streams changed against both controls even with
zero pause. Counts across controls can overlap.

The [focused comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52194476800/job/161401599716)
reproduced four cases. At tick 20,481 in the 979-tick test, all three
mixers requested tempo 0.952381 with 2,816 queued frames. `supply`
overrode that to 1.0. By the 128-frame partial write the trial had
1,600 frames left versus 1,969.46 on `unity`; it lost 4,096 frames.
In the six-field case both trials overrode 0.985507 at a queue of
2,944, even though the fast-cadence marker was clear. This implicates
the earlier refill rule too. The Windows movie, actual device timing
and any retail mixer change remain open.

**Request phase.** The [next trial](https://github.com/PipeKnight/tourist-trophy/actions/runs/52194794407/job/161402614272)
checked the queue relative to the request time and suppressed the refill
override after six consecutive declines. It passed both sets of jitter
and boundary tests. On the 6,912 declining queues it increased losses
on 32 schedules against `unity`. The five paced sets added 15, 9, 12,
11 and 5 regressions. All were at 224 ms. Reject this version.

**Partial refill.** The [next Linux experiment](https://github.com/PipeKnight/tourist-trophy/actions/runs/52196257556/job/161407325472)
retained the original refill override. It required six fields at full
rate within one sample tick and accounted for request timing before
spending the additional reserve. After a partial refill below the target,
it could keep a tenth of a block in the nominal playback position while
copying the original samples. The generated pair had SHA-256
`f8cd8ffc18cd780711497326cb22ef1d14e68e97f42b249fa453c3535d9a5e5a`.

All five paced sets passed the comparisons against both controls.
Underflows remained: 298, 298, 623, 628 and 587 across the five sets
of 5,184 schedules. The 6,912 declining queues had 708 dry events,
2,394,112 missing stereo frames and 848 exact streams. Partial and
complete fields had 144 and 300 dry events respectively. Both jitter
sets passed at each warm-up. Of 7,776 boundary cases, 3,633 kept exact
PCM through the eight extra requests. Both warm-ups passed the 1,800
and 2,160 refill checks without losing audio.

The [next 25,920 schedules](https://github.com/PipeKnight/tourist-trophy/actions/runs/52197705110/job/161411984705)
ruled out this trial. It passed 72 state checks and all twelve remaining
clock, interruption and load suites. At constant input periods of 960,
961 and 962 ticks, neither control had fewer losses on any schedule.
After the switch from 1,024 to 960 ticks, both eight and nine regular
fields caused 20 additional losses against `unity` (eight at 150 ms,
twelve at 224 ms in each set). All used 24 fields, depth 3,712 and
phase 384. For the 128-frame write with a 150 ms pause, `unity` kept
1,479.33 nominal frames and lost none; the trial kept 1,344 and lost
2,560 or 1,536 stereo frames.

A [shifted clock test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52198139600/job/161413420192)
isolated another error in the trial. Computing elapsed ticks by subtracting
two floating-point timestamps excluded 16 of 184 cases at the inclusive
one-tick threshold. Comparing the arrival time with the deadline computed
from the first timestamp passed all 184 cases at 23 clock origins and
all 72 state checks. That comparison alone does not address the low queues.

**Changing the reserve after a change of rate.** Combining the clock fix
and the consistent timestamp described below passed the [state, thread and
longer jitter checks](https://github.com/PipeKnight/tourist-trophy/actions/runs/52198727931/job/161415314533).
It reproduced all 40 losses after eight or nine regular fields. At request
22 after eight fields the queue held 2,304 frames. The trial raised the
requested 0.933333 to 1.0, then raised 0.8 to 1.0 at 2,240 frames. By
request 24 the nominal reserve was 135.33 frames below `unity`.
Requiring 2,560 physical frames [passed the 18 focused cases](https://github.com/PipeKnight/tourist-trophy/actions/runs/52199020690/job/161416237956)
but lost three previously exact streams in the first jitter set.

Waiting [16 PAL fields](https://github.com/PipeKnight/tourist-trophy/actions/runs/52199305996/job/161417141512)
covered one complete cycle of 15 device requests. Both jitter sets passed
with normal and extended playback. After 8, 9, 15 or 16 regular fields
there were no regressions. After 17 fields two 224 ms interruptions
produced 512 and 2,560 additional silent frames. A [different trial](https://github.com/PipeKnight/tourist-trophy/actions/runs/52200668309/job/161421473519)
limited phase compensation to one field and required 3,200 projected
frames at the producer mark. It passed the jitter comparisons but added
8, 14, 6, 13 and 10 loss comparisons across both controls after 15–19
regular fields respectively. The same schedule can fail against both
controls. Neither rule qualifies for a change to the playback speed.

[Tracing both priming lengths](https://github.com/PipeKnight/tourist-trophy/actions/runs/52202742781/job/161428091503)
reproduced the two 17-field failures. After 32 priming requests the
cycle rule first overrode 0.9 at request 59 (2,288 frames, age 1,023
ticks). After 64 requests it overrode 0.9375 at request 40 (2,801
frames, age 959 ticks). Both streams already differed from the input.
In contrast, with the projected reserve after 15 fields the first
difference occurred at request 20 with exact PCM, 2,816 frames and age
705 ticks. Overriding 0.952381 and the following slowdowns left 1,728
frames before the outage versus 1,969.37 with `unity`. Both priming
lengths lost 3,072 frames after the 128-frame partial write and 224 ms
pause. The times here are simulated.

[Remembering recent WSOLA jumps](https://github.com/PipeKnight/tourist-trophy/actions/runs/52203303858/job/161429875992)
passed the original jitter tests and removed both 17-field regressions.
Across nine sets of 5,184 transitions the comparison still failed
2, 3, 19 and 1 times at 18, 19, 20 and 21 regular fields respectively.
At 20 fields eight previously exact streams changed against **both**
controls even without an outage. One first differed at stereo frame
80,932 after a 128-frame write. The remaining nine failures across the
sets were additional losses with a 224 ms pause. Reject `AfterSplice`;
the extended jitter and edge steps did not run.

The [wall-clock comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52206612773/job/161440472567)
included pacing waits throughout the previous 600 ms. `WallReserve`
passed all 184 clock boundaries and both initial jitter sets at both
priming lengths. Nine sets of 5,184 transitions from 1,024 to 960 ticks
per field produced 0, 9, 30, 17, 13, 3, 7, 6 and 6 worse loss comparisons
after 29 through 37 regular fields. After 30 fields, for example, the
trial played at 1.0 instead of 0.933333 with 2,304 frames queued. A
150 ms pause then added 2,560 silent frames where `unity` lost none.
Reject this change. The extended jitter, edge and earlier transition
steps did not run. These device times were simulated.

The [contiguous-copy experiment](https://github.com/PipeKnight/tourist-trophy/actions/runs/52215001268/job/161467434411)
kept the WSOLA fallback cursor when the queue was too short to release
the reserve. `PreviewReserve` passed the 18 focused cases. With 32
priming blocks, one of the 4,608 uneven schedules ended at 0.925926
instead of 1.0, even though its PCM became exact. Across five groups of
5,184 paced schedules there were no additional losses or newly inexact
streams. After eight and nine regular fields, three unpaused schedules
per group ended slower than both controls. For example, after eight
fields, a 128-frame write with target 4,736 left the final tempo at
0.922559. Reject this variant. The longer runs did not execute.

The [three focused traces](https://github.com/PipeKnight/tourist-trophy/actions/runs/52218201191/job/161477682241)
reproduced final tempo values 0.925926, 0.922559 and 0.948230. In all
three, the mixer copied consecutive samples while tracking a slower
fallback cursor. The audible position relative to output was 0, −184
and −1,883 stereo frames, respectively, identical to the deadline
control. After 16 further requests all three reached 1.0 at the same
offsets. The nominal queue still affects producer pacing. These short
traces cannot establish recovery under clock feedback or in a game.

The [separate read cursor experiment](https://github.com/PipeKnight/tourist-trophy/actions/runs/52219353884/job/161481353723)
published the actual read position after a full contiguous copy while
retaining the search cursor for the next request. State, focused, jitter,
nearby, longer and edge tests passed. Across nine groups of 5,184 schedules
after 15–23 regular fields, the loss regressions against stock and unity
combined were 0/2/8/8/12/22/13/10/0. All 75 comparisons involved 224 ms
pauses (7 against stock, 68 against unity). After 16 fields, warm-up 32,
42 fields total, gap 21, target 3,712, age 959 and batch 960, unity had
no silence; the trial lost 3,072 stereo frames. The remaining suites did
not run. The experiment is rejected.

The [16-field reproduction](https://github.com/PipeKnight/tourist-trophy/actions/runs/52243690177/job/161558764558)
found the same 3,072 silent frames on the deadline, preview and separate
cursor variants. The separate cursor never parked a search in this case.
At request 39 all four variants had 2,818 frames and requested 0.954365.
Unity kept that speed internally. The others selected 1.0, spending an
extra 46.730 frames of the nominal reserve. After request 41, unity
retained 1,841.241 nominal frames and the others 1,666. At request 51
the latter had 349.429 left and could no longer produce a hop. Requests
51–53 were silent; new input arrived before request 52. This identifies
the first different decision on a virtual clock. It does not explain
the Windows movie stall.

The [next experiment](https://github.com/PipeKnight/tourist-trophy/actions/runs/52247395576/job/161570525973)
kept the requested search speed during a contiguous copy until refill.
At request 42 the saved speed was 0.937268353 and the nominal reserve
matched unity at 1,841.241 frames. The 3,072-frame gap disappeared.
All three short traces retained identical PCM and ended at speed 1.
The nine groups after 15–23 regular fields still gave 0/0/4/6/12/22/13/8/0
worse loss comparisons (7 against stock, 58 against unity), all with
224 ms pauses. After 17 regular fields, warm-up 32, 42 fields total,
gap 10, target 4,736, age 1 and batch 480, silence increased from
2,560 to 4,096 frames relative to unity. I rejected this change.

The [two further traces](https://github.com/PipeKnight/tourist-trophy/actions/runs/52281467468/job/161682550014)
located different first decisions. After 17 regular fields the first
difference was at request 38 with 2,304 frames in the queue. Unity
kept 0.933333; the trial published normal speed after copying 1,024
frames. After request 41 both were 1,568 frames from the audible end,
but the nominal queues were 1,764.827 and 1,568 respectively. For 18
regular fields, 60 total, gap 23, target 4,096, age 959 and batch 928,
all three trials first differed from stock on request 18. At request
60 stock had 2,486.458 nominal frames, the trial 1,739. The trial lost
2,560 frames to silence and stock lost none. These virtual-clock cases
use different stretch limits (5× stock, 7× trial).

The [three shorter traces](https://github.com/PipeKnight/tourist-trophy/actions/runs/52222058329/job/161490064852)
produced identical PCM with and without publishing the copy cursor.
Consumption never went backwards. The queue limit changed on 46, 32
and 49 requests, with no change to the full-queue decision. Both
variants read before the advertised retention boundary on 4, 5 and 5
requests. The samples were still present in these runs.

#### Search history in a full audio ring

The [capacity test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52222314081/job/161490889502)
filled the ring after plain playback, then requested 0.2× playback.
Changing only the far future changed output in 20/20 cases on both
stock and `9220804`'s mixer. The first differences were at stereo
frame 1,026 or 1,028. All 20 flush controls matched. Keeping the last
640 frames of plain playback removed those differences.

The [alternating test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52223901873/job/161495959882)
then found 18 expired sample reads with that change at block size 31.
Stock and the publication fix alone read expired samples at all eight
sizes and changed PCM at seven. Retaining search history across both
the nominal position and the continuation gave zero expired reads and
exact PCM for all 384 requests per size (1–2,048). The Linux sanitizer
run also passed 12 write/reset cases and 16 ring wraps per write size.
These tests fill the low-level stretcher directly. The normal game
producer sends 32 frames at a time and stops accepting sound above
24,000 queued frames, far below the 131,072-frame capacity. This is
an isolated boundary condition; the cause of the retail stalls is open.

#### Queue depth after a stalled device

The [variable-size comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52228403548/job/161510301090)
ran four seeds through eight sets of 384 requests, with 160 producer
pauses and eight flushes per seed. With matched absolute sample numbers
the longer search history produced identical sound and zero expired
reads in all four cases. Different starting sample numbers after a
flush changed the first output at requests 418, 1498, 1067 and 464,
despite zero expired reads. Accumulating the search position from the
last flush removed those differences but changed output in the separate
800-frame producer test. That experiment stays out of the runtime.

With the normal 32-frame writes, neither the 800 nor 960 frame workload
read expired samples. In the 800 case, switching from a nominal search
position to plain playback raised the reported queue as high as 24,554
frames. The producer refused new blocks above 24,000. At request 2230
the final search advanced beyond the available audio, from 398.815
frames waiting to −49.837. Clamping the position used by the producer
accepted 160 extra frames on refill and changed the output. Keeping
that position intact and bounding only the report preserved both PCM
checksums and playback counters.

The [fixed-size test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52229139440/job/161512681992)
used 1,024-frame requests, 32-frame writes and the `9220804` mixer
without changing ring retention. In each of four groups (5× or 8×,
800 or 960 frames), withholding input alone produced zero negative
reports in 297 schedules. Adding a 224 ms device delay with 384–511
frames remaining produced 69, 71, 60 and 54 negative reports. With
420 ms the counts were 153, 154, 111 and 98. Resetting at that point
also made discarded audio negative. A reporting-only change preserved
every output sample and both taps in these comparisons. This is a
virtual clock experiment. It does not show that the device stopped
during an observed retail pause, or that correcting the report can
prevent a dropout.

The [refill test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52229505567/job/161513848033)
found that the first reporting change counted 16.191858890 frames
from a new 32-frame write during a silent callback. Leaving consumption
alone when the device received no game sound passed all 3,080 reset
checks: rewind and flush, both before and after the write, on each of
the 770 failing schedules. The Linux address and undefined behavior
sanitizers also passed three streams of 2,097,152 frames each, written
in blocks of 1, 32 and 1,024. This test places the refill between device
requests.

A [second comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52232013365/job/161521787632)
used the overlay callback to inject the same 32-frame write after
the last mix but before the device recorded its statistics. The
previous change still counted 16.191858890 frames from that write.
The revised mixer records the amount available to the successful
overlap search. It leaves the nominal cursor and tempo control alone.
With the same virtual clock, all 770 late writes remained available
for discard on rewind. The 3,080 earlier reset checks passed again,
both output taps matched and the three concurrent streams completed
under Linux sanitizers. The overlay schedules a specific interleaving
in one thread. The concurrent streams test real producer and device
threads separately.

The [three-host comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52232423106)
verified the same mixer (`80245eadf918`) and reverse patch on Windows,
Linux and Apple Silicon. Each host matched 1,296 requests on each side
of publication and 340 ring wrap results. With both 32 and 64 warm-up
fields, the tests matched the movie, pause, 30 rewinds, 2,160 refills
and 1,800 first refills. Both older controls incorrectly counted
16.191858890 frames. The earlier [test of the rejected variant](https://github.com/PipeKnight/tourist-trophy/actions/runs/52230012698)
finished on Linux and Windows; the queued Mac job was cancelled.

The [packaged runtime test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52232652341)
ran the six empty-queue cases on each host. Flush and rewind discarded
zero frames without a refill and exactly 32 after either a normal write
or an overlay write. All three hosts passed 42 unit tests, 78 classic,
89 trigger, 22 wheel and 87 save checks, two-pass translation, VU reload,
threaded NTSC/PAL Quick and rollback, SPU2 `64EFDF5544AA83C0` and
sample-exact rewind. Windows also exercised concurrent preparation
with the Easy Setup ZIP commands. These tests use synthetic inputs.

**Remaining counter errors in `9a3fffb`.** A [longer refill check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52238408555/job/161542031880)
found that the public queue still subtracted 16.191858890 frames
from each reading following the delayed callback. Four writes of
32 frames with no new playback reported 15.808, 47.808, 79.808 and
111.808 frames. With requests varying between 1 and 2,048 frames,
the cumulative consumption fell five times as WSOLA switched to
plain playback. On a 31-frame request it fell from 242,061.954 to
241,839. The two fixed 1,024-frame stress runs had no such reversal.

The [next experiment](https://github.com/PipeKnight/tourist-trophy/actions/runs/52238684066)
separates the greatest input position charged to the output from the
position used by the pacing and drop checks. On Linux, Windows and Apple Silicon it
reported 32, 64, 96 and 128 frames, then discarded 128 on rewind.
All three matched every sample on both taps, tempo, `full()`, accepted
and dropped frames over four 4,096-iteration schedules. The schedules
included 39 transitions back to plain playback and 5,877 requests
without new sound. Each host also matched 1,296 requests on each side
of publication, three concurrent streams of 2,097,152 frames and 340
comparisons across ring boundaries. With both warm-ups (32 and 64),
the movie, pause, 30 rewinds and 2,160 and 1,800 refill cases matched
at the standard 5× limit. The controller outside the mixer also reads the
reported depth. Changes to live presentation timing need a retail test.

The [79th patch check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52240675262/job/161549176523)
rejected `9a3fffb` after a refill, verified the exact patch at `3851fd5`
in both directions and passed 3,564 schedules, 3,080 resets and 770
late writes under ASan and UBSan. [All three hosts](https://github.com/PipeKnight/tourist-trophy/actions/runs/52240601198)
passed 42 unit tests, the six exhausted-queue checks and 4,096 requests
each for batches of 800 and 960. Accepted/dropped totals were
1,669,312/173,888 and 1,720,736/491,104 in those deliberate overloads.
The controller, 87 save, two-pass setup and threaded Quick tests passed,
with SPU2 fingerprint `64EFDF5544AA83C0` and sample-exact rewind.
The [independent comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52243690224/job/161558764180)
verified 12 archives and 24 packages across `68677cd`, `9220804`,
`9a3fffb` and `3851fd5`, including six attestations for `main`.
240 of 242 sources stayed identical. Reversing each mixer patch restored
the preceding pair exactly. The rebuilt and packaged `3851fd5` source
bundles both identified as `60a1a3fec34d`.

**Window feedback:** [using the corrected display depth for pacing](https://github.com/PipeKnight/tourist-trophy/actions/runs/52241337740/job/161551276345)
changed six 60 Hz and four 50 Hz periods by up to 13 and 15 ticks at
10 MHz. At 6,496 frames the Linux CPU ceiling decision changed. At
1,280 frames the shutdown fade no longer engaged and four callbacks
charged 4,096 silent frames, although the output bytes matched.
Do not ship `3851fd5` alone.

The [separate pacing check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52243690219/job/161558764580)
applied `55c9f29` to the mixer and window. The displayed depth included
the full refill while the nominal cursor still drove the frame clock,
device hold and fade. No periods, holds or shutdown decisions differed.
Both sides primed at 3,808 frames and released at 3,840. At 1,312 frames
both counted 4,096 silent frames, an existing limitation after starvation.
All 3,564 schedules matched the original pacing position and PCM,
including resets and late writes. Reversal restored all three sources.
This tests the window expressions and real mixer on a virtual clock.

The [packaged `55c9f29` build](https://github.com/PipeKnight/tourist-trophy/actions/runs/52243641183)
passed 42 unit tests, all six exhausted-queue checks and both 4,096-request
sequences per host. Accepted/dropped totals matched `3851fd5` on
Windows x64, Linux x64 and macOS arm64. Each passed 78/89/22 controller
checks, 87 save checks, two-pass translation, VU reload, threaded Quick
load and rollback in NTSC and PAL. SPU2 yielded `64EFDF5544AA83C0`
and sample-exact rewind. The [six-package check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52243641183/job/161568055412)
matched both ZIP profiles and the same 242 runtime inputs across platforms.

The [independent comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52247395478/job/161570526048)
verified 15 archive digests and 30 packages across five builds, including
the six `main` attestations. Applying all 80 patches to the pinned source
reproduced bundle `8fe481aa9b04`. Only the two mixer files and `window.cpp`
changed from `3851fd5`; 239 inputs matched. Reversing the four audio
patches in order recovered each previous version byte for byte.

The [three-platform comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52247189985)
also verified the separate pacing calculation with the original 5× cap.
Each platform matched both PCM taps and counters in 1,296 threaded
comparisons on each side of publication, all 340 ring-wrap results and
three concurrent streams of 2,097,152 frames each. Both warm-ups (32
and 64) passed the movie, pause, 30 rewinds, 2,160 refill and 1,800
first-refill cases. Retail movie timing remains open.

#### Device requests during a sound write

The [Linux test](https://github.com/PipeKnight/tourist-trophy/actions/runs/52195886271/job/161406127010)
called the device while a 32-frame write was in progress. The stock
producer updated the time of its latest write before making the samples
available. With the same queue depth as a request immediately before
the write, the device could choose a different speed. At 2,304 queued
frames, for example, it chose 0.933333 instead of 0.2. A 150 ms pause
then cost 3,072 stereo frames. The earlier request had no loss.

Each comparison used 1,296 schedules, two signals, both warm-ups and
three positions for each request. Against the preceding request, the
interrupted write changed 928 results and increased silence in 276
on stock. The respective counts were 1,040 and 100 for `unity`, 1,168
and 216 for `supply`. Moving the timestamp past publication removed
all differences at this point.

The [opposite order](https://github.com/PipeKnight/tourist-trophy/actions/runs/52196626569/job/161408497866)
exposed the reverse problem with that move. Immediately after the ring
advanced, the time could still belong to the previous write. Stock,
`unity` and `supply` lost 67, 16 and 45 previously exact streams.
An experiment associated the pending timestamp with the producer's
starting position. It selected the time according to the observed
ring position, repeating the read only if that position advanced.
All 7,776 comparisons matched the respective uninterrupted order for
queue depth, tempo, consumption, dry events, silence, first PCM mismatch
and final tempo. The tests used deterministic calls within the write.
The [separate device thread](https://github.com/PipeKnight/tourist-trophy/actions/runs/52197153788/job/161410199776)
then repeated the 7,776 comparisons, with a two-second deadline while
the producer was suspended. Every stereo sample in both the mixed and
device recordings matched its control, including restarts and silence.
[Windows x64](https://github.com/PipeKnight/tourist-trophy/actions/runs/52197573500/job/161411555590)
matched all three generated source hashes from Linux and passed the
same 7,776 comparisons using the pinned portable compiler.
[Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52197573500/job/161411555179)
passed the identical source checks and all 7,776 comparisons.

The [concurrent Linux check](https://github.com/PipeKnight/tourist-trophy/actions/runs/52198479502/job/161414498518)
tested the proposed publication change separately on stock and on the
deadline trial. Each passed 12 checks for empty, dropped, accepted and
partial input, including the first audio after flush or rewind. Writes of
1, 32 and 1,024 frames each crossed the ring 16 times. Each of the six runs
played all 2,097,152 input frames. The observed head and timestamp agreed
in 26,096 snapshots on stock and 25,961 on the trial. The concurrent
portion used plain playback to isolate the ring and timestamp.
These checks do not establish how often this happens on a real device
or explain the long retail stalls.

**Stock 5× limit.** [Windows, Linux and Apple Silicon](https://github.com/PipeKnight/tourist-trophy/actions/runs/52199475680)
tested the publication fix separately, leaving the original tempo policy
in place. On each host the old source reproduced 928 changes including
276 increases in silence when the producer stopped just before publishing
the new samples. In uninterrupted order, both versions produced identical
device samples, queue depths, tempos and statistics for the movie, pauses,
30 rewinds and both refill sets (2,160 and 1,800) at each warm-up. All
340 double ring wraps matched. Each host also passed the 12 write and
reset cases and consumed all 2,097,152 frames at each write size.

The [actual patch from `9220804`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52201483464/job/161424048108)
produced the exact source pair tested above, SHA-256
`2ded61f0c20ebffb7d0f2541bb3df374c2c982843a15fdd51ec00d7823d1d19f`.
At a depth of 2,304 frames the original changed tempo from 0.2 to 1.0
on a zero-length write. The patch chose 0.2 in both cases. A separate
Linux test interleaved writes with each load in the device decision.
All 437 reachable schedules passed, including 369 requiring a third
read. Omitting the retry returned position 4,352 for timestamp 1.001
instead of 4,384. Reversing the base and pending-time reads associated
an empty write's 1.002 with position 4,352 instead of 1.000. This test
covers the tempo decision; the subsequent audio pull may see newer input.
The experimental 7× rules are absent from this patch. Retail A/B and
the cause of the Windows pauses remain open.

**Recovery after the earlier splice at 832.** With the measured
1,675-frame PCM delay and full 1,024-frame blocks, the queue after
`b` blocks should be `4736 + 32 * pushes - 1024 * b + 1675` stereo
frames. Count pushes since the last one before the pause. The recorded
depths agree to the displayed 0.1 ms:

| Previous refresh in push log | Pushes | Blocks | Queue (ms) | Adjacent observations since pause start (ms) |
| ---: | ---: | ---: | ---: | ---: |
| 842 | 307 | 11 | 103.6 | 223.837–224.239 |
| 844 | 365 | 13 | 99.6 | 263.742–263.938 |
| 846 | 421 | 15 | 94.2 | 301.519–303.216 |
| 848 | 481 | 17 | 91.6 | 341.862–343.709 |

The first and last changes are separated by an estimated 117.623–119.872 ms.
Six evenly spaced blocks at 48 kHz would take 128 ms. Push timestamps
precede queue reads, and the callback publishes its position after mixing
and copying to the audio taps. These observations cannot distinguish
irregular callback starts from variable processing time. Record callback
entry and both sides of the position store on the same SDL clock. Keep
instrumented measurements separate from the timed acceptance run.

The movie had seven refresh intervals over 100 ms and nine presentation
gaps over 100 ms. At 1441 the emulation interval was 96.71 ms but the
return gap was 115.051 ms. The opposite happened at 1424 (121.29 ms
and 94.448 ms). Keep both tests. At 1357, `wait_sound_ms` and the
last-push interval differ by 0.030 ms because the timestamps bracket
different operations.

At 8337 the long gap separated pushes seven and eight. The queue
fell from 68.2 to 6.7 ms. At 15764 all 30 pushes arrived within
1.236 ms and the long gap followed them. The next picture was late.
The movie had both patterns within one refresh. On this threaded
path `wait_sound_ms` covers pacing, writing the audio dumps and the
menu check. It cannot identify the particular blocking call. Capture
thread waits during the next occurrence before changing the timer.
`routes.py --timed` records slow returns by one-based index under
`slow_returns_ms` in `timing.json`. `audio_gaps` gives the three
intervals above for slow refreshes with both markers. In complete
movie and Motegi boots with one return per picture, it also covers
each slow return and the preceding refresh. With merged SDL flips,
the checker keeps the return indices separate. The continuity limits
still apply.

**Process CPU during the first Motegi pause.** Refresh 8337 reports
5,245.38 ms elapsed and 46.88 ms CPU. The Windows frame logger reads
kernel plus user time for the whole process with `GetProcessTimes`.
Between pushes seven and eight, the first and last thread snapshots
have the same process creation time and the same 30 thread IDs. Their
timestamps span 4,981.3929 ms, starting 173.2899 ms after push seven and
ending 81.4212 ms before push eight.

| Thread ID | CPU ticks at first snapshot | At last snapshot | Increase (ms) |
|---|---:|---:|---:|
| 38856 | 348,437,500 | 348,593,750 | 15.625 |
| 70964 | 2,968,750 | 3,125,000 | 15.625 |
| 67600 | 2,343,750 | 2,500,000 | 15.625 |

The other 27 counters were unchanged, including those of 40724 and
97676. The sum of the three increments rounds to the frame's CPU
reading. Even 38856, sampled as waiting with an unknown reason on all
21 occasions, gained CPU time between observations. These snapshots
cannot establish a single continuous wait. They lack thread names,
thread creation times and collection start times. On a diagnostic
repeat, record thread roles and compare the intervals of individual
calls against the two audio pushes. Count nested waits on the same
thread once and report simultaneous work on other threads separately.

**PAL Motegi queue after each pause.** The log reports 0.43 s at the
5× limit. With 512-frame steps at 48 kHz, only 40 such steps round to
that duration. One model allocates 17 to the first interruption and 23
to the second. It predicts that both interruptions start halfway through
a 1,024-frame request. The device recording confirms this alignment.

The Windows offline check matched SHA-256 for all three PCM streams.
It compared all 15,870 device requests to the mixer output, including
half-block returns, and rejected a one-block displacement at both
restarts. Positions are zero-based stereo frames; the end is exclusive.

| Refresh | Heard start | Heard end | Mixed position | Missing stereo frames | Duration |
|---|---:|---:|---:|---:|---:|
| 8337 | 8,007,168 | 8,249,344 | 8,007,168 | 242,176 | 5,045.333 ms |
| 15764 | 15,393,280 | 15,401,984 | 15,151,104 | 8,704 | 181.333 ms |

Both first requests returned 512 frames. The missing 250,880 frames
account for the entire length difference. This check locates the
silence without determining the onset of stretching or its tempo.
Before 15764, both 8,192 and 65,536 frames gave multiple matches.
Using 262,144 frames on both taps reached the transition into a
constant signal. The last 1,018,663 stereo frames from the chip all
have the same value. They begin at 14,958,841 in `chip.wav`,
14,978,048 in `mixed.wav` and 15,220,224 in `heard.wav`. The onset
distinguishes the four candidate prefixes below. Within that constant
signal, even the fades match with either one-frame displacement.

At 8337, assume a healthy producer and a recent active interval of
34.2 ms. A 34.20 ms refresh at 8287 included 28.096 ms between two
pushes. Its active interval was not logged. Starting with 3,307 stereo
frames after push seven, the model requests tempos 0.884 and 0.333
before hitting 0.2. The residual queue is 320.575 stereo frames.
After 88 new pushes, the next request still uses WSOLA. Modeled request
intervals of 20, 29.6, 20 and 20 ms then give queue readings within
all five observed ranges. Substituting 30 ms for 29.6 misses the last
three ranges. Starting at 3,308 also fits. A full-speed restart inferred
from the first queue change alone needs separate verification.

There is an earlier way to check these starting positions. Between
marker 8287 and the seventh push of 8337 there are 1,477 pushes of 32
stereo frames. The two candidate queues at 8287 are 3,147 and 3,148.
In both cases 46 full device requests at the original rate would leave
exactly the corresponding queue at 8337. A model starting 2.823 ms
after marker 8287 fits the first six observed queue changes with request
intervals of 19.45, 19.4, 31.1, 19.7 and 19.75 ms. The nominal cursor
lags the input by about 347 additional frames before request six. If
the mixer returns to the original samples on that request, there can
still be 47,104 uninterrupted frames on both taps. Compare that whole
segment against source offsets 7,945,877 and 7,945,876. On both
recordings the 47,104 frames before the proposed 21 hops matched
only the former offset in the search interval. They end at 7,992,981,
leaving 3,307 frames. The samples alone cannot distinguish a copy
from an identical WSOLA output.

The switch on request six has a separate timing check. Assume one
immediately published request per queue change and recovery toward
tempo 1 with a 30 ms time constant after the first request. The first
tempo is 0.82541 or 0.82602. It takes 106.589 or 106.484 ms to reach
0.995. Relative to the first change, the fifth occurs within 103.192 ms
and the sixth between 108.999 and 109.755 ms, allowing 1 µs for clock
rounding. Both starting queues therefore predict the same switch.
The three readings before and after the sixth change, including the
last 32-frame push, imply an advance of 1,369.599–1,372.801 frames.
After the switch only 2,987 or 2,988 whole frames fit the readings
62.2, 62.9 and 63.6 ms. These bounds allow a one-frame difference
from the expected continuation. They cannot establish sample identity.

**Sensitivity to the active interval at 8287.** Keep the six example
request times above, the 17 steps at the limit at 8337 and the eight
refill requests through 8345 listed below. Continue at 131.4, 152.2,
182.6, 203.5, 222.7, 242.5, 262.4 and 282.9 ms relative to 871108 s,
using the 40 ms reserve after 8345. Vary only the earlier 34.2 ms
interval. Compare three consecutive queue levels after each of 19
changes through 8351, rounding to single precision before formatting.
Of 100,001 values from 30 to 40 ms at 0.1 µs spacing, these fit all
57 selected readings:

| Queue at 8287 | Matching intervals (ms) | Count | First mismatch one step below / above (line of `pushes.txt`) |
|---:|---:|---:|---:|
| 3,147 | 34.1977–34.2001 | 25 | 258401 / 256851 |
| 3,148 | 34.1990–34.2024 | 35 | 258401 / 258525 |

Both include 34.2 ms. The ranges depend on the assumed request
times. They are **not measurements** of the mixer's active interval.
Even at whole microseconds, some fitting cases change the centre of
the WSOLA search by one sample.

**Comparison with the recordings.** The same ranges held over all
1,988 queue readings (lines 256694–258681). From 8287 through push
seven at 8337, both starting depths fit 1,527 readings. Moving a
request across the marker at 8290 broke the fit. Only a depth of
3,307 at the pause matched the preceding 47,104 stereo frames on
both taps, starting at chip offset 7,945,877. The corresponding depth
at 8287 was 3,147.

Searching the chip stream from a unique 2,048-frame prefix located
84 consecutive windows around the first silence. Each tap matched
86,016 channel values including both fades. The last window before
silence began at 7,995,224. Playback resumed at 7,995,736, leaving
552 source frames at the last push before the pause. A single changed
channel value at restart failed the comparison at each silence.

At exactly 34.2000 ms the model picked 7,995,225 for that last
window, giving 997 channel differences. Moving the fourth request
near 8287 from 782.800 to 782.920 ms relative to 871101 s and using
34.2015 ms matched both taps and all 1,988 readings. On the tested
grid, 34.2013–34.2016 ms worked with that request time; 34.2017 ms
also worked at 782.960 ms. These are possible schedules. The
recordings do not identify the request times or the cause of the
5.236 s interruption.

At 15764, both of these sequences consume 4,403.2 input frames, leaving
370.8 or 371.8 frames from starting queues of 4,774 or 4,775:

| Full-speed requests | Steps at 0.2 | Total output frames before silence | Steps at the limit left elsewhere if 8337 uses 17 |
|---:|---:|---:|---:|
| 2 | 23 | 13,824 | 0 |
| 3 | 13 | 9,728 | 10 |

After two requests the queue still holds 2,726 or 2,727 frames, above
the 2,688 required for the short-pause guard. With a healthy producer,
12 ms active history and no prior stretching, example request times
4, 24 and 44 ms after the last push give the first sequence. At 0.2,
19.5 and 39.6 ms the third request still fits under 40 ms. A fourth at
59.8 ms then starts the second sequence's slowdown. These are modeled
times. The two predictions differ by **4,096 output frames**. With 120
new pushes, a full-speed restart from the final 512 available frames
would give 3,328 queued frames at marker 15768 (69.3 ms) in either case.

Only the second sequence, starting with **4,775** queued frames,
predicts the observed onset. With 19 steps, the preceding 262,144
frames end at chip position 15,122,169. With 27 they end at
15,118,073, inconsistent with both candidate queue levels.
The predicted onset misses by one frame at 4,774 and 19 steps,
and by 4,096 or 4,097 frames with 27 steps.

Across all 515,947 queue readings, the last 27,343 allow just one
starting depth for straight playback: 3,328 frames and 827 whole
advances of 1,024. Including the refill and one request after the
last marker gives 829 requests. Both taps matched all 829, including
the fade. Together with the preceding checks this covers all 31,250
non-missing 512-frame blocks. Under straight playback, the source
ends at 15,975,328, leaving 2,176 frames and a net shift of 24,672.
The constant samples cannot prove this interpretation. The log
allows exactly 200 stretched blocks, including 40 at the limit.

For the sample check, advance the absolute double-precision cursor
and apply `floor` before subtracting the start of the sample buffer.
Shifting the origin to 6,144 frames before the last push first moves
the lower search bound by one frame at capped steps 10, 15 and 20
(counting from zero) in the 23-step model and at 5 and 10 in the
13-step model. This changes the coarse search grid. It does not by
itself establish a different winning window.

**Rejected extension at 8345.** The 17 + 23 allocation uses the entire
recorded 0.43 s at the limit. A possible continuation of the queue
model agrees with the local readings but exceeds this total. Assume
immediate publication, a healthy producer and a 34.2 ms active gap.
Relative to 871108 s on the audio clock, try requests at −36.7, −16.7,
12.9, 32.9, 52.9, 72.9, 92.9 and 112.9 ms. The last three fall between
the last push at 72.847 ms and the marker at 114.541 ms. With either
starting queue, their tempos are about 0.990, 0.808 and 0.200. The
resulting 44.8, 45.5 and 46.1 ms match the marker and the next two
distinct queue levels. The final request adds two more 512-frame steps
at the limit. A total of 42 steps would print **0.45 s**. Ignoring the
overdue push in this model gives 42.6, 43.2 and 43.9 ms instead.

Reject that combination of assumptions. Check the source positions
directly across the two silences and through the recovery, using the
preceding stereo samples and both fades. A match with audio samples
alone cannot determine the exact callback times.

#### Motegi recovery

The next two refreshes also rule out a family of explanations that
avoid the extra two steps at the limit. Keep the 17 + 23 allocation,
the healthy producer, the 34.2 ms history through the requests before
the update at 8345 and the five modeled refill requests above. Use
40 ms after the update, as bounded below. Assume every subsequent
request sees all 30 pushes of its refresh, publishes before the marker
and uses a complete 1,024-frame block. A request using the overdue
guard at these gaps and queue levels would hit the 5× limit, already
fully accounted for. Allow a return to plain playback before 8345.

| Marker | Queue at marker and after 1, 2 pushes (ms) | Queue at marker (stereo frames) |
|---|---|---:|
| 8345 | 44.8, 45.5, 46.1 | 2,149.599–2,151.201 |
| 8346 | 53.3, 53.9, 54.6 | 2,555.999–2,557.601 |
| 8347 | 55.8, 56.4, 57.1 | 2,675.999–2,677.601 |

Intersect each reading ±0.05001 ms after subtracting the new samples.
There are 960 frames between markers. At 8346 and 8347 the queue before
the first request is below 3,518 frames, too small for a return to
normal speed with a 40 ms reserve. Thus `(previous + 960 − current) /
1024` gives the sum of tempos: **0.53906–0.54219** at 8346 and
**0.81874–0.82188** at 8347.

* If 8346 had only one request, its tempo was at most 0.54219. From
  the last push at 871108.120721 s to marker 8347 at 871108.214096 s
  there are at most 93.377 ms including rounding. With 150 ms smoothing,
  even a rise toward 1 would reach only 0.75435. One request at 8347
  cannot suffice. Two or more would consume too much: the first tempo
  is at least 0.53906 and the second at least 0.53374, since it starts
  with at least 2,675.999 + 204.8 frames and the reserve formula is
  `(queue − 1856) / 1920`.
* Thus 8346 needs at least two requests. There is room for only two
  at a minimum tempo of 0.2. Both requested tempos exceed 0.47 before
  smoothing, so the preceding tempo at 8345 must be **≤0.27110**.
  Otherwise even two requests exceed the sum allowed at 8346.
* The last request before 8345 starts with at least 2,149.599 + 204.8
  frames if it ends in WSOLA. A 34.2 ms reserve gives at least
  **0.30360**. Earlier requests since the fifth refill have at least
  as much input until any switch to plain playback, which itself
  restores tempo 1. Starting at 0.97959, smoothing cannot get below
  that lower bound. In particular, returning to plain playback on
  request six and stretching again on seven fits 8345 alone at
  2,637–2,640 frames before request seven, but gives 0.47575–0.47759.

This contradiction depends on the assumptions above. Check which pushes
were visible to the device and when the producer saw the new position.
The archived readings alone cannot distinguish a delayed publication,
a different tempo history or a different allocation of capped samples.

#### Motegi cap accounting

**An earlier change at 932.** In the Windows PAL recording, refresh
932 took 48.03 ms. Its last push preceded the marker by 46.217 ms.
The next two refreshes took 8.44 and 3.33 ms. The queue changed
from 50.7 to 42.9 ms across the first 32-frame write after marker
932 (lines 28689–28690). Even allowing for rounding, a single plain
1,024-frame copy cannot explain this change.

Assume plain playback through marker 932, a healthy producer and a
first request that sees that write. There are then 2,464 frames in
the queue. A 32.170 ms active gap gives an initial tempo of 0.393742.
For example, use requests at 552500, 582300, 602670, 622900, 642300,
661900, 682500 and 701000 µs relative to second 870954. These fit
24 selected readings, three per observed change. In a 1 µs sweep from
32.100 to 32.240 ms, only 32.165–32.180 ms fit these readings for
this schedule. Moving just the second request by −100 or +90 µs
stays within its observation interval and breaks three readings.

The queue alone cannot determine how much audio was played. Adding
a request at 693000 µs also fits all 24 readings. The two schedules
use 14 or 16 stretched steps, with five or six distinct sequences of
search centres across the interval above. At marker 941, queues of
3,353 or 3,354 frames imply a final window starting at 891,943 or
891,942 and a plain copy from 892,455 or 892,454. The first schedule
predicts a shift of 473 or 474 stereo frames. The second predicts
1,497 or 1,498. After that copy, 725 more full requests predict
3,289 or 3,290 frames before the pause at 1715.

All 283 readings around the change allowed both schedules. Comparing
the recorded audio removed that ambiguity between the two examples.
The eight-request case with 3,354 frames queued matched both taps
across all five search grids. The last window started at 891,942,
then all 726 plain blocks matched the chip stream from 892,454 up to
1,635,878 (exclusive). Shifting the first plain block by one frame
either way failed. The net shift was 474 frames, leaving 3,290 queued
before 1715. Every nine-request grid instead resumed at 893,478.
The 865 preceding and 725 subsequent whole requests agree with the
queue readings. The request times remain examples.

Two shorter gaps **without underruns** may account for eight of the
ten outstanding steps in the 13-step model at 15764. Each push row
reports the queue **before** its 32 input frames. Subtract the queue
after the gap from the preceding reading plus 32 frames. Intersect
three consecutive readings on each side, allowing 0.05001 ms for
rounding. The resulting consumption agrees with whole 1,024-frame
requests at full speed followed by two requests at 0.2:

| Refresh | Pushes bracketing the gap | Elapsed (ms) | Input consumed (stereo frames) | Model |
|---|---|---:|---:|---:|
| 1715 | 8 → 9 | 65.135 | 1,431.999–1,435.201 | 1,024 + 409.6 |
| 9687 | 19 → 20 | 75.051 | 2,455.999–2,459.201 | 2,048 + 409.6 |

Assume a healthy producer, a previous active interval of at most
20 ms and plain playback before each gap. For 1715, try device
requests at 17.484, 37.484 and 57.484 ms after push eight and the next
request 30.3 ms later, after 53 more pushes. For 9687, use 6.794,
26.794, 46.794 and 66.794 ms after push 19, followed by another
request 19 ms later, after 41 more pushes. Use a 40 ms reserve after
the long refresh. These are example schedules, not recorded times.

The switch to a 40 ms reserve at the update for each of these
refreshes follows from the trace. Both gaps are below the 250 ms
cutoff and occur after the first push has cleared the preceding
wait. Thus the active interval already includes at least 65.134 or
75.050 ms. The last pushes were 70.844 and 80.527 ms after the
preceding marker. Both exceed the maximum two-period deadline of
40.4 ms, so the frame timer reset. Only 0.131 and 0.068 ms elapsed
from those last pushes to their markers.

The first example matched all 61 readings from lines 52936–52996
of `pushes.txt` with either 3,289 or 3,290 queued frames. The second
matched all 49 readings on lines 300080–300128 with 4,348 frames.
Starting at 4,347 predicted 64.0 and 66.0 ms where the log shows 64.1
and 66.1. Increasing only the recovery interval by 0.75 ms broke
both matches. The comparison rounds to single precision before
formatting to one decimal place, as `PushLog` does.

Holding the number of pushes fixed, varying the time since the
last capped request in 1 µs steps gave the following ranges for the
first recovery request. Each range admits **two** integer positions
for the centre of the search for its second 512-frame window. Both
positions were checked against the samples.

| Refresh | Starting queue (frames) | Interval matching the readings (ms) | Possible `floor(nom_)` at the second step |
|---|---:|---:|---:|
| 1715 | 3,289 | 29.953–30.371 | 1,637,478 or 1,637,479 |
| 1715 | 3,290 | 30.189–30.608 | 1,637,477 or 1,637,478 |
| 9687 | 4,348 | 18.912–19.443 | 9,290,914 or 9,290,915 |

**Return to normal speed after the shorter pauses.** Seven recovery
requests with two stretched steps each fit 21 selected readings per
pause. In these examples the eighth request crosses 0.995. The
mixer then copies from the end of the last selected window. Subtract
1,024 frames for that copy and 512 for the preceding window from
the input position implied by the next queue reading:

| Pause | First plain copy during refresh | Queue after copy | Predicted start of last stretched window in chip audio |
|---|---:|---:|---:|
| 1715 | 1724 | 4,331 or 4,332 | 1,642,645 or 1,642,644 |
| 9687 | 9696 | 3,206 or 3,207 | 9,296,122 or 9,296,121 |

These are stereo frame offsets. The corresponding search centres
in the examples were 1,642,567 and 9,295,918. The same schedules also
fit eight additional readings after 1715 and nine after 9687,
including the last push before each predicted change. Moving only the second
request by ±0.75 ms with unchanged push counts broke 18 of 21
readings in each case.

The full comparison on December 27 covered 309 readings at 1715
(lines 52936–53244) and 273 at 9687 (300080–300352). At 1715, a
starting queue of 3,289 placed the device one frame off the block
boundary. With 3,290, the last window started at 1,642,645. At 9687
it started at 9,296,121. Both taps matched the stretched windows and
the next 1,024 plain stereo frames from 1,643,157 and 9,296,633
respectively. Shifting either copy by one frame in either direction
failed. Of the examples tested, only final queues of 4,331 and 3,207
fit both the recordings and the readings. The callback times remain
modeled.

Together with the 8345 continuation above, the candidate counts at
1715, 8337, 8345, 9687 and 15764 are **4 + 17 + 2 + 4 + 13 = 40**.
That gives 20,480 frames, or 0.427 s, consistent with the logged
0.43 s. Substituting 23 at the last gap gives 0.53 s.

An independent search with the 34.2015 ms example at 8337 recovered
the windows without supplying their offsets. It matched 61, 464
and 49 queue readings around 1715, 8337–8351 and 9687 respectively,
and 8,192, 54,272 and 10,240 channel values per tap. Single-value
mutations failed. Both endpoints in each recovery interval passed
the queue test; moving 1 µs outside either endpoint failed. The
3,289-frame case displaced the device boundary by one stereo frame.
At 8337, starting with 3,308 instead of 3,307 gave 1,023 differences
on the first step. At 15764 only 4,775 and three plain requests
matched the long prefix and the remaining 13 capped steps. This
accounts for the entire counter under one schedule. The constant
tail and the unknown callback times still preclude a unique solution.

There is a separate prediction for the end of the race. If the
device returned to plain playback at 15768 and stayed there, the
queue readings of 69.3, 70.0 and 70.7 ms place the first completed
request at input position 15,127,456. The last three pushes show
86.0, 86.7 and 87.3 ms. Under the same assumption this gives 4,224
frames after the last push and 3,200 at the final marker (66.7 ms).
That is 827 more requests. Only one further 1,024-frame request
fits the 332.82 s consumed in the log. Including the first request,
829 blocks predict a restart at stereo frame 15,151,104 in `mixed.wav`
and 15,401,984 in `heard.wav`. Check these positions independently
of the assumed request times. The 2.13 s reported as stretched
also constrains the whole run to 200 steps of 512 frames, including
the 40 at the limit. A step can select its natural continuation and
leave the samples unchanged.

When checking this prediction, allow two device requests between
queue readings. At refreshes 2874, 3165, 6833, 7175, 10464, 15044
and 16517 the queue fell by 42.0 ms from the last push to the marker.
Including the 32 frames added by that push gives 2,048 input frames
within the rounding tolerance. Under plain playback this requires
two requests, even in the 21.952 ms interval at 15044. Conversely,
the 35.833 ms interval at 15201 fits only one. Elapsed time alone
cannot identify the request count.

**When did WebGPU return?** The three Windows traces use different
origins for SDL time and `steady_clock`. For these complete, threaded
WebGPU runs the last push and the previous frame counter precede the
post. `gs::post_present()` allows two outstanding messages. Acquiring
the next surface drains the preceding asynchronous submit. Thus return
`f` must have happened by the end of the post at `f+3`, where available.
Intersect these bounds on the clock offset across the run. Bound each
frame counter between its marker and the next push or marker, propagate
the frame durations in both directions allowing 5.001 µs of rounding
per interval, then subtract the lower bound on `wait_sound_ms` from
the latest frame counter to bound the end of the post. Allow another
microsecond for each comparison with a rounded marker.

The offset intervals were 23.275 ms wide for the PAL movie, 9.591 ms
for PAL Motegi and 22.727 ms for the US movie (21,694 returns total).
Conservative bounds below assume the same Windows counter rate and the
verified five PAL or six US blank refreshes. Negative means the call
returned before the marker. These are host API times, not scan-out times.

| Refresh | WebGPU return minus audio marker (ms) |
| --- | ---: |
| PAL movie 763 | −30.042 to −6.765 |
| PAL movie 832 | −47.512 to −24.235 |
| PAL movie 1546 | −223.890 to −200.613 |
| PAL Motegi 8337 | +0.660 to +10.254 |
| PAL Motegi 15764 | −336.700 to −327.107 |
| US movie 2211 | +0.749 to +23.479 |

**Windows default submit path.** A tighter check is possible for
all three recordings. Their startup logs list the Windows runner and all
`PS2_` settings. There was no `PS2_GPU_SUBMIT_THREAD` override. The
Windows default in `gpu.cpp` is zero, so the WebGPU call returned
inside `on_present()` before `gs.cpp` incremented `g_presented`. The
emulation thread could finish posting `f+2` only after return `f`.
The more conservative `f+3` bounds above also cover a separate submit
thread.

Applying `f+2` to all 21,694 returns narrows the three offset
intervals to 7.831309 ms (PAL movie), 0.437800 ms (Motegi) and
12.872020 ms (US movie). The following bounds round outwards.

| Refresh | WebGPU return minus audio marker (ms), default Windows path |
|---|---:|
| PAL movie 763 | −30.042 to −22.208 |
| PAL movie 832 | −47.512 to −39.678 |
| PAL movie 1546 | −223.890 to −216.056 |
| PAL Motegi 8337 | +0.660 to +1.101 |
| PAL Motegi 15764 | −336.700 to −336.260 |
| US movie 2211 | +0.749 to +13.624 |

Two observations suffice to bound the clock offset to a 1.1159 ms
interval. Return 15764 followed the last audio push of that refresh;
return 8345 preceded marker 8347. Allowing 1 µs at each boundary, an
assumed limit of one outstanding post conflicts with those readings
by at least 50.041 ms. For each post below, subtract its duration
(allowing 5.001 µs of rounding) from its marker to bound the latest
possible start. Compare that with the earliest possible return of the
picture two refreshes earlier.

| Refresh | Time inside `post_present()` (ms) | Earlier picture | Minimum time in the post before that return (ms) |
| ---: | ---: | ---: | ---: |
| 8344 | 22.20 | 8342 | 21.684 |
| 8345 | 41.58 | 8343 | 41.090 |
| 8346 | 42.16 | 8344 | 41.713 |
| 8347 | 44.71 | 8345 | 44.267 |

These four posts took 150.65 ms of 176.25 ms across the four refreshes.
The full trace bounds the overlap with outstanding returns to at
least 148.754 ms, up from 146.042 ms using only the two observations.
This slowdown followed the 5,236.104 ms gap between pushes at 8337.
Picture 8336 had returned at least 17.060 ms before push seven.
Picture 8337 returned at least 3.059 ms after push eight. Both pushes
precede the post of 8337. Waiting for the previous presentation to
return cannot explain that gap.

The same ordering holds during the other two long pauses between
pushes within a refresh. Using the full trace:

| Refresh | Previous return before the gap, at least (ms) | Current return after the gap, at least (ms) | Return interval (ms) | Independent `DwmFlush()` completed inside the gap (ms) |
|---|---:|---:|---:|---:|
| 1715 | 20.862 | 1.580 | 88.0172 | 4.198 / 7.258 |
| 9687 | 17.790 | 1.767 | 95.0491 | 2.959 / 5.961 |

Both probes succeeded. This rules out a continuous compositor stop
covering either entire pause. Neither probe identifies where the
emulation thread spent the time.

The SPU2 writes each 32-frame batch to `chip.wav` before calling
the host audio sink. Push eight brought the total to 7,996,320
stereo frames, 28,320 past the previous 48,000-frame header update.
The next periodic header update was still 19,680 frames away.
The ordinary write and other work between pushes were not timed.
At 15764 the picture had already
returned at least 336.260 ms before the audio marker. The post timings
measure elapsed time and include possible scheduling delays. They do
not isolate time executing GPU commands.

**Which Motegi refreshes reset the clock?** The PAL run used the frame
timer with no audio pacing override, Quick load or device restart. Use
19,799–20,200 µs per period including tick truncation. The previous
target cannot exceed the previous audio marker. A normal step advances
one period and a reset advances at least two, setting the target to the
decision time. Allow 1 µs when subtracting two rounded audio times.

* At 8337, the last push was already over five seconds past the previous
  marker, forcing a reset. From the last push at 871107.918339 s to
  marker 8338 at 871107.938180 s there are only 19,841 µs. Subtract
  one minimum period: the reset happened **within 43 µs of the last
  push**. At least 2,133 µs remained before marker 8337. The pacing
  code skipped `wait_until()` on this refresh. The earlier 5,236.104 ms
  gap was over before the clock decision.
* No further reset fits through 8344. Even the earliest possible second
  reset by 8344 would put that target at least 10,112 µs past its
  marker. The 22.20 ms post at 8344 still left the timer on its original
  sequence. At 8345, 8346 and 8347 the post ended at least **47.806,
  48.333 and 51.100 ms** after the preceding marker. All three exceed
  two maximum periods, so each reset the clock. For each lower bound
  take the later of last push plus `wait_window_ms` and marker minus
  `wait_sound_ms`, allowing 6 µs for the duration and 1 µs for the
  timestamp difference.
* Those three intervals are also lower bounds on the mixer's active
  time between successive `frame()` calls. The preceding `note_wait()`
  ended before the preceding marker, and no push interval in these
  refreshes reached the 250 ms exclusion. The history term in the tempo
  calculation therefore reached its 40 ms clamp at the update for 8345.
  A callback before that update could still see the older value.
* At 15764 the branch remains ambiguous. An ordinary target was due
  by marker 15763 plus 20.2 ms, at most **18.174 ms** past the last
  push. Marker 15764 would then be at least 319.202 ms late. Even if
  15764 reset, marker 15766 at 871256.952161 s bounds the target two
  minimum periods earlier; marker 15764 at 871256.930033 s still trails
  it by at least **17.469 ms**. Timer oversleep, late execution and
  audio dump work are not separated by this bound.

At 1546 the last push was already 116.522 ms after marker 1545.
Even two maximum PAL periods take only 40.4 ms. The previous target
had been reached before marker 1545, so the clock path would set a
new target of `now` without calling `wait_until()`. The last push
could bring the queue to at most 47.217 ms, well below the 270 ms
ceiling if the published cursor did not move backwards. At least
223.978 ms elapsed between the end of the post and the marker. This
leaves the thread's scheduling, audio processing and diagnostic I/O
open. The recorded `wait_sound_ms` alone cannot distinguish them.

Marker 1548 occurred only 27.333 ms after marker 1546. Subtracting
two minimum periods and allowing 1 µs of rounding puts the reset at
1546 **at least 12.264 ms before its marker**. A model placing the
whole pause before the call to `frame()` conflicts with this bound.
Without a second reset, the last push at 1547 must precede the target
at 1546 plus two maximum periods. This would put the reset at 1546
between 191.705 and 212.368 ms after its last push. If 1547 also
reset, the 1546 target preceded its marker by at least 32.063 ms.
In that case the reset at 1547 occurred within 61 µs of its last
push: marker 1548 followed that push by 19.859 ms. The bounds allow
both branches and do not locate `note_wait()`.

On the next diagnostic run, record the producer and audio thread IDs
and compare them with the host sample collection intervals. Bracket
`WaitForSingleObject` separately from arming the timer and yielding.
Record the requested delay, return status, timeouts and total elapsed
time, which can include descheduling. Compare the queue reads and the
steered period of each refresh with the callback position stores in
order. A callback can publish between the timestamp and the queue read.
Keep the measured wait separate from time spent on audio taps, WAV
header updates and the remaining work before the marker. Time the
periodic header updates inside each write, excluding file open and
close. Check each update against the 48,000-frame threshold and count
its time only once in the active interval.

**Limits of the Windows thread samples.** The US upgrade retry recorded
707 thread rows in 37 collections across four game processes. Within a
process, successive collection end times were 831.682–3,568.073 ms
apart. A subsecond pause can fall entirely between them. The wait reason
counter was nonzero for all 16 Ready rows and 14 of 18 Running rows.
Use it only for Waiting rows, with the right process and thread IDs and
the whole collection interval inside the delay. The older trace lacks
collection start times. A reader check excluded its unbounded sample
and separated two contained, three boundary and three unrelated samples
in a synthetic interval. The next instrumented build also records the
producer's own CPU cycle counter around the post, pacing and audio dump
operations. These counts can help distinguish work from a long pause.
They do not identify a Windows wait reason or measure elapsed time.

On UHD 770 DX12, Laguna passed four virtual pressure transitions,
36 checkpoints, 18 direct pictures and 432,000 stereo frames. Standard
Immediate/Fifo ran at 48.92/49.00 FPS (540 returns each); SDL at
59.93/59.88 (538/537). Worst frame 44.52 ms, gap 44.030 ms and
no audio loss. Standard stretched nine seconds to about eleven.
Outside the timed matrix, two concurrent `DwmFlush()` calls stalled
for 18,402.863 and 18,341.434 ms after the direct run's last frame.
UHD 770 DX12 Tsukuba reached 5090 with 101 captures and matched
16 direct images and all 768,000 stereo frames. Standard Immediate/Fifo
ran at 44.18/44.09 FPS, 800 returns each, with 16 seconds stretched
to 18.03/18.09. SDL ran at 49.93/48.17 FPS, 797 returns each.
Worst frame 87.89 ms, worst gap 89.227 ms and no audio loss.
All eight UHD runs exceeded 40 FPS. Only SDL approached the original rate.

### Windows process exit

I matched 12 capture directories from the same `95a38f4` session to
process IDs, creation times, thread samples and the host clock. Every run
reached its frame limit. `routes.py` waits for the process to exit before
`probe.verify()` reads and hashes the pictures. The first column of times
includes both shutdown and verification. The second gives the last time
the sampler still saw a thread, relative to the final write to `boot.log`.
The third is the span of consecutive samples at the end that reported
only one thread, always the same ID within each run.

| Headless capture | Log to checksum file (s) | Last thread seen (s) | One thread reported (s) | Ready samples |
| --- | ---: | ---: | ---: | ---: |
| RTX Vulkan US quick load | 21.664 | 21.447 | 21.259 | 75/76 |
| RTX Vulkan PAL quick load | 56.180 | 55.821 | 55.443 | 199/200 |
| RTX Vulkan PAL Tsukuba | 40.313 | 38.829 | 38.559 | 147/148 |
| RTX Vulkan PAL direct | 57.986 | 57.829 | 57.643 | 220/221 |
| RTX Vulkan PAL replay | 132.974 | 132.518 | 132.134 | 459/459 |
| UHD DX12 US direct | 373.400 | 372.537 | 231.077 | 790/791 |
| UHD DX12 PAL Tsukuba | 46.431 | 46.068 | 15.307 | 55/57 |
| UHD DX12 PAL direct | 92.917 | 92.354 | 58.469 | 217/217 |

The file times use the Windows wall clock. During the last row it jumped
forward 1.166 s, confirmed by two Kernel-General time changes. I removed
both steps before aligning file times with the median wall-clock offset
per process. Thread spans use the performance counter directly. Sampling
can miss a thread that exits during enumeration. Exact exit times were
unavailable. The gap from the last thread sample to checksum creation was
0.158–1.484 s across all eight headless runs. In four windowed captures
(both saves, US rewind and US Laguna), the whole interval from the log
to checksum creation was 0.598–2.622 s.

In all eight headless runs the last thread had appeared before the final
log write and differed from the thread with the most CPU time. Together
the final spans covered 609.891 s. The reported threads gained just
640.625 ms of CPU time. Of 2,162 Ready samples, 1,006 were at priority 1
on UHD and 1,084 at priority 7 on RTX. On the US direct run the two
independent compositor probes completed 2,129 and 2,126 calls during
the 231.077 s span, with maxima of 27.814 and 41.544 ms. Both earlier
18 s stalls ended before this span. The PAL direct run also had a
17.539 s compositor stall after the last log write.

In all eight headless runs the first thread listed was also the busiest.
Its last observation preceded the final thread sample by 21.584–261.174 s.
For each span with a single reported thread, I counted consecutive host
samples with both timestamps inside the span. Across 913 such pairs the
runner's read and write byte counters never advanced. CPU time increased
in 17 pairs and the page fault count in five. The host timestamps precede
the process queries. These readings cannot rule out a blocked operation.
Available memory during those samples was 1,025–7,014 MiB. Keep these
results separate from the repeat with at least 12 GiB free.

The sampler can miss a thread during enumeration. The two-thread
fixture verified process and thread lifetime matching on Windows. The
main thread and process exit intervals overlapped; the observer could
only establish that the worker exited first. For the repeat, retain
handles for the process and each observed thread. Match names by process
and thread ID plus both creation times. Check when Windows signals each
handle, especially `ps2 emulation` and `ps2 live-vu`. Count a delay after
a thread exits only when a later observation still finds the process
active. Keep the final card flush and VU drain intact.

### Windows US and development packages

**Windows and Linux `99b1466` and `60aed52`.** Four files per build
passed SHA-256 and provenance checks against [51982530510](https://github.com/PipeKnight/tourist-trophy/actions/runs/51982530510)
and [51985017755](https://github.com/PipeKnight/tourist-trophy/actions/runs/51985017755)
respectively. Both EXEs, both Easy Setup copies, both AppImages and
both extracted AppRun scripts identified both retail discs. The two
Windows and two Linux disc tools each passed nine fixture checks per
region. The Windows icons, ZIP profiles, Linux PNGs and `.DirIcon`
links matched. Each AppImage's support directory matched its tarball.
All 242 runtime inputs matched `419b494`. Of the six bundled Python
tools only `desktop.py` changed in `60aed52`. These checks exclude macOS.

**Hosted checks, reviewed December 27.** Both runs finished on the
first attempt. The macOS 26 jobs [160722083134](https://github.com/PipeKnight/tourist-trophy/actions/runs/51982530510/job/160722083134)
and [160729986548](https://github.com/PipeKnight/tourist-trophy/actions/runs/51985017755/job/160729986548)
verified arm64, mounted the DMG read-only, compared its app with the
ZIP, checked both signatures and tested both entry points with synthetic
inputs. Each platform's attestation step succeeded. Both `verify-packages`
jobs passed the six checksums and the comparisons of the profiles,
icons, executable formats and embedded runtime inputs. Retail disc
preparation and gameplay on Apple Silicon remain untested.

**Independent download on December 27.** Two fresh Linux jobs checked out
the original commits and downloaded the original archives. The jobs for
[`99b1466`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52087071555/job/161056877165)
and [`60aed52`](https://github.com/PipeKnight/tourist-trophy/actions/runs/52087071555/job/161056877485)
each matched three pinned archive digests and six package checksums.
Both ZIP profiles, icons and all 242 embedded runtime inputs matched
within each build. `gh attestation verify` required the original commit,
the public `main` ref and the hosted `host-tools.yml` signer. All six
subjects per job resolved to the expected original run. The independent
Windows review subsequently verified Apple archives `17931943053` and
`17931442278`, both DMG/ZIP pairs and their four attestations against
the original runs. Both complete local sets matched their ZIP profiles
and 242 shared runtime files.

**Windows USA `95a38f4`, RTX 4070 621.47 Vulkan, 1×, 1280×720.**
The installed runner (`b635174c…`) matched the neutral control after
both startup load and F8: 8/8 pictures and 96,000 stereo frames each.
Laguna reached 4590 with four virtual trigger transitions. The reload
matched all 36 checkpoints, 18 direct-sampling images and 432,000
stereo frames. All four timed passes and the movie had zero underruns,
drops and frames over 50 ms. Median host CPU was 35.03%, minimum
available memory 3,983 MiB. The movie matched 36 PCM anchors, drift
range 16.400 ms. The same anchors against absolute audio markers gave
16.385 ms, within the 16.667 ms limit by 0.282 ms.

The US movie log reports 0.62 s of stretching. All 2,147 output blocks
(2,198,528 stereo frames) matched both the start of the chip recording
and the device tap byte for byte. The chip recording continued another
2,624 stereo frames. From 2160 to 2220 the frame clock advanced
1,016.070 ms while both audio taps advanced exactly 48,000 frames.
Refresh 2211 took 33.24 ms, including 26.690 ms between SPU2 pushes
19 and 20. The corresponding presentation gap was 47.893 ms.

The last push was at least 33.204 ms after marker 2210, allowing 1 µs
for timestamp rounding. Just before that push the queue read 56.0 ms.
Adding 32 stereo frames and allowing 0.051 ms for queue rounding gives
an upper bound of 33.087 ms for two steered periods, assuming no
backwards jump in the published audio position. Since `wait_until()`
cannot finish before the previous deadline, this implies the clock
restarted at 2211. The old trace lacks the actual decision ticks.
Keep this case separate from the sample shift at PAL 832.

The US queue nevertheless shows short changes of nominal read position.
I grouped the readings after marker 2214 by cursor advance and intersected
their rounding intervals. Under the 1,024-frame block model, 29 positions
in eight groups fell off the plain-copy grid, from block 1721 to 1799.
They account for 0.619 s at 48 kHz, consistent with the reported 0.62 s.
The largest estimated lag was 240.8–242.4 stereo frames at block 1764.
WSOLA can still select the natural continuation in that range. The
nominal lag did not translate into a shift of the recorded PCM.

As a cross-check, assume a healthy producer, no overdue push and one
shared maximum active gap. For each of the eight onsets, infer the
tempo from the first block's lag and enumerate possible queue depths
in 32-frame steps. The historical limiter then gives a common gap of
33.2565–33.2645 ms. Seven onsets use the full input available at the
first changed reading. Block 1760 requires 3,232 frames, one push
less than the 3,264 available at that reading. The interval between
markers 2210 and 2211 is at most 33.243 ms including rounding. The
model therefore needs at least 13.5 µs of active time from the previous
`frame()` to marker 2210 after subtracting the wait. The trace lacks
the exact wait and device callback times, so this remains a possible
explanation. The observed PCM match is independent of these assumptions.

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
The independent reload retains the original limit.
Simulating the measured Laguna duration and a 2,100 s Motegi run
failed on `99b1466` and passed with the change. The PAL control
uses 2,760 s after a 1,020 s first track. A separate injected timeout
kept the partial log and reported the retry command.
An independent recovery on the original `b607a75` package used RTX
4070 Vulkan, retained the incomplete cache in a separate directory,
prepared both tracks and reloaded all 75 programs without a card.
All five protected hashes survived. This verifies recovery on another
API; it does not exercise the extended software timeout.
Under heavier load the first track itself timed out at 1,800 s.
Eleven successful batches totalled 69 programs, the last at 1,733.9 s.
No card or receipt appeared. The next change grants the same process
one extra 1,800 s only when a completed batch was reported in the
last ten minutes. Tests reject stale, missing and incomplete messages
and check that the extended wait also terminates.
An accelerated Windows check used a real child process and the captured
log. The same process could finish in the second interval, a second
timeout reported 3,600 s, and a log with all timestamps changed to
100 s stopped at the first deadline. A separate retail test was
interrupted at 1,624.91 s, before the extension could be exercised.
On the next retail run, record the process ID, elapsed time, latest
completed batch and program count at each return from the wait. Count
an extension only if the first wait expired and the same process then
finished. A completion before the deadline leaves this check open.

**A second launch during preparation.** On Windows, `60aed52` gives
the second launcher 1,800 seconds to acquire `setup.lock`. The first
launcher holds it across the build, both routes, the reload and any
subsequent play. The separate tool installer mutex has already been
released by then. The measured 1,204-second Laguna run and 1,800-second
Motegi timeout together exceed the old lock deadline. No second process
was recorded in that run.

The development launcher checks for changes to the size or modification
time of `warm.log`, `motegi.log` and `reload.log` in setup slots. If a
log was created or changed during the wait, it allows up to another
hour at each deadline, with a three-hour total limit. An unchanged cache
or a player session log alone cannot extend the wait. Only the operating
system granting the lock lets a second process enter setup.

On hosted Windows, the [comparison](https://github.com/PipeKnight/tourist-trophy/actions/runs/52082394415/job/161041993112)
used the source of `desktop.py` from both commits. Only the waiter's
clock advanced artificially. For the same 1,204 + 2,100 second schedule,
`60aed52` timed out at 1,800 s and `6cbf91b` acquired the lock at 3,305 s.
Updating `play.log` alone timed out at 1,800 s. One setup update followed
by no progress timed out at 5,400 s. Continuous updates timed out at
10,800 s. Interrupting the owner after a setup update allowed entry at
1,801 s. A fresh acquisition succeeded after every owner exited. The
test did not compile a game or measure a real 55-minute wait.

**Interrupted PAL preparation on Windows, `b607a75`.** The previous US
installation remained in the same profile. All 310 files matched the
unchanged receipt, including the runner, four DLLs, 12 VU libraries and
289 generated files (79,181,899 bytes).
The two cards, bindings and mod matched the original test fixtures. The
PAL translator reported 288 units and 132,335 dispatch entries. I hashed
all 290 generated files on disk (79,371,545 bytes). Every file matched
both its translation manifest and the `95a38f4` PAL receipt. The US files
also matched their corresponding `95a38f4` hashes. Both copies of the PAL
executable matched the translation input.
The first track completed batches of 2, 4 and 24 vector programs. The
interrupted fourth build left two empty temporary object files. There
was no PAL ready marker, player session or card in the build directory.
The remaining check is recovery in this same slot: compare the archived
cache with the 13 original files, require a fresh 68+8 build and a
76-program reload, then start USA/PAL/USA/PAL with the original cards.

**Matching the three setup logs.** Three US installations on Windows
(`f04b0f3`, `b607a75`, `95a38f4`) had identical route, frame, cycle,
program and library counts. An independent comparison of their logs found
27 combinations with matching counts. Only three shared the same cache
path across Laguna, Motegi and reload. The installation checker now
compares the temporary game and quick-save directories and the worker's
cache path across all three boots. It also checks static EE execution,
completion of queued VU work and explicit CPU rendering on reload.
The Python checks on the saved logs are pending.

The first-track timeout, setup verification and installation checker
now share the parser for completed batches. Earlier verification
accepted `error` in the duration field. A warm process must report
one complete cache load with the expected file and program counts.
It must precede the worker announcement and the first completed batch.
When the worker announces its output directory it must match the path
in the load report. The checker rejects directories and non-hexadecimal
library prefixes, following the backend's cache discovery rules.
In 12 saved Windows setup logs (two regions on `f04b0f3` and `95a38f4`),
all eight warm loads preceded the worker announcement. All reported
paths matched the installation slot, including the four cold starts.

An independent scan of 43 saved setup logs found 189 completed batch
reports. All matched the new format, including the duration field.
The saved `95a38f4` Windows logs contain these counts:

| Region | First track | Motegi additions | Independent reload |
| --- | ---: | ---: | ---: |
| US | 69 in 9 batches | 6 in 3 batches | 75 from 12 files |
| PAL | 68 in 8 batches | 8 in 3 batches | 76 from 11 files |

These are observations from existing logs. The revised Python checks
and a real run across the first deadline are still pending.

**Direct launches before and after repair.** The previous installation
check inspected both player logs after repair and accepted any positive
number of loaded vector programs. Repair can change the number of
library files. The checker now verifies each launch before changing its
cache, using the same game directory, regional card, quick-save path,
cache path and full program count checks as the upgrade and two-disc
tests. Each successful direct launch must add exactly one session.
Preparation and refusal to start with damaged files must add none.
Keep checking sound after both launches so a device interruption on the
first start still leaves evidence of the repair.

On 27 December an independent PowerShell check compared the first 12
lines of each of 32 Windows logs with four installations on disk. All
32 matched the expected game directory, card, quick-save directory,
program and library counts, and cache path. All 96 substitutions of
another slot failed. Counts alone would have accepted 18 substitutions:
both US installations loaded 75 programs from 12 files. This comparison
covered launch configuration only. The first US upgrade attempt still
has one recorded underrun.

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

**December 29, v1.0.0.** The [Developer Hub card](https://recomplauncher.com/dev?view=game&game=tourist-trophy)
showed “Download matches”, “Live now” on Windows, Linux and macOS and
**4 of 4**: Easy Setup, Straight to Game, Game Settings and Cloud Saves.
No feature was missing. The scan summary was Clean. The Windows ZIP
had two minor flags out of 74; the two Linux files and the macOS ZIP
each had zero. I checked the existing listing without reinstalling
through the client or transferring any cloud saves. The four-feature
score does not establish a numeric score on the former six-feature scale.

**December 26, v0.1.1.** The [Developer Hub card](https://recomplauncher.com/dev?view=game&game=tourist-trophy)
showed Live on Windows, Linux and macOS, download matches, and **3 of 4
Launcher Features**: Easy Setup, Game Settings and Cloud Saves.
Straight to Game was missing. The submission was approved. The file
list marked two minor flags on the Windows ZIP (2/74) and 0/74 on both
Linux files and the macOS ZIP. The Hub accepted this release.

SDK → Check My Release read v0.1.1 and returned “Looks good.”

Separately, on `b607a75`, `95a38f4`, `419b494` and `5458df5` the parser extracted from each
Windows EXE processed all 4,320 combinations of the ZIP's seven settings
and two regions. The test inspected the runner command and environment,
including card and quick directories, FFB off and static EE. It stubbed
setup and the game process. It does not test the launcher client or
cloud synchronization.

The new schema asks what Play opens after setup. Windows only displays
the picker with zero arguments. The Mac executable forwards the full
argument list to AppRun, where the pickers also require zero arguments.
The v1.0.0 profile added `start.opens: "game"` alongside the existing
`--direct` command. The rest of the profile matches the v0.1.1 ZIP.
Local validation against the December 26 schema passed. Straight to
Game appeared on the live v1.0.0 card.

**December 28, v0.1.1.** The current [launcher guide](https://github.com/elripalda/RecompLauncher/blob/0ed72bb1827c3217542b5a9f3fdb5f2317ded29a/docs/DEVELOPERS.md#L38-L48)
calls all four rows supplied by the release “Full Support”. The guide
does not give a conversion to the old six-feature score. The desktop
catalog audit found `TouristTrophy.app` in both program lists and the
same four save selectors in the published and development manifests.
On Windows, temporary Windows, Linux and Mac folder layouts selected
both regional cards, `keys.ini` and `wheel.ini`. All nine source and
destination combinations preserved the sample file hashes. Cache,
log, ISO, backup and temporary files stayed out. This checks paths
and local copies only. The observed score for v0.1.1 was 3/4.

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

Comparing the rebuilt cards page by page found differences in only
three files and one directory entry. The main replay occupies pages
3040–3053. Page 3056 reports the size of `icon0.ico` (11,210 bytes
for the port, 11,174 for PCSX2); the icon data differ on 3063–3079.
The 320-byte `thumbnail` also differs on 3080. `icon.sys` is identical.
I verified the main file's directory entry on page 3038 and followed
the allocation table on both cards. Both chains run from cluster 1479
through 1485, ending there. All 14 pages per card passed ECC, including
the 256 padding bytes on the last page. For each card the checker
rejected 112 single-bit changes in memory, one in the data and one in
the parity bytes of each 128-byte section.

For the next check I computed two additional card digests, exchanging
only those 14 pages with their spare bytes. An independent pass in
16-page blocks produced the same two digests. Both differ from the
originals and from one another. The profile, garage, directory entries,
icon and thumbnail stay with the receiving card. No original was
modified. These are fixture checks only.

Use the two existing Linux traces as controls. Group reads of the
changed pages by refresh, separating the first preview from the final
confirmation at 2940. For each crossed case compare the menu through
2880, motion from 3480, the image at 4200 and the full chip audio with
both controls. If both crossed cases fail, file consistency or a
dependency on both files remains possible. The Play result alone does
not identify the cause of the original rejection.

Optional high scales, additional field of view,
lighting, temporal reconstruction and physical effects require separate
evidence. Do not mix capture runs with real-time benchmarks. Keep local
game data, generated source, logs, images, states and cards out of Git.
