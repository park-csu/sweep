#!/usr/bin/env python3
"""Shared key legend and KLE profile helpers for the current preview."""
from dataclasses import dataclass
from pathlib import Path
import json
import re

NAMES = {"NAV": "Navigation", "NUM": "Numbers", "SYM": "Symbols", "FUN": "Function"}
COLORS = {
    "alpha": "#FFFFFF",
    "modifier": "#DAE7FF",
    "thumb": "#CDEDE5",
    "navigation": "#FFE8B7",
    "number": "#E7DFFF",
    "symbol": "#F9DCE8",
    "mouse": "#D9F0D5",
    "media": "#D8ECF9",
    "switch": "#DCE3F3",
    "danger": "#FFD9D5",
    "inactive": "#EBEEF3",
}
INK = "#25354B"
BACKGROUND = "#F4F6FA"
COLEMAK = dict(zip("qwertyuiopasdfghjkl;zxcvbnm,./'",
                   "qwfpgjluy;arstdhneiozxcvbkm,./'"))
SHIFTED = dict(zip("1234567890-=[]\\;'`,./", "!@#$%^&*()_+{}|:\"~<>?"))
MODIFIERS = {0xE0: "Ctrl", 0xE1: "Shift", 0xE2: "Alt", 0xE3: "Super",
             0xE4: "RCtrl", 0xE5: "RShift", 0xE6: "RAlt", 0xE7: "RSuper"}
SPECIAL = {0x28: "Enter", 0x29: "Esc", 0x2A: "Bksp", 0x2B: "Tab", 0x2C: "Space",
           0x39: "Bksp", 0x46: "PrtSc", 0x47: "ScrLk", 0x48: "Pause",
           0x49: "Ins", 0x4A: "Home", 0x4B: "PgUp", 0x4C: "Del", 0x4D: "End",
           0x4E: "PgDn", 0x4F: "→", 0x50: "←", 0x51: "↓", 0x52: "↑",
           0x65: "Menu", 0x79: "Redo", 0x7A: "Undo"}
CONSUMER = {0xB5: "Next", 0xB6: "Prev", 0xB7: "Stop", 0xCD: "Play",
            0xE2: "Mute", 0xE9: "Vol +", 0xEA: "Vol −"}
CLIPBOARD = {0x207004C: "Cut", 0x1070049: "Copy", 0x2070049: "Paste"}


@dataclass
class Legend:
    primary: str
    secondary: str = ""
    role: str = "alpha"
    detail: str = ""


def node_body(dts, name):
    match = re.search(r"\b" + re.escape(name) + r"\s*\{([^{}]*)\}", dts, re.S)
    if not match:
        raise ValueError(f"Missing devicetree node: {name}")
    return match[1]


def property_text(body, name):
    match = re.search(r"\b" + re.escape(name) + r"\s*=\s*<(.*?)>;", body, re.S)
    if not match:
        raise ValueError(f"Missing property: {name}")
    return match[1]


def bindings(body):
    result = []
    for name, params in re.findall(r"&(\w+)((?:\s+0x[0-9a-f]+)*)",
                                  property_text(body, "bindings")):
        result.append({"behavior": name, "params": [int(v, 16) for v in params.split()]})
    return result


def key_legend(code, host):
    if code in CLIPBOARD:
        return Legend(CLIPBOARD[code], role="navigation")
    usage, page, mods = code & 0xFFFF, (code >> 16) & 0xFF, (code >> 24) & 0xFF
    if page == 0x0C:
        return Legend(CONSUMER[usage], role="media")
    if page != 0x07:
        raise ValueError(f"Unsupported HID code {code:#x}")
    if usage in MODIFIERS:
        return Legend(MODIFIERS[usage], role="modifier")
    if 0x3A <= usage <= 0x45:
        return Legend(f"F{usage - 0x39}", role="navigation")
    char = None
    if 0x04 <= usage <= 0x1D:
        char = chr(ord("a") + usage - 0x04)
    elif 0x1E <= usage <= 0x27:
        char = "1234567890"[usage - 0x1E]
    elif usage in {0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38}:
        char = {0x2D: "-", 0x2E: "=", 0x2F: "[", 0x30: "]", 0x31: "\\",
                0x33: ";", 0x34: "'", 0x35: "`", 0x36: ",", 0x37: ".", 0x38: "/"}[usage]
    if char is not None:
        if host == "colemak":
            char = COLEMAK.get(char, char)
        if mods & 0x22:
            char = char.upper() if char.isalpha() else SHIFTED.get(char, char)
            mods &= ~0x22
        role = "alpha" if char.isalpha() else "number" if char.isdigit() else "symbol"
        label = char.upper() if char.isalpha() else char
        if mods:
            prefixes = [name for bit, name in [(1, "Ctrl"), (4, "Alt"), (8, "Super"),
                                               (16, "RCtrl"), (64, "RAlt"), (128, "RSuper")]
                        if mods & bit]
            label = "+".join(prefixes + [label])
        return Legend(label, role=role)
    if usage in SPECIAL:
        name = "Caps" if usage == 0x39 and host == "us" else SPECIAL[usage]
        return Legend(name, role="navigation")
    raise ValueError(f"Unsupported keyboard usage {usage:#x}")


def display_keys(layer, x=0, y=0):
    return [{**key, "x": key["x"] + x, "y": key["y"] + y} for key in layer["keys"]]


def decal(text, x, y, width=12, size=4, color=INK):
    return {"primary": text, "secondary": "", "x": x, "y": y, "w": width,
            "h": 0.5, "decal": True, "color": BACKGROUND, "text": color, "size": size}


def kle_profile(name, keys, notes):
    """Serialize positioned preview keys to KLE's one-key-per-row format."""
    result = [{"name": name, "backcolor": BACKGROUND, "notes": notes}]
    current_y = 0
    for key in sorted(keys, key=lambda item: (round(item["y"], 5), item["x"])):
        dual = bool(key["secondary"])
        props = {
            "x": round(key["x"], 5), "y": round(key["y"] - current_y, 5),
            "c": key["color"], "t": key.get("text", INK), "a": 1 if dual else 7,
            "f": key.get("size", 5 if len(key["primary"]) <= 2 else 3),
            "f2": 1, "w": key.get("w", 1), "h": key.get("h", 1),
            "d": key.get("decal", False),
        }
        result.append([props, key["primary"] + ("\n" + key["secondary"] if dual else "")])
        current_y = key["y"] + 1
    return result


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
