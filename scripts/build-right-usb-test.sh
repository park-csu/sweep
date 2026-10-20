#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
workspace="${1:?Usage: bash scripts/build-right-usb-test.sh /absolute/path/to/west-workspace}"
workspace="$(cd -- "$workspace" && pwd)"
expected=edf5c0814fd3ea202e43aad2d68fd32e882a518c
actual="$(git -C "$workspace/zmk" rev-parse HEAD)"
if [[ "$actual" != "$expected" ]]; then
    printf 'Expected ZMK %s; found %s. Use config/west.yml.\n' "$expected" "$actual" >&2
    exit 1
fi
python3 "$root/scripts/compile_preview.py"
cd "$workspace"
west build -p always -s zmk/app -d "$root/.build/right-usb-test" -b nice_nano_v2 -- \
    -DZMK_CONFIG="$root/config" -DZMK_EXTRA_MODULES="$root" \
    -DSHIELD=holykeebs_sweep_right \
    -DEXTRA_DTC_OVERLAY_FILE="$root/config/right_usb_test.overlay" \
    -DEXTRA_CONF_FILE="$root/config/right_usb_test.conf"
mkdir -p "$root/firmware"
cp "$root/.build/right-usb-test/zephyr/zmk.uf2" \
    "$root/firmware/holykeebs-sweep-right-usb-test.uf2"
python3 - "$root/firmware" <<'PY'
import hashlib
from pathlib import Path
import sys

root = Path(sys.argv[1])
lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
         for p in sorted(root.glob("*.uf2"))]
(root / "SHA256SUMS").write_text("".join(lines))
PY
printf 'Standalone test image: %s/firmware/holykeebs-sweep-right-usb-test.uf2\n' "$root"
