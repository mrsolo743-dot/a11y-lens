"""Демо-сайт вымышленной кофейни «Зерно» в двух вариантах: с ошибками и исправленный."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

BEFORE: Dict[str, str] = {
    "style.css": """body { font-family: sans-serif; margin: 0; color: #333; }
.hero { background: #6f4e37; color: #c8a98f; padding: 40px; }
.muted, footer p { color: #aaa; }
.price { color: #e0a96d; }
nav a { color: #888; margin-right: 12px; }
.btn { background: #f2c94c; color: #fff; padding: 8px 16px; border: 0; }
""",
    "index.html": """<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <nav>
    <a href="index.html"><img src="logo.png"></a>
    <a href="menu.html">Меню</a>
    <a href="contact.html">Контакты</a>
    <a href="#" onclick="openCart()"><svg width="20" height="20"><path d="M0 0h20v20H0z"/></svg></a>
  </nav>
  <div class="hero">
    <h1>Кофейня «Зерно»</h1>
    <p>Свежая обжарка каждый день</p>
    <button class="btn">Заказать</button>
  </div>
  <h3>Почему мы</h3>
  <p class="muted">Обжариваем зерно сами, маленькими партиями.</p>
  <img src="beans.jpg" alt="beans.jpg">
  <p>Новинки сезона — <a href="menu.html#new">подробнее</a></p>
  <div class="card" onclick="location='menu.html'">Посмотреть меню</div>
  <video src="promo.mp4" autoplay controls></video>
  <footer><p>© Кофейня «Зерно»</p></footer>
</body>
</html>
""",
    "menu.html": """<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><title></title><link rel="stylesheet" href="style.css"></head>
<body>
  <main>
    <h1>Меню</h1>
    <table>
      <tr><td>Напиток</td><td>Цена</td></tr>
      <tr><td>Эспрессо</td><td class="price">900 ₸</td></tr>
      <tr><td>Капучино</td><td class="price">1200 ₸</td></tr>
    </table>
    <h2 id="new">Новинки</h2>
    <ul>
      <li>Раф с халвой</li>
      <div>Какао с маршмеллоу</div>
    </ul>
    <h2 id="new"></h2>
    <marquee>Скидка 20% по утрам!</marquee>
  </main>
</body>
</html>
""",
    "contact.html": """<!DOCTYPE html>
<html lang="russian">
<head>
  <meta charset="utf-8">
  <title>Контакты — Зерно</title>
  <meta http-equiv="refresh" content="300">
</head>
<body>
  <main>
    <h1>Контакты</h1>
    <form>
      <input type="text" placeholder="Ваше имя" autocomplete="fullname">
      <input type="email" id="email" placeholder="Email">
      <label for="phone">Телефон</label>
      <input type="tel" id="tel">
      <p>Как с вами связаться?</p>
      <input type="radio" name="way" value="call"> Звонок
      <input type="radio" name="way" value="mail"> Письмо
      <span role="buton" tabindex="3" aria-labelledby="send-label">Отправить</span>
    </form>
    <iframe src="https://maps.example.com/embed?cafe"></iframe>
    <div aria-hidden="true"><a href="promo.html">Акция</a></div>
  </main>
</body>
</html>
""",
}

AFTER: Dict[str, str] = {
    "style.css": """body { font-family: sans-serif; margin: 0; color: #333; }
.hero { background: #4a3324; color: #fbefe4; padding: 40px; }
.muted, footer p { color: #595959; }
.price { color: #8a4b0f; }
nav a { color: #1f4f8f; margin-right: 12px; }
.btn { background: #8a5a00; color: #fff; padding: 8px 16px; border: 0; }
.skip { position: absolute; left: -999px; }
.skip:focus { left: 8px; }
""",
    "index.html": """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Кофейня «Зерно» — свежая обжарка каждый день</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <a class="skip" href="#main">Перейти к содержимому</a>
  <nav aria-label="Основное меню">
    <a href="index.html"><img src="logo.png" alt="Кофейня «Зерно» — на главную"></a>
    <a href="menu.html">Меню</a>
    <a href="contact.html">Контакты</a>
    <button type="button" class="btn" aria-label="Корзина" onclick="openCart()"><svg width="20" height="20" aria-hidden="true"><path d="M0 0h20v20H0z"/></svg></button>
  </nav>
  <main id="main">
    <div class="hero">
      <h1>Кофейня «Зерно»</h1>
      <p>Свежая обжарка каждый день</p>
      <button type="button" class="btn">Заказать</button>
    </div>
    <h2>Почему мы</h2>
    <p class="muted">Обжариваем зерно сами, маленькими партиями.</p>
    <img src="beans.jpg" alt="Мешок свежеобжаренных зёрен арабики">
    <p>Новинки сезона — <a href="menu.html#new">новинки в меню</a></p>
    <p><a href="menu.html">Посмотреть меню</a></p>
    <video src="promo.mp4" controls>
      <track kind="captions" src="promo.ru.vtt" srclang="ru" label="Русские субтитры">
    </video>
  </main>
  <footer><p>© Кофейня «Зерно»</p></footer>
</body>
</html>
""",
    "menu.html": """<!DOCTYPE html>
<html lang="ru">
<head><meta charset="utf-8"><title>Меню — Кофейня «Зерно»</title><link rel="stylesheet" href="style.css"></head>
<body>
  <main>
    <h1>Меню</h1>
    <table>
      <caption>Цены на напитки</caption>
      <tr><th scope="col">Напиток</th><th scope="col">Цена</th></tr>
      <tr><td>Эспрессо</td><td class="price">900 ₸</td></tr>
      <tr><td>Капучино</td><td class="price">1200 ₸</td></tr>
    </table>
    <h2 id="new">Новинки</h2>
    <ul>
      <li>Раф с халвой</li>
      <li>Какао с маршмеллоу</li>
    </ul>
    <p><strong>Скидка 20% по утрам!</strong></p>
  </main>
</body>
</html>
""",
    "contact.html": """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>Контакты — Кофейня «Зерно»</title>
</head>
<body>
  <main>
    <h1>Контакты</h1>
    <form>
      <label for="name">Ваше имя</label>
      <input type="text" id="name" autocomplete="name">
      <label for="email">Email</label>
      <input type="email" id="email" autocomplete="email">
      <label for="tel">Телефон</label>
      <input type="tel" id="tel" autocomplete="tel">
      <fieldset>
        <legend>Как с вами связаться?</legend>
        <label><input type="radio" name="way" value="call"> Звонок</label>
        <label><input type="radio" name="way" value="mail"> Письмо</label>
      </fieldset>
      <button type="submit">Отправить</button>
    </form>
    <iframe src="https://maps.example.com/embed?cafe" title="Карта: как нас найти"></iframe>
    <p><a href="promo.html">Акция недели</a></p>
  </main>
</body>
</html>
""",
}


def write_demo(target: Path) -> Dict[str, Path]:
    """Создаёт target/before и target/after. Возвращает пути к папкам."""
    out = {}
    for name, files in (("before", BEFORE), ("after", AFTER)):
        folder = target / name
        folder.mkdir(parents=True, exist_ok=True)
        for fname, content in files.items():
            (folder / fname).write_text(content, encoding="utf-8")
        out[name] = folder
    return out
