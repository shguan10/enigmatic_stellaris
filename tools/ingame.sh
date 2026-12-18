#!/bin/bash
# Load a save in a private Stellaris instance, run console commands in it, print what they logged.
#
#   tools/ingame.sh [--keep] [--dump] [--shot FILE] [--timeout S] <save> [console command]...
#   tools/ingame.sh [options] --new [console command]...
#
# <save> is a .sav path, absolute or relative to the real "save games/" directory. Each further
# argument is one console command, run in order as soon as the save has loaded (the game is still
# paused, on the save's date). Output is every `log` effect line, prefixed with the game date, and
# every error.log line written while the commands ran. So assertions look like:
#
#   tools/ingame.sh korinthsupervisors10_-299008119/2290.04.05post2.sav \
#     'event enigmatic.11' \
#     'effect every_subject = { if = { limit = { is_gestalt = yes } log = "gestalt [This.GetName]" } }'
#
# --new       start a new game instead of loading a save (the game's -quick start: default galaxy
#             settings, a random empire; the commands run on 2200.01.01, paused)
# --dump      after the commands, write the whole gamestate as text (path printed at the end)
# --shot F    screenshot the game's display into F after the commands
# --keep      leave the game running instead of killing it (to look at it, or take more shots)
#
# The game runs with its own user directory ($STELLARIS_HARNESS_DIR), so Shane's settings, saves,
# logs and continue button are untouched, and it loads the mod from the checkout this script is in
# (or $STELLARIS_MOD), so a worktree tests its own branch. STELLARIS_WITHOUT_MODS="mod/ugc_<id>.mod ..."
# leaves those entries of the real playset out; $STELLARIS_EXTRA_MODS (directories, colon-separated)
# loads more mods after the playset's; $STELLARIS_ARGS is added to the game's command line.
# Display: Xvfb + VirtualGL on the NVIDIA card when both are
# installed (invisible, accelerated), else a Xephyr window (software rendering, ~40 s to load a
# late-game save), else HARNESS_DISPLAY if set.
set -u

GAME=${STELLARIS_GAME:-$HOME/.local/share/Steam/steamapps/common/Stellaris}
REAL=$HOME/.local/share/Paradox\ Interactive/Stellaris
UD=${STELLARIS_HARNESS_DIR:-$HOME/.local/share/Paradox Interactive/Stellaris-harness}
MOD=${STELLARIS_MOD:-$(git -C "$(dirname "$0")" rev-parse --show-toplevel)}
DPY_NUM=55

keep=0 dump=0 new=0 shot= timeout=300
while [ $# -gt 0 ]; do
  case $1 in
    --keep) keep=1 ;;
    --dump) dump=1 ;;
    --new) new=1 ;;
    --shot) shot=$2; shift ;;
    --timeout) timeout=$2; shift ;;
    -h|--help) sed -n '2,29p' "$0"; exit 0 ;;
    --) shift; break ;;
    -*) echo "unknown option $1" >&2; exit 2 ;;
    *) break ;;
  esac
  shift
done
if [ $new = 0 ]; then
  [ $# -ge 1 ] || { sed -n '2,29p' "$0"; exit 2; }
  save=$1; shift
  case $save in /*) ;; *) save="$REAL/save games/$save" ;; esac
  [ -f "$save" ] || { echo "no save at $save" >&2; exit 2; }
fi

if pgrep -x stellaris >/dev/null; then
  echo "a stellaris process is already running; the harness would compete with it for Steam" >&2
  pgrep -ax stellaris >&2; exit 2
fi

# --- profile -------------------------------------------------------------------------------
mkdir -p "$UD/mod" "$UD/save games/harness"
if [ ! -f "$UD/settings.txt" ]; then
  sed -e 's/fullScreen=yes/fullScreen=no/' -e '/^\tsize=/,/}/{s/x=[0-9]*/x=1280/;s/y=[0-9]*/y=720/}' \
      -e 's/^\(master_volume\|music_volume\)=.*/\1=0.000000/' -e 's/^autosave=.*/autosave=0/' \
      "$REAL/settings.txt" >"$UD/settings.txt"
  sed -e 's/"fullscreen"/"windowed"/' -e 's/[0-9]\+x[0-9]\+/1280x720/g' \
      "$REAL/pdx_settings.txt" >"$UD/pdx_settings.txt"
  cp "$REAL/game_data.json" "$UD/" 2>/dev/null
