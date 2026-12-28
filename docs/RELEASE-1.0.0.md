**Happy New Year!** 🎄

This is version 1.0.0 of my independent port of Tourist Trophy, one of the New Year releases of all my racing ports. Thank you to everyone who played, sent logs and told me what was broken. Many of the fixes in these games started with your reports.

1.0.0 doesn't mean finished. It's a new starting point, and I'll keep improving the games in the new year. Have a great 2027, and drive carefully, at least outside the game!

### What it is

Tourist Trophy (Polyphony Digital, 2006) for PlayStation 2, compiled on your computer from your own disc. It needs your own DVD image as `.iso`: **USA (SCUS-97502)** or **Europe (SCES-53372)**, both version 1.00. No game files or BIOS are included.

### New since 0.1.1

- **The License School no longer crashes** when you open a test. The game unpacks a demonstration ride for each test, and tiny rounding errors in my port turned those files into garbage. A player told me about it, thank you!
- **The engines sound right.** While you rode, parts of the engine sound started over 30 times a second and others got stuck on top of it, far too loud. A player told me about it. Now you hear one clean engine that follows the revs.
- **Computers without Direct3D 12 and Vulkan:** the game could crash before it began. It now starts and says over the picture what is missing. It is too slow to play there, because the processor has to draw the picture.
- **NVIDIA cards on Windows:** the Direct3D 12 driver sometimes crashes before the game starts. The port now tries Vulkan once by itself and keeps the log of the first attempt.
- **Quick saves:** a button or stick that was held while saving no longer stays held after loading. The sound pauses while you save or load from the F1 menu.
- **Setup on slow computers** takes as long as it needs. Before, it could stop after 30 minutes. Now it gives up only when nothing has moved for an hour.
- **Setup checks the game data on your disc image** once and warns you if it is not as on the known disc. A damaged image can cause crashes.
- **RecompLauncher** now opens the game directly, and on Windows no empty console window stays beside it. The console can still flash for a moment.
- **Full screen on Linux without a window manager** fills the screen. Before, most of the picture was cut off there.
- **"F1: menu and quit"** appears for five seconds at the start. In full screen nothing said how to leave the game.
- **The game has its own icon** on Windows, Linux and macOS.

**Coming from an earlier version?** Start the new version with the same disc image and let it set the game up once more. That takes about as long as the first time. Your memory cards, quick saves and keys stay. Before you update, also save in the game itself: an older version cannot read new quick saves.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.0/TouristTrophy-Windows-x64.exe), run it and select the disc image. The [Easy Setup ZIP](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.0/TouristTrophy-Easy-Setup-Windows-x64.zip) contains that same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.0/TouristTrophy-Linux-x64.AppImage), or extract the [tarball](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.0/TouristTrophy-Linux-x64.tar.gz) and run `TouristTrophy/AppRun`.
- **Apple Silicon, macOS 15+:** open the [DMG](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.0/TouristTrophy-macOS-arm64.dmg) and copy TouristTrophy to Applications. The [ZIP](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.0/TouristTrophy-macOS-arm64.zip) contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

You need a graphics card with Direct3D 12 or Vulkan, on a Mac with Metal. Windows downloads its build tools on first use. Linux and macOS need [build tools](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.0/README.md#desktop-setup) that you install yourself. Setup compiles the game on your computer and prepares two race tracks. This can take a while, longer on a slow computer. Keep the disc image available for play.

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

- **License School, American disc:** I repeated the ride that crashed. The third test opens, and it can be ridden. In two rides with random buttons on the finished files nothing crashed. Nor did it in six on a build shortly before; four of those I stopped after the point where the game used to crash.
- **Engine sound:** the same license ride before and after the change. The sounds that started over and over are gone: 42 starts in 24 seconds instead of 15,447.
- **Full screen without a window manager:** seen on a simulated screen.
- **Computers without a graphics driver:** I tested this change in my other ports, where the game starts and shows the note.
- **Racing with this version:** the start of a race in Laguna Seca with the American disc and in Tsukuba with the European one, with engine sound, quick saves and riding on after loading.
- **Updating from 0.1.1, both discs:** memory card, keys and quick saves stay, and the old quick saves load.
- **Racing, with earlier versions of this port:** a full race over two laps in Motegi with sound and replay, with both discs.

The packages for all three systems are built and started on GitHub's machines without a disc.

### Known limits

- I have not tested this version by hand. Not tested with a disc: a real Windows PC and a Mac with this version. Real controllers and wheels are untested too.
- **A real Steam Deck and AMD cards are untested.** If it does not work for you there, please send me the newest file from the `logs` folder.
- If other programs use the graphics card heavily, the game can start very slowly, at about one picture per second, and stay that way. The first setup can stall in the same way. Earlier versions do this too. Close the other programs and start again. I am working on a fix for the next version.
- Now and then the picture can stop for a moment, and the sound with it. If that happens often on Windows, try `--api vulkan` or `--api dx12`, or `--presentation sdl`.
- A place I have not prepared can stutter on first use while something new is compiled.
- Replays do not move between this port and PCSX2, in either direction. Licence results do.
- The mirrors of some bikes show blurred bands instead of the road behind. Circle gives a clear view back.

If something is wrong, please [open an issue](https://github.com/PipeKnight/tourist-trophy/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.0/README.md) · [Tested routes](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.0/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.0/docs/ACCEPTANCE.md)
