#!/usr/bin/env python3
"""Compile the editable six-layer preview into a ZMK v0.3 keymap."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

try:
    from scripts import preview_keymap as preview
except ModuleNotFoundError:
    import preview_keymap as preview

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "layouts/preview"
DESTINATION = ROOT / "config/holykeebs_sweep.keymap"
NODES = ("BASE", "FUN", "SYM", "NAV", "NUM", "MOUSE")
QMK_CODES = {
    "SPC": "SPACE", "ENT": "ENTER", "BSPC": "BSPC", "QUOT": "SQT",
    "COMM": "COMMA", "DOT": "DOT", "SLSH": "FSLH", "PSCR": "PSCRN",
    "PGDN": "PG_DN", "PGUP": "PG_UP",
    "LCTL": "LCTRL", "LSFT": "LSHIFT", "LALT": "LALT", "LGUI": "LGUI",
}
QMK_MODS = {"LSFT": "LSHIFT", "LCTL": "LCTRL", "LALT": "LALT", "LGUI": "LGUI"}
MOUSE = {"MS_L": "&mmv MOVE_LEFT", "MS_D": "&mmv MOVE_DOWN",
         "MS_U": "&mmv MOVE_UP", "MS_R": "&mmv MOVE_RIGHT",
         "BTN1": "&mkp LCLK", "BTN2": "&mkp RCLK", "BTN3": "&mkp MCLK"}
MOUSE_ACTIONS = {"&mmv": {"MOVE_LEFT", "MOVE_DOWN", "MOVE_UP", "MOVE_RIGHT"},
                 "&msc": {"SCRL_UP", "SCRL_DOWN", "SCRL_LEFT", "SCRL_RIGHT"},
                 "&mkp": {"LCLK", "MCLK", "RCLK"}}
COLEMAK_TO_QWERTY = dict(zip(
    "QWFPGJLUY;ARSTDHNEIOZXCVBKM,./'",
    "QWERTYUIOPASDFGHJKL;ZXCVBNM,./'"))


def host_code(value, host):
    """Encode a logical key for the host, without applying Colemak twice."""
    if host == "us":
        return value
    if value in {"SEMI", "SEMICOLON"}:
        return "P"
    if value == "COLON":
        return "LS(P)"
    wrapped = re.fullmatch(r"(L[CSAG]|R[CSAG])\((.+)\)", value)
    if wrapped:
        return f"{wrapped[1]}({host_code(wrapped[2], host)})"
    if len(value) == 1 and value.isalpha():
        raw = COLEMAK_TO_QWERTY[value]
        return "SEMI" if raw == ";" else raw
    return value


def code(qmk):
    if not qmk.startswith("KC_"):
        raise ValueError(f"Unsupported QMK keycode: {qmk}")
    name = qmk[3:]
    if len(name) == 1 and name.isalpha():
        return name
    if name in QMK_CODES:
        return QMK_CODES[name]
    if name in {"ESC", "TAB", "DEL", "HOME", "END", "LEFT", "DOWN", "UP", "RGHT"}:
        return "RIGHT" if name == "RGHT" else name
    raise ValueError(f"Unsupported QMK keycode: {qmk}")


def policy(settings):
    """ZMK balanced corresponds to permissive hold; tap-preferred does not."""
    if settings.get("hold_on_other_key_press", False):
        flavor = "hold-preferred"
    else:
        flavor = "balanced" if settings.get("permissive_hold", False) else "tap-preferred"
    return (flavor, settings["tapping_term_ms"], settings["quick_tap_ms"],
            settings.get("require_prior_idle_ms", -1),
            tuple(settings.get("hold_trigger_key_positions", [])),
            settings.get("hold_trigger_on_release", False))


def hold_tap(label, name, timing, hold="kp", tap="kp"):
    flavor, tapping, quick = timing[:3]
    extra = []
    if len(timing) > 3:
        idle, positions, on_release = timing[3:]
        if idle >= 0:
            extra.append(f"            require-prior-idle-ms = <{idle}>;")
        if positions:
            extra.append("            hold-trigger-key-positions = <"
                         + " ".join(map(str, positions)) + ">;")
        if on_release:
            extra.append("            hold-trigger-on-release;")
    return [
        f"        {label}: {name} {{",
        '            compatible = "zmk,behavior-hold-tap";',
        "            #binding-cells = <2>;",
        f"            bindings = <&{hold}>, <&{tap}>;",
        f'            flavor = "{flavor}";',
        f"            tapping-term-ms = <{tapping}>;",
        f"            quick-tap-ms = <{quick}>;",
        *extra,
        "        };",
    ]


def generate(source=SOURCE):
    source = Path(source)
    paths = sorted(source.glob("[0-9][0-9]-*.json"))
    layers = [preview.read_layer(path) for path in paths]
    if tuple(layer["node"] for layer in layers) != NODES:
        raise ValueError("Expected BASE, FUN, SYM, NAV, NUM, MOUSE in that order")
    base_metadata = json.loads(paths[0].read_text())[0]
    settings = base_metadata["preview"]
    host = settings["host_layout"]
    if host not in ("us", "colemak"):
        raise ValueError("Supported host layouts are us and colemak")
    geometry = json.loads((ROOT / "tests/fixtures/sweeq.keyboard.json").read_text())[
        "layouts"]["LAYOUT_split_3x5_2"]["layout"]
    for layer in layers:
        by_xy = {(key["x"], key["y"]): key for key in layer["keys"]}
        layer["keys"] = [by_xy[(position["x"], position["y"])] for position in geometry]
    defaults = policy(settings["timing"])
    behaviors = [("b_mt", "base_mod_tap", defaults, "kp")]
    registered = {("kp", defaults): "b_mt"}

    def register(key, kind, node):
        config = dict(key.get("tap_hold", settings["timing"]))
        side = None
        guards = settings.get("hrm_guards", {})
        if node == "BASE" and kind == "kp" and guards:
            if not guards.get("opposite_hand_trigger"):
                raise ValueError("Base HRM guards require opposite-hand triggering")
            idle = guards.get("require_prior_idle_ms")
            if not isinstance(idle, int) or isinstance(idle, bool) or idle < 0:
                raise ValueError("Base HRM prior-idle must be a nonnegative integer")
            side = "left" if key["x"] < 5 else "right"
            config.update(
                require_prior_idle_ms=idle,
                hold_trigger_key_positions=[
                    index for index, position in enumerate(geometry)
                    if (position["x"] < 5) != (side == "left")],
                hold_trigger_on_release=guards.get("hold_trigger_on_release", False))
        timing = policy(config)
        lookup = (kind, timing)
        if lookup not in registered:
            label = f"hm_{side}" if side else "p_lt" if kind == "mo" else "p_mt"
            if label in registered.values():
                label += "_" + str(len(registered))
            name = (f"home_mod_{side}" if side else
                    "thumb_layer_tap" if kind == "mo" else "punctuation_mod_tap")
            if any(item[1] == name for item in behaviors):
                name += "_" + str(len(registered))
            registered[lookup] = label
            behaviors.append((label, name, timing, kind))
        return registered[lookup]

    def binding(key, node):
        if "qmk" not in key:
            value = key["zmk"]
            if value == "&kp PAUSE":
                value = "&kp PAUSE_BREAK"
            if value.startswith("&mt "):
                _, modifier, tap = value.split()
                return f"&{register(key, 'kp', node)} {modifier} {host_code(tap, host)}"
            if value.startswith("&kp "):
                return "&kp " + host_code(value[4:], host)
            parts = value.split()
            if len(parts) == 2 and parts[0] in MOUSE_ACTIONS and parts[1] in MOUSE_ACTIONS[parts[0]]:
                return value
            if value == "&to 0":
                return value
            if value.startswith(("&bt ", "&bt_sel1_clr")) or value == "&none":
                return value
            raise ValueError(f"Unsupported ZMK binding: {value}")
        value = key["qmk"].replace(" ", "")
        if value == "KC_NO":
            return "&none"
        if value.removeprefix("KC_") in MOUSE:
            return MOUSE[value[3:]]
        if value in {"MT_Z", "MT_X", "MT_C"}:
            tap = value[-1]
            modifier = {"Z": "LGUI", "X": "LALT", "C": "LCTRL"}[tap]
            return f"&{register(key, 'kp', node)} {modifier} {host_code(tap, host)}"
        match = re.fullmatch(r"(LSFT|LCTL|LALT|LGUI)_T\((KC_\w+)\)", value)
        if match:
            return f"&{register(key, 'kp', node)} {QMK_MODS[match[1]]} {host_code(code(match[2]), host)}"
        match = re.fullmatch(r"LT\(_(\w+),(KC_\w+)\)", value)
        if match:
            if match[1] not in NODES:
                raise ValueError(f"Unknown layer in {value}")
            return f"&{register(key, 'mo', node)} L_{match[1]} {host_code(code(match[2]), host)}"
        return "&kp " + host_code(code(value), host)

    layer_bindings = [[binding(key, layer["node"]) for key in layer["keys"]] for layer in layers]
    out = [
        "// Generated by scripts/compile_preview.py; edit layouts/preview/*.json.",
        ("// QWERTY-position keycodes: the host applies standard Colemak."
         if host == "colemak" else
         "// Native Colemak: configure this keyboard's host input layout as US."),
    ]
    for path in paths:
        out.append(f"// {path.name}: {sha256(path.read_bytes()).hexdigest()}")
    out += [
        "#include <behaviors.dtsi>",
        "#include <dt-bindings/zmk/keys.h>",
        "#include <dt-bindings/zmk/bt.h>",
        "#include <dt-bindings/zmk/mouse.h>",
        "#include <dt-bindings/zmk/modifiers.h>",
        "",
        *[f"#define L_{node} {index}" for index, node in enumerate(NODES)],
        "",
        "/ {",
        "    behaviors {",
    ]
    for label, name, timing, hold in behaviors:
        out += hold_tap(label, name, timing, hold)
    out += hold_tap("ctap", "combo_tap", ("tap-preferred", 150, 0), "none")
    out += [
        "        bt_clear1: bt_clear1 {",
        '            compatible = "zmk,behavior-macro";',
        "            #binding-cells = <0>;",
        "            wait-ms = <10>;",
        "            tap-ms = <5>;",
        "            bindings = <&bt BT_SEL 1>, <&bt BT_CLR>;",
        "        };",
        "        bt_sel1_clr: bt_sel1_clr {",
        '            compatible = "zmk,behavior-mod-morph";',
        "            #binding-cells = <0>;",
        "            bindings = <&bt BT_SEL 1>, <&bt_clear1>;",
        "            mods = <MOD_LSFT>;",
        "        };",
        "    };",
        "    combos {",
        '        compatible = "zmk,combos";',
    ]
    alpha_positions = {key["primary"].split(" / ")[0]: index
                       for index, key in enumerate(layers[0]["keys"][:30])}
    combo_codes = {"Esc": "ESC", "!": "EXCL", "Caps Lock": "CAPS"}
    toggle_count = 0
    for index, combo in enumerate(base_metadata["combos"]):
        if combo.get("type") == "layer_toggle":
            timeout = combo.get("timeout_ms")
            if (combo.get("layers") != ["BASE", "MOUSE"] or combo.get("tap_only") is not False
                    or combo.get("key_positions") != [30, 33]
                    or combo.get("layer") != "MOUSE" or combo.get("action") != "Toggle Mouse"
                    or combo.get("keys") != ["Bksp", "Space"] or not combo.get("thumb_chord")
                    or not isinstance(timeout, int) or isinstance(timeout, bool) or timeout <= 0):
                raise ValueError("Unsupported layer-toggle combo metadata")
            toggle_count += 1
            if toggle_count > 1:
                raise ValueError("Only one Mouse layer-toggle combo is supported")
            out += [
                "        mouse_toggle_combo {", f"            timeout-ms = <{timeout}>;",
                "            key-positions = <30 33>;", "            layers = <L_BASE L_MOUSE>;",
                "            slow-release;", "            bindings = <&tog L_MOUSE>;",
                "        };",
            ]
            continue
        if combo.get("layers") != ["BASE"] or not combo.get("tap_only"):
            raise ValueError("Only Base-only, tap-only combos are supported")
        if combo.get("action") not in combo_codes:
            raise ValueError(f"Unsupported typing combo action: {combo.get('action')}")
        action = combo_codes[combo["action"]]
        positions = " ".join(str(alpha_positions[key]) for key in combo["keys"])
        out += [
            f"        typing_combo_{index} {{",
            f"            timeout-ms = <{settings['timing']['combo_term_ms']}>;",
            f"            key-positions = <{positions}>;",
            "            layers = <L_BASE>;",
            "            slow-release;",
            f"            bindings = <&ctap 0 {action}>;",
            "        };",
        ]
    out += ["    };", "    keymap {", '        compatible = "zmk,keymap";']
    for layer, bindings in zip(layers, layer_bindings):
        out += [
            f"        {layer['node']} {{",
            f'            display-name = "{layer["name"]}";',
            "            bindings = <",
        ]
        for start, end in ((0, 10), (10, 20), (20, 30), (30, 34)):
            out.append("                " + "  ".join(bindings[start:end]))
        out += ["            >;", "        };"]
    out += ["    };", "};", ""]
    return "\n".join(out)


def export(source=SOURCE, destination=DESTINATION, check=False):
    destination = Path(destination)
    content = generate(source)
    if check:
        if not destination.exists() or destination.read_text() != content:
            raise ValueError(f"Stale firmware keymap: run {Path(__file__).name}")
    else:
        destination.write_text(content)
    return content


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=DESTINATION)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        export(args.source, args.output, args.check)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Keymap compilation failed: {error}\n")
    print(f"{'Verified' if args.check else 'Generated'} {args.output}")
