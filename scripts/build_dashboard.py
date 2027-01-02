#!/usr/bin/env python3
"""Build docs/index.html (English) and docs/ru.html (Russian).  Run after the notebooks:  python scripts/build_dashboard.py"""
import metrics
from dashboard_en import WORDS
from page_builder import build, num, num_en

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
insights_en = [
    ("Influencers and Meta return three times their cost; Apple ASA has not yet proven that it pays off",
     f"LTV:CAC is {num_en(e['UGC_ltv_cac'], 1)} and {num_en(e['Meta_ltv_cac'], 1)}, versus {num_en(e['Apple ASA_ltv_cac'], 2)} for Apple ASA (95% interval {num_en(e['Apple ASA_ltv_cac_low'], 2)}–{num_en(e['Apple ASA_ltv_cac_high'], 2)}).",
     "What to do: increase the influencer and Meta budgets, and get the Apple ASA cost per install below $3."),
    ("Three quarters of players do not return the next day",
     f"Retention is {num_en(100 * k['d1'])}% on day 1, {num_en(100 * k['d7'], 1)}% on day 7 and {num_en(100 * k['d30'], 1)}% on day 30.",
     "What to do: start with the first session and the tutorial, where the loss is greatest."),
    (f"10% of payers generate {num_en(100 * top['top10pct_payers_share'])}% of purchase revenue",
     f"{num_en(100 * k['payer_rate'], 1)}% of players pay. {item['item']} brings in {num_en(100 * item['revenue_share'])}% of revenue from {num_en(100 * item['purchase_share'])}% of purchases.",
     "What to do: look after the biggest payers and add low-priced bundles for the rest."),
    ("Channels differ in cost per install, not in revenue per player",
     f"The difference in revenue per player between channels is not statistically significant (p\u00a0=\u00a0{num_en(test['p_revenue_by_channel'], 2)}), although retention does differ.",
     "What to do: lower the cost per install instead of looking for a “channel with rich players”."),
]
views = {f"{p}|{s}": metrics.view(d, p, s) for p in metrics.PERIODS for s in ["all", *metrics.SYSTEMS]}
build({"views": views, "results": r, "deciles": d["deciles"].to_dict("records"), "drivers": d["drivers"].to_dict("records")}, insights, insights_en, WORDS)
