from __future__ import annotations

from ..model import Report
from ..rules import RULES

ICONS = {"error": "🔴", "warning": "🟡", "info": "🔵"}


def _esc(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def render_markdown(report: Report, **_) -> str:
    counts = report.counts()
    lines = [
        "## ♿ a11y-lens: отчёт о доступности",
        "",
        f"**Оценка: {report.score}/100** (уровень WCAG {report.level}) · "
        f"{ICONS['error']} {counts['error']} ошибок · {ICONS['warning']} {counts['warning']} предупреждений · "
        f"{ICONS['info']} {counts['info']} советов · файлов: {len(report.files)}",
        "",
        "| Файл | Оценка | Ошибки | Предупр. | Советы |",
        "|---|---:|---:|---:|---:|",
    ]
    for f in report.files:
        c = f.counts()
        lines.append(f"| `{_esc(f.path)}` | {f.score} | {c['error']} | {c['warning']} | {c['info']} |")
    by_rule = report.by_rule()
    if by_rule:
        lines += ["", "### Частые проблемы", "", "| Правило | WCAG | Кол-во | Что сделать |", "|---|---|---:|---|"]
        for rid, n in by_rule.items():
            info = RULES[rid]
            lines.append(f"| `{rid}` {_esc(info.title)} | {info.wcag or '—'} | {n} | {_esc(info.help)} |")
    problems = [f for f in report.files if f.issues]
    if problems:
        lines += ["", "<details><summary>Все проблемы</summary>", ""]
        for f in problems:
            lines.append(f"**`{_esc(f.path)}`**")
            lines.append("")
            for i in f.issues:
                lines.append(f"- {ICONS[i.severity]} строка {i.line}: {_esc(i.message)} (`{i.rule}`)")
            lines.append("")
        lines.append("</details>")
    return "\n".join(lines) + "\n"
