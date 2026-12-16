import json
import re
from pathlib import Path

import pytest

from a11y_lens.checker import Config, ConfigError, check_paths, discover, load_config, score_issues
from a11y_lens.cli import main
from a11y_lens.demo import write_demo
from a11y_lens.model import Issue
from a11y_lens.report import FORMATS, render


@pytest.fixture
def demo(tmp_path):
    return write_demo(tmp_path / "demo")


# ---------------------------------------------------------------- checker

def test_demo_before_has_problems_after_is_clean(demo):
    before = check_paths([str(demo["before"])])
    after = check_paths([str(demo["after"])])
    assert len(before.files) == 3 and before.score < 40
    assert before.counts()["error"] >= 20
    assert after.score == 100 and after.issues == []


def test_linked_stylesheet_is_used(demo):
    rep = check_paths([str(demo["before"] / "index.html")])
    msgs = [i.message for i in rep.issues if i.rule == "color-contrast"]
    assert any("#888888" in m for m in msgs)  # цвет из style.css


def test_discover_and_exclude(tmp_path):
    (tmp_path / "a.html").write_text("<p>x</p>")
    (tmp_path / "b.htm").write_text("<p>x</p>")
    (tmp_path / "c.txt").write_text("x")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "d.html").write_text("x")
    (tmp_path / "vendor").mkdir()
    (tmp_path / "vendor" / "e.html").write_text("x")
    names = [p.name for p in discover([str(tmp_path)], ["vendor/*"])]
    assert names == ["a.html", "b.htm"]
    with pytest.raises(FileNotFoundError):
        discover([str(tmp_path / "missing")], [])


def test_cp1251_file(tmp_path):
    f = tmp_path / "old.html"
    f.write_bytes('<html lang="ru"><head><title>Старый сайт</title></head><body><main><h1>Привет</h1></main></body></html>'.encode("cp1251"))
    rep = check_paths([str(f)])
    assert rep.issues == []


def test_score_function():
    mk = lambda r, s: Issue(r, s, "", "f", 1, 1)  # noqa: E731
    assert score_issues([]) == 100
    assert score_issues([mk("a", "error")]) == 92
    # повторы одного правила штрафуются меньше, чем разные правила
    same = score_issues([mk("a", "error")] * 4)
    diff = score_issues([mk(r, "error") for r in "abcd"])
    assert same > diff
    assert score_issues([mk(str(i), "error") for i in range(30)]) == 0


def test_config_loading(tmp_path):
    (tmp_path / ".a11y-lens.json").write_text(json.dumps({"level": "aaa", "disable": ["page-h1"]}))
    cfg = load_config(None, tmp_path)
    assert cfg.level == "AAA" and "page-h1" not in cfg.enabled_rules()
    assert load_config(None, tmp_path / "nowhere") == Config()


@pytest.mark.parametrize("data,msg", [
    ({"disable": ["nope"]}, "неизвестное правило"),
    ({"severity": {"page-h1": "fatal"}}, "неверный уровень"),
    ({"level": "A"}, "AA или AAA"),
    ({"colour": 1}, "неизвестные ключи"),
    ([], "JSON-объектом"),
])
def test_config_errors(tmp_path, data, msg):
    f = tmp_path / "c.json"
    f.write_text(json.dumps(data))
    with pytest.raises(ConfigError, match=msg):
        load_config(str(f), tmp_path)


def test_config_bad_json(tmp_path):
    f = tmp_path / "c.json"
    f.write_text("{oops")
    with pytest.raises(ConfigError, match="неверный JSON"):
        load_config(str(f), tmp_path)


# ---------------------------------------------------------------- отчёты

def test_all_formats_render(demo):
    rep = check_paths([str(demo["before"])])
    for fmt in FORMATS:
        out = render(rep, fmt)
        assert out.strip(), fmt


