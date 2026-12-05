#!/usr/bin/env bash
# Reproduce source (SW nested mouse/) and standalone (flat) outputs, then compare.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
source_repo="$root/.deps/source"
library="$root/.deps/library"
build_tools="$root/.deps/build-tools"
artifacts="$root/artifacts"
mkdir -p "$artifacts"
git -C "$root" rev-parse HEAD > "$artifacts/destination-revision.txt"
git -C "$source_repo" rev-parse HEAD > "$artifacts/source-revision.txt"

LIBRARY_REF=75ca79338607d014f96ca0aa0fdbeac130050ae1
BUILD_TOOLS_REF=3b97d05f6cf80709f677e56f173c223b32064c65

link_shared() {
  # Flattened ism-kicad-library checkout root exposes kicad/ → common/kicad/.
  rm -f "$root/common"
  ln -s "$library" "$root/common"
  # Flattened ism_hw/util.REPO_ROOT is parents[2] of ism_hw/ → .deps when scripts/
  # is the build-tools checkout root. Mirror the library there for ISM_SYM loads.
  rm -f "$root/.deps/common"
  ln -s "$library" "$root/.deps/common"
  # Flattened ism-hardware-build-tools checkout root is the former scripts/ tree.
  # Symlink it as scripts/, then overlay the device-owned flat generator.
  local device_gen
  device_gen="$(mktemp)"
  cp "$root/scripts/build_mouse.py" "$device_gen"
  rm -rf "$root/scripts"
  ln -s "$build_tools" "$root/scripts"
  cp "$device_gen" "$root/scripts/build_mouse.py"
  rm -f "$device_gen"
  git -C "$library" rev-parse HEAD | tee "$artifacts/library-revision.txt"
  git -C "$build_tools" rev-parse HEAD | tee "$artifacts/build-tools-revision.txt"
  test "$(cat "$artifacts/library-revision.txt")" = "$LIBRARY_REF"
  test "$(cat "$artifacts/build-tools-revision.txt")" = "$BUILD_TOOLS_REF"
  test -d "$root/common/kicad"
  test -f "$root/.deps/common/kicad/ISM.kicad_sym"
  test -f "$root/scripts/ism_hw/__init__.py"
  test -f "$root/scripts/build_mouse.py"
}

build_firmware() {
  local project="$1" label="$2" work="$3"
  (
    trap 'rm -rf -- "$work/source" "$work/build"' EXIT
    cp -a "$project/firmware" "$work/source"
    cmake -S "$work/source" -B "$work/build" -G Ninja -DPICO_BOARD=pico
    cmake --build "$work/build" --target ism_mouse
    test -s "$work/build/ism_mouse.uf2"
    cp "$work/build/ism_mouse.uf2" "$artifacts/$label.uf2"
  )
}

generate_board() {
  local project="$1" generator="$2" helpers="$3" label="$4"
  local output="$artifacts/$label"
  mkdir -p "$output"
  rm -f "$project"/kicad/{erc,drc}.rpt \
    "$project"/kicad/ism-mouse.kicad_{pcb,sch,pro} \
    "$project"/fab/{BOM.csv,ism-mouse-cpl.csv,ism-mouse-gerbers.zip}
  PYTHONPATH="$helpers" /usr/bin/python3 "$generator" 2>&1 | tee "$output/generator.log"
  cp "$project"/kicad/{erc,drc}.rpt \
    "$project"/kicad/ism-mouse.kicad_{pcb,sch,pro} \
    "$project"/fab/{BOM.csv,ism-mouse-cpl.csv,ism-mouse-gerbers.zip} \
    "$output/"
}

export_shell() {
  local project="$1" label="$2"
  local output="$artifacts/$label"
  mkdir -p "$output"
  rm -f "$project"/shell/mouse_case_{bottom,top}.{stl,step}
  bash "$project/shell/export.sh"
  for name in mouse_case_bottom mouse_case_top; do
    for extension in stl step; do
      test -s "$project/shell/$name.$extension"
      cp "$project/shell/$name.$extension" "$output/"
    done
  done
}

case "${1:-}" in
  firmware)
    firmware_work="$(mktemp -d "$root/.deps/firmware-parity.XXXXXX")"
    build_firmware "$source_repo/mouse" source "$firmware_work"
    build_firmware "$root" destination "$firmware_work"
    sha256sum "$artifacts"/{source,destination}.uf2
    cmp "$artifacts"/{source,destination}.uf2
    ;;
  board)
    link_shared
    # Source monorepo still nests the device and ships its own common/ + scripts/.
    generate_board \
      "$source_repo/mouse" \
      "$source_repo/scripts/build_mouse.py" \
      "$source_repo/scripts" \
      source
    # Standalone flat tree: scripts/ → pinned build-tools (+ overlaid flat generator).
    generate_board \
      "$root" \
      "$root/scripts/build_mouse.py" \
      "$root/scripts" \
      destination
    PYTHONPATH="$root/scripts" /usr/bin/python3 "$root/.github/compare-parity.py" board \
      "$artifacts/source" "$artifacts/destination"
    ;;
  mechanical)
    export_shell "$source_repo/mouse" source
    export_shell "$root" destination
    /usr/bin/python3 "$root/.github/compare-parity.py" mechanical \
      "$artifacts/source" "$artifacts/destination"
    ;;
  *)
    echo "Expected firmware, board, or mechanical" >&2
    exit 2
    ;;
esac
