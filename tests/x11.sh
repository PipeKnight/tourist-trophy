#!/usr/bin/env bash
# Only run under a private Xvfb display. No input or game data is needed.
set -euo pipefail
export SDL_VIDEODRIVER=x11
unset PS2_FULLSCREEN_GUARD
test_program=$1
log=$2

check_geometry() {
    "$test_program" 2>&1 | tee "$log"
    grep -Fxq "window manager: $1" "$log"
    test "$(grep -Fc 'SDL 1600x1200, X 1600x1200, ok' "$log")" -eq 4
    test "$(grep -Fc 'SDL 960x720, X 960x720, ok' "$log")" -eq 4
    grep -Fxq "full screen: all checks passed" "$log"
}

# Show what the guard changes on the same display and SDL build.
status=0
PS2_FULLSCREEN_GUARD=0 "$test_program" >"$log" 2>&1 || status=$?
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
openbox --sm-disable &
wm=$!
trap 'kill "$wm" 2>/dev/null || true' EXIT
timeout 10 bash -c 'until xprop -root _NET_SUPPORTING_WM_CHECK | grep -q "window id # 0x"; do sleep 0.1; done'
check_geometry yes
