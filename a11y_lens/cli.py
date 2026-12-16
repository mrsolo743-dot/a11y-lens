"""Командная строка a11y-lens.

Коды выхода: 0 — порог пройден, 1 — найдены проблемы выше порога или оценка ниже
--min-score, 2 — ошибка использования (нет файла, неверный конфиг).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .checker import Config, ConfigError, check_paths, load_config
from .demo import write_demo
from .model import SEVERITY_RANK
from .report import FORMATS, render
from .rules import RULES


def _csv(value: str) -> List[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="a11y-lens",
        description="Статическая проверка доступности HTML (по мотивам WCAG 2.2) без браузера и сети.",
    )
    p.add_argument("--version", action="version", version=f"a11y-lens {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("check", help="проверить файлы и папки")
    c.add_argument("paths", nargs="+", help="HTML-файлы или папки (ищутся *.html, *.htm)")
    c.add_argument("-f", "--format", choices=sorted(FORMATS), default="text")
    c.add_argument("-o", "--output", help="записать отчёт в файл")
    c.add_argument("-c", "--config", help="путь к JSON-конфигу (по умолчанию .a11y-lens.json)")
    c.add_argument("--fail-on", choices=["error", "warning", "info", "never"], default="error",
                   help="минимальный уровень, при котором код выхода = 1 (по умолчанию error)")
    c.add_argument("--min-score", type=int, default=None, help="код выхода 1, если оценка ниже")
    c.add_argument("--level", choices=["AA", "AAA"], help="уровень требований к контрасту")
    c.add_argument("--disable", type=_csv, default=[], help="отключить правила (через запятую)")
    c.add_argument("--only", type=_csv, default=[], help="запустить только эти правила")
    c.add_argument("--exclude", action="append", default=[], help="glob-шаблон исключения (можно повторять)")
    c.add_argument("--color", choices=["auto", "always", "never"], default="auto")

    r = sub.add_parser("rules", help="список правил")
    r.add_argument("--json", action="store_true")

    e = sub.add_parser("explain", help="описание правила")
    e.add_argument("rule")

    i = sub.add_parser("init", help="создать .a11y-lens.json")
    i.add_argument("-o", "--output", default=".a11y-lens.json")
    i.add_argument("--force", action="store_true")

    d = sub.add_parser("demo", help="создать демо-сайт (before/after) для экспериментов")
    d.add_argument("-o", "--output", default="a11y-demo")
    return p


def cmd_check(args) -> int:
    try:
        cfg = load_config(args.config, Path.cwd())
        if args.level:
            cfg.level = args.level
        cfg.disable = list(dict.fromkeys(cfg.disable + args.disable))
        if args.only:
            cfg.only = args.only
        cfg.exclude += args.exclude
        cfg.validate()
        report = check_paths(args.paths, cfg, base=Path.cwd())
    except ConfigError as exc:
        print(f"a11y-lens: ошибка конфига: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"a11y-lens: путь не найден: {exc}", file=sys.stderr)
        return 2
    if not report.files:
        print("a11y-lens: HTML-файлы не найдены", file=sys.stderr)
        return 2

    stream_is_tty = args.output is None and sys.stdout.isatty()
    color = args.color == "always" or (args.color == "auto" and stream_is_tty and not os.environ.get("NO_COLOR"))
    text = render(report, args.format, color=color)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        c = report.counts()
        print(f"Отчёт записан в {args.output}: оценка {report.score}/100, "
              f"ошибок {c['error']}, предупреждений {c['warning']}, советов {c['info']}")
    else:
        sys.stdout.write(text)

    failed = False
    if args.fail_on != "never":
        threshold = SEVERITY_RANK[args.fail_on]
        failed = any(SEVERITY_RANK[i.severity] >= threshold for i in report.issues)
    if args.min_score is not None and report.score < args.min_score:
        print(f"a11y-lens: оценка {report.score} ниже порога {args.min_score}", file=sys.stderr)
        failed = True
    if any(f.error for f in report.files):
        failed = True
    return 1 if failed else 0


def cmd_rules(args) -> int:
    if args.json:
        data = [{"id": r.id, "severity": r.severity, "wcag": r.wcag, "title": r.title, "help": r.help}
                for r in RULES.values()]
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    width = max(len(r) for r in RULES)
    for r in RULES.values():
        wcag = r.wcag or "—"
        print(f"{r.id:<{width}}  {r.severity:<7}  {wcag:<6}  {r.title}")
    print(f"\nВсего правил: {len(RULES)}")
    return 0


def cmd_explain(args) -> int:
    r = RULES.get(args.rule)
    if r is None:
        close = [rid for rid in RULES if args.rule in rid]
        hint = f" Возможно: {', '.join(close)}" if close else ""
        print(f"a11y-lens: неизвестное правило {args.rule!r}.{hint}", file=sys.stderr)
        return 2
    print(f"{r.id} — {r.title}")
    print(f"Уровень: {r.severity}")
    if r.wcag:
        print(f"Критерий WCAG: {r.wcag}")
    print(f"\n{r.help}")
    print(f"\nОтключить в разметке: <!-- a11y-ignore: {r.id} --> перед элементом")
    return 0


def cmd_init(args) -> int:
    out = Path(args.output)
    if out.exists() and not args.force:
        print(f"a11y-lens: {out} уже существует (используйте --force)", file=sys.stderr)
        return 2
    cfg = {
        "level": "AA",
        "disable": ["bypass-blocks"],
        "severity": {"page-h1": "info"},
        "exclude": ["vendor/**", "dist/**"],
        "css": [],
    }
    out.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Создан {out}")
    return 0


def cmd_demo(args) -> int:
    folders = write_demo(Path(args.output))
    print(f"Демо-сайт создан в {args.output}/")
    print(f"  a11y-lens check {folders['before'].as_posix()}   # сайт с ошибками")
    print(f"  a11y-lens check {folders['after'].as_posix()}    # исправленный сайт")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    handler = {"check": cmd_check, "rules": cmd_rules, "explain": cmd_explain,
               "init": cmd_init, "demo": cmd_demo}[args.command]
    return handler(args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
