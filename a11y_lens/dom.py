"""Лёгкое DOM-дерево поверх html.parser с номерами строк и столбцов.

Парсер терпим к «грязному» HTML: незакрытые теги закрываются автоматически,
лишние закрывающие игнорируются. Комментарии вида ``<!-- a11y-ignore: rule -->``
превращаются в директивы, которые подавляют проблемы у следующего элемента.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Dict, Iterator, List, Optional, Set, Union

VOID_ELEMENTS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}

# Элементы, открытие которых неявно закрывает открытый элемент того же рода.
AUTO_CLOSE = {
    "p": {"p"},
    "li": {"li"},
    "dt": {"dt", "dd"},
    "dd": {"dt", "dd"},
    "tr": {"tr"},
    "td": {"td", "th"},
    "th": {"td", "th"},
    "option": {"option"},
}

# Блочные элементы, перед которыми закрывается открытый <p>.
CLOSES_P = {
    "address", "article", "aside", "blockquote", "div", "dl", "fieldset",
    "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr",
    "main", "nav", "ol", "pre", "section", "table", "ul",
}

RAW_TEXT = {"script", "style"}

_IGNORE_RE = re.compile(r"^\s*a11y-ignore(-file)?(?::\s*(.*?))?\s*$", re.S)


@dataclass
class Element:
    tag: str
    attrs: Dict[str, str]
    line: int
    col: int
    parent: Optional["Element"] = None
    children: List[Union["Element", str]] = field(default_factory=list)
    ignore: Set[str] = field(default_factory=set)  # подавленные правила ("*" — все)

    # ---- навигация -------------------------------------------------
    def iter(self) -> Iterator["Element"]:
        """Обход в глубину, включая сам элемент."""
        stack: List[Element] = [self]
        while stack:
            node = stack.pop()
            yield node
            kids = [c for c in node.children if isinstance(c, Element)]
            stack.extend(reversed(kids))

    def find_all(self, *tags: str) -> List["Element"]:
        wanted = set(tags)
        return [e for e in self.iter() if e.tag in wanted and e is not self]

    def ancestors(self) -> Iterator["Element"]:
        node = self.parent
        while node is not None:
            yield node
            node = node.parent

    def has_ancestor(self, *tags: str) -> bool:
        return any(a.tag in tags for a in self.ancestors())

    def get(self, name: str, default: Optional[str] = None) -> Optional[str]:
        return self.attrs.get(name, default)

    def has(self, name: str) -> bool:
        return name in self.attrs

    @property
    def classes(self) -> List[str]:
        return (self.attrs.get("class") or "").split()

    def own_text(self) -> str:
        return "".join(c for c in self.children if isinstance(c, str))

    def text(self) -> str:
        parts: List[str] = []
        for c in self.children:
            if isinstance(c, str):
                parts.append(c)
            elif c.tag not in RAW_TEXT:
                parts.append(c.text())
        return "".join(parts)

    def is_ignored(self, rule_id: str) -> bool:
        for node in [self, *self.ancestors()]:
            if "*" in node.ignore or rule_id in node.ignore:
                return True
        return False

    def describe(self) -> str:
        bits = [self.tag]
        if self.get("id"):
            bits.append("#" + self.attrs["id"])
        bits.extend("." + c for c in self.classes[:2])
        return "".join(bits)


@dataclass
class Document:
    root: Element
    source: str
    path: str
    lines: List[str]
    file_ignore: Set[str]
    styles: List[str]  # содержимое всех <style>

    def iter(self) -> Iterator[Element]:
        for e in self.root.iter():
            if e is not self.root:
                yield e

    def find_all(self, *tags: str) -> List[Element]:
        return self.root.find_all(*tags)

    def first(self, tag: str) -> Optional[Element]:
        for e in self.iter():
            if e.tag == tag:
                return e
        return None

    def snippet(self, line: int) -> str:
        if 1 <= line <= len(self.lines):
            return self.lines[line - 1].strip()[:200]
        return ""


def _parse_ignore(comment: str):
    m = _IGNORE_RE.match(comment)
    if not m:
        return None
    is_file = bool(m.group(1))
    rules = {r.strip() for r in (m.group(2) or "").replace(",", " ").split() if r.strip()}
    return is_file, rules or {"*"}


class _Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Element("#document", {}, 1, 1)
        self.stack: List[Element] = [self.root]
        self.pending_ignore: Set[str] = set()
        self.file_ignore: Set[str] = set()
        self.styles: List[str] = []

    @property
    def current(self) -> Element:
        return self.stack[-1]

    def _close_until(self, tag: str) -> bool:
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return True
        return False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        cur = self.current.tag
        if tag in AUTO_CLOSE and cur in AUTO_CLOSE[tag]:
            self.stack.pop()
        elif tag in CLOSES_P and cur == "p":
            self.stack.pop()
        line, col = self.getpos()
        el = Element(
            tag,
            {k.lower(): (v if v is not None else "") for k, v in attrs},
            line,
            col + 1,
            parent=self.current,
        )
        if self.pending_ignore:
            el.ignore |= self.pending_ignore
            self.pending_ignore = set()
        self.current.children.append(el)
        if tag not in VOID_ELEMENTS:
            self.stack.append(el)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID_ELEMENTS and self.current.tag == tag.lower():
            self.stack.pop()

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in VOID_ELEMENTS:
            return
        self._close_until(tag)

    def handle_data(self, data):
        if self.current.tag == "style":
            self.styles.append(data)
        self.current.children.append(data)

    def handle_comment(self, data):
        parsed = _parse_ignore(data)
        if parsed is None:
            return
        is_file, rules = parsed
        if is_file:
            self.file_ignore |= rules
        else:
            self.pending_ignore |= rules


def parse_html(source: str, path: str = "<string>") -> Document:
    builder = _Builder()
    builder.feed(source)
    builder.close()
    return Document(
        root=builder.root,
        source=source,
        path=path,
        lines=source.splitlines(),
        file_ignore=builder.file_ignore,
        styles=builder.styles,
    )
