from __future__ import annotations

from ..model import Report

COLORS = {"error": "\033[31m", "warning": "\033[33m", "info": "\033[36m"}
LABELS = {"error": "ошибка", "warning": "предупр.", "info": "совет"}
RESET, BOLD, DIM = "\033[0m", "\033[1m", "\033[2m"


def grade(score: int) -> str:
    if score >= 90:
        return "отлично"
    if score >= 75:
        return "хорошо"
    if score >= 50:
        return "есть проблемы"
    return "плохо"


def render_text(report: Report, color: bool = False, **_) -> str:
    def c(code: str, s: str) -> str:
        return f"{code}{s}{RESET}" if color else s

    out = []
    for f in report.files:
        if f.error:
            out.append(c(BOLD, f.path) + "  " + c(COLORS["error"], f"не прочитан: {f.error}"))
            continue
        if not f.issues:
            out.append(c(BOLD, f.path) + f"  оценка {f.score}/100 — проблем не найдено")
            continue
        out.append(c(BOLD, f.path) + f"  оценка {f.score}/100")
        for i in f.issues:
            sev = c(COLORS[i.severity], f"{LABELS[i.severity]:<8}")
            wcag = f" [WCAG {i.wcag}]" if i.wcag else ""
            out.append(f"  {i.line:>4}:{i.col:<3} {sev} {i.message}  {c(DIM, i.rule + wcag)}")
        out.append("")
    counts = report.counts()
    out.append(
        c(BOLD, f"Итого: {len(report.files)} файл(ов), "
                f"{counts['error']} ошибок, {counts['warning']} предупреждений, {counts['info']} советов")
    )
    out.append(f"Оценка доступности (уровень {report.level}): {report.score}/100 — {grade(report.score)}")
    return "\n".join(out) + "\n"
