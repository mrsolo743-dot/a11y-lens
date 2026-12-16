"""Поиск файлов, загрузка конфига, запуск правил и подсчёт оценки."""
from __future__ import annotations

import fnmatch
import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from .css import StyleResolver
from .dom import parse_html
from .model import SEVERITIES, FileResult, Issue, Report
from .rules import RULES, Context, run_rules

HTML_EXT = (".html", ".htm", ".xhtml")
DEFAULT_EXCLUDE = ["node_modules/*", ".git/*", "**/node_modules/**", "**/.git/**"]
CONFIG_NAMES = (".a11y-lens.json", "a11y-lens.json")

WEIGHTS = {"error": 8.0, "warning": 3.0, "info": 0.5}


class ConfigError(ValueError):
    pass


@dataclass
class Config:
    disable: List[str] = field(default_factory=list)
    only: List[str] = field(default_factory=list)
    severity: Dict[str, str] = field(default_factory=dict)
    exclude: List[str] = field(default_factory=list)
    level: str = "AA"
    css: List[str] = field(default_factory=list)  # внешние CSS-файлы, общие для всех страниц

    @classmethod
    def from_dict(cls, data: Dict, base: Optional[Path] = None) -> "Config":
        if not isinstance(data, dict):
            raise ConfigError("конфиг должен быть JSON-объектом")
        known = {"disable", "only", "severity", "exclude", "level", "css"}
        unknown = set(data) - known
        if unknown:
            raise ConfigError(f"неизвестные ключи конфига: {', '.join(sorted(unknown))}")
        cfg = cls(
            disable=list(data.get("disable", [])),
            only=list(data.get("only", [])),
            severity=dict(data.get("severity", {})),
            exclude=list(data.get("exclude", [])),
            level=str(data.get("level", "AA")).upper(),
            css=[str((base / p) if base else p) for p in data.get("css", [])],
        )
        cfg.validate()
        return cfg

    def validate(self) -> None:
        for rid in [*self.disable, *self.only, *self.severity]:
            if rid not in RULES:
                raise ConfigError(f"неизвестное правило: {rid}")
        for rid, sev in self.severity.items():
            if sev not in SEVERITIES:
                raise ConfigError(f"неверный уровень {sev!r} для {rid} (нужно error/warning/info)")
        if self.level not in ("AA", "AAA"):
            raise ConfigError("level должен быть AA или AAA")

    def enabled_rules(self) -> List[str]:
        ids = self.only or list(RULES)
        return [r for r in ids if r not in self.disable]


def load_config(path: Optional[str], search_dir: Path) -> Config:
    candidates = [Path(path)] if path else [search_dir / n for n in CONFIG_NAMES]
    for cand in candidates:
        if cand.is_file():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise ConfigError(f"{cand}: неверный JSON ({exc.msg}, строка {exc.lineno})") from exc
            return Config.from_dict(data, cand.parent)
        if path:
            raise ConfigError(f"файл конфига не найден: {path}")
    return Config()


def discover(paths: Iterable[str], exclude: List[str]) -> List[Path]:
    found: List[Path] = []
    patterns = DEFAULT_EXCLUDE + exclude
    for p in paths:
        path = Path(p)
        if path.is_file():
            found.append(path)
            continue
        if not path.is_dir():
            raise FileNotFoundError(p)
        for dirpath, dirnames, filenames in os.walk(path):
            dirnames[:] = sorted(d for d in dirnames if d not in (".git", "node_modules"))
            for name in sorted(filenames):
                if name.lower().endswith(HTML_EXT):
                    full = Path(dirpath) / name
                    rel = full.relative_to(path).as_posix()
                    if any(fnmatch.fnmatch(rel, pat) for pat in patterns):
                        continue
                    found.append(full)
    seen, unique = set(), []
    for f in found:
        key = f.resolve()
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def _read(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1251"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _linked_css(doc, html_path: Path) -> List[str]:
    """Локальные <link rel=stylesheet href=...> рядом со страницей."""
    out = []
    for link in doc.find_all("link"):
        if "stylesheet" not in link.get("rel", "").lower():
            continue
        href = link.get("href", "")
        if not href or "://" in href or href.startswith("//") or href.startswith("data:"):
            continue
        target = (html_path.parent / href.split("?")[0].split("#")[0]).resolve()
        if target.is_file():
            out.append(_read(target))
    return out


def score_issues(issues: List[Issue]) -> int:
    """100 минус штрафы; повторы одного правила штрафуются логарифмически."""
    per_rule: Dict[tuple, int] = {}
    for i in issues:
        per_rule[(i.rule, i.severity)] = per_rule.get((i.rule, i.severity), 0) + 1
    penalty = sum(WEIGHTS[sev] * (1 + math.log2(n)) for (_, sev), n in per_rule.items())
    return max(0, int(round(100 - penalty)))


def check_source(source: str, path: str = "<string>", config: Optional[Config] = None,
                 extra_css: Optional[List[str]] = None, html_path: Optional[Path] = None) -> FileResult:
    config = config or Config()
    doc = parse_html(source, path)
    sheets = list(extra_css or [])
    if html_path is not None:
        sheets.extend(_linked_css(doc, html_path))
    sheets.extend(doc.styles)
    ctx = Context(doc=doc, styles=StyleResolver(sheets), level=config.level,
                  severity_override=config.severity)
    issues = run_rules(ctx, config.enabled_rules())
    return FileResult(path=path, issues=issues, score=score_issues(issues))


def check_paths(paths: List[str], config: Optional[Config] = None, base: Optional[Path] = None) -> Report:
    config = config or Config()
    files = discover(paths, config.exclude)
    extra_css = [_read(Path(p)) for p in config.css if Path(p).is_file()]
    results: List[FileResult] = []
    for f in files:
        shown = f.as_posix()
        if base is not None:
            try:
                shown = f.resolve().relative_to(base.resolve()).as_posix()
            except ValueError:
                pass
        try:
            source = _read(f)
        except OSError as exc:
            results.append(FileResult(path=shown, score=0, error=str(exc)))
            continue
        results.append(check_source(source, shown, config, extra_css, html_path=f))
    total = int(round(sum(r.score for r in results) / len(results))) if results else 100
    return Report(files=results, score=total, level=config.level)
