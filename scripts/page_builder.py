"""Puts styles, scripts, conclusions and data into self-contained pages: docs/index.html (English) and docs/ru.html (Russian)."""
import json
import math
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# English text for the parts that all dashboards share: charts.js and the page frame.
EN_SHARED = {
    "toLocaleString('ru-RU'": "toLocaleString('en-US'",
    "nf(v * 100, d) + NB + '%'": "nf(v * 100, d) + '%'",
    "a >= 1e7 ? 1 : 2) + NB + 'млн' : a >= 1e4 ? nf(v / 1e3) + NB + 'тыс.'": "a >= 1e7 ? 1 : 2) + 'M' : a >= 1e4 ? nf(v / 1e3) + 'K'",
    "v % 1e6 ? 1 : 0) + NB + 'млн' : a >= 1e3 ? nf(v / 1e3) + NB + 'тыс.'": "v % 1e6 ? 1 : 0) + 'M' : a >= 1e3 ? nf(v / 1e3) + 'K'",
    "fmt.short(v) + NB + '₽'": "'₽' + fmt.short(v)",
    "['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']": "['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']",
    "'Нет данных'": "'No data'",
    "'График' : 'Таблица'": "'Chart' : 'Table'",
    "`${title}: показать ${state.table ? 'график' : 'таблицу'}`": "`${title}: show ${state.table ? 'chart' : 'table'}`",
    "${NB}${k.points ? 'п.п.' : '%'}`), ` к ${since}`": "${k.points ? NB + 'pp' : '%'}`), ` vs ${since}`",
    "'Светлая тема' : 'Тёмная тема'": "'Light theme' : 'Dark theme'",
    "'/DA_Portfolio/ru.html'": "'/DA_Portfolio/'",
    '<html lang="ru">': '<html lang="en">',
    '<a class="btn" href="index.html" lang="en" hreflang="en">English</a>': '<a class="btn" href="ru.html" lang="ru" hreflang="ru">&#1056;&#1091;&#1089;&#1089;&#1082;&#1080;&#1081;</a>',
    ">Все проекты<": ">All projects<",
    ">Код на GitHub<": ">Code on GitHub<",
    ">Тема<": ">Theme<",
    ">Главные выводы<": ">Key findings<",
    "За всё время. Фильтры ниже на выводы не влияют.": "For the whole period. The filters below do not change the findings.",
    ">Всё время<": ">All time<",
}


def plain(x):
    """numpy / pandas values -> short JSON numbers; NaN -> null."""
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    if hasattr(x, "item"):
        x = x.item()
    if isinstance(x, float):
        return None if math.isnan(x) else float(f"{x:.6g}") if abs(x) < 1e6 else round(x)
    return x


def num(v, digits=0):
    return f"{v:,.{digits}f}".replace(",", "\u00a0").replace(".", ",")


def num_en(v, digits=0):
    return f"{v:,.{digits}f}"


def translate(page: str, words: dict[str, str]) -> str:
    """Russian page -> English page. Stops if a phrase is missing, so the two versions cannot drift apart."""
    for ru in sorted(words, key=len, reverse=True):
        assert ru in page, f"not on the page: {ru}"
        page = page.replace(ru, words[ru])
    left = re.findall(r".{0,40}(?:[А-Яа-яЁё]|NB}%|\d %).{0,40}", page)
    assert not left, f"not translated: {left[:5]}"
    return page


def build(payload: dict, insights: list[tuple[str, str, str]], insights_en: list[tuple[str, str, str]], words: dict[str, str]) -> None:
    src = ROOT / "scripts" / "dashboard"
    read = lambda name: (src / name).read_text(encoding="utf-8")
    items = lambda rows: "\n".join(f'<li><b>{escape(t)}</b><span class="muted">{escape(why)}</span><span class="do">{escape(do)}</span></li>' for t, why, do in rows)
    data = json.dumps(plain(payload), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = read("page.html")
    for mark, text in {"/*STYLE*/": read("style.css"), "__DATA__": data, "/*CHARTS*/": read("charts.js"), "/*APP*/": read("app.js")}.items():
        assert page.count(mark) == 1, mark
        page = page.replace(mark, text)
    pages = {"index.html": (translate(page, EN_SHARED | words), items(insights_en)),
             "ru.html": (page, items(insights).replace(" %", "\u00a0%").replace(" ₽", "\u00a0₽"))}
    for name, (text, list_items) in pages.items():
        assert text.count("<!--INSIGHTS-->") == 1
        target = ROOT / "docs" / name
        target.parent.mkdir(exist_ok=True)
        target.write_text(text.replace("<!--INSIGHTS-->", list_items), encoding="utf-8", newline="\n")
        print(f"{target.relative_to(ROOT)}: {target.stat().st_size / 1024:.0f} KB, {len(payload['views'])} selections")
