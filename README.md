# Tourist Trophy — static recompilation

An independent developer build for Tourist Trophy (USA, PS2, SCUS-97502).
The first milestone is a reproducible **headless boot**: compile the Emotion Engine
program locally, run a fixed controller sequence and compare the captured frames
between Windows x64, Linux x64 and macOS arm64. [Progress and limits](docs/STATUS.md).

## Local build

Use Python 3.10+, Git, Rust 1.92+ with Cargo, CMake 3.24+, Ninja and a Clang
C++20 toolchain with `std::format`. On Windows use the Visual Studio x64 developer
prompt with `clang-cl` on PATH. On Linux, set `CXX=clang++-18` if Clang is versioned.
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

From the project directory on Windows:

```sh
python tools/probe.py local/win/ps2run.exe "../Disc-Images/tourist-trophy/TouristTrophy.ISO" local/game --reference tests/boot-ntsc.sha256
```

Use `local/linux/ps2run` or `local/darwin/ps2run` for the other hosts.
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

- [GT4Recomp, Tourist Trophy target](https://github.com/AlexWooz/gt4-staticrecomp/tree/fa4ce44e6083b317110bb82a3e63d9c3d023953c)
  by AlexWooz, based on the work of moesuito and contributors: disc preparation,
  entry recovery and the original [TT study](https://github.com/AlexWooz/gt4-staticrecomp/blob/fa4ce44e6083b317110bb82a3e63d9c3d023953c/docs/TT-STUDY.md).
- [ps2-web-recomp](https://github.com/snuri00/ps2-web-recomp/tree/1b4808793a12c45125262fd2d5f50a9ec9f7c020)
  by Samir Nuri: offline EE translator, runtime, software renderer and native host.

Unofficial fan project, unaffiliated with Sony Interactive Entertainment or
Polyphony Digital. Supply your own disc image.
