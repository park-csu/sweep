# Holykeebs Sweeq matrix wiring

The source is
[`keyboards/holykeebs/sweeq/keyboard.json`](https://github.com/holykeebs/qmk_firmware/blob/95a85359aeaa22bb9a2eb8c58e619a71d348ad14/keyboards/holykeebs/sweeq/keyboard.json)
in the Holykeebs QMK fork. Sweeq uses a **4-row × 5-column diode matrix per
half**, with **COL2ROW** diode direction. Only columns 3 and 4 of the fourth row
are populated, for 17 keys per half.

`holykeebs_sweep.dtsi` uses `zmk,kscan-gpio-matrix`. Columns are active-high
outputs; rows are active-high inputs with pull-downs. Both halves have identical
row/column GPIO definitions. The right half is mirrored by the transform.

## Pin translation

QMK's Sweeq definition names RP2040 GPIOs. These are **not nRF52840 GPIO
numbers**. The PCB's Pro Micro header positions establish the mapping:

| Signal | QMK RP2040 pin | AVR header pin | ZMK `pro_micro` | nRF GPIO |
| --- | --- | --- | ---: | --- |
| Row 0 | GP4 | D4 | 4 | P0.22 |
| Row 1 | GP5 | C6 | 5 | P0.24 |
| Row 2 | GP6 | D7 | 6 | P1.00 |
| Row 3 | GP7 | E6 | 7 | P0.11 |
| Column 0 | GP29 | F4 | 21 | P0.31 |
| Column 1 | GP28 | F5 | 20 | P0.29 |
| Column 2 | GP27 | F6 | 19 | P0.02 |
| Column 3 | GP26 | F7 | 18 | P1.15 |
| Column 4 | GP22 | B1 | 15 | P1.13 |

Independent hardware evidence:

- [`sweeq/sweeq.kicad_pcb`](https://github.com/idank/keyboards/blob/f149b9b84515ff7f8c9e50f1673a0d941eba4377/sweeq/sweeq.kicad_pcb)
  connects U1/U2 pin functions D4/C6/D7/E6 to row0/1/2/3 and F4/F5/F6/F7/B1
  to col0/1/2/3/4, with `_l` net suffixes on the left-side controller.
- [QMK's RP2040-CE header mapping](https://github.com/holykeebs/qmk_firmware/blob/95a85359aeaa22bb9a2eb8c58e619a71d348ad14/platforms/chibios/converters/promicro_to_rp2040_ce/_pin_defs.h)
  confirms those AVR-to-RP2040 translations.
- [ZMK's nice!nano header mapping](https://github.com/zmkfirmware/zmk/blob/edf5c0814fd3ea202e43aad2d68fd32e882a518c/app/boards/arm/nice_nano/arduino_pro_micro_pins.dtsi)
  provides the nRF GPIOs in the last column.

The QMK serial/data pin and the SDA/SCL pins are unused by this BLE split.
P0.09/P0.10 are not used by this matrix; NFC pin reconfiguration is not needed.

## Scan-to-keymap transform

The transform is 4 rows × 10 logical columns. The right half uses `col-offset=5`.
QMK expresses its right half as rows 4–7; ZMK uses rows 0–3 and columns 5–9.
The corresponding physical key order is identical:

```text
Left matrix          Right matrix
(0,0)..(0,4)         (0,4)..(0,0)
(1,0)..(1,4)         (1,4)..(1,0)
(2,0)..(2,4)         (2,4)..(2,0)
     (3,3) (3,4)     (3,4) (3,3)

ZMK combined coordinates
(0,0)..(0,4)         (0,9)..(0,5)
(1,0)..(1,4)         (1,9)..(1,5)
(2,0)..(2,4)         (2,9)..(2,5)
     (3,3) (3,4)     (3,9) (3,8)

Keymap positions
 0  1  2  3  4        5  6  7  8  9
10 11 12 13 14       15 16 17 18 19
20 21 22 23 24       25 26 27 28 29
         30 31       32 33
```

The four thumb positions are 30/31 on the left and 32/33 on the right.
The Mouse toggle chord uses the two outer thumbs, positions 30 and 33.

`tests/fixtures/sweeq.keyboard.json` is an unmodified copy of the pinned QMK
definition. Tests derive the transform's expected coordinates from its
`LAYOUT_split_3x5_2` entries, including the mirrored right half and thumb columns.
