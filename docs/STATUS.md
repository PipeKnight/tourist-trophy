# Tourist Trophy — development status

## 2027-01-01 · Version 1.1.0

Released as [v1.1.0](https://github.com/PipeKnight/tourist-trophy/releases/tag/v1.1.0), built from `62ea1ea`. **The engine is now [ps2nr](https://github.com/PipeKnight/ps2nr)**, pinned in [ps2nr_sdk.py](../tools/ps2nr_sdk.py). The patches in `patches/order.txt` belong to 1.0.2 and are no longer applied; the
game's own changes are in ps2nr's profile for it.

**Compared with 1.0.2** on Linux with an NVIDIA card, the same saved moment and the same button presses in both:

| | Result |
|---|---|
| Processor time a picture, Laguna Seca, 1x, two slow cores | 39.1 to 34.8 ms |
| The same with eight slow cores, 1x and 2x | 42.0 to 37.4 ms and 51.3 to 45.8 ms |
| Slowest 5 % of the pictures | 5 to 6 % less time, but 5 % more at 1x with eight cores (one round) |
| Picture | 1 to 2 % darker because the texture filter is the console's; 0.07 to 0.20 % of the pixels clearly differ, at edges |
| Sound | echo about half as loud (1.0.2 read its volume wrongly), less above 6 kHz because of the sound chip's four-point filter, no clipped values instead of 616 in a replay |
| Whole race in Motegi, 18,840 pictures | race time 2:42.877 in both, 84 of 84 pictures the same apart from the filter |
| Memory card, replays | read by each version from the other. Loading a replay takes 0.13 s longer |
| Quick saves | those of 1.0.1 load. 1.0.2 refuses the new ones |

**Setup.** It prepares 227 vector programs on each disc, 1.0.2 had 216. In Laguna Seca, Tsukuba and Motegi, 6,000 and 9,000 pictures, none was missing.
That count covers vector unit 1, which prepares the picture. Programs of unit 0 were not counted, in 1.0.2 either.

**A setup that gave up for nothing.** Under Wine the setup with the European disc ended after 98 minutes with "Incomplete vector cache". All libraries were there, but one
work folder whose library was finished could not be deleted in time. The check took every such folder for an unfinished batch, in 1.0.2 as well. Now only a folder without its
library counts ([probe.py](../tools/probe.py)); the corrected check accepts what that run left behind.

**A setup that gave up while it was moving.** On a very busy computer the setup under Wine ended with "Setup made no progress for 60 minutes" at picture 5,800 of 6,900 of the race in Motegi. It counted the log, the compiler's
output and the vector programs as progress, but not the pictures; once all programs are there, a race writes nothing else. 1.0.2 has the same limit. A stopped setup keeps the compiled game, but plays both races again, so a
computer that is too slow would have failed every time. Now every new picture counts ([desktop.py](../tools/desktop.py), `test_pictures_count_as_progress`).

**Results of the finished files** (built from `62ea1ea`, signed, checked on 1 January 2027). All checksums are right. Against the signed files of `af642ba` only `desktop.py` with that correction is different, apart from time stamps
and the signature of the Mac app. The updates below ran with `af642ba`.

| | American disc | European disc |
|---|---|---|
| Linux package over a 1.0.2 installation, setup on a busy computer | passed, 6,530 s | passed, 6,511 s |
| Files of the player before and after | 31, unchanged, with 15 memory cards | 17, unchanged, with 8 memory cards |
| F8 loads a quick save of an older version; F1 with Display settings, Sound, Sticks and triggers | passed | passed |
| Two drives of 6,000 and 9,000 pictures | 227 programs, none missing | 227 programs, none missing |
| Windows setup under Wine: the game compiled by the `af642ba` program, both races and all vector programs by the corrected setup in the same folder | passed, 9,389 s for the second part | passed, 9,839 s for the second part |
| `TouristTrophy.exe` under Wine: second setup, start of the game, a disc of another game is refused | passed | passed |

The two drives were repeated after the release. In the first ones the game had stayed at its question about a memory card, which I saw only from pictures: at least three of the four never reached a race. The repeated ones take the
setup's own way without a card. Their pictures show races in Laguna Seca, Tsukuba and, with both discs, Motegi, without a call of a missing vector program.

16:9 in F1 was tried with `eb2501b`, whose game code is the same: it switches at once, is saved and is still there after a restart. The start program was started on Windows 11 in nine ways, without a game. With output handles that
are broken on purpose, `--prepare` fails there; I know of no program that starts it like that.

**Checked at `eb2501b`**, before both corrections of the setup: the whole setup on Linux with the American disc and two drives after it, the update in the folder of a 1.0.2 installation with
an old quick save, and 47 pictures and the sound of a race, bit for bit as with the engine commit before.

## 2026-12-30 · Version 1.0.2

**Published on 31 December 2026** as [v1.0.2](https://github.com/PipeKnight/tourist-trophy/releases/tag/v1.0.2), built from `0afcd58`. The checksums of the published files are those of the
tested ones.

**16:9 in one step.** `--widescreen`, or the new launcher setting "Picture format", makes the game itself draw 16:9, with more to see on both sides. Until now the option only
stretched the picture, and the game's own option was shown squeezed at 4:3. [picture_format.py](../tools/picture_format.py) changes the game's code during the setup so that it
reads its picture format from a copy, and [picture-format.patch](../patches/picture-format.patch) fills that copy before every picture. The option in the game and the memory card
stay as they are. Without `--widescreen` the window follows the game's option. In a time trial the pictures equal those with 16:9 set in the game (45 of 45), also on another
bike with mirrors (53 of 53). Without the option they equal those of 1.0.1 on both discs. Two players and the menus have only been looked at.

A race sets up its view when it begins, but lays out its display at every picture. A 4:3 race from an older quick save, loaded with `--widescreen`, therefore lost the edges of its
display. A loaded race now keeps the format it was saved in until the player is back in a menu, on both discs. The word that tells menus from races was found by
comparing the memory of eight menus and eight races.

**No vector programs compiled during play.** The setup played two races and compiled the 75 (American) or 76 (European) programs that they start.
Other tracks, cameras and pages start more, and each was interpreted until the compiler had finished. The setup now finds every place in the game's vector code where a program can
start ([vectors.py](../tools/vectors.py), the method of my Kaido Racer port) and compiles all of them, 216 on each disc. None had to be compiled in 18 drives and menu tours
afterwards. This takes several minutes more. On a computer without a usable graphics card the hidden races draw only every 500th picture
([test-skip-draw.patch](../patches/test-skip-draw.patch), from my Wangan Midnight port).
With the ps2nr engine the setup has 227 programs on each disc: its races start 86 instead of 75, and 141 more come from the vector code as before. Why there are eleven
more was not looked into. In long drives of Laguna Seca, Motegi and Tsukuba with finished setups none was missing.

**Faster first start.** [programs-later.patch](../patches/programs-later.patch) prepares only the graphics programs of the chosen resolution before the first picture; the others follow while the game runs.
With an empty cache of the graphics driver, picture 120 is reached after 12 to 13 seconds instead of 29 to 34 (three starts each by turns, Linux, NVIDIA, a busy server).

**A second start is refused.** The start program holds the setup's lock while the game runs. A second start waited for it without a word, on Windows for up to 30 minutes. It now ends at
once with "The game is already running. Close it before you start it again." During a setup it waits and says so. As in my Enthusia and TOCA ports.

**The setup shows how far it is, and leaves nothing behind.** Every long step reports its progress to the launcher: the download of the build tools on Windows, the translator, the
compiler, the hidden races, the vector programs and the check of the disc image. [together.py](../tools/together.py) (from my WRC and Battle Gear 3 ports) and the Windows EXE end the
compilers and the hidden game when the setup is closed. An editor that was opened from the game stays open after the game ends. `tests/test_windows_end.py` checks this on Windows with made-up programs.

**The first setup on Windows works with an EXE from the browser.** Windows marks files that a browser saved, and .NET refuses to load a marked file by its path. Since 0.1.1 the setup
script loads its check of the build tools out of the EXE, so with such an EXE it stopped with "An attempt was made to load an assembly from a network location". The EXE is now read as bytes.
Unpacked tools are moved into place with up to ten seconds of patience for a virus scanner. Both as in my WRC: Rally Evolved port. `tests/test_marked_exe.py` marks the compiled start program and
starts it on Windows, with made-up tools; the packaging job installs the real build tools with a marked copy of the finished EXE.

**The setup works in folders with letters like Ł and И.** Python read and printed in the old code page of Windows, while the translator names its files in UTF-8. So some letters in the path of
the data folder, such as a user's name, stopped the setup. All parts of the setup now use UTF-8, as in my Rumble Racing port, where a package test on Windows failed without this and passes with it.
The package test here, `tests/WindowsSetup.py`, now also works in such a folder. A finished setup is not built anew because of this.

**One whole setup** with the American disc, over an installation of 1.0.1, on a busy server and without the graphics card. Its start program was ended by force twice, while compiling and
in the first hidden race: four seconds later nothing was running any more, and the next start went on from there. The longest silence was 90 seconds, among the vector programs. Card, keys and
quick saves did not change. Beside the running game a second start and a second setup were refused in under two seconds, also after the start program alone had been ended; once the game was closed, the next
start had its card. The setup of an earlier build with the same vector programs ran with both discs. `check_runtime.py` passes with the package. This setup still counted 209 vector programs in its progress
instead of 141, because it included those of the hidden races; that is corrected and was checked with the test program of `check_runtime.py` only.

**The finished files** (0afcd58, 30 December 2026) were checked on a shared and busy server. Checksums and contents are right: against the packages checked the day before (b09cb72) only `desktop.py` and
`build.py`, the rebuilt start programs and the disc tool of Windows differ. Over 1.0.1 the setup passes with both discs and leaves the 32 (American) and 16 (European) player files unchanged; the American one was
stopped by a time limit among the vector programs, and a second run finished it without compiling the game anew, this time without the graphics card. Both installations then ran 600 pictures. The Windows EXE under Wine, with the code page 1252 and its output in a
pipe, set the American disc up in a folder named "José Ł Ж" in 27 minutes and ran 300 pictures from there, in both cases without a graphics card.

With the packages of b09cb72 on the graphics card: the starts of a race in Laguna Seca (5,460 frames) and Tsukuba (5,100) give the 91 and 85 pictures, the whole sound and the cycle counts of 1.0.1.
`check_resume_input.py` has the same pictures and sound after loading and after F8, with 216 programs loaded. Quick saves of an earlier version load with F8. Each of the 23 launcher choices was started once with the American
disc. The window was 1280x720 with 16:9 set, changed from 960x720 to 1280x720 when the option in the game was changed, and stayed 960x720 otherwise. These were not repeated for 0afcd58, because the sources of the game are the same in both packages.

Not tried: a real setup on a Windows PC or a Mac, RecompLauncher itself, the window following the game's own option on a real screen.

## 2026-12-29 · Version 1.0.1

**The game did not start on Windows: "[WinError 50] The request is not supported".** RecompLauncher starts the finished game with `--direct`. The EXE then closes
its own empty console, but the number of that console's input stayed behind and went on to Python, which copies the input for every program whose output it redirects.
Now the EXE hands on an empty input, and every start in the tools names one as well. The fix comes from my Kaido Battle 2 port. `tests/test_stale_input.py` checks the
tools. On Windows 11, without game data, the old EXE failed when its own input was unusable (error 6), and the new one starts. RecompLauncher itself was not run.

**No sound driver.** When SDL finds no usable sound driver, for example with an `SDL_AUDIODRIVER` it does not know, 1.0.0 does not start.
[sound-driver.patch](../patches/sound-driver.patch) comes unchanged from my Battle Gear 3 port, [silent-clock.patch](../patches/silent-clock.patch) from Rumble Racing. The game now starts
without sound and says so in the log, and a wait that ended a little early no longer makes the clock run fast without a sound device.
`ps2startsdltest` and `ps2frameclocktest` check both without a disc. With both discs 1.0.0 ends at once with such a driver, and this version, started beside it, opens its
window and shows the opening; it closes normally.

**The published 1.0.1** (c35aabf, 29 December 2026) went through its check on a shared and busy server. Both Linux files hold the same, and so do both Windows packages. Over a finished 1.0.0 the setup passes
with both discs and leaves the 31 (American) and 13 (European) player files unchanged; an older quick save loads with F8. The starts of a race in Laguna Seca (5,460 frames)
and Tsukuba (5,100) give the 91 and 85 pictures, the whole sound and the cycle counts of the finished 1.0.0. `check_resume_input.py` has the same pictures and sound after
loading and after F8. Each of the 23 launcher choices was started once with the American disc. Under Wine the Windows EXE knew the American disc, refused another game and
began to compile; I stopped it there. The runtime check and the start without a sound driver passed with a build of the same code. Left out: a change of scale during play,
because the changed line acts only with Direct3D 12 and FXC. Not tried: a real Windows PC and a Mac with a disc, RecompLauncher itself.

**Starts that stay at about one picture a second.** Seen on Linux with an NVIDIA card that other programs use as well. The card's memory
that the processor writes to directly can become very slow for one whole run: 87 % of the time went into the one copy of `ps2 submit`.
In 16 starts each, side by side, 0.1.1 and 1.0.0 were caught by it once each. [host-uploads.patch](../patches/host-uploads.patch) comes
unchanged from my Battle Gear 3 port. It times the uploads and changes over to ordinary memory when they lose too much time. It acts on
Linux with Vulkan only. The opening of the game draws the same 30 of 30 pictures at 1x and at 2x without the patch, with it, and with
slow uploads and slow textures imitated (`PS2_TEST_SLOW_UPLOADS=200`, `PS2_TEST_SLOW_TEXTURES=1`). `ps2uploadtest` checks the rule for
the change without a disc.

Then the real fault, on the busy test computer: 1.0.0, this build and this build with the change switched off, started at the same time, 1,800
frames from power-on, five rounds. 1.0.0 was caught once: 7 of 15 pictures in 110 seconds, while the other two finished in 24. This build was
caught once as well: "2 uploads in a row lost 539 ms, the last one with 0.92 MB in 433 ms". It changed over and finished together with the others.
In two longer rounds before that 1.0.0 crawled both times, with 5 pictures against 27 to 29 in 400 seconds, and this build did not have to change over.

**One crash that I cannot explain.** `check_runtime.py` ended once with a crash inside the NVIDIA driver, after its test program of two frames had
finished. The last drawing program was still being compiled then. It did not come back in 156 more starts, with the change and without it. The check
now waits for that program (`PS2_GS_WAIT_MIP=1`) and passes. The game window ends in another way, without the driver's clean-up.

**Recorded cycle counts.** With the exact arithmetic of 1.0.0 the race recordings end 378 (Laguna Seca) and 771 cycles (Tsukuba) later
than before. Sound and pictures after loading and after F8 match those of the run without loading. `check_race_audio.py` and
`check_resume_input.py` have the new counts.

## 2026-12-27 · Version 1.0.0

**A computer without a usable graphics card.** [no-software-card.patch](../patches/no-software-card.patch) comes unchanged
from my Wangan Midnight port. The runner passes over a graphics card that only exists in software (Microsoft Basic Render
Driver, lavapipe), draws with the processor and says so over the picture for 12 seconds. A player of another of my ports had
such a computer, and the runner crashed inside that driver. `PS2_GPU_SOFTWARE_ADAPTER=1` allows such a driver for tests.

**Full screen on X11 without a window manager.** [fullscreen-guard.patch](../patches/fullscreen-guard.patch) comes from my Enthusia
port. On a bare X server SDL reports the size of the display while the window keeps its own: on a 1600x1200 screen the window stayed at
960x720 and most of the picture was cut off. With the patch the window is 1600x1200 and the picture is whole. Under openbox both fill the
screen. `ps2fullscreentest` checks this without the game. Simulated screens only, not SteamOS in Gaming Mode.

**The hint "F1: menu and quit".** [start-hint.patch](../patches/start-hint.patch) comes from my WRC: Rally Evolved port.
It stands over the picture for five seconds, once per start, and waits while another note is up. `PS2_START_HINT=0` leaves
it out. `ps2padtest` checks when it appears.

**No empty console window.** With `--direct` and a console that no other program uses, the Windows EXE lets go of the console,
starts Python without a window and passes output and exit code on. The method comes from my Wangan Midnight port.

**The engine sound.** The game's sound driver switches voices on, reads the levels of all voices six samples later and reports
them to the game. A voice that has started and reads level 0 has ended for the game: it gives the voice up and starts the sound
again. The runtime computes 32 samples at a time, so a voice switched on inside such a batch still answered 0, and every
second refresh the same sounds began anew. Voices that had been given up played on.
[spu2-start-level.patch](../patches/spu2-start-level.patch) computes the level at the time of the read.
On the same US license ride, from frame 2600 to 4000, I counted 15,447 voice starts on 0.1.1 and 42 with the change.
The first second included 746 starts on 0.1.1 and 30 with the change. In each remaining one-second interval
the corrected build started at most three voices. `ps2soundstarttest`
plays the game's part without a disc. To look for this in another game, run a race with `PS2_TRACE_KON=1` and count the
`[kon] ... on` lines per second.

**The crash in the License School.** The game keeps a demonstration ride for each license test on the disc, scrambled with a cipher
that uses floating point: every byte needs the last bit of a product and a quotient, and each result feeds the next one. The
runtime rounded quotients to nearest and knew only one case in which the console's multiplier falls short. In the file of the
third American novice test (7,960 bytes) 54 results were off, and everything after the first of them was garbage. The game
computes a checksum afterwards but ignores it, takes the length of the ride from the garbage and copies up to 4 GB over its
memory, until another thread stumbles. [ee-last-bits.patch](../patches/ee-last-bits.patch) follows the console's multiplier and
divider digit by digit. The checksum in the file is right with it, and the test opens. `ps2floattest` checks the last bits without
a disc. It has to be exact everywhere: with the old rounding outside the cipher the demonstration ride of the third test takes
another course. A quotient takes about 147 ns instead of 18 on a slow core, but a ride has only about 850 divisions per picture,
0.3 % of the time of the game's thread. The behaviour of the hardware is a finding of
TellowKrinkle and others for PCSX2.

The fingerprint of `ps2spu2mixrandomtest` changed from `64EFDF5544AA83C0` to `F81CFEAD8F640EF9`, because the program also reads the
levels in the middle of a batch. With these reads left out of the fingerprint, the sound chip gives `908748B4800E27E8` with and without the
patch: 120 random set-ups, 1,873,728 samples.

With the ps2nr engine the fingerprint is `A261C4D570719CC8`. Its reverb has another filter and another way through the mixer, and since ps2nr
960eee8 a loud reverb keeps its sign where it wrapped around before. Undoing only that line gives `DCBFFF28DB87C1E7`, the value before it.

The arithmetic was tested with all 120 demonstration rides on the two discs (80 American, 40 European), 1,051,980 products and quotients
that feed one another. Each file holds a checksum: all 120 are right, and none is with the runtime's old rounding.

**Where these two corrections come from.** Both patches were written anew on 28 December 2026. The earlier versions, still in the
history as `spu2-fresh-level.patch` and `ee-float-bits.patch`, followed GPL sources: the arithmetic followed the code of PCSX2, the sound
level a correction in ps2-native-recomp from after its change to the GPL. They were never part of a release. The new arithmetic was written from
a description of the behaviour. The new sound level rests on my own measurements and on ps2-native-recomp
[`de44c37`](https://github.com/exoteric33/ps2-native-recomp/commit/de44c37bf00121d02d042b7f55510b292801ccb5) (MIT): the chip starts a
voice within one sample. AI sessions that had not been shown the earlier versions wrote both.

**The game data on the disc image.** Setup compares `TT.VOL` with the known sum of each edition, shows its
progress and warns if the contents differ. A readable replacement volume is allowed. As in `tt-disc`, a missing,
empty or truncated volume prevents setup. The comparison is cached separately for each region by image path,
size, modification time and expected sum. The session log says whether the comparison matched, differed or is pending.

**Setup without a fixed time limit.** A preparation run ends early only after an hour without a new log line, compiler output
or vector program.


## 2026-12-23 · European desktop edition (development)

SCES-53372 v1.00 runs at 50 Hz with 640×512 raw frames at 1×. It has a
first-boot language selection and a different track order. The installer
prepares Tsukuba and Motegi in a temporary directory without a card. Select a language
in your own profile on first launch. The US and European editions share
key bindings and wheel calibration, but use separate cards and quick saves.

Use the European runner, disc and game directory with `tools/routes.py`.
These routes are for disposable test profiles:

* `--desktop --route create --every 180 --frames 5400`: English, rider
  name and height, format, save. `--route reload --card PATH` starts a
  new process using a copy. For a paced opening movie use `--timed
  --frames 2300` on reload, then `tools/check_movie.py OUTPUT`.
* `--desktop --route tsukuba --save 4290 --every 120 --capture-audio`:
  no card, Arcade 1-on-1, Honda FTR '05, throttle, collision and recovery.
  Supply the resulting `checkpoint.state` and a copy of the prepared
  cache to `tools/check_timing.py --input tsukuba` or `tools/check_video.py`.
  The US pressure and steering recordings are for Laguna at 4050 only.
  To exercise the virtual controller on Tsukuba, use `--resume STATE`
  with `--wheel` or `--triggers` through frame 4830, or `--classic`
  through 5340. Use `--every 30` to see the rider, speed and timer.
* `--desktop --route save-replay --card PATH --capture-audio` starts from
  the initial PAL profile and saves a two-lap Motegi race. Use the resulting
  `qa.ps2` with `--route play-replay --card PATH --every 120 --capture-audio`.
  The PAL test ride is 2:44.888, 22 KB. For the reference profile use
  1× DX12 to capture the race, 1× Vulkan for playback, then run
  `tools/check_motegi.py RACE --captures --playback PLAYBACK`. For a
  separate paced window run replace `--capture-audio` with `--timed` on
  the race and `--captures` with `--warm` on the check.
* `--desktop --route music --card PATH` selects the second library entry
  and checks Play and Stop with the regional audio clock.

## 2026-12-23 · Desktop release v0.1.0

The desktop target uses `ps2-native-recomp` at
`157e1781de61c1b338986a8f6350024838c048f1` plus [the patch stack](../patches/order.txt).
The reference below uses a different translator and renderer. Game code,
test profiles and checkpoints stay local. See [acceptance](ACCEPTANCE.md)
for the exact builds, tests and pending launcher review.

**Build and dispatch.** The desktop scanner adds 91 entries after the initial
1,131,326-instruction pass. The second pass covers 1,132,682 instructions,
14,933 functions and 132,084 distinct labels in 287 units, including Options at
`0x00202FB0`. No rejected seeds or explicit unsupported-instruction stops.
The development runner built with the reference scanner's 992 seeds has
15,771 functions and the same set of labels. Do not equate code coverage
with complete gameplay. `PS2_EE_LIVE=0` throughout. New VU programs can run in
the interpreter while the compiler works. Warm-up now waits for pending batches
and checks for compiler failure. One 22-program batch took 122.6 seconds,
exceeding the old fixed 90-second limit.

**Matched Windows/Linux software GS.** Windows LLVM-MinGW 23.1.1 and Ubuntu
24.04 WSL2 Clang 18.1.3. All 10 [boot samples](../tests/desktop-boot-ntsc.sha256)
agree through frame 600 (2,949,146,740 cycles). With the same frame-4050
Laguna Seca state and virtual triggers, both reached 4590 (22,560,841,697
cycles); all [18 race captures](../tests/desktop-laguna-ntsc.sha256) agreed.
Both produced 540 pictures in 540 refreshes. Dummy SDL video/audio and CPU GS
are correctness controls: 9 seconds of guest sound took 199.90 s on Windows
and 246.67 s on Linux under load, with 174 and 178 underruns respectively.
Only the first three desktop boot captures match the old headless backend.

**Tsukuba hang.** An interrupt wakeup can be pending when the lock owner
masks interrupts again before the scheduler runs. Preempting the owner in
that interval leaked its masked COP0 Status into the sound worker. Thread 9
repeated GetThreadId from `0x004FA714` with return address `0x004A4E20`
and starved thread 10. Defer asynchronous scheduling until interrupts
are enabled; explicit blocking syscalls and idle service still run.

Reproduce on Windows Vulkan with the first saved card, `--route tsukuba
--save 12000 --frames 12300 --every 300`, then `--route idle --resume
CHECKPOINT --card CARD --frames 13320 --every 60 --save 13260
--press 12960:start:12 --press 13140:cross:12`. Both restored runs loaded
82 VU programs from the same 17 libraries. The first two samples agree.

| From frame 12000 | Before | With interrupt fix |
| --- | --- | --- |
| Observed race | Frozen at 2:17.450, ignored Start | Paused at 2:31.000, continued to 2:33.483 |
| Status at 13260 | `70000C01` | `70010C01` |
| Threads at 13320 | 9 running, 10 ready | Both asleep awaiting wakeup |
| DMA starts on channels 0 / 1 / 2 | 5,100 / 151 / 9,362 | 44,880 / 1,320 / 77,203 |
| Raster dispatches | 32,767 | 283,068 |
| Cycles at frame limit | 65,470,566,148 | 65,470,524,873 |

Both reached the host frame limit without dispatch misses. `verify_race_progress`
rejects the old sequence (identical frames 12180–12780) and passes the corrected
one. The automatic screen check supplements visual timer and input inspection.
An independent boot of the fixed build with `--route tsukuba --every 180
--frames 18000` passed the same progress test: 100 captures, 17,994 pictures,
88,473,660,873 cycles and a running clock at 3:54.983. The bike stayed
parked after braking; the opponent continued around the course.

**Card progression.** Create the profile with `tools/routes.py RUNNER ISO GAME
--desktop --route create --frames 4500`. Windows Vulkan showed Save successful;
6,185 page reads, 5,600 page writes, 423 erases. A separate boot of a copy
read 391 pages without changing the card. `--route braking --card INITIAL`
reproduces the inputs for Novice N-1 on the Yamaha Grand Majesty 250.
The staged run stopped in the target area at 28.032 seconds (gold: 28.270).
Returning to TT World wrote 694 pages and erased 53 blocks. The backup matched
the initial profile. Cold boot of the new card on Windows and Linux read 391
pages with zero writes or erases. The gold trophy is visible at frame 2640.
The test's initial Best field reads 0:00.000. Opening Rankings after the
cold load shows first place, 0:28.032 and gold. `--route rankings --card GOLD
--every 60` verified this in a single process starting at boot (4,620 frames,
22,708,306,573 cycles, 391 page reads, zero writes and erases). The saved card remained
byte-identical. The Windows package also reproduced the complete license
route from boot (9,120 frames, 44,826,779,600 cycles) and reloaded the new
card in a separate process. The initial card and backup matched.

**Two-lap race and replay.** `--route motegi --card INITIAL --every 120`
finished Twin Ring Motegi Super Speedway from boot on the Windows package
runner: Yamaha TW225E '05 won in 2:33.401; Honda FTR '05 was second by
9.529 s (1:22.243 + 1:20.687 = 2:42.930). FINISH at frame 14280,
Results at 14520, automatic replay by 15480. The run ended at frame 16200
with 79,626,322,428 cycles and 16,194 pictures. Resuming at 15000 and
selecting Save Replay wrote 1,526 pages and erased 133 blocks. The backup
matched the original. Replay Theater shows Single Race, the track, bike,
2:42.930 and 22 KB. Selecting the movie and then Play showed both riders
in motion and multiple camera changes. `--route play-replay --card REPLAY`
starts from boot. On both Windows Vulkan and Linux CPU GS the same 23 KB
recording from the packaged Windows runner yielded 435 reads, no writes or
erases, 5,214 pictures and 25,657,393,046 cycles at frame 5220. All 43 pairs
of images were compared. The largest mean absolute error in any RGB channel
was 0.096 levels at frame 3840. Both playback sequences passed the motion
check from frame 3480. Both copies of the input card were unchanged.

An independent Windows `--route save-replay --card INITIAL` ran from power-on
through both laps and the save confirmation without loading a state. 18,840
frames, 92,602,467,789 cycles, 18,834 pictures, 731 page reads, 1,526 writes
and 133 erases. The backup matched the input. A new process showed the 23 KB
Single Race entry at 2:42.930 and played it through frame 5220. The card
before and after playback had SHA-256
`8cce610e84cf0813d38f50d7ff13b850d81a1e96ff4c062860ea18bfae5f2625`.
Playback of an imported PCSX2 2.8.2 recording failed. The error dialog
animates its OK button and scrolls the footer, so changing frame hashes alone
passed it incorrectly. `verify_replay` now also requires two substantial
scene changes in the central band after Play. It rejected the error and
accepted both Windows runs and the Linux playback above. See the [cross-load
tests](ACCEPTANCE.md#replay-interoperability) before transferring a card.

On Windows `46e9672`, a full repeat with `--capture-audio --every 120`
matched all 157 race/save and 43 playback captures, as well as both cycle
counts. The eight files in the two card directories were identical to the
earlier run. The new card passed the filesystem and ECC checks (3,104
written pages). Its backup matched the original, and reopening the 2:42.930
replay left the new card unchanged. Guest PCM matched across the first
17 seconds of the two boots. One-second samples of the ride, automatic
replay and reloaded replay had distinct stereo channels (RMS 2,592–9,111).

**Photo Mode.** In a separate staged run, Best Shot Photo produced twelve
thumbnails. Saving the front view of the Honda to slot 1 showed Save successful
and wrote 1,606 pages with 138 erases. Photo Lab initially opens **Film**;
select **Photo** to see the 52 KB Motegi picture and Preview to view it
full-screen. The preview matched the rider and framing of the source.
First entry into TT World can autosave after leaving License School. Both
the initial photo save and that autosave retained exact pre-write backups.
The packaged Windows runner's `--route photo-lab --card PHOTO` reproduced
the preview from power-on in 6,720 frames (33,030,242,133 cycles, 907 reads,
694 writes and 53 erases). The final image matched the staged preview byte
for byte. The saved picture is compressed: the upper 390 lines differed
from the original shot by 2.126 / 1.908 / 3.403 levels on average.

The full `--route save-photo --card INITIAL --every 180` Windows run
completed the two laps and saved the picture without a state restore:
25,620 frames, 125,927,610,760 cycles, 25,559 new pictures, 909 reads,
1,606 writes and 138 erases. `mcformat.py check` found no ECC errors.
The new card's SHA-256 was
`5b4d70c51833adcf23c765501efee6053ffef8534de8d60bb6b2afc302c7164c`.
A separate Photo Lab boot read 909 pages and autosaved (694 writes, 53
erases), with the same hash on its pre-write backup. The upper 390 lines
of the restored preview at frame 6720 differed from the original frame
23040 by 2.137 / 1.923 / 3.449 RGB levels on average.

**Sound.** Windows Vulkan, `--route music --card INITIAL --every 120`:
selected Discommunication / Sun Paulo, Play at 3240, Stop at 4140.
4,560 frames, 22,413,347,102 cycles, 38 captures, 391 card reads and
no writes. The player indicator changed to green during playback.
`verify_music` measured 12 s of distinct stereo channels (one-second
RMS 5,422–6,548) with quiet windows before and after. Guest PCM from
3120 through 4440 matched a separate state restore byte for byte.

For `tools/check_race_audio.py COAST THROTTLE BRAKE PAUSE`, use four
`tools/routes.py` outputs, each `--desktop --route idle --resume LAGUNA4050
--frames 4590 --every 60 --capture-audio --window`. Use no input, then `--press
4100:cross:480`, then `--press 4100:square:480`, then `--press 4100:start:12
--press 4220:down:12 --press 4340:up:12 --press 4460:cross:12`.
All four matched before input. On the local Windows package `73b83609…`
the acceleration tone rose from 83 to 93 Hz, dropped at the 4→5 shift
and rose to 99 Hz. The brake run stopped and held a 63 Hz idle tone.
During pause, Exit and Continue produced nearly identical navigation
sounds two seconds apart (RMS difference 1.88 PCM levels). The timer
held at 0:03.650 and advanced again after Continue. These check game
audio content separately from device pacing.

The ps2nr v13 checks read each window's `pushes.txt` alongside `chip.wav`.
Use `--release 0.1` or `--release 1.0` on the analysis commands only for archived 60 Hz runs.
The v13 race and paused-device checks require independent cycle and audio
references before they can qualify a retail build. For Music Theater, use
`--desktop --route music` with a disposable copy of a formatted card. The
route opens a window to record the SPU2 events and checks 12 consecutive
seconds from the measured end of field 3360.

The v13 setup, 600-refresh card boot, Quick and released-throttle
checks use `tools/retail_clocks.py`. Its reference table is empty until
two independent retail captures agree for each disc, route and frame
limit. A missing reference fails with the observed cycle count. The same
file lists the counts of the released versions with the old engine. For
upgrades, name the version of the earlier package with `--previous-build`:
`0.1`, `1.0` (the default), `ps2nr`, or `ps2nr-shared` for the earlier
`48a3b99` migration build, which used v13 clocks and the public save
directories.

To collect the initial stops, add `--observe-clocks` to `check_install.py`
or `check_resume_input.py`. The installer records warm-up, Motegi, the
preparation of the other tracks' programs, CPU reload and card boot
twice each, including repair. Before repair overwrites
the setup logs, the installer checks the SDK revision. It keeps both sets of raw setup logs, receipts,
launcher digests and observations in `initial-setup` and `repaired-setup`
under the private QA directory. The input check records
the four final ride stops. Each line contains a digest of the decoded log
with normalized line endings. A complete, consistent collection exits
with code 3 and leaves the reference table untouched. Retain the logs,
package digest and disc revision privately and compare an independent run
before adding a reference. Run again without the flag for acceptance.
During observation, each route must compile at least one new VU program.
Motegi must load the complete first batch, the preparation of the other
tracks both routes' combined total and the CPU reload every program.
The evidence records the compiled and loaded counts per route.
Repair must reproduce the same coverage, and the direct and resume tests
must load that total. The normal checks still enforce the reference counts.

**Challenge Mode.** From TT World after N-1, Right opens Challenge Mode.
After accepting the explanation, Down → Honda → FTR '05 → Tricolore
opened Autumn Ring Mini (three laps, Yamaha TW225E '05 opponent).
From the start menu at 11520, press Cross at 11640, accelerate at
11940 for 145 frames and ride off the track. FAIL and the replay appeared.
Cross at 12360 selected Retry. Square at 12540 for 300 frames stopped the
Honda, Start at 13020 paused at 0:08.449, Cross at 13260 resumed, and
Cross at 13440 for 600 frames accelerated back to 33 mph before another
fall. Windows Vulkan reached 14220, 69,894,314,017 cycles. This checks
the failure, retry and pause paths; no motorcycle unlock tested.

**Other routes.** Down opens Practice and its circuit list,
Down then Right opens Photo Mode. A fresh card showed empty photo and replay
lists. Additional routes reached Options, Music Theater (20 tracks), the
N-1 demonstration and the Laguna Seca Time Trial.
`--route motegi-cameras --card INITIAL --every 120` ran the Motegi Time
Trial for 7,620 frames (37,453,876,024 cycles, 391 card reads and no writes).
Select cycled through chase, handlebars and road views. The clock started
after the line and advanced from 0:00.663 at frame 6240 to 0:20.663 at 7440.
The stand, chain-link fence, distant hills and rider shadow are visible.
Repeating from 4620 at 2× produced 3,000 new pictures in 3,000 refreshes
and identical final cycles. On 25 paired captures (4680–7560, step 120)
the largest per-channel mean error after downsampling was 5.539 at 6840.
At 5280 and 7200 both scales show the road through the tinted windscreen,
the same fence geometry and hill outlines. These views do not establish
working rear-view reflections.

**Looking back.** Windows Vulkan from Laguna 4050, `--route idle --frames
4590 --every 30 --press 4100:select:12 --press 4200:circle:270`. The
handlebars gave way to a full rear view by 4230. The bridge receded and
the control tower entered at left, then the handlebars and forward road
returned by 4500. At both 1× and 2×: 540 pictures, 22,560,841,697 cycles,
18 paired captures, worst channel mean difference 4.877. No in-mirror
view was visible from the FTR riding position.

**Suzuki RG 250 Gamma '83.** Windows `46e9672`, Vulkan, `--route suzuki
--card INITIAL --every 120`. This selects the white/blue street bike in
Laguna Time Trial. Select at 5160 brings the windscreen, instruments and
both mirrors into view. The mirror faces show blurred light and dark
bands, not a discernible rear scene. Circle at 5700 shows the road behind;
release restores the cockpit. Select at 6180 switches to the road view.
From boot the route produced 6,474 pictures in 6,480 refreshes, with all
34 captures after frame 2400 identical to the restored route. The card
was unchanged (391 reads, no writes or erases).
Restoring from frame 4920 at 2× matched the 1× cycle count of 31,850,548,073.
All 13 comparisons with `tools/check_scale.py NORMAL DOUBLE --first 5040
--last 6480 --step 120` passed (worst channel mean error 3.863).
The left and right mirror interiors at 5280, 5400 and 5520 differed by
at most 4.997 and 2.320 levels per channel on average after downsampling.
The CPU renderer reproduced the bands. In five native-scale comparisons
at 5040–5520, the worst channel mean error versus Vulkan was 0.091 for
the whole picture and 0.223 within the sampled mirror regions at 5280–5520.
This rules out a Vulkan-only discrepancy at those frames.

**Widescreen from a saved card.** `--widescreen` sets the output aspect
and PS2 system preference. The original 4:3 card still showed 4:3 under
Options → Screen. Use `--route save-wide --card INITIAL --widescreen`
to change the game setting and save from the main menu. On Windows Vulkan
this took 7,080 frames and 34,799,686,369 cycles. The game confirmed the
save; 803 reads, 694 writes, 53 erases and a byte-identical pre-save backup.

For comparison set `PS2_WINDOW_SIZE=1280x720`, then boot `--desktop
--route time-trial --frames 4800 --every 120 --check-viewport` with
`--card INITIAL` and with `--card WIDE --widescreen`. Pass the two capture
directories to `python tools/check_aspect.py NORMAL WIDE` (Pillow).
The game produced 4,794 pictures with 391 card reads and no writes on
each boot. At frames 3960, 4320 and 4680 the rider, road and barriers line
up in the centre at equal display heights, with more visible on the sides.
Maximum channel mean error in the central area was 1.623 levels. The
stretch-only hypothesis differed by at least 10.187 levels. As a negative
control, `--widescreen` with the original 4:3 card produced a 16:9 viewport
but all 40 raw images matched the 4:3 run. The comparison rejected it.

## 2026-12-22 · US NTSC headless reference

**Input.** SCUS-97502, version 1.00, NTSC, 3,004,628,992 bytes.
ISO SHA-256 `3d89e633ef4c6eb74d42e7a471a013c706c283fd0fff53733ab00803ddaeccdd`.
The original TT branch's two disc tests passed with this image. `SYSTEM.CNF`,
the loader, `CORE.TT`, IOP image and IRX set match the branch's baseline.
`TT.VOL` spans 2,764,576,768 bytes. The local adapter rejected an unrelated
SLUS-20721 disc before preparing anything. A truncated 1 MiB image failed at
the volume check; a different cached executable was refused and preserved.
The probe revalidates the disc and ELF before each run. Only the USA code
profile has been tested on this older headless backend.

**Local translation.** The 5,359,868-byte EE program starts at `0x00100008`,
SHA-256 `97bf58d31538d542e86898e300ebed8a6309881c7c67327d026e8e6a1b11b614`.
The first pass covered 1,082,980 instructions. The TT branch's entry scanner
found 992 extra addresses, including the Options destination `0x00202FB0`.
The donor treats every token as a hexadecimal PC, so the input list omits the
legacy decimal count header. All 992 seeds were accepted. The second pass
covered 1,112,246 instructions, 15,641 functions and 128,952 analysis entries;
the generated files contain 129,566 distinct dispatch labels and no explicit
unsupported-operation `stop()` sites. The 287 units, table and header stay local.
A second translation compared equal on Linux; removing the table in a scratch
copy prevented cache reuse.

**Execution.** Software GS, ahead-of-time EE, interpreted VU microcode and
IOP runtime with native service replacements. No card mounted. These checks
use the original TT preparation and entry recovery, not the old Windows-only
renderer build or its optional gameplay hooks. The three frame lists under
`tests/` record complete PPM hashes, not game assets or a console reference.

| Host | Evidence |
| --- | --- |
| Linux x64 (Ubuntu 24.04, WSL2, Clang 18.1.3, `-O1`) | 600 frames without input, 2,949,127,933 cycles. The SCEA splash and missing-card prompt are visible. With scripted input: 1,800 frames, 8,847,416,997 cycles. Opening movie, title menu and Arcade 1-on-1 selector confirmed visually. No missing EE dispatches. |
| Windows x64 (clang-cl 21, MSVC 14.44, `/O2`) | Same ELF and entry list. The 600-frame and 1,800-frame runs matched both Linux cycle counts and all 10 + 15 sampled frames byte for byte. No missing EE dispatches. |
| macOS arm64 | Host tools and package smoke passed on Actions. Disc run pending. |

Five synthetic checks passed on Windows and Linux. They cover normal completion,
an early dispatch halt despite a zero process exit, recorded misses, incomplete
or flat captures and a one-pixel reference mismatch. The Linux host tools also
built using the two pinned source checkouts without the original sibling snapshot.

### Arcade route (no memory card)

For the longer route, keep the five `--press` arguments from the README,
change the frame budget to `--frames 3600 --every 180`, use
`--reference tests/laguna-ntsc.sha256 --timeout 900` and append:

```text
--press 1800:cross:12 --press 2040:cross:12 --press 2280:cross:12 --press 2520:cross:12 --press 2760:cross:12 --press 3000:cross:12 --press 3240:cross:12
```

Linux captures show Mazda Raceway Laguna Seca at 1,980, the displacement
selector at 2,160, the Honda FTR '05 at 2,520, Tricolore at 2,700 and
the rider equipment menu at 2,880. The riding options appear at 3,060,
the loading screen at 3,420 and the Laguna Seca Single Race screen with
Start selected at 3,600. Windows and Linux reached the requested limit in
17,694,793,180 guest cycles each with no missing EE dispatches. All 20 PPMs
matched byte for byte between hosts, bringing the total to 45 matching
samples across three runs. A longer Windows reference run produced race
images through 5460, but its log lacks a final stop record after an outer
timeout. It does not count as a verified run.
