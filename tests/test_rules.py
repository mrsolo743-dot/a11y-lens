"""Каждое правило: случай, где оно срабатывает, и случай, где молчит."""
import pytest

from a11y_lens.rules import RULES
from tests.conftest import page, rules_of

CASES = [
    # (правило, плохой HTML, хороший HTML)
    ("html-lang-missing",
     "<html><head><title>t</title></head><body><main><h1>x</h1></main></body></html>",
     page("")),
    ("html-lang-invalid", page("", lang="russian"), page("", lang="en-US")),
    ("document-title", page("", head=""), page("")),
    ("meta-viewport-zoom",
     page("", head='<title>t</title><meta name="viewport" content="width=device-width, maximum-scale=1.5">'),
     page("", head='<title>t</title><meta name="viewport" content="width=device-width, initial-scale=1">')),
    ("meta-refresh",
     page("", head='<title>t</title><meta http-equiv="refresh" content="5; url=/x">'),
     page("", head='<title>t</title><meta http-equiv="refresh" content="0; url=/x">')),
    ("img-alt-missing", page('<img src="a.png">'), page('<img src="a.png" alt="">')),
    ("img-alt-redundant", page('<img src="a.png" alt="photo">'), page('<img src="a.png" alt="Команда на митапе">')),
    ("input-image-alt", page('<input type="image" src="go.png">'), page('<input type="image" src="go.png" alt="Найти">')),
    ("area-alt-missing", page('<map name=m><area href="/a"></map>'), page('<map name=m><area href="/a" alt="Север"></map>')),
    ("svg-img-name", page('<svg role="img"></svg>'), page('<svg role="img"><title>График продаж</title></svg>')),
    ("media-autoplay", page('<audio src=a.mp3 autoplay></audio>'), page('<audio src=a.mp3 autoplay muted></audio>')),
    ("video-captions", page('<video src=v.mp4 controls></video>'),
     page('<video src=v.mp4 controls><track kind="captions" src="v.vtt"></video>')),
    ("form-label", page('<input type="text" placeholder="Имя">'),
     page('<label for="n">Имя</label><input type="text" id="n">')),
    ("label-for-missing", page('<label for="zz">Имя</label><input aria-label="Имя">'),
     page('<label for="n">Имя</label><input id="n">')),
    ("fieldset-legend",
     page('<label><input type=radio name=a> Да</label><label><input type=radio name=a> Нет</label>'),
     page('<fieldset><legend>Согласны?</legend><label><input type=radio name=a> Да</label>'
          '<label><input type=radio name=a> Нет</label></fieldset>')),
    ("autocomplete-invalid", page('<label>Имя <input autocomplete="fullname"></label>'),
     page('<label>Имя <input autocomplete="shipping given-name"></label>')),
    ("link-name", page('<a href="/x"><img src="i.png" alt=""></a>'), page('<a href="/x"><img src="i.png" alt="Профиль"></a>')),
    ("link-generic", page('<a href="/x">Подробнее…</a>'), page('<a href="/x">Подробнее о тарифах</a>')),
    ("link-href-js", page('<a href="javascript:void(0)">Открыть</a>'), page('<a href="/open">Открыть</a>')),
    ("button-name", page('<button><i class="icon"></i></button>'), page('<button aria-label="Закрыть"><i></i></button>')),
    ("click-non-interactive", page('<div onclick="go()">Открыть</div>'),
     page('<div role="button" tabindex="0" onclick="go()">Открыть</div>')),
    ("heading-order", page('<h3>Раздел</h3>'), page('<h2>Раздел</h2><h3>Подраздел</h3><h2>Ещё</h2>')),
    ("heading-empty", page('<h2> </h2>'), page('<h2><img src=a alt="Новости"></h2>')),
    ("page-h1", "<html lang=ru><head><title>t</title></head><body><main><h2>x</h2></main></body></html>", page("")),
    ("landmark-main", "<html lang=ru><head><title>t</title></head><body><h1>x</h1></body></html>", page("")),
    ("bypass-blocks",
     "<html lang=ru><head><title>t</title></head><body><nav><a href=/a>A</a></nav><main><h1>x</h1></main></body></html>",
     "<html lang=ru><head><title>t</title></head><body><a href=#m>К содержимому</a><nav><a href=/a>A</a></nav>"
     "<main id=m><h1>x</h1></main></body></html>"),
    ("table-headers", page('<table><tr><td>a</td></tr><tr><td>1</td></tr></table>'),
     page('<table><tr><th>a</th></tr><tr><td>1</td></tr></table>')),
    ("list-structure", page('<ul><li>a</li><p>b</p></ul>'), page('<ul><li>a</li><li>b</li></ul>')),
    ("iframe-title", page('<iframe src="/m"></iframe>'), page('<iframe src="/m" title="Карта"></iframe>')),
    ("deprecated-element", page('<marquee>Скидки</marquee>'), page('<p>Скидки</p>')),
    ("duplicate-id", page('<p id="a">1</p><p id="a">2</p>'), page('<p id="a">1</p><p id="b">2</p>')),
    ("aria-valid-role", page('<div role="buton">x</div>'), page('<div role="note">x</div>')),
    ("aria-idref", page('<p aria-describedby="nope">x</p>'), page('<p aria-describedby="d">x</p><p id="d">d</p>')),
    ("aria-hidden-focusable", page('<div aria-hidden="true"><button>x</button></div>'),
     page('<div aria-hidden="true"><button tabindex="-1">x</button></div>')),
    ("tabindex-positive", page('<p tabindex="2">x</p>'), page('<p tabindex="0">x</p>')),
    ("color-contrast", page('<p style="color:#999">серый текст</p>'), page('<p style="color:#555">тёмный текст</p>')),
]