fi
# Same playset as the real profile, with this checkout as the mod.
cp "$REAL/dlc_load.json" "$UD/dlc_load.json"
# STELLARIS_WITHOUT_MODS="mod/ugc_123.mod ...": leave those playset entries out.
for m in ${STELLARIS_WITHOUT_MODS:-}; do
  grep -q "\"$m\"" "$UD/dlc_load.json" || { echo "$m is not in the playset" >&2; exit 2; }
  sed -i "\|\"$m\"|d" "$UD/dlc_load.json"
done
sed -i -z 's/,\(\n[[:space:]]*\]\)/\1/' "$UD/dlc_load.json"  # the entry removed may have been the last
rm -f "$UD"/mod/*.mod
grep -o '"mod/[^"]*\.mod"' "$UD/dlc_load.json" | tr -d '"' | while read -r m; do
  cp "$REAL/$m" "$UD/$m"
done
sed -i "s|^path=.*|path=\"$MOD\"|" "$UD/mod/enigmatic.mod"
grep -q "^path=\"$MOD\"" "$UD/mod/enigmatic.mod" || { echo "mod/enigmatic.mod not in the playset" >&2; exit 2; }
# More mods, loaded after the playset's, from $STELLARIS_EXTRA_MODS (directories, colon-separated).
n=0
IFS=: read -r -a extra <<<"${STELLARIS_EXTRA_MODS:-}"
for dir in "${extra[@]}"; do
  [ -f "$dir/descriptor.mod" ] || { echo "no descriptor.mod in $dir" >&2; exit 2; }
  n=$((n + 1))
  { grep -v '^path=' "$dir/descriptor.mod"; echo; echo "path=\"$dir\""; } >"$UD/mod/harness_extra_$n.mod"
  python3 -I -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p))
d["enabled_mods"].append(sys.argv[2]); json.dump(d, open(p, "w"), indent=2)' \
    "$UD/dlc_load.json" "mod/harness_extra_$n.mod"
done

if [ $new = 0 ]; then
  cp "$save" "$UD/save games/harness/$(basename "$save")"
  # The game repoints continue_game.json at every save or dump it writes, so set it on every run.
  printf '{\n\t"title":\t"save games/harness/%s",\n\t"desc":\t"harness",\n\t"date":\t""\n}\n' \
    "$(basename "$save" .sav)" >"$UD/continue_game.json"
  start=(--continuelastsave) what=$(basename "$save")
else
  # -quick with no save: the front end makes a human, a random empire design and the default galaxy.
  start=(-quick) what="new game"
fi
rm -f "$UD/save games/dump_harness.sav.txt"

# --- display -------------------------------------------------------------------------------
launch=()
if [ -n "${HARNESS_DISPLAY:-}" ]; then
  dpy=$HARNESS_DISPLAY
else
  dpy=:$DPY_NUM
  if command -v Xvfb >/dev/null && command -v vglrun >/dev/null; then
    server=Xvfb
    nv=$(for c in /sys/class/drm/card[0-9]*; do
           [ "$(basename "$(readlink -f "$c/device/driver")")" = nvidia ] && echo /dev/dri/${c##*/}
         done | head -1)
    launch=(vglrun -d "${nv:-egl}")
  else
    server=Xephyr
  fi
  if ! DISPLAY=$dpy xdpyinfo >/dev/null 2>&1; then
    if [ $server = Xvfb ]; then
      setsid Xvfb $dpy -screen 0 1280x720x24 -nolisten tcp >/dev/null 2>&1 < /dev/null &
    else
      setsid Xephyr $dpy -screen 1280x720 -ac -noreset -title stellaris-harness >/dev/null 2>&1 < /dev/null &
    fi
    for _ in $(seq 50); do DISPLAY=$dpy xdpyinfo >/dev/null 2>&1 && break; sleep 0.1; done
  fi
