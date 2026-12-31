"""Streamlit version of the dashboard.  Run from the project root:  streamlit run app/streamlit_dashboard.py"""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import metrics  # noqa: E402

st.set_page_config(page_title="Idle Empire: удержание и LTV", page_icon="🎮", layout="wide")
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#8a8a8a"
CHANNEL = {"Organic": "Органика", "UGC": "Блогеры (UGC)"}


@st.cache_data(show_spinner="Загружаю данные…")
def load():
    return metrics.load()


def show(fig, height=360, **layout):
    fig.update_layout(height=height, separators=", ", margin=dict(l=0, r=0, t=30, b=0), **layout)
    st.plotly_chart(fig, width="stretch")


def num(v, digits=0):
    return f"{v:,.{digits}f}".replace(",", " ").replace(".", ",")


data = load()
st.title("Idle Empire: удержание, LTV и окупаемость рекламы")
st.caption("Синтетические данные мобильной игры: 60 000 установок, 2024–2025. Сессии и реклама записаны для 18 000 игроков, удержание считается по ним.")
left, right = st.columns(2)
period = left.selectbox("Месяцы установки", metrics.PERIODS, format_func=lambda p: "Всё время" if p == "all" else p)
system = right.selectbox("Платформа", ["all", *metrics.SYSTEMS], format_func=lambda s: "Обе" if s == "all" else s)
v = metrics.view(data, period, system)
k = v["kpi"]

cols = st.columns(6)
cols[0].metric("Установки", num(k["installs"]))
cols[1].metric("Удержание D1", f"{num(100 * k['d1'], 1)} %")
cols[2].metric("Удержание D30", f"{num(100 * k['d30'], 1)} %")
cols[3].metric("Доля платящих", f"{num(100 * k['payer_rate'], 1)} %")
cols[4].metric("LTV", f"${num(k['ltv'], 2)}")
cols[5].metric("LTV : CAC", num(k["ltv_cac"], 2), help="Весь доход к расходам на привлечение, включая бесплатную органику")

retention, money, payers, churn = st.tabs(["Удержание", "LTV и CAC", "Кто платит", "Прогноз ухода"])
with retention:
    st.subheader("Доля игроков, активных на N-й день")
    show(go.Figure(go.Scatter(x=list(range(1, 91)), y=v["curve"][1:], line=dict(color=BLUE, width=2))), yaxis_tickformat=".0%", yaxis_rangemode="tozero", xaxis_title="День после установки")
    st.subheader("По каналам")
    heat = pd.DataFrame(v["heat"]).assign(channel=lambda d: d["channel"].replace(CHANNEL), day=lambda d: "D" + d["day"].astype(str))
    show(px.imshow(heat.pivot(index="channel", columns="day", values="rate")[[f"D{d}" for d in metrics.DAYS]], text_auto=".1%", color_continuous_scale="Blues", aspect="auto"), coloraxis_showscale=False, xaxis_title=None, yaxis_title=None)
with money:
    e = pd.DataFrame(v["economics"]).assign(channel=lambda d: d["channel"].replace(CHANNEL))
    paid = e[e["cac"] > 0]
    st.subheader("LTV : CAC с 95 % интервалом")
    fig = go.Figure(go.Bar(x=paid["ratio"], y=paid["channel"], orientation="h", marker_color=BLUE, texttemplate="%{x:.2f}", textposition="inside", insidetextanchor="start", error_x=dict(type="data", symmetric=False, array=paid["high"] - paid["ratio"], arrayminus=paid["ratio"] - paid["low"], color=GRAY)))
    fig.add_vline(x=1, line_dash="dash", line_color=GRAY, annotation_text="окупаемость", annotation_position="top")
    show(fig, yaxis_autorange="reversed")
    st.subheader("Покупки на одну установку по дням против CAC (пунктир), $")
    names = [r["channel"] for r in v["economics"] if r["cac"]]
    fig = make_subplots(1, len(names), shared_yaxes=True, subplot_titles=[CHANNEL.get(c, c) + (f": день {v['payback'][c]}" if v["payback"][c] is not None else ": не окупился") for c in names])
    for i, c in enumerate(names, 1):
        fig.add_trace(go.Scatter(y=v["cumulative"][c], line=dict(color=BLUE, width=2), showlegend=False), 1, i)
        fig.add_hline(y=float(data["cac"][c]), line_dash="dash", line_color=GRAY, row=1, col=i)
    show(fig, 300)
    st.dataframe(e[["channel", "installs", "ltv", "cac", "ratio", "low", "high", "payer_rate"]].round(3), width="stretch", hide_index=True)
with payers:
    a, b = st.columns(2)
    a.subheader("Какую часть покупок дают самые крупные плательщики")
    with a:
        show(go.Figure(go.Scatter(x=list(range(1, 101)), y=v["concentration"]["share"], line=dict(color=BLUE, width=2))), yaxis_tickformat=".0%", yaxis_rangemode="tozero", xaxis_title="Топ плательщиков, %")
    b.subheader("Что покупают")
    items = pd.DataFrame(v["items"])
    with b:
        show(go.Figure([go.Bar(y=items["item"], x=items[c], name=n, orientation="h", marker_color=color) for c, n, color in (("revenue_share", "Доля в доходе", BLUE), ("purchase_share", "Доля в числе покупок", ORANGE))]), xaxis_tickformat=".0%", yaxis_autorange="reversed", legend=dict(orientation="h", y=1.12))
with churn:
    c = data["results"]["churn_model"]
    st.caption("Фильтры на этот раздел не действуют. Уход: ни одной сессии на 8–30-й день. Признаки берутся только из первой недели.")
    cols = st.columns(3)
    cols[0].metric("ROC AUC модели", num(c["roc_auc"], 2), help=f"95 % интервал {num(c['roc_auc_low'], 2)}–{num(c['roc_auc_high'], 2)}")
    cols[1].metric("Простое правило: активные дни", num(c["auc_rule"], 2))
    cols[2].metric("Уходят в среднем", f"{num(100 * c['churn_rate'], 1)} %")
    st.subheader("Фактический уход по группам риска")
    show(px.bar(data["deciles"], x="decile", y="actual", color_discrete_sequence=[BLUE], text_auto=".0%"), yaxis_tickformat=".0%", xaxis_title="Группа риска: 1 – низкий, 10 – высокий", yaxis_title=None, xaxis_dtick=1)
    st.info("Модель слабая: первая неделя почти не предсказывает, вернётся ли игрок. Её можно использовать для приоритета рассылок, но не для решений по отдельным игрокам.")
