from __future__ import annotations

import json

from .. import __version__
from ..model import Report
from ..rules import RULES


def to_data(report: Report) -> dict:
    used = sorted({i.rule for i in report.issues})
    return {
        "tool": "a11y-lens",
        "version": __version__,
        "level": report.level,
        "score": report.score,
        "summary": {**report.counts(), "files": len(report.files), "by_rule": report.by_rule()},
        "files": [
            {
                "path": f.path,
                "score": f.score,
                "error": f.error or None,
                "counts": f.counts(),
                "issues": [i.to_dict() for i in f.issues],
            }
            for f in report.files
        ],
        "rules": {
            rid: {"title": RULES[rid].title, "help": RULES[rid].help, "wcag": RULES[rid].wcag,
                  "severity": RULES[rid].severity}
            for rid in used
        },
    }


def render_json(report: Report, **_) -> str:
    return json.dumps(to_data(report), ensure_ascii=False, indent=2) + "\n"
