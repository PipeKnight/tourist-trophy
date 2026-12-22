# Tourist Trophy — development status

## 2026-12-22 · US NTSC baseline

**Input.** SCUS-97502, version 1.00, NTSC, 3,004,628,992 bytes.
ISO SHA-256 `3d89e633ef4c6eb74d42e7a471a013c706c283fd0fff53733ab00803ddaeccdd`.
The original TT branch's two disc tests passed with this image. `SYSTEM.CNF`,
the loader, `CORE.TT`, IOP image and IRX set match the branch's baseline.
`TT.VOL` spans 2,764,576,768 bytes. The local adapter rejected an unrelated
SLUS-20721 disc before preparing anything. A truncated 1 MiB image failed at
the volume check; a different cached executable was refused and preserved.
The probe revalidates the disc and ELF before each run. Only this USA code
profile is tested.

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
| macOS arm64 | Host-tool workflow configured; build and disc run pending. |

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
samples across three runs. The race itself has not started yet.

## Acceptance still open

1. Verify Options navigation, a complete Arcade race and a saved result after a
   cold restart. Use a disposable card, then check Tourist Trophy mode,
   challenges, license demos, time trials, replays and photo mode separately.
2. Measure video timing and audio with an interactive window. Preserve classic
   controls and pressure; check simultaneous buttons, partial, full and released
   trigger input through the PS2 pad backend and in a race.
3. Validate other disc revisions separately. Separate retail detection from
   build compatibility and verify runner reuse against the actual code.
4. Test native builds and local disc preparation on each OS. Package Windows
   portable EXE and Easy Setup ZIP, Linux AppImage and tarball, and Apple Silicon
   DMG from one commit in GitHub Actions. Verify checksums and entry points.
   No game code in packages. No release or RecompLauncher score yet; verify
   at least five features on the actual Developer Hub card before acceptance.
