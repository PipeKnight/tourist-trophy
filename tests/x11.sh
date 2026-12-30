#!/usr/bin/env bash
# Only run under a private Xvfb display. No input or game data is needed.
set -euo pipefail
export SDL_VIDEODRIVER=x11
unset PS2_FULLSCREEN_GUARD
test_program=$1
log=$2
mode=$3

check_geometry() {
    echo "Checking $mode display $DISPLAY"
    timeout -k 2 20 stdbuf -oL -eL "$test_program" 2>&1 | tee "$log"
    grep -Fxq "window manager: $1" "$log"
    test "$(grep -Fc 'SDL 1600x1200, X 1600x1200, ok' "$log")" -eq 4
    test "$(grep -Fc 'SDL 960x720, X 960x720, ok' "$log")" -eq 4
    grep -Fxq "full screen: all checks passed" "$log"
}

if [ "$mode" = managed ]; then
    # Wait for Openbox's startup hook, not just its first root property.
    # Keep the user's session configuration and autostart programs out of Xvfb.
    export HOME="$log.home"
    export XDG_CONFIG_HOME="$HOME/config"
    mkdir -p "$XDG_CONFIG_HOME"
    cd "$HOME"
    mkfifo ready
    exec 3<>ready
    openbox --sm-disable --startup "sh -c 'echo ready > \"\$HOME/ready\"'" 3>&- >openbox.log 2>&1 &
    wm=$!
    trap 'cat openbox.log; kill "$wm" 2>/dev/null || true; wait "$wm" || true' EXIT
    read -r -t 10 message <&3
    test "$message" = ready
    exec 3>&-
    xprop -root _NET_SUPPORTING_WM_CHECK
    check_geometry yes
    exit 0
fi
test "$mode" = bare
# Show what the guard changes on the same display and SDL build.
status=0
PS2_FULLSCREEN_GUARD=0 timeout -k 2 20 "$test_program" >"$log" 2>&1 || status=$?
cat "$log"
grep -Fxq 'window manager: no' "$log"
if [ "$status" = 1 ]; then
    grep -Fq 'SDL 1600x1200, X 960x720, WRONG' "$log"
else
    test "$status" = 0
    grep -Fxq "full screen: all checks passed" "$log"
    echo "SDL alone handled this display; clipping was not reproduced"
fi
check_geometry no
