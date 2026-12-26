# Holykeebs Sweeq — ZMK + Colemak/Callum

A 34-key wireless split configuration for the **diode-matrix Holykeebs Sweeq**,
with a **nice!nano v2-pin-compatible nRF52840 controller on each half**.
The left half is the USB/Bluetooth central; the right half connects over BLE.

- Five JSON-defined layers: Base, Function (tri-layer), Symbols, Navigation and Numbers.
- QWERTY-position firmware keycodes; the host applies standard Colemak once.
- Callum-style one-shot modifiers (no Base home-row modifiers) + Caps Word (`&caps_word`).
- Press both inner thumbs (`Enter + Space`) to send `Shift+Space` for language switching.
- Battery reporting and guarded travel sleep.
- [Editable profiles and live layout overview](layouts/preview/README.md).

## 1. Check the hardware

Use `nice_nano_v2` only if your clone has the same GPIO-to-header mapping and a
compatible Adafruit nRF52 UF2 bootloader. “Pro Micro nRF52840” describes several
boards; check the seller's schematic/pinout and the bootloader's `INFO_UF2.TXT`.
The firmware images target **nRF52840, application address `0x26000`**.
Controller footprint compatibility alone does not establish GPIO or bootloader
compatibility.

The pin table in [docs/wiring.md](docs/wiring.md) lists the required nRF GPIOs.
Check controller orientation and continuity with power disconnected before
installing or flashing. The wiring source is `keyboards/holykeebs/sweeq`.
Its QMK RP2040 GPIO names are translated to the matching Pro Micro header
positions for the nRF52840 controller. This PCB uses four row pins, five column
pins and switch diodes.
The shield/build names remain `holykeebs_sweep_left` and `holykeebs_sweep_right`.

For wireless use, power both halves independently. Connect a battery only to
the controller's documented battery terminals, with verified polarity and a
charger appropriate to that cell. Leave the TRRS cable disconnected: the split
transport here is BLE, not QMK serial.

Battery reporting is enabled on both halves, sampled every 60 seconds using
the `nice_nano_v2` target's internal nRF52840 VDDH sensor. The left central also
fetches and exposes the right half's battery level over BLE. Many hosts display
only the left battery; reading both may require a BLE utility.
Percentages assume the controller connects the battery to VDDH as on a
nice!nano v2; clones with different power wiring may report inaccurate levels.
External-power switching remains disabled because clone circuits differ.
Sleep is enabled after 15 minutes idle; a key wakes the keyboard.
For carrying the keyboard, use the guarded travel-sleep chords described below.

## 2. Build

### GitHub Actions

1. Push this repository to GitHub. Keep `config`, `layouts`, `scripts`, `src`,
   `zephyr`, `dts`, `CMakeLists.txt`, `Kconfig`, `tests` and `.github` together.
2. Open **Actions → Build firmware** and run the workflow, or push a change.
3. Download and unzip the **firmware** artifact from the successful run.

It contains:

```text
holykeebs-sweep-left.uf2
holykeebs-sweep-right.uf2
settings-reset.uf2
```

The build workflow and ZMK source are pinned to **ZMK v0.3.0**, which supports the
Mouse movement and scrolling bindings. Keep the `nice_nano_v2` board name with this release;
newer ZMK documentation may show a different board naming scheme.

### Local build

