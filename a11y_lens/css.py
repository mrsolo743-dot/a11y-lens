"""Минимальный CSS-каскад: достаточно, чтобы оценить цвета, фон и размер шрифта.

Поддерживается: селекторы тега, ``*``, ``#id``, ``.class``, ``[attr]``/``[attr=v]``,
их сочетания, комбинаторы «потомок» (пробел) и «ребёнок» (``>``), ``!important``,
inline ``style``. Правила внутри ``@media`` и т. п. учитываются (как будто
условие выполнено), селекторы с псевдоклассами (``:hover``) пропускаются —
они не описывают исходное состояние страницы.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .color import RGBA, blend, parse_color
from .dom import Element

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_COMPOUND_RE = re.compile(
    r"^(?P<tag>\*|[a-zA-Z][a-zA-Z0-9-]*)?(?P<rest>(?:#[\w-]+|\.[\w-]+|\[[^\]]+\])*)$"
)
_PART_RE = re.compile(r"#[\w-]+|\.[\w-]+|\[[^\]]+\]")

INHERITED = {"color", "font-size", "font-weight", "visibility"}

# Размеры заголовков по умолчанию в браузерах (px при базовом 16px).
DEFAULT_FONT_SIZE = {"h1": 32.0, "h2": 24.0, "h3": 18.72, "h4": 16.0, "h5": 13.28, "h6": 10.72,
                     "small": 13.33}
DEFAULT_BOLD = {"h1", "h2", "h3", "h4", "h5", "h6", "b", "strong", "th"}


@dataclass
class Compound:
    tag: Optional[str]
    ids: List[str] = field(default_factory=list)
    classes: List[str] = field(default_factory=list)
    attrs: List[Tuple[str, Optional[str]]] = field(default_factory=list)

    def matches(self, el: Element) -> bool:
        if self.tag and self.tag != "*" and el.tag != self.tag:
            return False
        if any(el.get("id") != i for i in self.ids):
            return False
        cls = el.classes
        if any(c not in cls for c in self.classes):
            return False
        for name, val in self.attrs:
            if not el.has(name):
                return False
            if val is not None and el.get(name) != val:
                return False
        return True


@dataclass
class Selector:
    parts: List[Tuple[str, Compound]]  # (комбинатор перед частью, часть); первый — ""
    specificity: Tuple[int, int, int]

    def matches(self, el: Element) -> bool:
        return _match_from(self.parts, len(self.parts) - 1, el)


def _match_from(parts, idx: int, el: Optional[Element]) -> bool:
    if el is None:
        return False
    comb, comp = parts[idx]
    if not comp.matches(el):
        return False
    if idx == 0:
        return True
    if comb == ">":
        return _match_from(parts, idx - 1, el.parent)
    anc = el.parent
    while anc is not None:
        if _match_from(parts, idx - 1, anc):
            return True
        anc = anc.parent
    return False


def parse_selector(text: str) -> Optional[Selector]:
    text = re.sub(r":root\b", "html", text.strip())
    if not text or ":" in text or "+" in text or "~" in text:
        return None
    text = re.sub(r"\s*>\s*", " > ", text)
    tokens = text.split()
    parts: List[Tuple[str, Compound]] = []
    comb = ""
    a = b = c = 0
    for tok in tokens:
        if tok == ">":
            comb = ">"
            continue
        m = _COMPOUND_RE.match(tok)
        if not m:
            return None
        comp = Compound(tag=(m.group("tag") or None))
        if comp.tag and comp.tag != "*":
            comp.tag = comp.tag.lower()
            c += 1
        for p in _PART_RE.findall(m.group("rest")):
            if p[0] == "#":
                comp.ids.append(p[1:])
                a += 1
            elif p[0] == ".":
                comp.classes.append(p[1:])
                b += 1
            else:
                inner = p[1:-1]
                if "=" in inner:
                    name, val = inner.split("=", 1)
                    comp.attrs.append((name.strip().lower(), val.strip().strip("\"'")))
                else:
                    comp.attrs.append((inner.strip().lower(), None))
                b += 1
        parts.append((comb or " " if parts else "", comp))
        comb = ""
    if not parts:
        return None
    return Selector(parts, (a, b, c))


def parse_declarations(text: str) -> Dict[str, Tuple[str, bool]]:
    decls: Dict[str, Tuple[str, bool]] = {}
    for chunk in text.split(";"):
        if ":" not in chunk:
            continue
        name, value = chunk.split(":", 1)
        name = name.strip().lower()
        value = value.strip()
        important = False
        if value.lower().endswith("!important"):
            important = True
            value = value[: -len("!important")].strip()
        if name and value:
            decls[name] = (value, important)
    return decls


@dataclass
class Rule:
    selector: Selector
    decls: Dict[str, Tuple[str, bool]]
    order: int


def parse_stylesheet(css: str, start_order: int = 0) -> List[Rule]:
    css = _COMMENT_RE.sub("", css)
    rules: List[Rule] = []
    order = start_order
    i, n = 0, len(css)
    buf = ""
    while i < n:
        ch = css[i]
        if ch == "{":
            prelude = buf.strip()
            buf = ""
            depth, j = 1, i + 1
            while j < n and depth:
                if css[j] == "{":
                    depth += 1
                elif css[j] == "}":
                    depth -= 1
                j += 1
            body = css[i + 1 : j - 1]
            if prelude.startswith("@"):
                if prelude.lower().startswith(("@media", "@supports", "@layer")):
                    inner = parse_stylesheet(body, order)
                    rules.extend(inner)
                    order += len(inner) + 1
            else:
                decls = parse_declarations(body)
                for sel_text in prelude.split(","):
                    sel = parse_selector(sel_text)
                    if sel is not None:
                        rules.append(Rule(sel, decls, order))
                        order += 1
            i = j
            continue
        if ch == ";" and buf.strip().startswith("@"):
            buf = ""  # @import, @charset
        else:
            buf += ch
        i += 1
    return rules


def _background_parts(value: str) -> Tuple[Optional[RGBA], bool]:
    """Из shorthand background достаёт цвет и признак наличия картинки/градиента."""
    low = value.lower()
    has_image = "url(" in low or "gradient(" in low
    color = None
    for m in re.finditer(r"(rgba?\([^)]*\)|hsla?\([^)]*\)|#[0-9a-f]{3,8}\b|[a-z]+)", low):
        c = parse_color(m.group(1))
        if c is not None:
            color = c
    return color, has_image


def _font_size_px(value: str, parent_px: float) -> float:
    v = value.strip().lower()
    keywords = {"xx-small": 9, "x-small": 10, "small": 13, "medium": 16, "large": 18,
                "x-large": 24, "xx-large": 32, "xxx-large": 48}
    if v in keywords:
        return float(keywords[v])
    if v == "smaller":
        return parent_px / 1.2
    if v == "larger":
        return parent_px * 1.2
    m = re.match(r"^([\d.]+)(px|pt|em|rem|%)?$", v)
    if not m:
        return parent_px
    num, unit = float(m.group(1)), m.group(2) or "px"
    if unit == "px":
        return num
    if unit == "pt":
        return num * 4 / 3
    if unit == "em":
        return num * parent_px
    if unit == "rem":
        return num * 16
    return num / 100 * parent_px


@dataclass
class Computed:
    color: RGBA
    background: Optional[RGBA]  # None — фон неизвестен (картинка/градиент)
    font_size: float
    bold: bool
    hidden: bool
    vars: Dict[str, str] = field(default_factory=dict)  # пользовательские свойства --x


_VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*(?:\([^()]*\))?[^()]*))?\)")


def resolve_vars(value: str, variables: Dict[str, str], depth: int = 0) -> str:
    """Подставляет var(--name, fallback). Глубина ограничена на случай циклов."""
    if depth > 8 or "var(" not in value:
        return value

    def sub(m):
        name, fallback = m.group(1), m.group(2)
        if name in variables:
            return resolve_vars(variables[name], variables, depth + 1)
        return (fallback or "").strip()

    return resolve_vars(_VAR_RE.sub(sub, value), variables, depth + 1)


WHITE: RGBA = (255.0, 255.0, 255.0, 1.0)
BLACK: RGBA = (0.0, 0.0, 0.0, 1.0)


class StyleResolver:
    def __init__(self, stylesheets: List[str]):
        self.rules: List[Rule] = []
        order = 0
        for css in stylesheets:
            parsed = parse_stylesheet(css, order)
            self.rules.extend(parsed)
            order += len(parsed) + 1
        self._cache: Dict[int, Computed] = {}

    def declared(self, el: Element) -> Dict[str, str]:
        matched: List[Tuple[Tuple, str, str]] = []
        for rule in self.rules:
            if rule.selector.matches(el):
                for name, (value, imp) in rule.decls.items():
                    matched.append(((imp, 0, rule.selector.specificity, rule.order), name, value))
        if el.get("style"):
            for name, (value, imp) in parse_declarations(el.attrs["style"]).items():
                matched.append(((imp, 1, (0, 0, 0), 0), name, value))
        matched.sort(key=lambda t: t[0])
        result: Dict[str, str] = {}
        for _, name, value in matched:
            result[name] = value
        return result

    def compute(self, el: Element) -> Computed:
        key = id(el)
        if key in self._cache:
            return self._cache[key]
        parent = self.compute(el.parent) if el.parent is not None and el.parent.tag != "#document" else None
        decl = self.declared(el)
        variables = dict(parent.vars) if parent else {}
        for name, value in decl.items():
            if name.startswith("--"):
                variables[name] = value
        decl = {k: resolve_vars(v, variables) for k, v in decl.items() if not k.startswith("--")}

        p_color = parent.color if parent else BLACK
        p_bg = parent.background if parent else WHITE
        p_size = parent.font_size if parent else 16.0
        p_bold = parent.bold if parent else False
        p_hidden = parent.hidden if parent else False

        color = p_color
        if "color" in decl:
            c = parse_color(decl["color"])
            if c is not None:
                color = c

        bg = p_bg
        own_bg = None
        has_image = False
        if "background-color" in decl:
            own_bg = parse_color(decl["background-color"])
        if "background" in decl:
            c, has_image = _background_parts(decl["background"])
            if c is not None:
                own_bg = c
        if "background-image" in decl and decl["background-image"].strip().lower() != "none":
            has_image = True
        if has_image:
            bg = None
        elif own_bg is not None and bg is not None:
            bg = own_bg if own_bg[3] >= 1 else blend(own_bg, bg)

        size = p_size
        if el.tag in DEFAULT_FONT_SIZE:
            size = DEFAULT_FONT_SIZE[el.tag] * (p_size / 16.0)
        if "font-size" in decl:
            size = _font_size_px(decl["font-size"], p_size)

        bold = p_bold or el.tag in DEFAULT_BOLD
        if "font-weight" in decl:
            w = decl["font-weight"].strip().lower()
            if w in ("bold", "bolder"):
                bold = True
            elif w in ("normal", "lighter"):
                bold = False
            elif w.isdigit():
                bold = int(w) >= 700

        hidden = p_hidden or el.has("hidden")
        if decl.get("display", "").strip().lower() == "none":
            hidden = True
        if decl.get("visibility", "").strip().lower() == "hidden":
            hidden = True

        comp = Computed(color, bg, size, bold, hidden, variables)
        self._cache[key] = comp
        return comp
