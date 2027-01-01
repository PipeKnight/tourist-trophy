An independent port of Tourist Trophy for PS2. It supports the US (SCUS-97502) and European (SCES-53372) discs. See [what is new in version 1.1.0](docs/RELEASE-1.1.0.md).

Each region has its own memory card and quick states. Keep an in-game card save before updating: an older version cannot read new quick states. On Windows the program checks the installed build tools before use. If it finds damage, run setup again to restore them from verified archives.

## ps2nr SDK build

Keep a local checkout of `PipeKnight/ps2nr` beside this repository or set
`PIPEKNIGHT_PS2_SOURCE` to its path. Git and Python 3.10+ are required to export the SDK.
Run `python tools/ps2nr_sdk.py local/backend.zip` to create and check the archive for this game.
The helper pins `29894072c8aa24a44954556e9a32f683c16ac3fb` and verifies SHA-256. The SDK includes the game profile;
skip the historical patch series. Original PS2 runtime by exoteric33 and contributors,
adapted for this game by PipeKnight. Earlier release and gameplay notes refer to their
respective builds.

Supply your own DVD image. The installer reconstructs and statically translates
the Emotion Engine program on your computer. The game uses a PS2 compatibility
runtime, with a vector interpreter and locally compiled VU libraries, SDL2,
sound and WebGPU. Keep the image accessible while playing.
See [tested routes](docs/STATUS.md), [open checks](docs/ACCEPTANCE.md) and [slow checks without a disc](docs/LAB.md).

## Desktop setup

