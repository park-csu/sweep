#!/usr/bin/env bash
set -euo pipefail

# Run inside an initialized ZMK/Zephyr build environment.
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
workspace="${1:?Usage: bash scripts/build.sh /absolute/path/to/west-workspace}"
workspace="$(cd -- "$workspace" && pwd)"
expected=edf5c0814fd3ea202e43aad2d68fd32e882a518c
actual="$(git -C "$workspace/zmk" rev-parse HEAD)"
if [[ "$actual" != "$expected" ]]; then
    printf 'Expected ZMK %s; found %s. Use config/west.yml.\n' "$expected" "$actual" >&2
    exit 1
fi
python3 "$root/scripts/compile_preview.py"
mkdir -p "$root/firmware"
cd "$workspace"
for side in left right; do
    west build -p always -s zmk/app -d "$root/.build/$side" -b nice_nano_v2 -- \
        -DZMK_CONFIG="$root/config" -DZMK_EXTRA_MODULES="$root" \
        -DSHIELD="holykeebs_sweep_$side"
    cp "$root/.build/$side/zephyr/zmk.uf2" "$root/firmware/holykeebs-sweep-$side.uf2"
done
west build -p always -s zmk/app -d "$root/.build/settings-reset" -b nice_nano_v2 -- \
    -DSHIELD=settings_reset
cp "$root/.build/settings-reset/zephyr/zmk.uf2" "$root/firmware/settings-reset.uf2"
python3 - "$root/firmware" <<'PY'
import hashlib
from pathlib import Path
import sys

root = Path(sys.argv[1])
lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
         for p in sorted(root.glob("*.uf2"))]
(root / "SHA256SUMS").write_text("".join(lines))
PY
printf 'Firmware written to %s/firmware/\n' "$root"
