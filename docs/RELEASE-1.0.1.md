This update fixes a **Windows start error**: with 1.0.0 the game may not start from RecompLauncher and say "[WinError 50] The request is not supported". If you play Tourist Trophy on Windows, please take it. If your game already runs, you can stay with 1.0.0, unless the slow starts on Linux below sound familiar.

### What it is

Tourist Trophy (Polyphony Digital, 2006) for PlayStation 2, compiled on your computer from your own disc. It needs your own DVD image as `.iso`: **USA (SCUS-97502)** or **Europe (SCES-53372)**, both version 1.00. No game files or BIOS are included.

### New since 1.0.0

- **Windows:** the game starts from RecompLauncher also where it said "[WinError 50] The request is not supported" or "[WinError 6] The handle is invalid" after a finished setup. A player reported it for other ports of mine. The mistake was in my own start program, and this game had it too.
- **Slow starts on Linux:** with an NVIDIA card that other programs used too, a start or the setup could stay at about one picture a second until it was started again. The game now notices this and sends its data to the card another way.
- **The game starts without a usable sound driver.** Without one it closed at once. Now it runs without sound.
- **Faster start with the older Windows shader compiler (FXC):** where Direct3D 12 has only that one, the start no longer prepares resolutions that you don't use. The first switch to another resolution can take longer there.

Nothing else has changed. The new things in [1.0.0](https://github.com/PipeKnight/tourist-trophy/releases/tag/v1.0.0) are part of this version too.

**Coming from an earlier version?** Start the new version with the same disc image and let it set the game up once more. That takes about as long as the first time. Your memory cards, quick saves and keys stay. Before you update, also save in the game itself: an older version cannot read new quick saves.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.1/TouristTrophy-Windows-x64.exe), run it and select the disc image. The [Easy Setup ZIP](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.1/TouristTrophy-Easy-Setup-Windows-x64.zip) contains that same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.1/TouristTrophy-Linux-x64.AppImage), or extract the [tarball](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.1/TouristTrophy-Linux-x64.tar.gz) and run `TouristTrophy/AppRun`.
- **Apple Silicon, macOS 15+:** open the [DMG](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.1/TouristTrophy-macOS-arm64.dmg) and copy TouristTrophy to Applications. The [ZIP](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.1/TouristTrophy-macOS-arm64.zip) contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

You need a graphics card with Direct3D 12 or Vulkan, on a Mac with Metal. Windows downloads its build tools on first use. Linux and macOS need [build tools](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.1/README.md#desktop-setup) that you install yourself. Setup compiles the game on your computer and prepares two race tracks. This can take a while, longer on a slow computer. Keep the disc image available for play.

### Riding

| | Keyboard | Controller |
| --- | --- | --- |
| Accelerate | Space or Enter | Cross |
| Brake | B or left mouse button | Square |
| Steer | A and D | left stick |
| Look back | E | Circle |
| Pause | Escape | Start |
| Move through the menus, choose, back | arrow keys, Enter, Z | D-pad, Cross, Triangle |
| Quick menu | F1 | Select and Start together |

The quick menu holds quick saves, picture, resolution, keys and quit. For analog triggers, launch with `--controls racing-triggers`: right trigger for the accelerator, left trigger for the brake. For a wheel use `--controls wheel` and press F6 to calibrate it. Its motor stays off.

For a wide picture, launch with `--widescreen` and choose **Options → Screen → Aspect Ratio → 16:9** in the game.

### What I tested

I test with programs that press the buttons, on Linux with an NVIDIA card.

**With the finished files of this version:**

- **Updating from 1.0.0, both discs:** the setup finishes, and memory card, keys and quick saves were unchanged afterwards. An older quick save loads.
- **Riding:** the start of a race in Laguna Seca with the American disc and in Tsukuba with the European one. Every picture I took and the whole sound are the same as with 1.0.0. After loading and after F8 the ride goes on with the right sound.
- **Settings:** one start with every choice of every setting that RecompLauncher offers, with the American disc.
- **The Windows program** under Wine: it accepts the American disc, refuses wrong files and begins the setup.

**Shortly before, with the same change:**

- **The start on Windows:** the same start, with an input that cannot be used, fails with the old program and works with the new one. I tried that on Windows 11 with a stand-in for the game, not through RecompLauncher itself.
- **Slow starts:** the opening shows the same pictures with and without the change, at 1x and at 2x, and also when I slow the transfers down on purpose. The real fault came up once more while I tested: 1.0.0 crawled, and the new version changed over and kept its speed.
- **No usable sound driver:** both discs start and show the opening, where 1.0.0 closes at once.
- **The older shader compiler:** the change is not tested on such a computer.

**With 1.0.0 and earlier:**

- **License School, American disc:** I repeated the ride that crashed. The third test opens, and it can be ridden. In two rides with random buttons on the finished files nothing crashed. Nor did it in six on a build shortly before; four of those I stopped after the point where the game used to crash.
- **Engine sound:** the same license ride before and after the change. The sounds that started over and over are gone: 42 starts in 24 seconds instead of 15,447.
- **Full screen without a window manager:** seen on a simulated screen.
- **Computers without a graphics driver:** I tested this change in my other ports, where the game starts and shows the note.
- **Updating from 0.1.1, both discs:** memory card, keys and quick saves stay, and the old quick saves load.
- **Racing, with earlier versions of this port:** a full race over two laps in Motegi with sound and replay, with both discs.

The packages for all three systems are built and started on GitHub's machines without a disc.

### Known limits

- I have not tested this version by hand. Not tested with a disc: a real Windows PC and a Mac with this version. Real controllers and wheels are untested too.
- **A real Steam Deck and AMD cards are untested.** If it does not work for you there, please send me the newest file from the `logs` folder.
- The slow starts were seen on Linux with an NVIDIA card. The fix works there with Vulkan only. If the game crawls on another system, please send me the log.
- Now and then the picture can stop for a moment, and the sound with it. If that happens often on Windows, try `--api vulkan` or `--api dx12`, or `--presentation sdl`.
- A place I have not prepared can stutter on first use while something new is compiled.
- Replays do not move between this port and PCSX2, in either direction. Licence results do.
- The mirrors of some bikes show blurred bands instead of the road behind. Circle gives a clear view back.

If something is wrong, please [open an issue](https://github.com/PipeKnight/tourist-trophy/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.1/README.md) · [Tested routes](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.1/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.1/docs/ACCEPTANCE.md)
