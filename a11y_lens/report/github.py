"""Аннотации для GitHub Actions (workflow commands)."""
from __future__ import annotations

from ..model import Report

LEVEL = {"error": "error", "warning": "warning", "info": "notice"}


def _esc_data(s: str) -> str:
    return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _esc_prop(s: str) -> str:
    return _esc_data(s).replace(":", "%3A").replace(",", "%2C")


def render_github(report: Report, **_) -> str:
    out = []
    for i in report.issues:
        title = f"a11y {i.rule}" + (f" (WCAG {i.wcag})" if i.wcag else "")
        out.append(
            f"::{LEVEL[i.severity]} file={_esc_prop(i.path)},line={i.line},col={i.col},"
            f"title={_esc_prop(title)}::{_esc_data(i.message)}"
        )
    c = report.counts()
    out.append(f"a11y-lens: оценка {report.score}/100, ошибок {c['error']}, "
               f"предупреждений {c['warning']}, советов {c['info']}")
    return "\n".join(out) + "\n"
