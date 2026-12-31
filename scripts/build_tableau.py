"""Builds Tableau/Gaming_LTV_Cohort_Analytics.twb and .twbx. Run after 00_generate_data.py."""
import pandas as pd

import metrics
from tableau_builder import Sheet, Source, build

CHANNEL = {"Organic": "Органика", "UGC": "Блогеры (UGC)"}
d = metrics.load()
users, days = d["users"], range(1, 91)
users["channel_ru"] = users["channel"].map(lambda c: CHANNEL.get(c, c))
users["spend"], users["month"], users["is_payer"] = users["channel"].map(d["cac"]), users["install_month"] + "-01", users["iap"] > 0
cube = users.groupby(["month", "channel_ru", "os", "device_tier"], as_index=False).agg(
    installs=("user_id", "size"), payers=("is_payer", "sum"), iap=("iap", "sum"), tracked=("tracked", "sum"), ads=("ad", "sum"), spend=("spend", "sum")).round(3)

# Retention: only tracked players who were observed for at least N days count in the base of day N.
t = users[users["tracked"]]
active = d["sessions"].drop_duplicates().merge(t[["user_id", "channel_ru", "os", "observed"]], on="user_id").groupby(["channel_ru", "os", "day"]).size()
rows = [{"channel_ru": c, "os": o, "day": n, "players": int((g["observed"] >= n).sum()), "active": int(active.get((c, o, n), 0))}
        for (c, o), g in t.groupby(["channel_ru", "os"]) for n in days]

S = Source("installs", "Установки", cube, {
    "month": ("date", "Месяц установки", ""), "channel_ru": ("string", "Канал", ""), "os": ("string", "Платформа", ""), "device_tier": ("string", "Класс устройства", ""),
    "installs": ("integer", "Установки", "n#,##0"), "payers": ("integer", "Плательщики", "n#,##0"), "iap": ("real", "Покупки, $", "n#,##0"),
    "tracked": ("integer", "Игроки с трекингом", "n#,##0"), "ads": ("real", "Доход от рекламы, $", "n#,##0"), "spend": ("real", "Затраты на рекламу, $", "n#,##0")},
    {"ltv": ("SUM([iap])/SUM([installs]) + SUM([ads])/SUM([tracked])", "LTV, $", "n0.00"),
     "ltv_cac": ("IIF(SUM([spend])=0, NULL, (SUM([iap])/SUM([installs]) + SUM([ads])/SUM([tracked]))/(SUM([spend])/SUM([installs])))", "LTV : CAC", "n0.00"),
     "payer_rate": ("SUM([payers])/SUM([installs])", "Доля плательщиков", "p0.0%")})
R = Source("retention", "Удержание", pd.DataFrame(rows), {
    "channel_ru": ("string", "Канал", ""), "os": ("string", "Платформа", ""), "day": ("integer", "День после установки", ""),
    "players": ("integer", "Игроки", "n#,##0"), "active": ("integer", "Активные", "n#,##0")},
    {"retention": ("SUM([active])/SUM([players])", "Удержание", "p0.0%")}, dimensions=["day"])

F = ["os", "device_tier"]
build("Gaming_LTV_Cohort_Analytics", "Idle Empire: удержание, LTV и окупаемость рекламы", [
    Sheet("LTV : CAC по каналам (окупаемость от 1)", S, "Bar", ["none:channel_ru"], ["usr:ltv_cac"], label="usr:ltv_cac", sort=("none:channel_ru", "usr:ltv_cac"), filters=F),
    Sheet("Удержание по дням", R, "Line", ["usr:retention"], ["none:day"]),
    Sheet("Доход от покупок по месяцу установки, $", S, "Bar", ["sum:iap"], ["tmn:month"], filters=F),
    Sheet("Доля плательщиков по каналам", S, "Bar", ["none:channel_ru"], ["usr:payer_rate"], label="usr:payer_rate", sort=("none:channel_ru", "usr:payer_rate"), filters=F),
], F)