First install the [ZMK native toolchain](https://zmk.dev/docs/development/local-toolchain/setup/native)
or use a ZMK development container. The environment needs West, CMake, Ninja,
Python dependencies, and an ARM toolchain compatible with Zephyr 3.5.

Use an activated Python virtual environment for pip and West. From this
repository root, initialize a **separate sibling workspace** so Zephyr's
checkout does not collide with this repository's `zephyr/module.yml`:

```sh
repo="$PWD"
workspace="$(dirname "$repo")/sweep-workspace"
mkdir -p "$workspace/config"
cp config/west.yml "$workspace/config/west.yml"
west init -l "$workspace/config"
cd "$workspace"
west update
west zephyr-export
python3 -m pip install -r zephyr/scripts/requirements-base.txt
bash "$repo/scripts/build.sh" "$workspace"
```

Run `west init` only once. For subsequent builds, update the workspace's
`config/west.yml` from this repository if the manifest changes, run `west update`
inside that workspace, then run the build script. An existing workspace using
this manifest can be passed directly:

```sh
# From this repository root:
bash scripts/build.sh /absolute/path/to/sweep-workspace
```

Outputs are in `firmware/`; pristine build trees are in `.build/`.
The script checks the ZMK revision before building.

## 3. Flash and pair

1. Connect one controller to USB using a data cable.
2. Enter its UF2 bootloader, normally by pressing reset twice quickly. If there
   is no button, follow the controller's instructions for briefly connecting
   **RST to GND** twice.
3. Copy `holykeebs-sweep-left.uf2` to the **left** controller's bootloader drive.
4. Repeat with `holykeebs-sweep-right.uf2` on the **right** controller.
5. Power both halves on. They automatically pair with each other.
6. For USB typing, connect the **left** half to the host. For wireless typing,
   pair **HK Sweep** in the host's Bluetooth settings.

The right half is a peripheral, not a second host keyboard. USB on that half
does not provide normal keyboard output to the host.

### Bluetooth radio compatibility

Both halves use the **1 Mbps BLE PHY** (`CONFIG_BT_CTLR_PHY_2M=n`) for reliable
host interoperability. Some controllers repeatedly time out after switching to
2 Mbps; disabling that PHY is a
[documented ZMK workaround](https://github.com/zmkfirmware/zmk/blob/main/docs/docs/troubleshooting/connection-issues.mdx#additional-bluetooth-options).
Flash the matching left/right images to apply the radio configuration; existing
Bluetooth bonds are retained.

### Activate battery reporting

Flash the left and right UF2 images to their respective halves,
then restart both halves and reconnect **HK Sweep** over Bluetooth.
Allow at least 60 seconds for a battery sample. On Linux, find the keyboard's
address with `bluetoothctl devices`, then use `bluetoothctl info <address>`
to check the host-visible battery percentage. `upower -d` may also list it.
If battery services remain missing after reconnecting, forget and re-pair
the keyboard to refresh the host's cached GATT services.

### Travel sleep and wake

Each half has its own **physical QWERTY-position chord**:

| Half | Physical ZMK positions | Labels with this host's Colemak layout |
| --- | --- | --- |
| Left | `A S D F` | `A R S T` |
| Right | `J K L ;` | `N E I O` |

On battery power, hold **only those four keys on that half for one second**,
then release all four. That half enters nRF52840 **SYSTEM OFF**. Repeat on the
other half to pack both away. Other keys on that same half cancel the hold;
pressing another key while releasing the qualified chord also cancels sleep.
The keys keep their normal keymap bindings while the keyboard is awake.

To wake, press the same four keys together, hold for one second, then release.
The guard checks the local matrix before Bluetooth, USB and battery-reporting
timers start, so the wake chord does not type or need the other half to be awake.
The one-second wake timer starts when startup can scan the full chord;
bootloader/startup time is additional.
Assemble all four within one second of the guard starting, and release within
the ten-second attempt window. A debounced extra key, an early release, or a timeout
returns the half to SYSTEM OFF without enabling Bluetooth or typing.

The wake guard requires each raw matrix state to settle for **30 ms** before
acting on it. Brief contact bounce is filtered out.
Confirmed changes use their first-observed timestamp, so debounce does not
turn a short hold into a valid one-second hold. The sleep chord uses the normal
matrix scanner's existing **5 ms press/release debounce**.

Any key in **ARST** on the left or **NEIO** on the right (physical `ASDF` /
`JKL;`) can initiate wake validation using the existing matrix pins.
All four keys are still required to complete the one-second hold: the hardware
trigger is any-of-four, not an all-four AND condition. A failed attempt goes
back to sleep waiting for all held chord keys to release, avoiding a repeated
reboot loop under sustained bag pressure. There is no periodic scanning or
radio activity while in SYSTEM OFF; a wake attempt briefly powers the CPU to
validate the chord.

USB power prevents manual travel sleep. For recovery from a travel lock,
connect USB and reset once; USB-powered startup clears the lock. Double-reset
into the UF2 bootloader also remains available for reflashing.
The lock is stored separately from Bluetooth bonds and survives reset.

The normal 15-minute inactivity sleep remains a separate any-key-wake mode.
Enter travel sleep explicitly before carrying the keyboard. The standalone
right USB test and settings-reset images do not use the travel guard.

Implementation: `src/sweep_power.c` wraps the matrix scanner; the portable
hold/wake state machines are in `src/sweep_chord.h` and `src/sweep_wake.h`.
`zephyr/module.yml` lets both the local scripts and pinned GitHub workflow load
the feature without modifying the upstream ZMK checkout.

### Recover stale Bluetooth bonds

If Bluetooth is connected but typing stops, first select the host's active
profile: hold the left inner Enter thumb (Function) and tap K for **BT0**.
An inactive host profile can remain connected without receiving key output.

If the halves do not connect:

1. Forget **HK Sweep** on the host.
2. Flash `settings-reset.uf2` to **both** controllers and let it run on each.
3. Re-enter each bootloader and flash its normal left/right image.
4. Restart both halves together, then pair the host again.

Settings reset erases stored Bluetooth bonds and other persistent ZMK settings.
It is a temporary recovery image, not the keyboard firmware.
See [ZMK connection recovery](https://zmk.dev/docs/troubleshooting/connection-issues).

### Test the right half directly over USB

Build the separate standalone test image with:

```sh
bash scripts/build-right-usb-test.sh /absolute/path/to/sweep-workspace
```

Flash `firmware/holykeebs-sweep-right-usb-test.uf2` to the right controller.
It appears as **HK Right Test** and types directly over USB without the left
half. A fresh build uses the current generated keymap with a Colemak host layout.
The right top row is `J L U Y '`. Split support and persistent settings are disabled.

After testing, reflash **`firmware/holykeebs-sweep-right.uf2`** to restore the
normal split peripheral. The standalone test does not load or overwrite the
saved split bonds. The normal build script and GitHub build matrix do not select
this test configuration.

## 4. Layout and host input

The firmware emits **QWERTY-position keycodes**. Keep the host input layout set
to **standard Colemak**: the host performs the letter mapping exactly once.
The compiler also adapts semicolon/colon to their Colemak host positions.
The editable profiles retain host-visible Colemak labels.

The editable source is `layouts/preview/[0-9][0-9]-*.json`. Regenerate the
firmware keymap and preview with:

```sh
python3 scripts/compile_preview.py
python3 scripts/preview_keymap.py
```

The normal build script regenerates `config/holykeebs_sweep.keymap` before
building. Check that it is current with
`python3 scripts/compile_preview.py --check`. Do not hand-edit that generated
keymap. The [layout guide](layouts/preview/README.md) describes all six layers,
punctuation relationships, thumb exceptions and per-key timing.

Host-visible Base:

```text
 Q  W  F  P  G       J  L  U  Y  '
 A  R  S  T  D       H  N  E  I  O
 Z  X  C  V  B       K  M  ,  .  /
      Bksp Enter      Space Shift(OS)
```

The corresponding raw firmware rows are:

```text
 Q  W  E  R  T       Y  U  I  O  '
 A  S  D  F  G       H  J  K  L  ;
 Z  X  C  V  B       N  M  ,  .  /
```

| Thumb | Tap | Hold |
| --- | --- | --- |
| Left outer | Backspace | Navigation |
| Left inner | Enter | Numbers |
| Right inner | Space | Symbols |
| Right outer | One-shot Shift (`&sk LSHIFT`) | Shift |

Hold **Navigation + Symbols** (left outer + right inner thumbs) together to
activate **Function** via ZMK `conditional_layers`.

**Language switch:** on Base, press the two **inner thumbs (Enter + Space)**
within **100 ms** of each other. The chord sends one `Shift+Space` tap on press,
without sending Enter/Space or activating their layers.

Base has **no home-row modifiers**: all 30 finger keys are plain taps.
One-shot modifiers (`&sk` GUI/Alt/Ctrl/Shift, 1000 ms release, `quick-release`,
`ignore-modifiers`) live on the left home row of Navigation and Numbers, plus
one-shot Shift on the right outer Base thumb.

Base typing combos (25 ms):
- `W + F` = Escape (tap-only)
- `F + P` = `!` (tap-only)
- `W + F + P` = Caps Lock (tap-only)
- `U + Y` = **Caps Word** (`&caps_word`, also directly on Navigation `W`)

Navigation puts one-shot modifiers on the left home row, `Undo/Cut/Copy/Paste/Redo`
on the left bottom row, `Esc` and `Caps Word` on the left top row, plain repeatable
arrows on `H/N/E/I`, `Home/PgDn/PgUp/End/Del` above, and `Tab` on the right outer thumb.
Numbers puts a 3×3 numpad (`789/456/123` + `0` on right inner thumb) and arithmetic
operators on the right hand, with matching one-shot modifiers on the left home row.
Symbols groups all 30 non-comma/dot US symbols with `!@#$%^&*` on top, five vertical
unshifted/shifted pairs on the left, and stacked `{}` / `()` / `[]` brackets on the right.

**Bluetooth management:** hold Navigation + Symbols for Function. J/H/K select profiles 2/1/0.
One-shot Shift + H selects profile 1 and clears its bond. The default profile after a
settings reset is 0. The host sees the keyboard as **HK Sweep**.

**Bootloader:** double-reset the controller physically. The current five-layer
layout does not bind bootloader entry to a typing key.

## 5. Verify

Source checks require Python and a C compiler (`cc`) for the portable
sleep/wake state-machine tests:

```sh
python3 -m unittest discover -s tests -v
```

After building only the left target:

```sh
SWEEP_LEFT_BUILD_DIR=.build/left python3 -m unittest discover -s tests -v
```

After building both targets:

```sh
SWEEP_BUILD_DIR=.build python3 -m unittest discover -s tests -v
```

The left-only suite checks QWERTY-position keycodes, all Base/Numbers/Symbols taps
against the editable profiles, modifier and thumb timing, mouse bindings,
matrix wiring, battery settings, and every UF2 block. The ordinary tests also
exercise the portable travel-sleep/wake state machines and live preview.
The optional standalone right-USB check uses `SWEEP_RIGHT_USB_TEST_BUILD_DIR`.

After flashing, test all 34 positions, thumb taps/holds, typing combos,
home-row modifiers, inner-thumb language switching, Mouse toggle/movement/scrolling/buttons,
USB output, and BLE output.
For travel mode, disconnect USB and test each half independently: a short hold
must not sleep/wake it; an extra key must cancel; the one-second chord followed
by release must sleep/wake it. USB plus reset recovers a travel-locked half.
Measure actual battery current before relying on travel-mode power consumption.

## Sources and attribution

- [Holykeebs QMK Sweeq definition](https://github.com/holykeebs/qmk_firmware/blob/95a85359aeaa22bb9a2eb8c58e619a71d348ad14/keyboards/holykeebs/sweeq/keyboard.json):
  wiring source, revision `95a85359aeaa22bb9a2eb8c58e619a71d348ad14`.
- [Sweeq PCB](https://github.com/idank/keyboards/blob/f149b9b84515ff7f8c9e50f1673a0d941eba4377/sweeq/sweeq.kicad_pcb):
  independently confirms row/column nets at the Pro Micro header.
- [vpzed/zmk_sweep](https://github.com/vpzed/zmk_sweep/tree/bace3933b6b6e330ed2ddd68a339740969d1445d):
  reference for Sweep + `nice_nano_v2` split builds and 5 ms debounce.
- [Manna Harbour's Miryoku ZMK](https://github.com/manna-harbour/miryoku_zmk/tree/559aa4beae75cb3206ab411b7da2adb9665c6896):
  Navigation and Mouse design reference.
- [Mini-ryoku](https://github.com/ChuseCubr/mini-ryoku/tree/7a710dde8718acfabfd5125f6926116f3b5d229d):
  Base and typing-combo design, copyright 2023 ChuseCubr, GPL-2.0-or-later.
- [Selenium](https://github.com/OneDeadKey/zmk-config-aekeynox/tree/3cadeede766f31bc1e34d7c9d8ee918073cf8478):
  Function, Numbers and Symbols design; see
  [the MIT notice](layouts/preview/SELENIUM-LICENSE).
- [ZMK v0.3.0](https://github.com/zmkfirmware/zmk/tree/edf5c0814fd3ea202e43aad2d68fd32e882a518c).

The shield definitions and Mini-ryoku-derived layout are GPL-2.0-or-later; see
`COPYING`. Selenium-derived profiles include their MIT attribution.
