#!/usr/bin/env python3
"""Build docs/index.html.  Run after the notebooks:  python scripts/build_dashboard.py"""
import metrics
from page_builder import build, num

d = metrics.load()
r = d["results"]
k, e, pay, top, test = r["kpi"], r["economics"], r["payback_days"], r["concentration"], r["tests"]
item = metrics.view(d)["items"][0]
insights = [
    ("Блогеры и Meta окупаются втрое, Apple ASA пока не доказал окупаемость",
     f"LTV : CAC {num(e['UGC_ltv_cac'], 1)} и {num(e['Meta_ltv_cac'], 1)} против {num(e['Apple ASA_ltv_cac'], 2)} у Apple ASA (95 % интервал {num(e['Apple ASA_ltv_cac_low'], 2)}–{num(e['Apple ASA_ltv_cac_high'], 2)}).",
     "Что делать: увеличивать бюджет блогеров и Meta, для Apple ASA добиться цены ниже $3."),
    ("Три четверти игроков не возвращаются на следующий день",
     f"Удержание: {num(100 * k['d1'])} % на 1-й день, {num(100 * k['d7'], 1)} % на 7-й, {num(100 * k['d30'], 1)} % на 30-й.",
     "Что делать: начать с первой сессии и обучения, там самая большая потеря."),
    (f"10 % плательщиков дают {num(100 * top['top10pct_payers_share'])} % дохода от покупок",
     f"Платят {num(100 * k['payer_rate'], 1)} % игроков. {item['item']} даёт {num(100 * item['revenue_share'])} % дохода при {num(100 * item['purchase_share'])} % покупок.",
     "Что делать: беречь крупных плательщиков, для остальных добавить недорогие наборы."),
    ("Каналы отличаются ценой установки, а не доходом с игрока",
     f"Разница дохода на игрока между каналами статистически не доказана (p\u00a0=\u00a0{num(test['p_revenue_by_channel'], 2)}), хотя возвращаются игроки по-разному.",
     "Что делать: снижать цену установки, а не искать «канал с богатыми игроками»."),
]
views = {f"{p}|{s}": metrics.view(d, p, s) for p in metrics.PERIODS for s in ["all", *metrics.SYSTEMS]}
build({"views": views, "results": r, "deciles": d["deciles"].to_dict("records"), "drivers": d["drivers"].to_dict("records")}, insights)
