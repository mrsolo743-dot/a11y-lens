"""Форматы отчётов."""
from __future__ import annotations

from typing import Callable, Dict

from ..model import Report
from .github import render_github
from .html import render_html
from .json_report import render_json
from .markdown import render_markdown
from .text import render_text

FORMATS: Dict[str, Callable[..., str]] = {
    "text": render_text,
    "json": render_json,
    "markdown": render_markdown,
    "github": render_github,
    "html": render_html,
}


def render(report: Report, fmt: str, **kwargs) -> str:
    return FORMATS[fmt](report, **kwargs)
