This version runs on **a new engine**. The game looks and plays as before, but needs about 11 % less processor time. A setup page for steering wheels is new. If your game runs well, you can stay with 1.0.2.

### What it is

Tourist Trophy (Polyphony Digital, 2006) for PlayStation 2, compiled on your computer from your own disc. It needs your own DVD image as `.iso`: **USA (SCUS-97502)** or **Europe (SCES-53372)**, both version 1.00. No game files or BIOS are included.

### New since 1.0.2

- **A new engine:** the game now runs on [ps2nr](https://github.com/PipeKnight/ps2nr), which all my PlayStation 2 ports will share. Improvements reach this game faster that way.
- **About 11 % less processor time** for each picture, measured on my test computer in a race in Laguna Seca at 1x and 2x.
- **The picture is 1 to 2 % darker.** The filter for surfaces now works like the console's. Single points at edges differ too; the rest of the picture is the same.
- **The sound is closer to the console.** The echo is about half as loud as in 1.0.2, where it was too loud, and the very highest tones are a little softer. Very loud moments are no longer cut off.
- **A page for your steering wheel:** start with the wheel layout and press F6. The page asks for left, right, accelerator, brake and the buttons one after the other. It shows what arrives, and it goes on even if a pedal trembles or a lever stays in gear.
- **16:9 in F1:** the line "Picture format" switches at once and stays for the next start. Until now this needed an option at the start.
- **More in F1:** VSync, less input lag, full screen, window size and a speed display under "Display settings", then pages for the sound, for example the volume and the sound device, and for sticks and triggers.
- **Quick saves keep the end of the echo,** so the sound goes on unchanged after loading.
- **The setup does not give up on a slow computer any more** while it still moves forward. Before, it could stop during the race that it plays unseen, and stop there again at every new try.
- **Windows: the setup no longer gives up near its end** because a folder it has finished with cannot be deleted at once, for example while a virus scanner reads in it.
- **Windows: a save waits up to five seconds** when a virus scanner holds the file. A memory card file that is read-only is reported at once.

The new things in [1.0.2](https://github.com/PipeKnight/tourist-trophy/releases/tag/v1.0.2), [1.0.1](https://github.com/PipeKnight/tourist-trophy/releases/tag/v1.0.1) and [1.0.0](https://github.com/PipeKnight/tourist-trophy/releases/tag/v1.0.0) are part of this version too.

### If you update

- **Start the new version with the same disc image** and let it set the game up once more. That takes as long as the first time.
- **Your memory cards, replays, keys, wheel calibration and quick saves stay,** and older quick saves still load.
- **Before you update, also save in the game itself.** If you go back to an older version, it can read your memory card and the replays on it, but not the quick saves of the new version.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.1.0/TouristTrophy-Windows-x64.exe), run it and select the disc image. The [Easy Setup ZIP](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.1.0/TouristTrophy-Easy-Setup-Windows-x64.zip) contains that same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.1.0/TouristTrophy-Linux-x64.AppImage), or extract the [tarball](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.1.0/TouristTrophy-Linux-x64.tar.gz) and run `TouristTrophy/AppRun`.
- **Apple Silicon, macOS 15+:** open the [DMG](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.1.0/TouristTrophy-macOS-arm64.dmg) and copy TouristTrophy to Applications. The [ZIP](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.1.0/TouristTrophy-macOS-arm64.zip) contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

You need a graphics card with Direct3D 12 or Vulkan, on a Mac with Metal. Windows downloads its build tools on first use. Linux and macOS need [build tools](https://github.com/PipeKnight/tourist-trophy/blob/v1.1.0/README.md#desktop-setup) that you install yourself. Setup compiles the game on your computer and plays the start of two races unseen. This can take a while, longer on a slow computer. Keep the disc image available for play.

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

The quick menu holds quick saves, picture, resolution, sound, keys and quit. For analog triggers, launch with `--controls racing-triggers`: right trigger for the accelerator, left trigger for the brake. For a wheel use `--controls wheel` and press F6 to set it up. Its motor stays off.

For a wide picture, choose 16:9 under "Picture format" in F1 or in RecompLauncher, or launch with `--widescreen`. It is best to switch before a race: I have not tried it during one.

### What I tested

I test with programs that press the buttons, on Linux with an NVIDIA card.

**With the finished files and both discs.** The two updates ran with the files before the last correction of the setup; only that one file of the setup is different:

- **The update** in the folder of a 1.0.2 installation, on Linux: all memory cards, keys and quick saves were unchanged, and an old quick save loaded with F8. The quick menu and its new pages opened with F1, and the game went on afterwards.
- **Two drives** after each update, in Laguna Seca or Tsukuba and in Motegi: none of the programs for the picture was missing.
- **The Windows version under Wine,** which runs Windows programs on Linux: the setup, a second setup that reused everything, and the start of the game. The build tools lay there already, because Wine cannot unpack them. My first try ran into the old one-hour limit; the corrected setup then went on in the same folder.
- **On Windows 11** I only tried the start program, without a game.

**With the new engine shortly before, compared with 1.0.2:**

- **A whole race in Motegi** with the American disc and the same button presses in both versions: the same race time to the thousandth, and the same pictures apart from the filter.
- **Replays:** each version plays the replays of the other.
- **Speed:** a race in Laguna Seca on two and on eight slow processor cores.
- **Going back:** 1.0.2 reads the memory card and the replay that the new version saved, and refuses its quick saves with a message.

The packages for all three systems are built and started on GitHub's machines without a disc. Those machines have no real graphics card. They also check the wheel page with 34 made-up wheels and pedals, and controllers that are unplugged while a button is held.

### Known limits

- I have not tested this version by hand. Not tested: a real setup and the game on a Windows PC or a Mac, and RecompLauncher itself. Under Wine I supplied the build tools myself, so their download on Windows is not tested in this version.
- **AMD and Intel graphics cards and a real Steam Deck are untested,** and so are real controllers and wheels. If it does not work for you there, please send me the newest file from the `logs` folder.
- Not played: a whole career or License School from beginning to end.
- Now and then the picture can stop for a moment, and the sound with it. If that happens often on Windows, try `--api vulkan` or `--api dx12`, or `--presentation sdl`.
- At 2x and more the race itself is mostly only enlarged. That was the same in 1.0.2.
- The European disc runs at 50 Hz. 60 Hz is not in this version.
- Replays do not move between this port and PCSX2, in either direction. Licence results do.
- The mirrors of some bikes show blurred bands instead of the road behind. Circle gives a clear view back.

If something is wrong, please [open an issue](https://github.com/PipeKnight/tourist-trophy/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/tourist-trophy/blob/v1.1.0/README.md) · [Tested routes](https://github.com/PipeKnight/tourist-trophy/blob/v1.1.0/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/tourist-trophy/blob/v1.1.0/docs/ACCEPTANCE.md)
