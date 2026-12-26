# Colemak + Callum Preview

This five-layer, 34-key layout uses pure Colemak letters on Base (zero home-row
modifiers), Callum-style one-shot modifiers (`&sk`), Caps Word (`&caps_word`),
a right-hand 3×3 numpad, grouped symbols, and a `NAV + SYM → FUN` tri-layer.

These profiles generate both the preview and `config/holykeebs_sweep.keymap`.
Refreshing the images alone does not regenerate or flash firmware.

| Editable profile | Layout |
| --- | --- |
| `00-base.json` | Pure Colemak (no HRM); Nav/Num on left thumbs, Sym/OS-Shift on right |
| `01-fun.json` | Tri-layer (`Nav + Sym`): F1–F12 + Caps on left, BT & Media on right |
| `02-sym.json` | All 30 symbols: `!@#$%^&*` top, vertical shift pairs left, stacked brackets right |
| `03-nav.json` | Left one-shot mods + Esc/CapsWord + Undo/Cut/Copy/Paste/Redo; right arrows |
| `04-num.json` | Left one-shot mods; right 3×3 numpad (`789/456/123` + thumb `0`) & arithmetic |

## Thumb controls

| Thumb | Tap | Hold |
| --- | --- | --- |
| Left outer | Backspace | Navigation |
| Left inner | Enter | Numbers |
| Right inner | Space | Symbols |
| Right outer | One-shot Shift (`&sk LSHIFT`) | Shift |

- **Function (Tri-layer):** hold **Navigation** (left outer) and **Symbols**
  (right inner) together in either order.
- **Language switch:** press both **inner thumbs (Enter + Space)** within 100 ms
  on Base to send one `Shift+Space` tap.

## Combos (Base only)

- `W + F` → `Esc` (25 ms, tap-only)
- `F + P` → `!` (25 ms, tap-only)
- `W + F + P` → `Caps Lock` (25 ms, tap-only)
- `U + Y` → `Caps Word` (`&caps_word`, 25 ms)
- `Enter + Space` → `Shift+Space` (100 ms inner-thumb chord)

## Edit and refresh

```sh
python3 scripts/compile_preview.py
python3 scripts/preview_keymap.py
```

The build scripts run `compile_preview.py` automatically before building.
`preview_keymap.py` refreshes [all-layers.png](all-layers.png), individual layer
PNGs, SVG, and metadata in place (requires Inkscape).
