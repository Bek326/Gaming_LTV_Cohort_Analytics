"""Puts styles, scripts, conclusions and data into one self-contained docs/index.html."""
import json
import math
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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


def build(payload: dict, insights: list[tuple[str, str, str]]) -> None:
    src = ROOT / "scripts" / "dashboard"
    read = lambda name: (src / name).read_text(encoding="utf-8")
    items = "\n".join(f'<li><b>{escape(t)}</b><span class="muted">{escape(why)}</span><span class="do">{escape(do)}</span></li>' for t, why, do in insights)
    data = json.dumps(plain(payload), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    items = items.replace(" %", "\u00a0%").replace(" ₽", "\u00a0₽")
    page = read("page.html")
    for mark, text in {"/*STYLE*/": read("style.css"), "<!--INSIGHTS-->": items, "__DATA__": data, "/*CHARTS*/": read("charts.js"), "/*APP*/": read("app.js")}.items():
        assert page.count(mark) == 1, mark
        page = page.replace(mark, text)
    target = ROOT / "docs" / "index.html"
    target.parent.mkdir(exist_ok=True)
    target.write_text(page, encoding="utf-8", newline="\n")
    print(f"{target.relative_to(ROOT)}: {target.stat().st_size / 1024:.0f} KB, {len(payload['views'])} selections")
