"""Общие структуры данных: проблема, описание правила, результат проверки файла."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, List

SEVERITIES = ("error", "warning", "info")
SEVERITY_RANK = {"error": 3, "warning": 2, "info": 1}


@dataclass(frozen=True)
class RuleInfo:
    id: str
    severity: str
    wcag: str  # номер критерия, например "1.1.1"; "" — лучшая практика
    title: str
    help: str


@dataclass
class Issue:
    rule: str
    severity: str
    message: str
    path: str
    line: int
    col: int
    element: str = ""
    snippet: str = ""
    wcag: str = ""

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class FileResult:
    path: str
    issues: List[Issue] = field(default_factory=list)
    score: int = 100
    error: str = ""  # ошибка чтения файла

    def counts(self) -> Dict[str, int]:
        out = {s: 0 for s in SEVERITIES}
        for i in self.issues:
            out[i.severity] += 1
        return out


@dataclass
class Report:
    files: List[FileResult]
    score: int
    level: str = "AA"

    @property
    def issues(self) -> List[Issue]:
        return [i for f in self.files for i in f.issues]

    def counts(self) -> Dict[str, int]:
        out = {s: 0 for s in SEVERITIES}
        for i in self.issues:
            out[i.severity] += 1
        return out

    def by_rule(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for i in self.issues:
            out[i.rule] = out.get(i.rule, 0) + 1
        return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))