def test_every_rule_has_a_case():
    assert {c[0] for c in CASES} == set(RULES)


@pytest.mark.parametrize("rule,bad,good", CASES, ids=[c[0] for c in CASES])
def test_rule_fires_and_stays_silent(rule, bad, good):
    assert rule in rules_of(bad), f"{rule} не сработало"
    assert rule not in rules_of(good), f"{rule} сработало на корректной разметке"


def test_good_page_has_no_issues():
    assert rules_of(page("<p>Привет</p>")) == []


def test_contrast_large_text_threshold():
    # #949494 на белом ≈ 3.03:1 — мало для обычного, хватает для крупного
    assert "color-contrast" in rules_of(page('<p style="color:#949494">t</p>'))
    assert "color-contrast" not in rules_of(page('<p style="color:#949494;font-size:24px">t</p>'))
    assert "color-contrast" not in rules_of(page('<p style="color:#949494;font-size:19px;font-weight:bold">t</p>'))


def test_contrast_aaa_level():
    html = page('<p style="color:#666">t</p>')  # 5.74:1
    assert "color-contrast" not in rules_of(html)
    assert "color-contrast" in rules_of(html, level="AAA")


def test_contrast_skips_hidden_and_image_backgrounds():
    assert "color-contrast" not in rules_of(page('<p style="color:#eee;display:none">t</p>'))
    assert "color-contrast" not in rules_of(page('<div style="background-image:url(a.jpg)"><p style="color:#eee">t</p></div>'))


def test_contrast_from_style_block_and_dark_bg():
    html = page('<p class="x">t</p>', head='<title>t</title><style>body{background:#222} .x{color:#444}</style>')
    assert "color-contrast" in rules_of(html)


def test_label_wrapping_and_aria():
    assert "form-label" not in rules_of(page('<label>Имя <input></label>'))
    assert "form-label" not in rules_of(page('<input aria-label="Поиск">'))
    assert "form-label" not in rules_of(page('<span id=l>Поиск</span><input aria-labelledby="l">'))
    assert "form-label" not in rules_of(page('<input type="hidden"><input type="submit">'))
    assert "form-label" in rules_of(page('<select><option>1</option></select>'))


def test_presentational_images_ok():
    assert "img-alt-missing" not in rules_of(page('<img src=a role="presentation">'))


def test_button_role_and_input_button():
    assert "button-name" in rules_of(page('<input type="button">'))
    assert "button-name" not in rules_of(page('<input type="button" value="OK">'))
    assert "button-name" in rules_of(page('<span role="button" tabindex="0"></span>'))


def test_ignore_comment_suppresses():
    html = page('<!-- a11y-ignore: img-alt-missing --><img src="a.png"><img src="b.png">')
    assert rules_of(html).count("img-alt-missing") == 1
    html2 = page('<img src="a.png">', head='<title>t</title><!-- a11y-ignore-file -->')
    assert rules_of(html2) == []


def test_severity_override_and_disable():
    from a11y_lens.checker import Config, check_source
    res = check_source(page('<img src="a.png">'), "t.html",
                       Config(severity={"img-alt-missing": "info"}, disable=["tabindex-positive"]))
    assert [i.severity for i in res.issues] == ["info"]
    res = check_source(page('<img src="a.png">'), "t.html", Config(disable=["img-alt-missing"]))
    assert res.issues == []


def test_only_rules():
    assert rules_of(page('<img src=a><h3>x</h3>'), only=["heading-order"]) == ["heading-order"]


def test_fragment_does_not_require_document_rules():
    assert rules_of('<p>фрагмент</p>') == []


def test_issue_has_snippet_and_position():
    from a11y_lens.checker import check_source
    res = check_source("<html lang=ru><head><title>t</title></head><body><main><h1>x</h1>\n<img src=a.png>\n</main></body></html>")
    issue = res.issues[0]
    assert issue.line == 2 and issue.col == 1 and issue.snippet == "<img src=a.png>" and issue.wcag == "1.1.1"
