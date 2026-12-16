# ♿ a11y-lens

**Статическая проверка доступности HTML-страниц** по мотивам WCAG 2.2. Работает без браузера, без сети и без зависимостей, только на стандартной библиотеке Python. Находит типовые ошибки, которые мешают людям с экранным диктором, со слабым зрением и тем, кто пользуется только клавиатурой. Выдаёт оценку от 0 до 100 и отчёты для людей и для CI.

![HTML-отчёт a11y-lens](docs/screenshot.png)

## Возможности

- **36 правил** с привязкой к критериям WCAG:
  - изображения и медиа: `alt`, бессмысленный alt (`photo`, `img_01.png`), SVG, автовоспроизведение, субтитры;
  - формы: поля без подписи (в том числе «только placeholder»), `label for` на несуществующее поле, радиокнопки без `fieldset`/`legend`, неверный `autocomplete`;
  - ссылки и кнопки: без имени, «подробнее»/«нажмите здесь», `href="#"`, `div onclick`;
  - структура: `lang`, `<title>`, порядок и пустые заголовки, `h1`, `<main>`, ссылка «к содержимому», таблицы без `th`, кривые списки, `iframe` без `title`, `marquee`;
  - ARIA и фокус: дубликаты `id`, несуществующие роли, ссылки ARIA на отсутствующие `id`, `aria-hidden` на фокусируемом элементе, `tabindex > 0`, запрет зума и `meta refresh`;
  - **контраст текста** по формуле WCAG: учитываются `<style>`, подключённые локальные `.css`, inline-стили, каскад и специфичность, `!important`, наследование, полупрозрачные фоны, CSS-переменные `var(--x)`, размер и жирность шрифта (крупный текст), уровни AA и AAA.
- **Свой HTML-парсер** на `html.parser`, терпимый к «грязной» разметке. Показывает строку и столбец каждой проблемы и фрагмент кода.
- **Оценка 0–100** для каждого файла и для сайта целиком. Повторы одного правила штрафуются логарифмически, чтобы одна системная ошибка не обнуляла оценку.
- **Отчёты:** `text` (цветной в терминале), `json`, `markdown` (для PR-комментариев), `github` (аннотации GitHub Actions), `html` (автономный интерактивный отчёт с фильтрами, поиском, подсказками и тёмной темой; сам отчёт проходит проверку a11y-lens без замечаний).
- **CI:** коды выхода, `--fail-on error|warning|info|never`, `--min-score`.
- **Настройка:** `.a11y-lens.json` (отключение правил, смена уровня, исключения, общий CSS), флаги `--disable` и `--only`, директивы в разметке `<!-- a11y-ignore: правило -->` и `<!-- a11y-ignore-file -->`.
- **Кодировки:** UTF-8, UTF-8 с BOM, cp1251.
- **Демо-сайт** вымышленной кофейни «Зерно» в двух вариантах: с ошибками (`examples/before`) и исправленный (`examples/after`).

## Пример вывода

```text
$ a11y-lens check examples/before/menu.html
examples/before/menu.html  оценка 46/100
     3:29  ошибка   Пустой <title>  document-title [WCAG 2.4.2]
     7:5   предупр. Таблица из 3 строк без единого <th>  table-headers [WCAG 1.3.1]
     9:28  ошибка   Контраст 2.09:1 (#e0a96d на #ffffff, обычный текст 16px) — нужно 4.5:1  color-contrast [WCAG 1.4.3]
    15:7   ошибка   <div> напрямую внутри <ul>  list-structure [WCAG 1.3.1]
    17:5   ошибка   id="new" уже используется (строка 12)  duplicate-id [WCAG 4.1.2]
    17:5   ошибка   <h2> без текста  heading-empty [WCAG 2.4.6]
    18:5   предупр. Устаревший элемент <marquee>  deprecated-element [WCAG 2.2.2]

Итого: 1 файл(ов), 6 ошибок, 2 предупреждений, 0 советов
Оценка доступности (уровень AA): 46/100 — плохо
```

## Установка

Нужен Python 3.9 или новее. Зависимостей нет.

```bash
git clone https://github.com/mrsolo743-dot/a11y-lens.git
cd a11y-lens
pip install -e .            # появится команда a11y-lens
# или без установки:  python -m a11y_lens ...
```

