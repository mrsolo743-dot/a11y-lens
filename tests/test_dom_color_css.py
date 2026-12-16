import pytest

from a11y_lens.color import contrast_ratio, parse_color, to_hex
from a11y_lens.css import StyleResolver, parse_selector, parse_stylesheet, resolve_vars
from a11y_lens.dom import parse_html


# ---------------------------------------------------------------- DOM

def test_positions_and_tree():
    doc = parse_html("<div>\n  <p id=a>x</p>\n  <img src=i.png>\n</div>")
    p = doc.first("p")
    assert (p.line, p.col) == (2, 3)
    assert p.parent.tag == "div"
    img = doc.first("img")
    assert img.children == [] and img.parent.tag == "div"


def test_auto_close_paragraph_and_li():
    doc = parse_html("<ul><li>a<li>b</ul><p>one<p>two<div>x</div>")
    lis = doc.find_all("li")
    assert [li.parent.tag for li in lis] == ["ul", "ul"]
    ps = doc.find_all("p")
    assert all(p.parent.tag == "#document" for p in ps)
    assert doc.first("div").parent.tag == "#document"


def test_stray_end_tag_ignored():
    doc = parse_html("<div><span>a</b></span></div>")
    assert doc.first("span").parent.tag == "div"


def test_text_skips_script_and_style():
    doc = parse_html("<div>Hi <script>var x</script><style>a{}</style><b>there</b></div>")
    assert doc.first("div").text() == "Hi there"
    assert doc.styles == ["a{}"]


def test_ignore_directives():
    doc = parse_html("<!-- a11y-ignore-file: page-h1 --><!-- a11y-ignore: img-alt-missing, link-name --><img src=x><img src=y>")
    imgs = doc.find_all("img")
    assert imgs[0].is_ignored("img-alt-missing") and imgs[0].is_ignored("link-name")
    assert not imgs[1].is_ignored("img-alt-missing")
    assert doc.file_ignore == {"page-h1"}


def test_ignore_all_applies_to_descendants():
    doc = parse_html("<!-- a11y-ignore --><div><img src=x></div>")
    assert doc.first("img").is_ignored("anything")


def test_describe():
    doc = parse_html('<a id="x" class="btn big extra">t</a>')
    assert doc.first("a").describe() == "a#x.btn.big"


# ---------------------------------------------------------------- цвета

@pytest.mark.parametrize("value,expected", [
    ("#fff", "#ffffff"), ("#ABCDEF", "#abcdef"), ("red", "#ff0000"),
    ("rgb(10, 20, 30)", "#0a141e"), ("rgb(10 20 30 / 50%)", "#0a141e"),
    ("rgba(100%, 0%, 0%, 0.5)", "#ff0000"), ("hsl(0, 100%, 50%)", "#ff0000"),
    ("hsl(120deg 100% 25%)", "#008000"),
])
def test_parse_color(value, expected):
    assert to_hex(parse_color(value)) == expected


def test_parse_color_alpha_and_invalid():
    assert parse_color("#0000ff80")[3] == pytest.approx(128 / 255)
    assert parse_color("transparent")[3] == 0
    assert parse_color("notacolor") is None
    assert parse_color("rgb(1,2)") is None
    assert parse_color("") is None


def test_contrast_known_values():
    black, white = parse_color("#000"), parse_color("#fff")
    assert contrast_ratio(black, white) == pytest.approx(21.0)
    assert contrast_ratio(white, white) == pytest.approx(1.0)
    assert contrast_ratio(parse_color("#767676"), white) == pytest.approx(4.54, abs=0.01)


def test_contrast_with_alpha_foreground():
    half = parse_color("rgba(0,0,0,0.5)")
    ratio = contrast_ratio(half, parse_color("#fff"))
    assert 3.5 < ratio < 4.5


# ---------------------------------------------------------------- CSS

def test_selector_specificity_and_match():
    sel = parse_selector("nav > ul li.item#x[data-a=b]")
    assert sel.specificity == (1, 2, 3)
    doc = parse_html('<nav><ul><li class="item" id="x" data-a="b">t</li></ul></nav>')
    assert sel.matches(doc.first("li"))
    assert not parse_selector("nav > li").matches(doc.first("li"))
    assert parse_selector("nav li").matches(doc.first("li"))


def test_pseudo_class_selectors_skipped_but_root_supported():
    assert parse_selector("a:hover") is None
    assert parse_selector(":root") is not None


def test_stylesheet_media_and_comments():
    rules = parse_stylesheet("/* c */ @import url(x.css); p{color:red} @media (min-width:1px){ .a{color:blue} } @font-face{font-family:x}")
    sels = [r.selector.parts[-1][1] for r in rules]
    assert [s.tag for s in sels] == ["p", None]


def test_cascade_order_important_inline():
    doc = parse_html('<style>p{color:red} .x{color:green} p{color:blue !important}</style>'
                     '<p class="x" style="color:black">t</p>')
    comp = StyleResolver(doc.styles).compute(doc.first("p"))
    assert to_hex(comp.color) == "#0000ff"


def test_inline_important_beats_sheet_important():
    doc = parse_html('<style>p{color:blue !important}</style><p style="color:red !important">t</p>')
    assert to_hex(StyleResolver(doc.styles).compute(doc.first("p")).color) == "#ff0000"


def test_inheritance_background_and_font():
    doc = parse_html('<style>div{background:#000 ;color:#fff;font-size:20px} span{font-size:1.5em}</style>'
                     '<div><p><span>x</span></p></div>')
    comp = StyleResolver(doc.styles).compute(doc.first("span"))
    assert to_hex(comp.background) == "#000000"
    assert to_hex(comp.color) == "#ffffff"
    assert comp.font_size == pytest.approx(30)


def test_background_image_makes_bg_unknown():
    doc = parse_html('<div style="background:url(a.png) #fff"><p>x</p></div>')
    assert StyleResolver([]).compute(doc.first("p")).background is None


def test_semi_transparent_bg_blends():
    doc = parse_html('<div style="background:#000"><p style="background:rgba(255,255,255,.5)">x</p></div>')
    assert to_hex(StyleResolver([]).compute(doc.first("p")).background) == "#808080"


def test_heading_defaults_and_bold():
    doc = parse_html('<h2>x</h2><p style="font-weight:700;font-size:14pt">y</p>')
    r = StyleResolver([])
    h2 = r.compute(doc.first("h2"))
    assert h2.font_size == 24 and h2.bold
    p = r.compute(doc.first("p"))
    assert p.bold and p.font_size == pytest.approx(18.67, abs=0.01)


def test_hidden_detection():
    doc = parse_html('<style>.h{display:none}</style><div class="h"><p>x</p></div><div hidden><b>y</b></div>')
    r = StyleResolver(doc.styles)
    assert r.compute(doc.first("p")).hidden
    assert r.compute(doc.first("b")).hidden


def test_css_variables():
    doc = parse_html('<style>:root{--fg:#123456;--bg:var(--base);--base:#fff} p{color:var(--fg);'
                     'background:var(--bg)} b{color:var(--missing, red)}</style><html><body><p>x<b>y</b></p></body></html>')
    r = StyleResolver(doc.styles)
    assert to_hex(r.compute(doc.first("p")).color) == "#123456"
    assert to_hex(r.compute(doc.first("p")).background) == "#ffffff"
    assert to_hex(r.compute(doc.first("b")).color) == "#ff0000"


def test_resolve_vars_cycle_is_bounded():
    # главное — функция завершается, а не уходит в бесконечную рекурсию
    assert isinstance(resolve_vars("var(--a)", {"--a": "var(--b)", "--b": "var(--a)"}), str)
