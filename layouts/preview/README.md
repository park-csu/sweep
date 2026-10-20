# Colemak + Selenium preview

This six-layer, 34-key layout uses Colemak letters, home-row modifiers, and
[Selenium](https://onedeadkey.github.io/selenium/)-derived Function, Symbols and
Numbers layers. Symbols rearranges Selenium's complete symbol set for consistency
with Numbers.

These profiles generate both the preview and `config/holykeebs_sweep.keymap`.
Refreshing the images alone does not regenerate or flash firmware.

The source is
[OneDeadKey/zmk-config-aekeynox](https://github.com/OneDeadKey/zmk-config-aekeynox),
commit `3cadeede766f31bc1e34d7c9d8ee918073cf8478`. Reference files are
`include/aekeynox/selenium.keymap` and `include/aekeynox/aliases/qwerty.h`.

| Editable profile | Layout |
| --- | --- |
| `00-base.json` | Colemak; Numbers/Function on left thumbs, Navigation/Symbols on right |
| `01-fun.json` | Left 3×4 F-key grid; vertically paired volume/brightness controls |
| `02-sym.json` | All 30 symbols; shifted NumRow home row and aligned punctuation |
| `03-nav.json` | Miryoku-inspired home-row modifiers and plain arrows |
| `04-num.json` | Home-row digits, shifted digits above, matching arithmetic/punctuation |
| `05-mouse.json` | Miryoku-style right-hand movement/scrolling, left-hand modifiers and thumb clicks |

## Thumb controls

Base thumb taps and holds are:

| Thumb | Tap | Hold |
| --- | --- | --- |
| Left outer | Backspace | Numbers |
| Left inner | Enter | Function |
| Right inner | Tab | Navigation |
| Right outer | Space | Symbols |

Tap both outer thumbs together to **toggle Mouse**. Repeat the chord to return
to Base. This is a tap chord, not a requirement to keep both thumbs held.

Layer thumb taps are:

| Layer | Left outer | Left inner | Right inner | Right outer |
| --- | --- | --- | --- | --- |
| Function | Delete | — | Tab | Space |
| Symbols | Backspace | Space | Tab | — |
| Navigation | Backspace | Enter | — | Space |
| Numbers | — | Enter | Tab | Space |
| Mouse | Left click | Middle click | Base | Right click |

An inactive thumb is the layer's held activator. The other thumb key on that
same hand is not independently usable with the holding thumb.

- Symbols puts Backspace and Space under the free left thumb. Release Symbols
  to tap the normal Enter key.
- Numbers puts Tab and Space under the free right thumb. For Backspace or Enter,
  release Numbers first. Numeric correction uses release–tap Backspace–hold
  Numbers again.
- Function puts Tab and Space under the free right thumb. Its Delete thumb is
  on the holding hand; use the quote-position Delete while holding Function.
- Navigation puts Backspace and Enter under the free left thumb.
- Mouse is toggled, leaving both thumbs free. Hold the left outer left-click
  thumb while moving with the right fingers to drag. The right inner Base thumb
  exits Mouse without emitting Backspace.

## Finger keys and consistency

On Base, Function, Symbols and Numbers, modifier positions are fixed:
GUI/Alt/Ctrl/Shift on A/R/S/T and Shift/Ctrl/Alt/GUI on N/E/I/O.
D/H have no modifier holds. All use left-side modifier codes.
There is no AltGr; the W/Y-position actions are plain taps.

Those four layers use home-row mod-taps. Navigation instead supplies dedicated
left home-row modifiers and plain right home-row arrows, with no right-side
modifiers. Mouse also supplies dedicated left home-row modifiers.
Bottom-row keys are plain letters/punctuation on Base, punctuation on
Numbers/Symbols, and media keys on Function. Navigation's bottom finger row is
inactive; Mouse uses its right bottom row for scrolling.

Symbols uses this arrangement (modifier holds omitted):

```text
- = { } `    \ ; [ ] '
! @ # $ %    ^ & * ( )
~ " _ + |    ? : < > /
```

All 30 symbols fit the finger keys without manually holding Shift. The home row
matches the shifted forms of Numbers' `1234567890`. Pairs are adjacent: `{}`
on F/P, `[]` on U/Y, `()` on I/O and `<>` on comma/dot.

Numbers supplies raw punctuation; Symbols supplies its conventional US shifted
form at the same key:

| Base position | Numbers | Symbols |
| --- | --- | --- |
| Z | `` ` `` | `~` |
| X | `'` | `"` |
| C | `-` | `_` |
| V | `=` | `+` |
| B | `\` | `\|` |
| K | `/` | `?` |
| comma | `,` | `<` |
| period | `.` | `>` |

This extends the same number/shifted-symbol principle used on the home row.
The adjacent minus/equals arrangement is also used by
[Callum's 34-key layout](https://github.com/callum-oakley/keymap);
[Shweep](https://github.com/malparty/shweep/blob/main/keymap.c) likewise places
several raw and shifted punctuation forms at matching Number/Symbol positions.

Plain minus and equals are on Symbols' Q/W; backslash and semicolon are on
J/L. All 30 symbols are available without manually holding Shift.
Numbers keeps comma, dot and slash at their
Base positions, with colon on M; colon and that slash position are identical
on Symbols. Numbers' K-position slash is an additional plain key. To enter plus,
use Symbols' V or Shift with Numbers' equals key.

Function uses Selenium's F1–F4 / F5–F8 / F9–F12 grid, Scroll Lock on D and
Pause on B. Volume up/down use U/comma; brightness up/down use Y/dot. Both
directions are plain keypresses so a hold can reach the host's repeat behavior.
Mute/Ctrl and Lock/Alt occupy E/I. Play/Shift and PrtSc/GUI complete the right
home-row mod-taps; F5–F8 provide GUI/Alt/Ctrl/Shift on the left.

PrtSc is on O in Function and Navigation; Delete stays on quote in both.
Function has a second Delete on its left outer thumb. Bluetooth controls are
BT0–BT2, with Shift + BT1 clearing that profile.

### Miryoku reference for Navigation

[Miryoku's reference manual](https://github.com/manna-harbour/miryoku/blob/master/docs/reference/readme.org#details)
uses dedicated modifiers opposite plain navigation keys, preserving immediate
arrow auto-repeat. The design reference is
[`MIRYOKU_ALTERNATIVES_NAV_VI`](https://github.com/manna-harbour/miryoku_zmk/blob/559aa4beae75cb3206ab411b7da2adb9665c6896/miryoku/miryoku_babel/miryoku_layer_alternatives.h),
with left GUI/Alt/Ctrl/Shift and right Left/Down/Up/Right.

The adapted Navigation home row is:

```text
GUI Alt Ctrl Shift — | ← ↓ ↑ → PrtSc
```

There are no arrow mod-taps. Hold Ctrl or Shift on the left while pressing or
holding an arrow on the right. Navigation provides Backspace on the left outer
thumb. Q is inactive; Escape is the Base-only W+F combo.
Home/Page Down/Page Up/End are on J/L/U/Y.

The right inner Tab thumb activates Navigation. Its entire bottom finger row
is inactive.

### Separate Mouse layer

The reference is
[`MIRYOKU_ALTERNATIVES_MOUSE_VI`](https://github.com/manna-harbour/miryoku_zmk/blob/559aa4beae75cb3206ab411b7da2adb9665c6896/miryoku/miryoku_babel/miryoku_layer_alternatives.h).
Movement mirrors the home-row arrows; scrolling is below.
The layer has no mod-taps, so movement, scrolling and button holds repeat or
remain held normally.

```text
—     —    —     —     — | Redo   Paste   Copy   Cut    Undo
GUI   Alt  Ctrl  Shift — | ←ptr   ↓ptr    ↑ptr   →ptr   —
—     —    —     —     — | ←wheel ↓wheel  ↑wheel →wheel —
```

Thumbs, left to right: **Left click, Middle click, Base, Right click**.
Q is inactive; the right inner Base thumb exits Mouse. Clipboard shortcuts use
Ctrl+Shift+Z and Ctrl+V/C/X/Z. Thumb placement and the toggle activation adapt Miryoku's
three-button thumb arrangement to four physical thumbs.

## Timing and combos

Base metadata records default timing: 150 ms tapping term, 100 ms quick-tap,
permissive hold, and a 25 ms combo term.

Per-key `tap_hold` properties override those defaults:

- All four Base layer thumbs use a 150 ms tapping term and **zero quick-tap**.
  Tapping then immediately holding selects the layer instead of repeating the
  tap action. For repeated Backspace, use the plain Backspace on Symbols or
  Navigation.
- Base home-row mod-taps use a **200 ms tapping term**, 100 ms quick-tap and
  balanced behavior. `preview.hrm_guards` adds opposite-hand triggers, evaluated
  on release, and a 125 ms prior-idle guard. Pause briefly after typing before
  starting a modifier chord. Function home-row mods retain balanced 150/100 ms.
- Symbols and Numbers home-row mod-taps use a **200 ms tapping term**,
  100 ms quick-tap, and neither permissive hold nor hold-on-other-key-press.
  Short sequences favor characters; deliberately hold the key for the modifier.
  Tap-then-hold remains available for character repetition. Their bottom-row
  punctuation has no tap-hold timing.

These properties are exported into `layout-map.json` and translated into ZMK
hold-tap behaviors by `scripts/compile_preview.py`. The renderer itself does not
execute key timing.

Three Mini-ryoku-derived combos are **Base-only and tap-only**:

- W+F = Escape
- F+P = `!`
- W+F+P = Caps Lock

Minus and quote are direct keys.

The separate **Backspace + Space outer-thumb chord** toggles Mouse from Base
or Mouse. Its profile metadata records physical positions 30/33 and a 100 ms
chord window. It toggles immediately on press, once per chord, regardless of
how long the thumbs remain held. It is inactive on other layers. Both the combo
panel and generated `thumb_chords` metadata describe this toggle.

## Edit and refresh

Edit a profile JSON, then run from the project root:

```sh
python3 scripts/preview_keymap.py
```

Generate the six-layer firmware keymap, including the Mouse toggle and Base
home-row guards:

```sh
python3 scripts/compile_preview.py
```

Both build scripts run this compiler before building. The firmware emits
**QWERTY-position keycodes** for a **standard Colemak host input layout**.
The compiler translates logical letter and semicolon/colon codes so the host
applies Colemak exactly once.

The script reads all `NN-layer.json` profiles and refreshes the two-column
[overview](all-layers.png), individual PNGs, SVG, overview JSON and metadata in
place. Source profiles remain untouched and no backups are created.
Rendering requires Inkscape.

Each KLE row is `[properties, "legend"]`; `\n` separates tap and hold legends.
`x` is horizontal position, `y` is relative to the next row position, `c` is
color, and `w`/`h` are size. Keep the one-key-per-row format.

Legends drive the image. `qmk` records logical QMK keycodes; `zmk` records
logical ZMK bindings. Optional `tap_hold` records a per-key timing
override. Source provenance is in each imported profile and Base's preview
metadata. Labels show host-visible Colemak actions; the QMK/ZMK references
describe logical US keycodes before the compiler's host-layout translation.

Top legends show taps; bottom legends show holds or shifted actions. `—` is
inactive and `▽` means transparent. These profiles are the editable layout source;
the generated firmware keymap is `config/holykeebs_sweep.keymap`.

Selenium reference code is MIT-licensed; see [SELENIUM-LICENSE](SELENIUM-LICENSE).
The Mini-ryoku-derived design is copyright 2023 ChuseCubr,
GPL-2.0-or-later; see the repository's `COPYING`.