fi

# --- run -----------------------------------------------------------------------------------
igc=(-igc='effect log = "HARNESS_BEGIN"')
for c in "$@"; do igc+=("-igc=$c"); done
[ $dump = 1 ] && igc+=(-igc='debug_dumpgamestate harness')
igc+=(-igc='effect log = "HARNESS_END"')

rm -f "$UD/logs/game.log" "$UD/logs/error.log"
cd "$GAME" || exit 1
DISPLAY=$dpy setsid "${launch[@]}" ./stellaris -userdir="$UD" "${start[@]}" ${STELLARIS_ARGS:-} "${igc[@]}" \
  >"$UD/stdout.txt" 2>&1 </dev/null &
pid=$!
t0=$(date +%s) status=timeout
while [ $(( $(date +%s) - t0 )) -lt "$timeout" ]; do
  grep -qs 'HARNESS_END' "$UD/logs/game.log" && { status=done; break; }
  kill -0 $pid 2>/dev/null || { status=exited; break; }
  sleep 1
done
echo "== $status after $(( $(date +%s) - t0 ))s ($what, mod at $MOD)"

# debug_dumpgamestate finishes writing after the commands after it have run: wait for the file to
# appear and stop growing (killing the game first loses it).
if [ $dump = 1 ] && [ $status = done ]; then
  f="$UD/save games/dump_harness.sav.txt" last=-1
  for _ in $(seq 120); do
    size=$(stat -c %s "$f" 2>/dev/null || echo -1)
    [ "$size" -gt 0 ] && [ "$size" = "$last" ] && break
    last=$size; sleep 1
  done
fi

[ -n "$shot" ] && [ $status = done ] && { sleep 2; DISPLAY=$dpy import -window root "$shot" && echo "== screenshot: $shot"; }

if [ $keep = 0 ] || [ $status != done ]; then
  # vglrun is a shell wrapper: kill the whole session. The game ignores SIGTERM while running.
  pkill -TERM -s $pid 2>/dev/null
  for _ in 1 2 3 4 5; do kill -0 $pid 2>/dev/null || break; sleep 1; done
  pkill -KILL -s $pid 2>/dev/null
  wait $pid 2>/dev/null
else
  echo "== game left running on DISPLAY=$dpy (session $pid; stop it with: pkill -KILL -s $pid)"
fi

echo "== log"
sed -n '/HARNESS_BEGIN/,/HARNESS_END/p' "$UD/logs/game.log" | grep 'Log effect' \
  | grep -v 'HARNESS_\(BEGIN\|END\)' | sed 's/^\[[0-9:]*\]\[effect_impl[^]]*\]: \(\[[0-9.]*\]\) Log effect, file: [^ ]* *line: [0-9]*\. /\1 /'
begin=$(grep -m1 'HARNESS_BEGIN' "$UD/logs/game.log" | cut -c2-9)
if [ -n "$begin" ]; then
  echo "== error.log since the save loaded"
  awk -v b="$begin" 'substr($0,2,8) >= b' "$UD/logs/error.log"
fi
[ $dump = 1 ] && [ -f "$UD/save games/dump_harness.sav.txt" ] && echo "== gamestate: $UD/save games/dump_harness.sav.txt"
if [ $status = exited ]; then
  echo "== the game exited by itself; last output:"; tail -20 "$UD/stdout.txt"
  ls -td "$UD"/crashes/* 2>/dev/null | head -1
fi
[ $status = done ]