Download the [Windows x64 EXE](https://github.com/PipeKnight/tourist-trophy/releases/latest/download/TouristTrophy-Windows-x64.exe)
or choose a [package for another platform](https://github.com/PipeKnight/tourist-trophy/releases/latest).
The Windows EXE opens a disc picker. Easy Setup contains that same program
and its RecompLauncher profile. First setup downloads build tools and graphics
dependencies, compiles the game and prepares its vector programs. Allow time for
this step. Subsequent launches verify the selected disc and reuse a compatible build.

```powershell
.\TouristTrophy-Windows-x64.exe --prepare --disc "D:\Games\TouristTrophy.ISO"
.\TouristTrophy-Windows-x64.exe --direct --disc "D:\Games\TouristTrophy.ISO" --controls racing-triggers
```

`--inspect-disc --disc IMAGE.iso` checks the image without installing.
`--direct` requires a completed setup. Run `--prepare` again to repair missing
or damaged generated files. Use `--data-dir DIR` consistently for a custom profile.
After an update, keep the same profile and run `--prepare` with the new
package. An interrupted setup can be resumed with that same command.
Preparing the tracks may take as long as your computer needs. Setup gives up
only when nothing has moved for an hour: no new log line, compiler output or
vector program. In that case close other CPU-intensive applications and retry.
Setup checks the compiled programs again before marking the installation complete.
It also compares the game data on the disc image with the known disc, once per
image. A warning there means that the image is probably damaged or was changed.
While the game runs, a second start is refused. While a setup runs, a second
start waits for it and says so.
Closing the program during a setup also ends the compilers and the hidden game.
Setup then goes on from there with the next `--prepare`.

Linux x64: run the AppImage or the extracted `TouristTrophy/AppRun`. On macOS
arm64, copy the app from the DMG to Applications. Use the same arguments with
`TouristTrophy.app/Contents/MacOS/TouristTrophy`. On both systems install
Python 3.10+, CMake, Ninja, curl, SDL2 development files and a C++20 Clang
toolchain. On Ubuntu 24.04 set `CXX=clang++-18` if needed. The macOS package
is ad-hoc signed. Package tests and actual gameplay are tracked separately.
Packages also include a macOS ZIP with `TouristTrophy.app`
and `recomplauncher.json` together at the top level.

| Platform | Default profile |
| --- | --- |
| Windows | `%LOCALAPPDATA%\TouristTrophyRecomp` |
| Linux | `$XDG_DATA_HOME/TouristTrophyRecomp` or `~/.local/share/TouristTrophyRecomp` |
| macOS | `~/Library/Application Support/TouristTrophyRecomp` |

`TouristTrophy.ps2` is the US game card. This version uses a separate
`TouristTrophy-PAL.ps2` and separate quick states for the European disc.
Keep your cards, their backups, `keys.ini` and
`wheel.ini` when upgrading. Session logs are under `logs/`. The `cache/`
directory is for tools, generated code and warmed programs.
Both editions can use the same profile. After a runtime update, run
`--prepare` once with each disc you use.
Setup runs the opening course and Motegi without a memory card, compiles the
vector programs of the other tracks, then checks that a fresh process can load
them all before enabling play.
The [installation checks](docs/ACCEPTANCE.md#package-and-apple-silicon-checks)
use disposable copies of both regional saves and verify the card opened
and the compiled vector libraries after each test launch.

### Riding

- **Classic** is the default. Use the D-pad or arrow keys for menus, the left
  stick or WASD to steer, Cross (Space/Enter) to accelerate, Square (B or left
  click) to brake, Triangle (Z or right click), Circle (E) to look back on
  the track and Start (Escape) to pause.
  Existing key files take priority.
- **Racing triggers** map RT to Cross and LT to Square with analog pressure.
  The face buttons still work. Hold Back and press LB/RB for L2/R2.
- **Wheel**: `--controls wheel`, then F6. The page "Steering wheel" opens and
  the game waits. Press Enter on "Ask for all, one after the other" and keep
  hands and feet off until it asks. Then turn fully left and right, and press
  the accelerator and the brake. Hold each for about a second. A button,
  paddle or pedal for each other line follows; Space skips one, Esc ends the
  questions and keeps what you have set. F6 closes the page. To change one
  line later, choose it and press Enter; Delete empties it. `wheel.ini` of
  older versions still counts. A combined axis cannot give independent
  simultaneous gas and brake. Motor output is off.
- **F1** opens the quick menu; F11 toggles fullscreen. F5/F8 save and load a
  quick state. "F1: menu and quit" appears for five seconds at each start.
  Quick saves of the versions before this one still load. The other way round
  they do not: before you go back to an older version, save to the in-game
  memory card.
- **Sound**: F1 → Mix headroom starts at 0 dB. Use 3, 6, 9 or 12 dB to lower
  the mix before clipping. The choice is saved in `keys.ini`.
- **Display**: `--size 2560x1440`, `--fullscreen`, `--widescreen` (the
  game draws 16:9, also in F1 under "Picture format"), `--scale 1` or `--scale 2`, `--vsync on|off`. `--scale auto` can
  drop from 2× to 1×. Higher fixed scales need more GPU memory and time.
  Use `--presentation sdl` for compatibility. On Windows `--api vulkan` or
  `--api dx12` overrides automatic selection for one launch.
  If Windows reports a lost graphics device, try the other API. Auto tries
  it on the next launch after a confirmed WebGPU device loss and remembers
  it after the game displays pictures and exits normally.
  If the NVIDIA DX12 driver crashes before the game starts and
  before the memory card opens, Auto tries Vulkan once and keeps the
  first log. If the game has already started, Auto waits until your next
  launch. Choosing an API yourself disables this retry.
  Unsaved progress from the interrupted session cannot be recovered this way.
- **No usable graphics card**: without Direct3D 12, Vulkan or Metal the
  processor draws the picture and a note says so for 12 seconds. This is
  usually too slow to play. The program no longer uses a graphics card that
  only exists in software, such as the Microsoft Basic Render Driver.
- **Intel UHD 770 on Windows**: if the race runs slowly or the sound stretches,
  try `--api dx12 --scale 1 --presentation sdl --vsync on`. On the tested
  PC this ran the short Laguna Seca section near 60 FPS, versus about 48
  with standard DX12 presentation. SDL can skip displaying some pictures.
  See [timing results and limitations](docs/ACCEPTANCE.md#sdl-copy-queue).
- **16:9**: choose 16:9 in the launcher or start with `--widescreen`. The game
  then draws the wide picture itself, with more to see on both sides. Its own
  option and your memory card stay as they are. Without the choice the window
  follows **Options → Screen → Aspect Ratio** in the game. A race loaded from a
  quick save keeps the format it was saved in until you are back in a menu.
- **Quick start**: `--quick-start` skips advance preparation of unused 1×–4×
  shaders. The first manual change to another scale may pause while the
  driver compiles it. Initial game setup is still required.
- **Low Spec**: `--scale low-spec` starts at 1× without a separate VU thread.
  `--scale low-spec-single` also runs the game and drawing on one thread.
  Both limit background compilation to one job and default to a 640×480
  window unless you choose a size or fullscreen.

### Finding saved results

For license tests, open **Rankings** to see a saved time even if the initial
Best field reads zero. After an Arcade race, choose **Save Replay**. In
**Replay Theater**, select the recorded movie, move right to Play and confirm.
For pictures saved with **Best Shot Photo**, open **Photo Lab → Photo**.
The initial Film list can be empty even when a photo is on the card.

Keep a separate copy of your card when moving between this build and PCSX2.
Both read the tested N-1 license result, but Motegi replays only played on
the system that recorded them. The other system showed “Data is corrupted.”

## Developer builds

Use `python tools/desktop.py --prepare --disc IMAGE.iso` to build the desktop
version from source. Use `--direct` in place of `--prepare` to play. On Windows
use LLVM-MinGW for this target. Source builds also need Git, Rust and Cargo.
Building the Linux distribution requires `rsvg-convert` (`librsvg2-bin` on Ubuntu).

### Headless reference

Use Python 3.10+, Git, Rust 1.92+ with Cargo, CMake 3.24+, Ninja and a Clang
C++20 toolchain with `std::format`. On Windows use LLVM-MinGW `clang++` for
the runner and the Rust MSVC toolchain for the disc utility. On Linux, set
`CXX=clang++-18` if Clang is versioned.
Use a separate checkout or `--work` directory for each host.
For WSL, sync the checkout and required local inputs to the Linux filesystem
under `$HOME` first. Keep generated code, Cargo and CMake outputs there too.

```sh
python tools/build.py --disc "/path/to/TouristTrophy.ISO"
```

The first build fetches pinned source dependencies and Rust crates. To use the
original TT source snapshot beside this checkout, append
`--gt4 ../gt4-staticrecomp-task-tt-target`. `--tools-only` in place of `--disc ...`
builds the host tools and runtime library without a disc.

## Run a boot check

From the project directory in PowerShell:

```powershell
$rev = py -B -c "from tools.ps2nr_sdk import REV; print(REV)"
py tools/probe.py "local/$rev/win/ps2run.exe" "../Disc-Images/tourist-trophy/TouristTrophy.ISO" local/game --reference tests/boot-ntsc.sha256
```

Use `local/<revision>/linux/ps2run` or `local/<revision>/darwin/ps2run` for the other hosts.
This check stops at 600 vertical blanks, without a memory card. It writes
the log, PPM frames and their SHA-256 list to a new `local/game/probe-*` folder.
The reference checks every sampled image against the Linux software renderer.
Omit it when changing the input sequence or frame count and review the pictures.

To select **Start game** at the second card prompt and reach Arcade → 1-on-1,
replace `--reference tests/boot-ntsc.sha256` with:

```text
--frames 1800 --every 120 --press 420:cross:12 --press 540:right:12 --press 600:cross:12 --press 1200:start:12 --press 1560:start:12 --reference tests/arcade-ntsc.sha256
```

Run the disc-free checks with `python -m unittest discover -s tests`.
Keep the disc, generated C++, compiled runner, captures and saves private.
The repository and host-tools workflow contain no game data.

## Credits

- [GT4Recomp](https://github.com/moesuito/gt4-staticrecomp) by João Alano and the
  GT4Recomp contributors (MIT): its study of wide pictures describes the record
  that holds the picture format. I found the places in Tourist Trophy with it.
- [GT4Recomp, Tourist Trophy target](https://github.com/AlexWooz/gt4-staticrecomp/tree/fa4ce44e6083b317110bb82a3e63d9c3d023953c)
  by AlexWooz, based on the work of moesuito and contributors: disc preparation,
  entry recovery and the original [TT study](https://github.com/AlexWooz/gt4-staticrecomp/blob/fa4ce44e6083b317110bb82a3e63d9c3d023953c/docs/TT-STUDY.md).
- [ps2-web-recomp](https://github.com/snuri00/ps2-web-recomp/tree/1b4808793a12c45125262fd2d5f50a9ec9f7c020)
  by Samir Nuri: original offline EE translator, runtime, software renderer and native host.
- [PipeKnight/ps2nr](https://github.com/PipeKnight/ps2nr):
  desktop backend and boot probe. The game profile incorporates adaptations
  from the [local patches](patches/order.txt). The port keeps audio
  paused through quick menu saves and loads, and refreshes both controllers
  after loading so a released button or stick cannot stay held from a save.
  The optional readback log now separates GPU waits from writing screenshots.
  The Motegi save test also checks directory timestamps and implements the
  memory card parity rules documented in Samir Nuri and exoteric33's
  [mcformat.py](https://github.com/PipeKnight/ps2nr/blob/7349ee8a71aecd87d2d889a4670c3dee7cf4c423/scripts/mcformat.py)
  ([MIT licence](patches/LICENSE)).
- [PCSX2](https://github.com/PCSX2/pcsx2) and TellowKrinkle: how the PS2's floating-point multiplier and
  divider get their last bit. Only the finding is used, no code.
- ps2-native-recomp [`de44c37`](https://github.com/exoteric33/ps2-native-recomp/commit/de44c37bf00121d02d042b7f55510b292801ccb5)
  (MIT): the sound chip starts a voice within one sample, the base of `spu2-start-level.patch`.

Unofficial fan project, unaffiliated with Sony Interactive Entertainment or
Polyphony Digital. Supply your own disc image.
