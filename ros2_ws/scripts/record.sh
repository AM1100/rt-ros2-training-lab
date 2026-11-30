#!/usr/bin/env bash
set -e
if [[ $# -gt 1 ]]; then
  printf 'Usage: %s [bag-directory]\n' "$0" >&2
  exit 2
fi
bag="${1:-$PWD/bags/$(date +%Y%m%d-%H%M%S)}"
mkdir -p -- "$(dirname -- "$bag")"
exec ros2 bag record -s mcap -o "$bag" /camera/image_raw /ball/detection
