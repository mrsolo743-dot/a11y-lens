"""Автономный HTML-отчёт: данные встроены как JSON, интерфейс — чистый JS без зависимостей."""
from __future__ import annotations

import json

from ..model import Report
from .json_report import to_data

TEMPLATE = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>a11y-lens — отчёт о доступности</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--fg:#1d2330;--muted:#5a6475;--line:#dde1e8;--accent:#1f5fbf;
--err:#b3261e;--warn:#8a5a00;--info:#0b6b83;--ok:#1b7f3b;--code:#f0f2f5}
[data-theme=dark]{--bg:#12151b;--card:#1b2029;--fg:#e6e9ef;--muted:#a3acbb;--line:#2e3542;--accent:#7aa7ff;
--err:#ff8a80;--warn:#ffcc66;--info:#6fd3ea;--ok:#7ddc9a;--code:#232a35}
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--fg)}
a{color:var(--accent)}
.skip{position:absolute;left:-999px;top:0;background:var(--accent);color:#fff;padding:8px 12px;z-index:9}
.skip:focus{left:8px}
header{padding:20px 24px 8px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
header h1{font-size:22px;margin:0;flex:1}
main{padding:0 24px 40px;max-width:1200px;margin:0 auto}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:12px 0 20px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.card .num{font-size:28px;font-weight:700}
.card .lbl{color:var(--muted);font-size:13px}
.score{display:flex;align-items:center;gap:12px}
.ring{width:64px;height:64px}
.sev-error{color:var(--err)}.sev-warning{color:var(--warn)}.sev-info{color:var(--info)}
section{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;margin-bottom:16px}
section h2{font-size:17px;margin:0 0 10px}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:13px;color:var(--muted);font-weight:600}
th.n,td.n{text-align:right;font-variant-numeric:tabular-nums}
.bar{height:8px;border-radius:4px;background:var(--line);min-width:80px}
.bar>span{display:block;height:100%;border-radius:4px}
.filters{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;margin-bottom:12px}
.filters label{display:inline-flex;gap:6px;align-items:center}
select,input[type=search],button{font:inherit;color:var(--fg);background:var(--card);border:1px solid var(--line);border-radius:6px;padding:5px 8px}
button{cursor:pointer}
button:focus-visible,select:focus-visible,input:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.issue{border-top:1px solid var(--line);padding:10px 2px}
.issue:first-child{border-top:0}
.issue .head{display:flex;gap:10px;flex-wrap:wrap;align-items:baseline}
.badge{font-size:12px;font-weight:700;border:1px solid currentColor;border-radius:999px;padding:0 8px}
.rule{font-family:ui-monospace,Consolas,monospace;font-size:13px;color:var(--muted)}
.loc{font-family:ui-monospace,Consolas,monospace;font-size:13px}
pre{background:var(--code);border-radius:6px;padding:8px 10px;margin:6px 0 0;overflow:auto;font-size:13px;white-space:pre-wrap;word-break:break-all}
details{margin-top:4px}
summary{cursor:pointer;color:var(--accent);font-size:13px}
.help{color:var(--muted);font-size:14px;margin:4px 0 0}
.empty{color:var(--muted);padding:12px 0}
.count{color:var(--muted);font-size:14px}
footer{color:var(--muted);font-size:13px;text-align:center;padding:20px}
</style>
</head>
<body>
<a class="skip" href="#issues">Перейти к списку проблем</a>
<header>
  <h1>♿ a11y-lens — отчёт о доступности</h1>
  <button type="button" id="theme" aria-pressed="false">Тёмная тема</button>
</header>
<main>
  <div class="cards" id="cards"></div>
  <section aria-labelledby="files-h">
    <h2 id="files-h">Файлы</h2>
    <table id="files"><thead><tr><th scope="col">Файл</th><th scope="col">Оценка</th><th scope="col" class="n"><span class="sev-error">Ошибки</span></th><th scope="col" class="n"><span class="sev-warning">Предупр.</span></th><th scope="col" class="n"><span class="sev-info">Советы</span></th></tr></thead><tbody></tbody></table>
  </section>
  <section aria-labelledby="rules-h">
    <h2 id="rules-h">Частые проблемы</h2>
    <table id="rules"><thead><tr><th scope="col">Правило</th><th scope="col">WCAG</th><th scope="col" class="n">Количество</th></tr></thead><tbody></tbody></table>
  </section>
  <section aria-labelledby="issues-h" id="issues" tabindex="-1">
    <h2 id="issues-h">Проблемы <span class="count" id="shown" aria-live="polite"></span></h2>
    <div class="filters" role="group" aria-label="Фильтры">
      <label><input type="checkbox" class="sev" value="error" checked> Ошибки</label>
      <label><input type="checkbox" class="sev" value="warning" checked> Предупреждения</label>
      <label><input type="checkbox" class="sev" value="info" checked> Советы</label>
      <label>Файл <select id="f-file"><option value="">все</option></select></label>
      <label>Правило <select id="f-rule"><option value="">все</option></select></label>
      <label>Поиск <input type="search" id="f-q" placeholder="текст, id, строка…"></label>
      <button type="button" id="reset">Сбросить</button>
    </div>
    <div id="list"></div>
  </section>
</main>
<footer id="foot"></footer>
<script id="data" type="application/json">__DATA__</script>
<script>
(function(){
"use strict";
var D = JSON.parse(document.getElementById("data").textContent);
var SEV = {error:"ошибка", warning:"предупреждение", info:"совет"};
function el(tag, attrs, kids){
  var e = document.createElement(tag);
  if (attrs) for (var k in attrs){
    if (k === "text") e.textContent = attrs[k];
    else if (k === "cls") e.className = attrs[k];
    else e.setAttribute(k, attrs[k]);
  }
  (kids||[]).forEach(function(c){ if (c) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
  return e;
}
function scoreColor(s){ return s >= 90 ? "var(--ok)" : s >= 75 ? "var(--accent)" : s >= 50 ? "var(--warn)" : "var(--err)"; }

// карточки
var cards = document.getElementById("cards");
var ring = '<svg class="ring" viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="15.9" fill="none" stroke="var(--line)" stroke-width="3.5"/>' +
  '<circle cx="18" cy="18" r="15.9" fill="none" stroke="' + scoreColor(D.score) + '" stroke-width="3.5" stroke-dasharray="' + D.score + ' 100" transform="rotate(-90 18 18)" stroke-linecap="round"/></svg>';
var sc = el("div", {cls:"card score", id:"score-card"});
sc.innerHTML = ring;
sc.appendChild(el("div", null, [el("div", {cls:"num", text: D.score + "/100"}), el("div", {cls:"lbl", text:"оценка, уровень " + D.level})]));
cards.appendChild(sc);
[["error","Ошибки"],["warning","Предупреждения"],["info","Советы"]].forEach(function(p){
  cards.appendChild(el("div", {cls:"card"}, [el("div", {cls:"num sev-" + p[0], text: String(D.summary[p[0]])}), el("div", {cls:"lbl", text:p[1]})]));
});
cards.appendChild(el("div", {cls:"card"}, [el("div", {cls:"num", text:String(D.summary.files)}), el("div", {cls:"lbl", text:"файлов проверено"})]));

// файлы
var ftb = document.querySelector("#files tbody");
var fsel = document.getElementById("f-file");
D.files.forEach(function(f){
  var bar = el("div", {cls:"bar", role:"img", "aria-label":"оценка " + f.score + " из 100"}, [el("span")]);
  bar.firstChild.style.width = f.score + "%"; bar.firstChild.style.background = scoreColor(f.score);
  var link = el("a", {href:"#", text:f.path, "data-file": f.path});
  link.addEventListener("click", function(ev){ ev.preventDefault(); fsel.value = f.path; apply(); document.getElementById("issues").focus(); });
  ftb.appendChild(el("tr", null, [el("td", null, [link, f.error ? el("div", {cls:"sev-error", text:"не прочитан: " + f.error}) : null]),
    el("td", null, [el("div", {text:String(f.score)}), bar]),
    el("td", {cls:"n", text:String(f.counts.error)}), el("td", {cls:"n", text:String(f.counts.warning)}), el("td", {cls:"n", text:String(f.counts.info)})]));
  fsel.appendChild(el("option", {value:f.path, text:f.path}));
});

// правила
var rtb = document.querySelector("#rules tbody");
var rsel = document.getElementById("f-rule");
var byRule = D.summary.by_rule;
Object.keys(byRule).forEach(function(rid){
  var info = D.rules[rid] || {};
  var btn = el("a", {href:"#", text: rid});
  btn.addEventListener("click", function(ev){ ev.preventDefault(); rsel.value = rid; apply(); document.getElementById("issues").focus(); });
  rtb.appendChild(el("tr", null, [el("td", null, [btn, " — " + (info.title || "")]), el("td", {text: info.wcag || "—"}), el("td", {cls:"n", text:String(byRule[rid])})]));
  rsel.appendChild(el("option", {value:rid, text:rid + " (" + byRule[rid] + ")"}));
});
if (!Object.keys(byRule).length) rtb.appendChild(el("tr", null, [el("td", {colspan:"3", cls:"empty", text:"Проблем не найдено 🎉"})]));

// проблемы
var all = [];
D.files.forEach(function(f){ f.issues.forEach(function(i){ all.push(i); }); });
var list = document.getElementById("list");
function apply(){
  var sevs = {};
  document.querySelectorAll(".sev").forEach(function(c){ sevs[c.value] = c.checked; });
  var file = fsel.value, rule = rsel.value, q = document.getElementById("f-q").value.trim().toLowerCase();
  var shown = all.filter(function(i){
    if (!sevs[i.severity]) return false;
    if (file && i.path !== file) return false;
    if (rule && i.rule !== rule) return false;
    if (q){
      var hay = (i.message + " " + i.rule + " " + i.element + " " + i.snippet + " " + i.path + ":" + i.line).toLowerCase();
      if (hay.indexOf(q) < 0) return false;
    }
    return true;
  });
  list.textContent = "";
  document.getElementById("shown").textContent = "(" + shown.length + " из " + all.length + ")";
  if (!shown.length){ list.appendChild(el("p", {cls:"empty", text: all.length ? "Ничего не найдено по фильтрам." : "Проблем не найдено 🎉"})); return; }
  var frag = document.createDocumentFragment();
  shown.slice(0, 1000).forEach(function(i){
    var info = D.rules[i.rule] || {};
    var det = el("details", null, [el("summary", {text:"Как исправить"}), el("p", {cls:"help", text: info.help || ""})]);
    frag.appendChild(el("div", {cls:"issue", "data-rule": i.rule, "data-severity": i.severity}, [
      el("div", {cls:"head"}, [
        el("span", {cls:"badge sev-" + i.severity, text: SEV[i.severity]}),
        el("strong", {text: i.message}),
      ]),
      el("div", null, [el("span", {cls:"loc", text: i.path + ":" + i.line + ":" + i.col}), " ",
        el("span", {cls:"rule", text: i.rule + (i.wcag ? " · WCAG " + i.wcag : "") + (i.element ? " · " + i.element : "")})]),
      i.snippet ? el("pre", {text: i.snippet}) : null,
      det
    ]));
  });
  list.appendChild(frag);
}
document.querySelectorAll(".sev").forEach(function(c){ c.addEventListener("change", apply); });
fsel.addEventListener("change", apply); rsel.addEventListener("change", apply);
document.getElementById("f-q").addEventListener("input", apply);
document.getElementById("reset").addEventListener("click", function(){
  document.querySelectorAll(".sev").forEach(function(c){ c.checked = true; });
  fsel.value = ""; rsel.value = ""; document.getElementById("f-q").value = ""; apply();
});
var theme = document.getElementById("theme");
function setTheme(dark){
  document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
  theme.setAttribute("aria-pressed", dark ? "true" : "false");
  try { localStorage.setItem("a11y-lens-theme", dark ? "dark" : "light"); } catch (e) {}
}
var saved = null; try { saved = localStorage.getItem("a11y-lens-theme"); } catch (e) {}
setTheme(saved === "dark");
theme.addEventListener("click", function(){ setTheme(document.documentElement.getAttribute("data-theme") !== "dark"); });
document.getElementById("foot").textContent = "Сгенерировано a11y-lens " + D.version + ". Статическая проверка не заменяет тестирование с реальными пользователями и экранными дикторами.";
apply();
})();
</script>
</body>
</html>
"""


def render_html(report: Report, **_) -> str:
    data = json.dumps(to_data(report), ensure_ascii=False)
    # "<" встречается только внутри строк JSON, поэтому < безопасно и для JSON.parse,
    # и для HTML-парсера (не закроет <script> и не откроет комментарий).
    data = data.replace("<", "\\u003c")
    return TEMPLATE.replace("__DATA__", data)
