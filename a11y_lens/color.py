"""Разбор CSS-цветов и расчёт контраста по формуле WCAG 2.x."""
from __future__ import annotations

import colorsys
import re
from typing import Optional, Tuple

RGBA = Tuple[float, float, float, float]  # r, g, b в 0..255, a в 0..1

NAMED_COLORS = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000",
    "blue": "#0000ff", "yellow": "#ffff00", "gray": "#808080", "grey": "#808080",
    "silver": "#c0c0c0", "maroon": "#800000", "olive": "#808000", "lime": "#00ff00",
    "aqua": "#00ffff", "cyan": "#00ffff", "teal": "#008080", "navy": "#000080",
    "fuchsia": "#ff00ff", "magenta": "#ff00ff", "purple": "#800080",
    "orange": "#ffa500", "pink": "#ffc0cb", "brown": "#a52a2a", "gold": "#ffd700",
    "lightgray": "#d3d3d3", "lightgrey": "#d3d3d3", "darkgray": "#a9a9a9",
    "darkgrey": "#a9a9a9", "dimgray": "#696969", "gainsboro": "#dcdcdc",
    "whitesmoke": "#f5f5f5", "beige": "#f5f5dc", "ivory": "#fffff0",
    "lavender": "#e6e6fa", "khaki": "#f0e68c", "coral": "#ff7f50",
    "salmon": "#fa8072", "tomato": "#ff6347", "crimson": "#dc143c",
    "darkred": "#8b0000", "darkgreen": "#006400", "darkblue": "#00008b",
    "skyblue": "#87ceeb", "lightblue": "#add8e6", "steelblue": "#4682b4",
    "royalblue": "#4169e1", "indigo": "#4b0082", "violet": "#ee82ee",
    "tan": "#d2b48c", "chocolate": "#d2691e", "slategray": "#708090",
    "lightyellow": "#ffffe0", "lightgreen": "#90ee90", "darkorange": "#ff8c00",
    "rebeccapurple": "#663399", "orangered": "#ff4500", "seagreen": "#2e8b57",
}

_HEX_RE = re.compile(r"^#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$", re.I)
_FUNC_RE = re.compile(r"^(rgba?|hsla?)\((.*)\)$", re.I)


def _num(token: str, scale: float) -> float:
    token = token.strip()
    if token.endswith("%"):
        return float(token[:-1]) / 100.0 * scale
    return float(token)


def parse_color(value: str) -> Optional[RGBA]:
    """Возвращает (r, g, b, a) или None, если цвет не распознан."""
    if not value:
        return None
    v = value.strip().lower()
    if v == "transparent":
        return (0.0, 0.0, 0.0, 0.0)
    if v in NAMED_COLORS:
        v = NAMED_COLORS[v]
    m = _HEX_RE.match(v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(ch * 2 for ch in h)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return (float(r), float(g), float(b), a)
    m = _FUNC_RE.match(v)
    if not m:
        return None
    kind, body = m.group(1), m.group(2)
    body = body.replace("/", " ").replace(",", " ")
    parts = body.split()
    if len(parts) not in (3, 4):
        return None
    try:
        alpha = _num(parts[3], 1.0) if len(parts) == 4 else 1.0
        if kind.startswith("rgb"):
            r, g, b = (_num(p, 255.0) for p in parts[:3])
        else:
            hue = float(parts[0].replace("deg", "")) % 360 / 360.0
            sat = _num(parts[1], 1.0)
            light = _num(parts[2], 1.0)
            if not parts[1].endswith("%"):
                sat /= 100.0
            if not parts[2].endswith("%"):
                light /= 100.0
            rr, gg, bb = colorsys.hls_to_rgb(hue, light, sat)
            r, g, b = rr * 255, gg * 255, bb * 255
    except ValueError:
        return None
    clamp = lambda x, hi: max(0.0, min(hi, x))  # noqa: E731
    return (clamp(r, 255), clamp(g, 255), clamp(b, 255), clamp(alpha, 1.0))


def blend(top: RGBA, bottom: RGBA) -> RGBA:
    """Альфа-композиция top поверх непрозрачного bottom."""
    a = top[3]
    return (
        top[0] * a + bottom[0] * (1 - a),
        top[1] * a + bottom[1] * (1 - a),
        top[2] * a + bottom[2] * (1 - a),
        1.0,
    )


def relative_luminance(c: RGBA) -> float:
    def channel(v: float) -> float:
        s = v / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(c[0]) + 0.7152 * channel(c[1]) + 0.0722 * channel(c[2])


def contrast_ratio(fg: RGBA, bg: RGBA) -> float:
    if bg[3] < 1:
        bg = blend(bg, (255.0, 255.0, 255.0, 1.0))
    if fg[3] < 1:
        fg = blend(fg, bg)
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def to_hex(c: RGBA) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(int(round(x)) for x in c[:3]))
