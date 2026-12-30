This version brings **real 16:9**, races without programs that are still being compiled, and a faster first start. It also repairs the first setup on Windows with a program that a browser saved. If your game runs well and you play in 4:3, you can stay with 1.0.1.

### What it is

Tourist Trophy (Polyphony Digital, 2006) for PlayStation 2, compiled on your computer from your own disc. It needs your own DVD image as `.iso`: **USA (SCUS-97502)** or **Europe (SCES-53372)**, both version 1.00. No game files or BIOS are included.

### New since 1.0.1

- **16:9 in one step:** choose 16:9 under "Picture format" in RecompLauncher, or start with `--widescreen`. The game then draws the wide picture itself, in races and menus, and in races you see more on both sides. You no longer have to change anything in the game, and its own option and your memory card stay as they are. If you leave the setting alone, the window follows the option in the game. A race from a quick save keeps the format it was saved in until you are back in a menu.
- **No late compiling in races:** the setup now prepares all 216 programs of the PlayStation 2's vector unit. Before, it prepared about 75, and the others were compiled while you played, which could make a new track or camera stutter. The setup takes several minutes longer for this.
- **Faster first start:** the first picture waits only for the resolution that you use, and the others follow while the game runs. On my test computer the first start took about 13 seconds instead of about 31. Later starts take as long as before.
- **Windows: the first setup works with the EXE from your browser.** Windows marks files that a browser saved. With such an EXE, versions 0.1.1 to 1.0.1 could stop at the build tools with a message about a "network location". You do not need to unblock the file. The setup also waits when a virus scanner holds the new build tools for a moment.
- **Windows: the setup works in more folders.** Some letters in the path of the data folder, such as a user's name with Ł, Ж or И, could stop it.
- **A second start is refused:** if the game is already running, the new start says so and ends. Before, it waited without a word.
- **The setup shows how far it is,** in every long step. If you close it, nothing goes on running unseen, and the next setup goes on from there.

The new things in [1.0.1](https://github.com/PipeKnight/tourist-trophy/releases/tag/v1.0.1) and [1.0.0](https://github.com/PipeKnight/tourist-trophy/releases/tag/v1.0.0) are part of this version too.

**Coming from an earlier version?** Start the new version with the same disc image and let it set the game up once more. That can take several minutes longer than the first time. Your memory cards, quick saves and keys stay. Before you update, also save in the game itself: an older version cannot read new quick saves.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.2/TouristTrophy-Windows-x64.exe), run it and select the disc image. The [Easy Setup ZIP](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.2/TouristTrophy-Easy-Setup-Windows-x64.zip) contains that same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.2/TouristTrophy-Linux-x64.AppImage), or extract the [tarball](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.2/TouristTrophy-Linux-x64.tar.gz) and run `TouristTrophy/AppRun`.
- **Apple Silicon, macOS 15+:** open the [DMG](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.2/TouristTrophy-macOS-arm64.dmg) and copy TouristTrophy to Applications. The [ZIP](https://github.com/PipeKnight/tourist-trophy/releases/download/v1.0.2/TouristTrophy-macOS-arm64.zip) contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

You need a graphics card with Direct3D 12 or Vulkan, on a Mac with Metal. Windows downloads its build tools on first use. Linux and macOS need [build tools](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.2/README.md#desktop-setup) that you install yourself. Setup compiles the game on your computer and plays the start of two races unseen. This can take a while, longer on a slow computer. Keep the disc image available for play.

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

For a wide picture, choose 16:9 under "Picture format" in RecompLauncher or launch with `--widescreen`.

### What I tested

I test with programs that press the buttons, on Linux with an NVIDIA card.

**With the finished files:**

- **Updating from 1.0.1, both discs:** the setup passes, also after an interruption, and memory card, keys and quick saves stay unchanged.
- **The Windows program,** under Wine on Linux and without a graphics card: a whole setup with the American disc in a folder named "José Ł Ж", then a start of 300 pictures.

**With files built the same day, which differ only in how the setup starts Python:**

- **Races:** the start of a race in Laguna Seca (American disc) and Tsukuba (European disc) shows the same 91 and 85 pictures as 1.0.1, with exactly the same sound.
- **Quick saves:** a save made with an earlier version loads with F8, with both discs. After loading, pictures and sound go on exactly as without it.
- **Settings:** one start with every choice of every setting that RecompLauncher offers, with the American disc.
- **The window's format,** on a simulated screen: it is wide with the new setting, and it follows the option in the game without it.

**Shortly before that, with the same code of the game:**

- **16:9:** a time trial and a ride on another bike with mirrors show the same pictures as with 16:9 set in the game. Without the setting the pictures are those of 1.0.1, with both discs. I looked at the menus and at two players, and the proportions are right.
- **Quick saves:** an older 4:3 race looks as before when it is loaded with 16:9 on, with both discs. Back in the menu the picture is wide again (American disc).
- **Late compiling:** nothing was compiled during play in 18 rides and menu tours.
- **The first start:** three starts each of 1.0.1 and this version by turns, with an empty cache of the graphics driver.
- **The setup:** one whole setup with the American disc over 1.0.1. I ended it by force twice; nothing was left running, and the next setup went on from there. Memory card, keys and quick saves were unchanged.
- **A second start:** refused beside the running game in under two seconds, and so was a second setup. Once the game was closed, the next start had its memory card.
- **The Windows program,** on Windows 11 with stand-ins for the setup and the game: nothing stays behind when it is ended by force, and an editor that you opened from the game stays open after the game ends.

**With 1.0.1:**

- **The start on Windows:** the start with an input that cannot be used works, on Windows 11 with a stand-in for the game.
- **No usable sound driver:** both discs start and show the opening.

**With 1.0.0 and earlier:**

- **License School, American disc:** I repeated the ride that crashed. The third test opens, and it can be ridden. In two rides with random buttons on the finished files nothing crashed. Nor did it in six on a build shortly before; four of those I stopped after the point where the game used to crash.
- **Engine sound:** the same license ride before and after the change. The sounds that started over and over are gone: 42 starts in 24 seconds instead of 15,447.
- **Full screen without a window manager:** seen on a simulated screen.
- **Computers without a graphics driver:** I tested this change in my other ports, where the game starts and shows the note.
- **Updating from 0.1.1, both discs:** memory card, keys and quick saves stay, and the old quick saves load.
- **Racing, with earlier versions of this port:** a full race over two laps in Motegi with sound and replay, with both discs.

The packages for all three systems are built and started on GitHub's machines without a disc.

### Known limits

- I have not tested this version by hand. Not tested: a real setup and the game on a Windows PC or a Mac, RecompLauncher itself, and the window following the game's own 16:9 option on a real screen. Real controllers and wheels are untested too.
- **A real Steam Deck and AMD cards are untested.** If it does not work for you there, please send me the newest file from the `logs` folder.
- The slow starts were seen on Linux with an NVIDIA card. The fix works there with Vulkan only. If the game crawls on another system, please send me the log.
- Now and then the picture can stop for a moment, and the sound with it. If that happens often on Windows, try `--api vulkan` or `--api dx12`, or `--presentation sdl`.
- 60 Hz with the European disc, and 16:9 as a line in the F1 menu, are not in this version.
- Replays do not move between this port and PCSX2, in either direction. Licence results do.
- The mirrors of some bikes show blurred bands instead of the road behind. Circle gives a clear view back.

If something is wrong, please [open an issue](https://github.com/PipeKnight/tourist-trophy/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.2/README.md) · [Tested routes](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.2/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/tourist-trophy/blob/v1.0.2/docs/ACCEPTANCE.md)
