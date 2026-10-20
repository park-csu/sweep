#!/usr/bin/env python3
"""Refresh the preview from layouts/preview/NN-layer.json profiles."""
import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import shutil
import subprocess

try:
    from scripts import export_kle as kle
except ModuleNotFoundError:
    import export_kle as kle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "layouts/preview"
ACTIVATION = {"BASE": "Default typing"}
NOTE = (
    "Layout design preview. Labels show logical key actions. Top legend = tap; "
    "bottom = hold / Shift action. An em dash means inactive; ▽ means transparent."
)


def read_layer(path):
    """Read the editable KLE profile's one-key-per-row format."""
    layer_id, node = path.stem.split("-", 1)
    node = node.upper()
    profile = json.loads(path.read_text())
    if not isinstance(profile, list) or not profile or not isinstance(profile[0], dict):
        raise ValueError("Expected KLE metadata followed by key rows")
    name = profile[0].get("name", kle.NAMES.get(node, node.title())).split(" · ")[-1]
    keys, y = [], 0
    roles = {color: role for role, color in kle.COLORS.items()}
    for index, row in enumerate(profile[1:]):
        if (not isinstance(row, list) or len(row) != 2
                or not isinstance(row[0], dict) or not isinstance(row[1], str)):
            raise ValueError(f"Key row {index + 1}: expected [properties, legend]")
        props, label = row
        if props.get("d") or any(props.get(p, 0) for p in ("r", "rx", "ry")):
            raise ValueError(f"{name} keys must be unrotated physical keys")
        y = round(y + props.get("y", 0), 5)
        primary, _, secondary = label.partition("\n")
        color = props.get("c", kle.COLORS["alpha"])
        keys.append({
            "position": index, "x": props.get("x", 0), "y": y,
            "w": props.get("w", 1), "h": props.get("h", 1),
            "primary": primary, "secondary": secondary, "color": color,
            "text": props.get("t", kle.INK), "role": roles.get(color, "alpha"),
            **({"qmk": props["qmk"]} if "qmk" in props else {}),
            **({field: props[field] for field in ("zmk", "tap_hold") if field in props}),
        })
        y += 1
    if len(keys) != 34:
        raise ValueError(f"Expected 34 {name} keys, found {len(keys)}")
    return {"id": int(layer_id), "node": node, "name": name,
            "activation": profile[0].get("description", ACTIVATION.get(node, "")),
            "combos": profile[0].get("combos", []), "keys": keys}


def bounds(layers):
    keys = [key for layer in layers for key in layer["keys"]]
    left = min(0, min(k["x"] for k in keys))
    top = min(0, min(k["y"] for k in keys))
    width = max(k["x"] + k["w"] for k in keys) - left
    height = max(k["y"] + k["h"] for k in keys) - top
    return left, top, width, height


def combo_caption(combos):
    base_only = all(combo.get("layers") == ["BASE"] for combo in combos)
    tap_only = all(combo.get("tap_only") for combo in combos)
    heading = "COMBOS · BASE ONLY" if base_only else "COMBOS"
    note = ("Tap only · " if tap_only else "")
    note += ("Release layer thumbs before use" if base_only
             else "Base key positions · active layers shown per combo")
    return heading, note


def combo_label(combo):
    scope = " / ".join(node.title() for node in combo.get("layers", [])) or "All layers"
    return " + ".join(combo["keys"]) + " → " + combo["action"] + f" [{scope}]"


def overview(layers, settings=None):
    settings = settings or {}
    left, top, width, height = bounds(layers)
    stride = max(7.2, height + 1.7)
    column_stride = max(14, width + 2)
    columns = min(2, len(layers) + bool(layers[0]["combos"]))
    keys = [
        kle.decal(settings.get("title", "SWEEQ / LAYOUT PREVIEW"),
                  0.4, 0, columns * column_stride - 2, 8),
        kle.decal(settings.get("subtitle", "34 KEYS PER LAYER"),
                  0.4, 0.7, columns * column_stride - 2, 4),
    ]
    for index, layer in enumerate(layers):
        x, y = 0.4 + index % columns * column_stride, 2 + index // columns * stride
        keys.extend([
            kle.decal(layer["name"].upper(), x, y, 12, 7),
            kle.decal(layer["activation"], x, y + 0.6, 12, 3),
            *kle.display_keys(layer, x - left, y + 1.2 - top),
        ])
    if layers[0]["combos"]:
        x = 0.4 + len(layers) % columns * column_stride
        y = 2 + len(layers) // columns * stride
        heading, note = combo_caption(layers[0]["combos"])
        keys.extend([kle.decal(heading, x, y, 12, 5),
                     kle.decal(note, x, y + 0.6, 12, 3)])
        for index, combo in enumerate(layers[0]["combos"]):
            keys.append(kle.decal(combo_label(combo), x, y + 1.2 + index * 0.55, 12, 3))
    return keys


