"""Правила проверки доступности.

Каждое правило — функция ``check(ctx)``, которая вызывает ``ctx.report(...)``.
Метаданные (уровень, критерий WCAG, описание) лежат в :data:`RULES`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from .color import contrast_ratio, to_hex
from .css import StyleResolver
from .dom import Document, Element
from .model import Issue, RuleInfo

RULES: Dict[str, RuleInfo] = {}
CHECKS: Dict[str, Callable[["Context"], None]] = {}


def rule(id: str, severity: str, wcag: str, title: str, help: str):
    def deco(fn):
        RULES[id] = RuleInfo(id, severity, wcag, title, help)
        CHECKS[id] = fn
        return fn
    return deco


@dataclass
class Context:
    doc: Document
    styles: StyleResolver
    level: str = "AA"
    severity_override: Dict[str, str] = field(default_factory=dict)
    issues: List[Issue] = field(default_factory=list)
    _ids: Optional[Dict[str, List[Element]]] = None

    @property
    def ids(self) -> Dict[str, List[Element]]:
        if self._ids is None:
            self._ids = {}
            for el in self.doc.iter():
                if el.get("id"):
                    self._ids.setdefault(el.attrs["id"], []).append(el)
        return self._ids

    def report(self, rule_id: str, el: Optional[Element], message: str) -> None:
        if rule_id in self.doc.file_ignore or "*" in self.doc.file_ignore:
            return
        if el is not None and el.is_ignored(rule_id):
            return
        info = RULES[rule_id]
        line = el.line if el is not None else 1
        self.issues.append(Issue(
            rule=rule_id,
            severity=self.severity_override.get(rule_id, info.severity),
            message=message,
            path=self.doc.path,
            line=line,
            col=el.col if el is not None else 1,
            element=el.describe() if el is not None else "",
            snippet=self.doc.snippet(line) if el is not None else "",
            wcag=info.wcag,
        ))


# --------------------------------------------------------------------------
# Вспомогательные функции
# --------------------------------------------------------------------------

def norm(text: Optional[str]) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def accessible_name(el: Element, ctx: Context, _depth: int = 0) -> str:
    """Упрощённый расчёт доступного имени (accname 1.2)."""
    if _depth > 3:
        return ""
    ref = el.get("aria-labelledby")
    if ref:
        names = []
        for rid in ref.split():
            for target in ctx.ids.get(rid, [])[:1]:
                names.append(subtree_text(target, ctx, _depth + 1))
        if norm(" ".join(names)):
            return norm(" ".join(names))
    if norm(el.get("aria-label")):
        return norm(el.get("aria-label"))
    if el.tag in ("img", "area") or (el.tag == "input" and el.get("type", "").lower() == "image"):
        if norm(el.get("alt")):
            return norm(el.get("alt"))
    if el.tag == "input":
        t = el.get("type", "text").lower()
        if t in ("submit", "reset", "button"):
            if el.has("value"):
                return norm(el.get("value"))
            return {"submit": "Submit", "reset": "Reset"}.get(t, "")
    if el.tag in ("a", "button", "summary", "h1", "h2", "h3", "h4", "h5", "h6", "label",
                  "legend", "th", "td", "option", "caption"):
        txt = subtree_text(el, ctx, _depth + 1)
        if txt:
            return txt
    if norm(el.get("title")):
        return norm(el.get("title"))
    return ""


def subtree_text(el: Element, ctx: Context, depth: int = 0) -> str:
    parts: List[str] = []
    for c in el.children:
        if isinstance(c, str):
            parts.append(c)
        elif c.tag in ("script", "style") or c.get("aria-hidden") == "true" or c.has("hidden"):
            continue
        elif c.tag in ("img", "svg") or c.get("aria-label") or c.get("aria-labelledby"):
            if c.tag == "svg":
                title = next((t for t in c.find_all("title")), None)
                parts.append(c.get("aria-label") or (title.text() if title else ""))
            else:
                parts.append(accessible_name(c, ctx, depth + 1))
        else:
            parts.append(subtree_text(c, ctx, depth))
    return norm(" ".join(parts))


def is_focusable(el: Element) -> bool:
    if el.has("disabled"):
        return False
    ti = el.get("tabindex")
    if ti is not None:
        try:
            return int(ti) >= 0
        except ValueError:
            return False
    if el.tag == "a" and el.has("href"):
        return True
    if el.tag in ("button", "select", "textarea", "summary", "iframe"):
        return True
    if el.tag == "input" and el.get("type", "").lower() != "hidden":
        return True
    return el.get("contenteditable", "false").lower() in ("", "true")


def is_presentational(el: Element) -> bool:
    return el.get("role", "").lower() in ("presentation", "none")


# --------------------------------------------------------------------------
# Документ
# --------------------------------------------------------------------------

LANG_RE = re.compile(r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})*$")


@rule("html-lang-missing", "error", "3.1.1", "У <html> нет атрибута lang",
      "Экранный диктор выбирает голос и правила произношения по lang. Добавьте <html lang=\"ru\">.")
def _html_lang_missing(ctx: Context) -> None:
    html = ctx.doc.first("html")
    if html is None:
        if ctx.doc.first("body") is not None or ctx.doc.first("head") is not None:
            ctx.report("html-lang-missing", None, "Нет элемента <html> с атрибутом lang")
        return
    if not norm(html.get("lang")):
        ctx.report("html-lang-missing", html, "У <html> не указан язык страницы (lang)")


@rule("html-lang-invalid", "warning", "3.1.1", "Неверное значение lang",
      "Значение lang должно быть тегом BCP 47: ru, en, kk, en-US, sr-Latn.")
def _html_lang_invalid(ctx: Context) -> None:
    for el in ctx.doc.iter():
        lang = el.get("lang")
        if lang and norm(lang) and not LANG_RE.match(norm(lang)):
            ctx.report("html-lang-invalid", el, f"Некорректный код языка: lang=\"{lang}\"")


@rule("document-title", "error", "2.4.2", "Нет заголовка страницы <title>",
      "Заголовок вкладки — первое, что слышит пользователь диктора. Он должен быть непустым и описывать страницу.")
def _document_title(ctx: Context) -> None:
    if ctx.doc.first("html") is None and ctx.doc.first("head") is None:
        return  # фрагмент, а не документ
    title = ctx.doc.first("title")
    if title is None:
        ctx.report("document-title", ctx.doc.first("head") or ctx.doc.first("html"), "На странице нет <title>")
    elif not norm(title.text()):
        ctx.report("document-title", title, "Пустой <title>")


@rule("meta-viewport-zoom", "error", "1.4.4", "Запрет масштабирования страницы",
      "user-scalable=no и maximum-scale < 2 мешают людям со слабым зрением увеличить текст.")
def _meta_viewport(ctx: Context) -> None:
    for el in ctx.doc.find_all("meta"):
        if el.get("name", "").lower() != "viewport":
            continue
        content = el.get("content", "").lower().replace(" ", "")
        params = dict(p.split("=", 1) for p in re.split(r"[,;]", content) if "=" in p)
        if params.get("user-scalable") in ("no", "0"):
            ctx.report("meta-viewport-zoom", el, "viewport запрещает масштабирование (user-scalable=no)")
            continue
        try:
            if "maximum-scale" in params and float(params["maximum-scale"]) < 2:
                ctx.report("meta-viewport-zoom", el,
                           f"maximum-scale={params['maximum-scale']} не даёт увеличить страницу хотя бы в 2 раза")
        except ValueError:
            pass


@rule("meta-refresh", "error", "2.2.1", "Автоматическое обновление/переход по таймеру",
      "<meta http-equiv=refresh> с задержкой перезагружает страницу без согласия пользователя. Используйте серверный редирект.")
def _meta_refresh(ctx: Context) -> None:
    for el in ctx.doc.find_all("meta"):
        if el.get("http-equiv", "").lower() != "refresh":
            continue
        m = re.match(r"\s*(\d+)", el.get("content", ""))
        if m and int(m.group(1)) > 0:
            ctx.report("meta-refresh", el, f"Страница обновляется/переходит через {m.group(1)} с")


# --------------------------------------------------------------------------
# Изображения и медиа
# --------------------------------------------------------------------------

REDUNDANT_ALT = {"image", "img", "picture", "photo", "graphic", "icon", "logo", "pic",
                 "картинка", "изображение", "фото", "фотография", "иконка", "рисунок", "логотип",
                 "сурет", "untitled", "spacer", "*"}
FILENAME_RE = re.compile(r"^[\w\-. ]+\.(png|jpe?g|gif|svg|webp|avif|bmp)$", re.I)


@rule("img-alt-missing", "error", "1.1.1", "У изображения нет alt",
      "Добавьте alt с описанием смысла картинки, а для декоративной — пустой alt=\"\".")
def _img_alt(ctx: Context) -> None:
    for el in ctx.doc.find_all("img"):
        if el.has("alt") or el.get("aria-label") or el.get("aria-labelledby"):
            continue
        if is_presentational(el) or el.get("aria-hidden") == "true":
            continue
        src = el.get("src", "")
        ctx.report("img-alt-missing", el, f"<img src=\"{src[:60]}\"> без атрибута alt")


@rule("img-alt-redundant", "warning", "1.1.1", "Бессмысленный alt",
      "alt вроде «картинка», «photo» или имени файла ничего не сообщает. Опишите, что изображено и зачем.")
def _img_alt_redundant(ctx: Context) -> None:
    for el in ctx.doc.find_all("img"):
        alt = norm(el.get("alt"))
        if not alt:
            continue
        if alt.lower() in REDUNDANT_ALT or FILENAME_RE.match(alt):
            ctx.report("img-alt-redundant", el, f"alt=\"{alt}\" не описывает изображение")


@rule("input-image-alt", "error", "1.1.1", "Кнопка-картинка без alt",
      "<input type=image> — это кнопка; alt становится её именем.")
def _input_image(ctx: Context) -> None:
    for el in ctx.doc.find_all("input"):
        if el.get("type", "").lower() == "image" and not accessible_name(el, ctx):
            ctx.report("input-image-alt", el, "<input type=\"image\"> без alt — у кнопки нет имени")


@rule("area-alt-missing", "error", "1.1.1", "Область карты без alt",
      "Каждой <area href> нужен alt — это текст ссылки.")
def _area(ctx: Context) -> None:
    for el in ctx.doc.find_all("area"):
        if el.has("href") and not accessible_name(el, ctx):
            ctx.report("area-alt-missing", el, "<area> со ссылкой без alt")


@rule("svg-img-name", "warning", "1.1.1", "SVG с role=img без имени",
      "Если SVG передаёт смысл, дайте ему <title> или aria-label; декоративный SVG пометьте aria-hidden=\"true\".")
def _svg(ctx: Context) -> None:
    for el in ctx.doc.find_all("svg"):
        if el.get("role", "").lower() != "img":
            continue
        has_title = any(c.tag == "title" and norm(c.text()) for c in el.children if not isinstance(c, str))
        if not (has_title or accessible_name(el, ctx)):
            ctx.report("svg-img-name", el, "<svg role=\"img\"> без <title> и aria-label")


@rule("media-autoplay", "warning", "1.4.2", "Автовоспроизведение со звуком",
      "Звук, который включается сам, мешает диктору. Добавьте muted или уберите autoplay.")
def _autoplay(ctx: Context) -> None:
    for el in ctx.doc.find_all("video", "audio"):
        if el.has("autoplay") and not el.has("muted"):
            ctx.report("media-autoplay", el, f"<{el.tag} autoplay> без muted")


@rule("video-captions", "warning", "1.2.2", "Видео без субтитров",
      "Добавьте <track kind=\"captions\" src=\"...vtt\" srclang=\"ru\"> для глухих и слабослышащих.")
def _captions(ctx: Context) -> None:
    for el in ctx.doc.find_all("video"):
        if el.has("muted") and el.has("autoplay") and not el.has("controls"):
            continue  # фоновое видео без звука
        tracks = [t for t in el.find_all("track") if t.get("kind", "subtitles").lower() in ("captions", "subtitles")]
        if not tracks:
            ctx.report("video-captions", el, "<video> без дорожки субтитров <track kind=\"captions\">")


# --------------------------------------------------------------------------
# Формы
# --------------------------------------------------------------------------

LABELLESS_INPUTS = {"hidden", "submit", "reset", "button", "image"}


def _has_label(el: Element, ctx: Context) -> bool:
    if accessible_name(el, ctx):
        return True
    if el.has_ancestor("label"):
        lab = next(a for a in el.ancestors() if a.tag == "label")
        if norm(subtree_text(lab, ctx)):
            return True
    eid = el.get("id")
    if eid:
        for lab in ctx.doc.find_all("label"):
            if lab.get("for") == eid and norm(subtree_text(lab, ctx)):
                return True
    return False


@rule("form-label", "error", "1.3.1", "Поле формы без подписи",
      "Свяжите поле с <label for=\"id\">, оберните в <label> или дайте aria-label. placeholder не заменяет подпись.")
def _form_label(ctx: Context) -> None:
    for el in ctx.doc.find_all("input", "select", "textarea"):
        if el.tag == "input" and el.get("type", "text").lower() in LABELLESS_INPUTS:
            continue
        if el.get("aria-hidden") == "true" or el.has("hidden"):
            continue
        if _has_label(el, ctx):
            continue
        hint = " (есть только placeholder)" if el.get("placeholder") else ""
        kind = el.tag if el.tag != "input" else f"input type=\"{el.get('type', 'text')}\""
        ctx.report("form-label", el, f"<{kind}> без связанной подписи{hint}")


@rule("label-for-missing", "error", "1.3.1", "label for ссылается на несуществующее поле",
      "Атрибут for должен совпадать с id поля формы.")
def _label_for(ctx: Context) -> None:
    for lab in ctx.doc.find_all("label"):
        target = lab.get("for")
        if target and target not in ctx.ids:
            ctx.report("label-for-missing", lab, f"<label for=\"{target}\">: элемента с таким id нет")


@rule("fieldset-legend", "warning", "1.3.1", "Группа радиокнопок без fieldset/legend",
      "Сгруппируйте радиокнопки одного name в <fieldset> с <legend> — иначе непонятно, к какому вопросу они относятся.")
def _radio_group(ctx: Context) -> None:
    groups: Dict[str, List[Element]] = {}
    for el in ctx.doc.find_all("input"):
        if el.get("type", "").lower() == "radio" and el.get("name"):
            groups.setdefault(el.attrs["name"], []).append(el)
    for name, items in groups.items():
        if len(items) < 2:
            continue
        first = items[0]
        grouped = False
        for anc in first.ancestors():
            if anc.tag == "fieldset" and any(c.tag == "legend" for c in anc.children if not isinstance(c, str)):
                grouped = True
                break
            if anc.get("role", "").lower() in ("radiogroup", "group") and accessible_name(anc, ctx):
                grouped = True
                break
        if not grouped:
            ctx.report("fieldset-legend", first, f"Радиокнопки name=\"{name}\" ({len(items)} шт.) не сгруппированы")


@rule("autocomplete-invalid", "warning", "1.3.5", "Неизвестное значение autocomplete",
      "Используйте стандартные токены (name, email, tel, street-address, cc-number…) — это помогает автозаполнению.")
def _autocomplete(ctx: Context) -> None:
    tokens = {
        "on", "off", "name", "honorific-prefix", "given-name", "additional-name", "family-name",
        "honorific-suffix", "nickname", "email", "username", "new-password", "current-password",
        "one-time-code", "organization-title", "organization", "street-address", "address-line1",
        "address-line2", "address-line3", "address-level4", "address-level3", "address-level2",
        "address-level1", "country", "country-name", "postal-code", "cc-name", "cc-given-name",
        "cc-additional-name", "cc-family-name", "cc-number", "cc-exp", "cc-exp-month",
        "cc-exp-year", "cc-csc", "cc-type", "transaction-currency", "transaction-amount",
        "language", "bday", "bday-day", "bday-month", "bday-year", "sex", "url", "photo", "tel",
        "tel-country-code", "tel-national", "tel-area-code", "tel-local", "tel-extension", "impp",
        "home", "work", "mobile", "fax", "pager", "shipping", "billing", "webauthn",
    }
    for el in ctx.doc.find_all("input", "select", "textarea"):
        val = norm(el.get("autocomplete")).lower()
        if not val:
            continue
        bad = [t for t in val.split() if t not in tokens and not t.startswith("section-")]
        if bad:
            ctx.report("autocomplete-invalid", el, f"autocomplete=\"{val}\": неизвестный токен {bad[0]!r}")


# --------------------------------------------------------------------------
# Ссылки и кнопки
# --------------------------------------------------------------------------

GENERIC_LINK = {
    "click here", "here", "read more", "more", "learn more", "link", "this", "details",
    "нажмите здесь", "здесь", "тут", "подробнее", "читать далее", "далее", "ссылка", "по ссылке",
    "узнать больше", "ещё", "еще", "сюда", "толығырақ", "осында",
}


@rule("link-name", "error", "2.4.4", "Ссылка без текста",
      "Дайте ссылке видимый текст, alt у картинки внутри или aria-label.")
def _link_name(ctx: Context) -> None:
    for el in ctx.doc.find_all("a"):
        if not el.has("href") or el.get("aria-hidden") == "true":
            continue
        if not accessible_name(el, ctx):
            ctx.report("link-name", el, f"Ссылка href=\"{el.get('href', '')[:60]}\" не имеет доступного имени")


@rule("link-generic", "warning", "2.4.4", "Неинформативный текст ссылки",
      "«Подробнее» и «нажмите здесь» непонятны вне контекста (диктор читает список ссылок). Опишите цель: «Тарифы для бизнеса».")
def _link_generic(ctx: Context) -> None:
    for el in ctx.doc.find_all("a"):
        if not el.has("href"):
            continue
        name = accessible_name(el, ctx).lower().strip(" .…!→»>")
        if name in GENERIC_LINK:
            ctx.report("link-generic", el, f"Текст ссылки «{accessible_name(el, ctx)}» не говорит, куда она ведёт")


@rule("link-href-js", "warning", "", "Ссылка без настоящего адреса",
      "<a href=\"#\"> или javascript: с обработчиком клика — это кнопка. Используйте <button>.")
def _link_js(ctx: Context) -> None:
    for el in ctx.doc.find_all("a"):
        href = norm(el.get("href")).lower()
        if href in ("#", "javascript:void(0)", "javascript:void(0);", "javascript:;") or (
                href.startswith("javascript:") and el.get("role") != "button"):
            ctx.report("link-href-js", el, f"href=\"{el.get('href')}\" — вероятно, это должна быть кнопка")


@rule("button-name", "error", "4.1.2", "Кнопка без имени",
      "Кнопке-иконке нужен aria-label или скрытый текст, иначе диктор скажет просто «кнопка».")
def _button_name(ctx: Context) -> None:
    for el in ctx.doc.iter():
        is_button = el.tag == "button" or el.get("role", "").lower() == "button" or (
            el.tag == "input" and el.get("type", "").lower() == "button")
        if not is_button or el.get("aria-hidden") == "true":
            continue
        name = accessible_name(el, ctx) or subtree_text(el, ctx)
        if not name:
            ctx.report("button-name", el, f"<{el.describe()}> без текста и aria-label")


@rule("click-non-interactive", "warning", "2.1.1", "onclick на неинтерактивном элементе",
      "<div onclick> недоступен с клавиатуры. Используйте <button> или добавьте role, tabindex=\"0\" и обработку Enter/Space.")
def _click_div(ctx: Context) -> None:
    for el in ctx.doc.iter():
        if not el.has("onclick") or el.tag in ("a", "button", "input", "select", "textarea", "summary",
                                               "option", "label", "body", "html"):
            continue
        if el.get("role") and el.has("tabindex"):
            continue
        ctx.report("click-non-interactive", el, f"<{el.describe()}> с onclick недоступен с клавиатуры")


# --------------------------------------------------------------------------
# Структура
# --------------------------------------------------------------------------

HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")


def _heading_level(el: Element) -> Optional[int]:
    if el.tag in HEADINGS:
        return int(el.tag[1])
    if el.get("role", "").lower() == "heading":
        try:
            return int(el.get("aria-level", "2"))
        except ValueError:
            return 2
    return None


@rule("heading-order", "warning", "1.3.1", "Пропуск уровня заголовка",
      "Уровни заголовков не должны перепрыгивать (h2 → h4): по ним строится оглавление для диктора.")
def _heading_order(ctx: Context) -> None:
    prev = 0
    for el in ctx.doc.iter():
        lvl = _heading_level(el)
        if lvl is None:
            continue
        if prev and lvl > prev + 1:
            ctx.report("heading-order", el, f"После h{prev} сразу идёт h{lvl}")
        prev = lvl


@rule("heading-empty", "error", "2.4.6", "Пустой заголовок",
      "Пустой заголовок попадает в навигацию диктора, но ничего не сообщает.")
def _heading_empty(ctx: Context) -> None:
    for el in ctx.doc.iter():
        if _heading_level(el) is None:
            continue
        if not (accessible_name(el, ctx) or subtree_text(el, ctx)):
            ctx.report("heading-empty", el, f"<{el.tag}> без текста")


@rule("page-h1", "warning", "", "Нет заголовка первого уровня",
      "У страницы должен быть ровно один h1 — главный заголовок содержимого.")
def _page_h1(ctx: Context) -> None:
    if ctx.doc.first("body") is None:
        return
    h1 = [e for e in ctx.doc.iter() if _heading_level(e) == 1]
    if not h1:
        ctx.report("page-h1", ctx.doc.first("body"), "На странице нет h1")
    elif len(h1) > 1:
        ctx.report("page-h1", h1[1], f"На странице {len(h1)} заголовка h1 — оставьте один")


@rule("landmark-main", "warning", "1.3.1", "Нет основной области <main>",
      "Оберните основное содержимое в <main>: пользователи диктора переходят к нему одной клавишей.")
def _landmark_main(ctx: Context) -> None:
    body = ctx.doc.first("body")
    if body is None:
        return
    mains = [e for e in ctx.doc.iter() if e.tag == "main" or e.get("role", "").lower() == "main"]
    if not mains:
        ctx.report("landmark-main", body, "На странице нет <main> (или role=\"main\")")
    elif len([m for m in mains if not m.has("hidden")]) > 1:
        ctx.report("landmark-main", mains[1], f"Найдено {len(mains)} элементов main — должен быть один видимый")


@rule("bypass-blocks", "info", "2.4.1", "Нет ссылки «Перейти к содержимому»",
      "Если перед контентом есть навигация, добавьте первой ссылкой <a href=\"#main\">Перейти к содержимому</a>.")
def _skip_link(ctx: Context) -> None:
    body = ctx.doc.first("body")
    if body is None or not body.find_all("nav"):
        return
    first_link = next((e for e in body.iter() if e.tag == "a" and e.has("href")), None)
    if first_link is None:
        return
    href = first_link.get("href", "")
    if not (href.startswith("#") and len(href) > 1 and href[1:] in ctx.ids):
        ctx.report("bypass-blocks", first_link, "Первая ссылка страницы не ведёт к основному содержимому")


@rule("table-headers", "warning", "1.3.1", "Таблица данных без заголовков",
      "Отметьте заголовки столбцов/строк через <th> (и scope), чтобы диктор озвучивал их при переходе по ячейкам.")
def _tables(ctx: Context) -> None:
    for el in ctx.doc.find_all("table"):
        if is_presentational(el):
            continue
        rows = [r for r in el.find_all("tr") if next((a for a in r.ancestors() if a.tag == "table"), None) is el]
        if len(rows) < 2:
            continue
        if not any(c.tag == "th" for r in rows for c in r.children if not isinstance(c, str)):
            ctx.report("table-headers", el, f"Таблица из {len(rows)} строк без единого <th>")


@rule("list-structure", "error", "1.3.1", "Неверная структура списка",
      "Внутри <ul>/<ol> допустимы только <li> (и script/template).")
def _lists(ctx: Context) -> None:
    for el in ctx.doc.find_all("ul", "ol"):
        if el.get("role"):
            continue
        for c in el.children:
            if isinstance(c, str):
                continue
            if c.tag not in ("li", "script", "template"):
                ctx.report("list-structure", c, f"<{c.tag}> напрямую внутри <{el.tag}>")


@rule("iframe-title", "error", "4.1.2", "iframe без title",
      "Дайте iframe атрибут title, описывающий содержимое: «Карта проезда», «Видео: обзор продукта».")
def _iframe(ctx: Context) -> None:
    for el in ctx.doc.find_all("iframe", "frame"):
        if el.get("aria-hidden") == "true" or is_presentational(el):
            continue
        if not (norm(el.get("title")) or accessible_name(el, ctx)):
            ctx.report("iframe-title", el, f"<{el.tag} src=\"{el.get('src', '')[:60]}\"> без title")


@rule("deprecated-element", "warning", "2.2.2", "Устаревший мигающий/бегущий элемент",
      "<marquee> и <blink> движутся без возможности остановить. Уберите их.")
def _deprecated(ctx: Context) -> None:
    for el in ctx.doc.find_all("marquee", "blink"):
        ctx.report("deprecated-element", el, f"Устаревший элемент <{el.tag}>")


# --------------------------------------------------------------------------
# ARIA и фокус
# --------------------------------------------------------------------------

VALID_ROLES = set("""
alert alertdialog application article banner blockquote button caption cell checkbox code
columnheader combobox complementary contentinfo definition deletion dialog directory document
emphasis feed figure form generic grid gridcell group heading img insertion link list listbox
listitem log main marquee math menu menubar menuitem menuitemcheckbox menuitemradio meter
navigation none note option paragraph presentation progressbar radio radiogroup region row
rowgroup rowheader scrollbar search searchbox separator slider spinbutton status strong
subscript superscript switch tab table tablist tabpanel term textbox time timer toolbar tooltip
tree treegrid treeitem
""".split())

ID_REF_ATTRS = ("aria-labelledby", "aria-describedby", "aria-controls", "aria-owns",
                "aria-activedescendant", "aria-errormessage", "aria-details", "aria-flowto")


@rule("duplicate-id", "error", "4.1.2", "Повторяющийся id",
      "id должен быть уникален: label for, aria-labelledby и якоря находят только первый элемент.")
def _dup_id(ctx: Context) -> None:
    for idv, els in ctx.ids.items():
        for el in els[1:]:
            ctx.report("duplicate-id", el, f"id=\"{idv}\" уже используется (строка {els[0].line})")


@rule("aria-valid-role", "error", "4.1.2", "Неизвестная ARIA-роль",
      "Значение role должно быть из спецификации WAI-ARIA 1.2.")
def _role(ctx: Context) -> None:
    for el in ctx.doc.iter():
        role = norm(el.get("role")).lower()
        if not role:
            continue
        first = role.split()[0]
        if first not in VALID_ROLES:
            ctx.report("aria-valid-role", el, f"role=\"{role}\" не существует в WAI-ARIA")


@rule("aria-idref", "error", "4.1.2", "ARIA ссылается на несуществующий id",
      "aria-labelledby/aria-describedby/aria-controls должны указывать на существующие id.")
def _idref(ctx: Context) -> None:
    for el in ctx.doc.iter():
        for attr in ID_REF_ATTRS:
            val = el.get(attr)
            if not val:
                continue
            missing = [r for r in val.split() if r not in ctx.ids]
            if missing:
                ctx.report("aria-idref", el, f"{attr}: нет элемента с id \"{missing[0]}\"")


@rule("aria-hidden-focusable", "error", "4.1.2", "Фокусируемый элемент скрыт от диктора",
      "aria-hidden=\"true\" на элементе, куда попадает фокус клавиатуры, создаёт «пустые» остановки. Уберите aria-hidden или добавьте tabindex=\"-1\".")
def _hidden_focus(ctx: Context) -> None:
    for el in ctx.doc.iter():
        if el.get("aria-hidden") != "true":
            continue
        for node in el.iter():
            if is_focusable(node) and not node.has("inert"):
                ctx.report("aria-hidden-focusable", node,
                           f"<{node.describe()}> получает фокус, но скрыт через aria-hidden")
                break


@rule("tabindex-positive", "warning", "2.4.3", "Положительный tabindex",
      "tabindex > 0 ломает естественный порядок обхода. Используйте 0 или -1 и меняйте порядок в разметке.")
def _tabindex(ctx: Context) -> None:
    for el in ctx.doc.iter():
        ti = el.get("tabindex")
        try:
            if ti is not None and int(ti) > 0:
                ctx.report("tabindex-positive", el, f"tabindex=\"{ti}\"")
        except ValueError:
            pass


# --------------------------------------------------------------------------
# Контраст
# --------------------------------------------------------------------------

@rule("color-contrast", "error", "1.4.3", "Недостаточный контраст текста",
      "Нужно не меньше 4.5:1 для обычного текста и 3:1 для крупного (≥ 24px или ≥ 18.66px жирным); для AAA — 7:1 и 4.5:1.")
def _contrast(ctx: Context) -> None:
    seen = set()
    for el in ctx.doc.iter():
        if el.tag in ("script", "style", "head", "title", "meta", "option", "#document"):
            continue
        if not norm(el.own_text()):
            continue
        if el.has_ancestor("head") or el.has_ancestor("svg"):
            continue
        comp = ctx.styles.compute(el)
        if comp.hidden or comp.background is None:
            continue
        large = comp.font_size >= 24 or (comp.bold and comp.font_size >= 18.66)
        if ctx.level == "AAA":
            need = 4.5 if large else 7.0
        else:
            need = 3.0 if large else 4.5
        ratio = contrast_ratio(comp.color, comp.background)
        if ratio + 1e-9 < need:
            key = (to_hex(comp.color), to_hex(comp.background), el.line)
            if key in seen:
                continue
            seen.add(key)
            size = "крупный" if large else "обычный"
            ctx.report("color-contrast", el,
                       f"Контраст {ratio:.2f}:1 ({to_hex(comp.color)} на {to_hex(comp.background)}, "
                       f"{size} текст {comp.font_size:.0f}px) — нужно {need:g}:1")


def run_rules(ctx: Context, enabled: Optional[List[str]] = None) -> List[Issue]:
    for rid, fn in CHECKS.items():
        if enabled is not None and rid not in enabled:
            continue
        fn(ctx)
    ctx.issues.sort(key=lambda i: (i.line, i.col, i.rule))
    return ctx.issues
