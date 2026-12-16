"""Проверка интерактивного HTML-отчёта в настоящем браузере (Playwright).

Пропускается, если Playwright или Chromium не установлены.
"""
import pytest

from a11y_lens.checker import check_paths
from a11y_lens.demo import write_demo
from a11y_lens.report import render

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as exc:  # pragma: no cover
            pytest.skip(f"Chromium недоступен: {exc}")
        yield b
        b.close()


@pytest.fixture
def report_page(browser, tmp_path):
    demo = write_demo(tmp_path / "demo")
    rep = check_paths([str(demo["before"])])
    path = tmp_path / "report.html"
    path.write_text(render(rep, "html"), encoding="utf-8")
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(path.as_uri())
    yield page, rep, errors
    page.close()


def test_report_renders_without_errors(report_page):
    page, rep, errors = report_page
    total = len(rep.issues)
    assert page.locator(".issue").count() == total
    assert page.locator("#shown").inner_text() == f"({total} из {total})"
    assert page.locator("#files tbody tr").count() == 3
    assert f"{rep.score}/100" in page.locator("#score-card").inner_text()
    assert errors == []


def test_filters(report_page):
    page, rep, errors = report_page
    total = len(rep.issues)
    errors_n = rep.counts()["error"]
    page.uncheck("input.sev[value=error]")
    assert page.locator(".issue").count() == total - errors_n
    page.click("#reset")
    page.select_option("#f-rule", "color-contrast")
    assert page.locator(".issue").count() == rep.by_rule()["color-contrast"]
    assert all(r == "color-contrast" for r in page.locator(".issue").evaluate_all("els => els.map(e => e.dataset.rule)"))
    page.click("#reset")
    page.fill("#f-q", "marquee")
    assert page.locator(".issue").count() == 1
    page.fill("#f-q", "ничего-такого-нет")
    assert "Ничего не найдено" in page.locator("#list").inner_text()
    assert errors == []


def test_file_link_and_rule_link_filter(report_page):
    page, rep, _ = report_page
    page.click('#files a[data-file$="menu.html"]')
    menu_n = sum(1 for i in rep.issues if i.path.endswith("menu.html"))
    assert page.locator(".issue").count() == menu_n
    page.click("#reset")
    page.click('#rules a:text("form-label")')
    assert page.locator("#f-rule").input_value() == "form-label"


def test_help_and_theme_toggle(report_page):
    page, _, errors = report_page
    first = page.locator(".issue").first
    first.locator("summary").click()
    assert first.locator(".help").is_visible()
    page.click("#theme")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    assert page.get_attribute("#theme", "aria-pressed") == "true"
    page.click("#theme")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    assert errors == []


def test_report_passes_its_own_check(tmp_path):
    """Отчёт о доступности сам должен быть доступным."""
    from a11y_lens.checker import check_source
    rep = check_paths([str(write_demo(tmp_path / "d")["before"])])
    res = check_source(render(rep, "html"), "report.html")
    assert res.issues == []
