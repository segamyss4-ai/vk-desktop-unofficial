#!/bin/sh
set -eu
app_dir=$(dirname "$(readlink -f "$0")")
if [ ! -f "$app_dir/main.cjs" ]; then
    app_dir=/usr/lib/vk-desktop
fi
if [ "${XDG_SESSION_TYPE:-}" = wayland ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
    exec electron44 --ozone-platform=wayland "$app_dir/main.cjs" "$@"
fi
exec electron44 "$app_dir/main.cjs" "$@"