def test_json_report_structure(demo):
    data = json.loads(render(check_paths([str(demo["before"])]), "json"))
    assert data["tool"] == "a11y-lens" and data["summary"]["files"] == 3
    issue = data["files"][0]["issues"][0]
    assert {"rule", "severity", "message", "line", "col", "snippet", "wcag"} <= set(issue)
    assert set(data["rules"]) == set(data["summary"]["by_rule"])


def test_github_annotations_escape():
    from a11y_lens.model import FileResult, Report
    rep = Report([FileResult("a,b:c.html", [Issue("img-alt-missing", "warning", "50% плохо\nещё", "a,b:c.html", 3, 4)])], 90)
    line = render(rep, "github").splitlines()[0]
    assert line.startswith("::warning file=a%2Cb%3Ac.html,line=3,col=4,")
    assert line.endswith("::50%25 плохо%0Aещё")


def test_html_report_escapes_script(tmp_path):
    f = tmp_path / "x.html"
    f.write_text('<p>x</p><img src="</script><script>alert(1)</script>">')
    html = render(check_paths([str(f)]), "html")
    data_block = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1)
    assert "</script" not in data_block and "<script" not in data_block
    json.loads(data_block)  # остаётся валидным JSON


def test_markdown_table(demo):
    md = render(check_paths([str(demo["before"])]), "markdown")
    assert "| Файл | Оценка |" in md and "color-contrast" in md


# ---------------------------------------------------------------- CLI

def test_cli_check_exit_codes(demo, capsys):
    assert main(["check", str(demo["before"])]) == 1
    assert "Оценка доступности" in capsys.readouterr().out
    assert main(["check", str(demo["after"])]) == 0
    assert main(["check", str(demo["before"]), "--fail-on", "never"]) == 0
    assert main(["check", str(demo["after"]), "--min-score", "101"]) == 1


def test_cli_fail_on_warning(tmp_path):
    f = tmp_path / "w.html"
    f.write_text('<html lang=ru><head><title>t</title></head><body><main><h1>x</h1><h3>y</h3></main></body></html>')
    assert main(["check", str(f)]) == 0
    assert main(["check", str(f), "--fail-on", "warning"]) == 1
    assert main(["check", str(f), "--disable", "heading-order", "--fail-on", "warning"]) == 0


def test_cli_output_file_and_formats(demo, tmp_path, capsys):
    out = tmp_path / "r.json"
    main(["check", str(demo["before"]), "-f", "json", "-o", str(out)])
    assert json.loads(out.read_text(encoding="utf-8"))["score"] < 40
    assert "Отчёт записан" in capsys.readouterr().out


def test_cli_usage_errors(tmp_path, capsys):
    assert main(["check", str(tmp_path / "missing")]) == 2
    assert main(["check", str(tmp_path)]) == 2  # пустая папка
    assert main(["check", str(tmp_path), "--only", "bogus"]) == 2
    assert "неизвестное правило" in capsys.readouterr().err


def test_cli_rules_explain(capsys):
    assert main(["rules"]) == 0
    assert "color-contrast" in capsys.readouterr().out
    assert main(["rules", "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)) >= 30
    assert main(["explain", "img-alt-missing"]) == 0
    assert "1.1.1" in capsys.readouterr().out
    assert main(["explain", "contrast"]) == 2
    assert "color-contrast" in capsys.readouterr().err


def test_cli_init_and_demo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["init"]) == 0
    cfg = json.loads(Path(".a11y-lens.json").read_text(encoding="utf-8"))
    Config.from_dict(cfg)  # валиден
    assert main(["init"]) == 2
    assert main(["init", "--force"]) == 0
    assert main(["demo", "-o", "d"]) == 0
    assert (tmp_path / "d" / "after" / "index.html").is_file()
    # конфиг из текущей папки подхватывается автоматически (bypass-blocks отключён)
    assert main(["check", "d/before", "--fail-on", "never"]) == 0


def test_cli_color_output(demo, capsys):
    main(["check", str(demo["before"]), "--color", "always"])
    assert "\033[31m" in capsys.readouterr().out