## Запуск

```bash
a11y-lens check site/                          # проверить папку (ищутся *.html, *.htm)
a11y-lens check index.html about.html          # отдельные файлы
a11y-lens check site/ -f html -o a11y-report.html   # интерактивный отчёт
a11y-lens check site/ -f markdown > a11y.md    # для комментария в PR
a11y-lens check site/ -f github                # аннотации в GitHub Actions
a11y-lens check site/ --level AAA              # строгий контраст (7:1)
a11y-lens check site/ --fail-on warning --min-score 90
a11y-lens check site/ --disable bypass-blocks,page-h1 --exclude "vendor/**"

a11y-lens rules                 # список правил
a11y-lens explain color-contrast   # описание правила и как исправить
a11y-lens init                  # создать .a11y-lens.json
a11y-lens demo -o a11y-demo     # создать демо-сайт before/after
```

Коды выхода: `0` — всё в порядке, `1` — найдены проблемы не ниже `--fail-on` (по умолчанию `error`) или оценка ниже `--min-score`, `2` — ошибка использования.

### Конфиг `.a11y-lens.json`

```json
{
  "level": "AA",
  "disable": ["bypass-blocks"],
  "only": [],
  "severity": { "page-h1": "info" },
  "exclude": ["vendor/**", "dist/**"],
  "css": ["static/main.css"]
}
```

`css` — общие таблицы стилей, которые применяются ко всем страницам (например, если стили подключаются через шаблонизатор). Локальные `<link rel="stylesheet">` подхватываются автоматически.

### Подавление в разметке

```html
<!-- a11y-ignore: img-alt-missing -->
<img src="tracking-pixel.gif">

<!-- a11y-ignore-file: color-contrast -->   (для всего файла)
<!-- a11y-ignore -->                       (все правила для следующего элемента и его потомков)
```

### GitHub Actions

```yaml
- run: pip install a11y-lens   # или pip install -e .
- run: a11y-lens check public/ -f github --fail-on error --min-score 85
```

## Запуск тестов

```bash
pip install -e ".[dev]"
python -m playwright install chromium   # для браузерных тестов HTML-отчёта
pytest -q
```

109 тестов: парсер, цвета и каскад CSS, каждое правило (срабатывает на плохой разметке и молчит на хорошей), конфиг, CLI, все форматы отчётов, экранирование, а также проверка HTML-отчёта в Chromium через Playwright: фильтры, поиск, ссылки, тема, отсутствие ошибок в консоли. Если Playwright не установлен, браузерные тесты пропускаются.

## Структура проекта

```text
a11y-lens/
├── a11y_lens/
│   ├── __main__.py        # python -m a11y_lens
│   ├── cli.py             # команды check / rules / explain / init / demo
│   ├── checker.py         # поиск файлов, конфиг, запуск правил, оценка
│   ├── dom.py             # HTML → дерево элементов с позициями, директивы ignore
│   ├── css.py             # мини-каскад CSS: селекторы, специфичность, наследование, var()
│   ├── color.py           # разбор цветов, альфа-смешивание, контраст WCAG
│   ├── rules.py           # 36 правил и расчёт доступного имени
│   ├── model.py           # Issue, FileResult, Report
│   ├── demo.py            # демо-сайт before/after
│   └── report/            # text, json, markdown, github, html
├── tests/                 # pytest (+ Playwright для HTML-отчёта)
├── examples/before|after  # демо-сайт кофейни «Зерно»
├── docs/                  # скриншот и пример HTML-отчёта
├── .github/workflows/ci.yml
├── pyproject.toml
├── ИНСТРУКЦИЯ.md          # проверка локально и загрузка на GitHub
├── ОБЪЯСНЕНИЕ.md          # как устроен код
└── LICENSE (MIT)
```

## Ограничения

Это статический анализ: JavaScript не выполняется, медиазапросы считаются выполненными, псевдоклассы (`:hover`, `:focus`) пропускаются, а текст на фоновых картинках и градиентах не проверяется на контраст. Автоматика находит примерно треть проблем доступности. Порядок фокуса, понятность текста и работу с реальным экранным диктором стоит проверять вручную.

## Лицензия

MIT
