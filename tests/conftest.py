import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from a11y_lens.checker import Config, check_source  # noqa: E402


def page(body: str, head: str = "<title>Тест</title>", lang: str = "ru") -> str:
    lang_attr = f' lang="{lang}"' if lang is not None else ""
    return (f"<!DOCTYPE html><html{lang_attr}><head><meta charset=utf-8>{head}</head>"
            f"<body><main><h1>Заголовок</h1>{body}</main></body></html>")


def rules_of(source: str, **cfg):
    res = check_source(source, "t.html", Config(**cfg))
    return [i.rule for i in res.issues]


@pytest.fixture
def run():
    return rules_of


@pytest.fixture
def mk():
    return page
