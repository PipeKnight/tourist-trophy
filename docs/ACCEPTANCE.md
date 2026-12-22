# Tourist Trophy acceptance

Status on 2026-12-22. Scope: SCUS-97502 v1.00, NTSC, locally supplied USA
DVD. The [baseline](STATUS.md) uses `ps2-web-recomp` at `1b480879`.
The desktop candidate uses `ps2-native-recomp` at `157e1781` plus
[`patches/order.txt`](../patches/order.txt). A result on one backend or
platform does not certify the other. All release gates are still open.

| Required area | Evidence so far | Next check for acceptance |
| --- | --- | --- |
| Disc | USA CNF, loader, TT.VOL, program and IOP files checked. SLUS-20721, a truncated volume and wrong cached code rejected. | Separate retail detection from the GT4Recomp pinned preparation profile. Test revised layouts, custom loader diagnostics and code/dependency-specific reuse. |
| Setup | Windows and Linux reference builds, second translation reuse, missing table detection. | Desktop cold/warm runs, interrupted builds, locks, corrupt/missing EE and VU cache repair; verify drain and no writes to the player card. |
| Graphics | 45 paired software captures and guest clocks match through the Laguna Seca Start screen. | Window and fullscreen, guest 4:3/16:9, 1440p/4K and pillarboxing on 21:9/32:9. Inspect moving 1×/2× menus, movies, road, rider, mirrors, shadows, glass and distance. Test API fallback, relaunch and overrides. |
| Timing and sound | Guest cycle counts in STATUS. | Cold and warm timed driving without captures, VSync on/off, original cap, Standard and SDL. Check audio taps, underruns, drops, video sync, engine, effects, speech and music. Record FPS, 1% lows, worst frame, >100 ms stalls, output progress and guest time; target ≥40 FPS on UHD 770 at 1×. |
| Classic | Shared keyboard and DS2 backend integrated in desktop source. | Protocol pressure, simultaneous input, menus, focus loss, hotplug and keyboard fallback. |
| Racing triggers | Optional `racing-triggers`: RT → Cross, LT → Square, Back + LB/RB → L2/R2. | Pressure, face-button priority, both chord release orders and visible acceleration/braking in a race. |
| Wheels | F6 and separate pedal code integrated. | SDL matrix, F6, neutral, locks, braking and reconnection during play. |
| Feedback | Default motor off. | Test mock limits/stops. Trace USB commands through startup, driving, pause, disconnect and exit; keep input-only without signed driving evidence. Physical wheel unverified. |
| Saves | Disposable card accepted, rider name and height screens reached. | Finish a race, record result, fully restart and reload; verify copied-card upgrade, settings and mod preservation, interrupted and concurrent writes. |
| Distribution | Private source repository. | Same-commit Actions build: portable x64 EXE, Easy Setup ZIP, Linux x64 AppImage and tarball, Apple Silicon DMG. Check version, contents, checksums, attestations, paths with spaces and brackets, setup, direct start and updates. Test local disc preparation and gameplay per platform separately. |
| RecompLauncher | 2026-12-22: no submitted version, score and missing features unknown. | Test each integration in the client against the release. Record the matching Developer Hub version, date, missing features and score ≥5/6. |

Keep a matched PCSX2 comparison (version, settings, costs and regressions)
before claiming an advantage. Optional high scales, additional field of view,
lighting, temporal reconstruction and physical effects require separate
evidence. Do not mix capture runs with real-time benchmarks. Keep local
game data, generated source, logs, images, states and cards out of Git.