def svg(layers, settings=None):
    settings = settings or {}
    # Fit the canvas around edited key positions and sizes.
    left, top, key_width, key_height = bounds(layers)
    panel_width = max(924, 44 + key_width * 70)
    panel_height = max(472, 106 + key_height * 70)
    combos = layers[0]["combos"]
    panel_height = max(panel_height, 112 + len(combos) * 38 if combos else 0)
    slots = len(layers) + bool(combos)
    columns = min(2, slots)
    rows = (slots + columns - 1) // columns
    width, height = columns * (panel_width + 56), 140 + rows * (panel_height + 28)

    def position(index):
        return 28 + index % columns * (panel_width + 56), 140 + index // columns * (panel_height + 28)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{height:g}" '
        f'viewBox="0 0 {width:g} {height:g}">',
        '<style>text{font-family:"DejaVu Sans",sans-serif;fill:#25354b}'
        '.heading{font-size:28px;font-weight:bold}.small{font-size:16px;fill:#53647b}'
        '.hold{font-size:11px;fill:#43546b}</style>',
        f'<rect width="{width:g}" height="{height:g}" fill="#f4f6fa"/>',
    ]

    def text(x, y, content, size=20, cls="", anchor="start", color=None):
        style = f' style="fill:{escape(color, quote=True)}"' if color else ""
        out.append(f'<text x="{x:g}" y="{y:g}" font-size="{size}" class="{cls}" '
                   f'text-anchor="{anchor}"{style}>{escape(content)}</text>')

    text(32, 49, settings.get("title", "SWEEQ / LAYOUT PREVIEW"), 34, "heading")
    text(34, 83, settings.get("subtitle", "34 KEYS PER LAYER"), cls="small")
    text(34, 114, "Top = tap · Bottom = hold / Shift · — = inactive · ▽ = transparent", cls="small")
    for index, layer in enumerate(layers):
        x, y = position(index)
        out.append(f'<g id="layer-{layer["node"].lower()}"><rect x="{x}" y="{y:g}" '
                   f'width="{panel_width:g}" height="{panel_height:g}" rx="20" '
                   'fill="#fff" stroke="#dce3ed"/>')
        text(x + 22, y + 39, f'{layer["id"]:02d}  {layer["name"].upper()}', cls="heading")
        text(x + 22, y + 67, layer["activation"], cls="small")
        for key in layer["keys"]:
            kx, ky = x + 22 + (key["x"] - left) * 70, y + 82 + (key["y"] - top) * 70
            kw, kh = key["w"] * 70 - 4, key["h"] * 70 - 4
            center_x = kx + key["w"] * 35
            center_y = ky + key["h"] * 35
            out.append(f'<g><title>Position {key["position"]}: {escape(key["primary"])} '
                       f'{escape(key["secondary"])}</title><rect x="{kx+2:g}" y="{ky+2:g}" '
                       f'width="{kw:g}" height="{kh:g}" rx="10" '
                       f'fill="{escape(key["color"], quote=True)}" stroke="#d6dee9"/>')
            size = 26 if len(key["primary"]) <= 2 else 15 if len(key["primary"]) <= 6 else 12
            color = "#96a1af" if key["role"] == "inactive" else key["text"]
            text(center_x, center_y + (-5 if key["secondary"] else 8), key["primary"],
                 size, anchor="middle", color=color)
            if key["secondary"]:
                text(center_x, center_y + 18, key["secondary"], cls="hold", anchor="middle",
                     color=key["text"])
            out.append("</g>")
        out.append("</g>")
    if combos:
        combo_x, combo_y = position(len(layers))
        out.append(f'<g id="combos"><rect x="{combo_x:g}" y="{combo_y:g}" width="{panel_width:g}" '
                   f'height="{panel_height:g}" rx="20" fill="#e9eff8" stroke="#dce3ed"/>')
        heading, note = combo_caption(combos)
        text(combo_x + 22, combo_y + 39, heading, cls="heading")
        text(combo_x + 22, combo_y + 67, note, cls="small")
        for index, combo in enumerate(combos):
            text(combo_x + 22, combo_y + 110 + index * 38, combo_label(combo), 20)
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def export(output=OUT):
    source_paths = sorted(output.glob("[0-9][0-9]-*.json"))
    if not source_paths or source_paths[0].name != "00-base.json":
        raise ValueError("Expected 00-base.json as the first layer")
    layers = [read_layer(path) for path in source_paths]
    settings = json.loads(source_paths[0].read_text())[0].get("preview", {})
    if (len({layer["id"] for layer in layers}) != len(layers)
            or len({layer["node"] for layer in layers}) != len(layers)):
        raise ValueError("Layer IDs and names must be unique")
    kle.write_json(output / "all-layers.json",
                   kle.kle_profile("PREVIEW · Sweeq · All layers", overview(layers, settings), NOTE))
    kle.write_json(output / "layout-map.json", {
        "schema": 1, "status": "design-preview-not-firmware",
        "host_layout": settings.get("host_layout", "us"),
        "alpha_layout": settings.get("alpha_layout", ""),
        "source": settings.get("source", {}),
        "thumb_chords": [combo for combo in layers[0]["combos"]
                         if combo.get("thumb_chord", False)],
        "combos": layers[0]["combos"],
        "physical_key_count": 34,
        "source_sha256": {path.name: sha256(path.read_bytes()).hexdigest() for path in source_paths},
        "timing": settings.get("timing", {}),
        "hrm_guards": settings.get("hrm_guards", {}),
        "overview_order": [layer["node"] for layer in layers], "layers": layers,
    })
    (output / "all-layers.svg").write_text(svg(layers, settings))
    return layers


def refresh(output=OUT):
    """Overwrite generated files in place; leave the source JSON untouched."""
    if not shutil.which("inkscape"):
        raise RuntimeError("Install inkscape to render the preview PNGs")
    layers = export(output)
    svg_path = (output / "all-layers.svg").resolve()
    images = [("all-layers.png", [])] + [
        (f'{layer["id"]:02d}-{layer["node"].lower()}.png',
         [f'--export-id=layer-{layer["node"].lower()}', "--export-id-only"])
        for layer in layers
    ]
    for filename, options in images:
        subprocess.run(["inkscape", str(svg_path), *options,
                        "--export-filename=" + str((output / filename).resolve())],
                       check=True, capture_output=True, text=True)
    return layers


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT,
                        help="Directory containing NN-layer.json profiles and the generated preview")
    args = parser.parse_args()
    try:
        refresh(args.output)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Preview refresh failed: {error}\n")
    print(f"Refreshed {args.output / 'all-layers.png'} and individual layer images")
