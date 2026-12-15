#!/bin/zsh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
RUNTIME_DIR="$ROOT_DIR/build-xcode/Release"
DISC_DIR="$RUNTIME_DIR/disc"
TRACK1="$DISC_DIR/Mortal Kombat Trilogy (USA) (Rev 1) (Track 01).bin"

# 1. Populate local overlay_toolchain with native macOS emitters + Apple Clang if missing
if [[ ! -f "$RUNTIME_DIR/overlay_toolchain/psxrecomp-game" ]]; then
  mkdir -p "$RUNTIME_DIR/overlay_toolchain"
  cp -R "$ROOT_DIR/psxrecomp/overlay_toolchain/include" "$RUNTIME_DIR/overlay_toolchain/"
  echo "/usr/bin/clang" > "$RUNTIME_DIR/overlay_toolchain/compiler.txt"
  find "$ROOT_DIR/build-xcode" -type f \( -name "psxrecomp-game" -o -name "psxrecomp-bios" \) \
    -exec cp -f {} "$RUNTIME_DIR/overlay_toolchain/" \;
fi

# 2. On first deployment with user's disc present, verify & generate native shards locally
if [[ -f "$TRACK1" && ! -f "$RUNTIME_DIR/.first_run_generated" ]]; then
  (cd "$RUNTIME_DIR" && python3 "$ROOT_DIR/psxrecomp/psxrecomp_cli.py" verify-disc)
  (cd "$RUNTIME_DIR" && python3 "$ROOT_DIR/psxrecomp/psxrecomp_cli.py" generate)
  touch "$RUNTIME_DIR/.first_run_generated"
fi

# 3. Pre-warm Track 01 into macOS RAM page cache for zero-latency reads
if [[ -f "$TRACK1" ]]; then
  cat "$TRACK1" > /dev/null &
fi

cd "$RUNTIME_DIR"
exec "./Mortal_Kombat_Trilogy_Recompiled" "$@"
