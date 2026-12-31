"""Metrics for one dashboard selection. Shared by the HTML dashboard and the Streamlit app.

Sessions and ads are tracked only for the first 18,000 users, so retention and ad revenue
use tracked users, while installs and purchases use everyone.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PERIODS = ["all", "2025", "2024"]
SYSTEMS = ["iOS", "Android"]
DAYS = [1, 3, 7, 14, 30, 60, 90]
OBS_END = pd.Timestamp("2025-12-31")
TRACKED_MAX_ID = 18_000


def load() -> dict:
    data, results = ROOT / "data", ROOT / "results"
    users = pd.read_csv(data / "users.csv", parse_dates=["install_date"])
    sessions = pd.read_csv(data / "sessions.csv", parse_dates=["date"], usecols=["user_id", "date"])
    purchases = pd.read_csv(data / "iap_purchases.csv", parse_dates=["ts"])
    ads = pd.read_csv(data / "ads_events.csv", usecols=["user_id", "impressions", "rewarded_videos"])
    users["observed"], users["tracked"] = (OBS_END - users["install_date"]).dt.days, users["user_id"] <= TRACKED_MAX_ID
    users["iap"] = users["user_id"].map(purchases.groupby("user_id")["amount_usd"].sum()).fillna(0)
    ads["revenue"] = ads["impressions"] * 0.002 + ads["rewarded_videos"] * 0.005
    users["ad"] = users["user_id"].map(ads.groupby("user_id")["revenue"].sum()).fillna(0)
    install = users.set_index("user_id")["install_date"]
    sessions["day"] = (sessions["date"] - sessions["user_id"].map(install)).dt.days
    purchases["day"] = (purchases["ts"].dt.normalize() - purchases["user_id"].map(install)).dt.days
    return {"users": users, "sessions": sessions[["user_id", "day"]], "purchases": purchases, "cac": pd.read_csv(data / "cac.csv").set_index("channel")["cac"],
            "results": json.loads((results / "metrics.json").read_text(encoding="utf-8")), "deciles": pd.read_csv(results / "churn_deciles.csv"),
            "drivers": pd.read_csv(results / "churn_drivers.csv")}


def view(d: dict, period: str = "all", system: str = "all") -> dict:
    u = d["users"]
    if period != "all":
        u = u[u["install_month"].str.startswith(period)]
    if system != "all":
        u = u[u["os"] == system]
    cac, tracked = d["cac"], u[u["tracked"]]
    # merge brings the user's attributes to every session / purchase of the selection
    s = d["sessions"].merge(tracked[["user_id", "channel", "observed"]], on="user_id")
    p = d["purchases"].merge(u[["user_id", "channel", "observed"]], on="user_id")

    observed, active = np.sort(tracked["observed"].to_numpy()), s.groupby("day")["user_id"].nunique()
    eligible = lambda day: len(observed) - np.searchsorted(observed, day)
    curve = [float(active.get(day, 0) / eligible(day)) for day in range(91)]
    channels = list(cac.index)
    base = {(c, n): int(((tracked["channel"] == c) & (tracked["observed"] >= n)).sum()) for c in channels for n in DAYS}
    hits = s[s["day"].isin(DAYS)].groupby(["channel", "day"]).size()
    heat = [{"channel": c, "day": n, "users": base[c, n], "rate": float(hits.get((c, n), 0) / base[c, n])} for c in channels for n in DAYS]

    rng, economics = np.random.default_rng(42), []
    for c in channels:
        x, ad = u.loc[u["channel"] == c, "iap"].to_numpy(), tracked.loc[tracked["channel"] == c, "ad"].mean()
        boot = np.array([x[rng.integers(0, len(x), len(x))].mean() for _ in range(400)]) + ad
        low, high = np.percentile(boot, [2.5, 97.5])
        economics.append({"channel": c, "installs": len(x), "ltv": x.mean() + ad, "cac": float(cac[c]), "payer_rate": float((x > 0).mean()),
                          **({"ratio": (x.mean() + ad) / cac[c], "low": low / cac[c], "high": high / cac[c]} if cac[c] else {"ratio": None, "low": None, "high": None})})

    mature = u[u["observed"] >= 90].groupby("channel").size()
    daily = p[(p["observed"] >= 90) & (p["day"] <= 90)].pivot_table(index="day", columns="channel", values="amount_usd", aggfunc="sum").reindex(index=range(91), columns=channels).fillna(0)
    cumulative = daily.cumsum() / mature.reindex(channels)
    payback = {}
    for c in channels:
        reached = cumulative.index[cumulative[c] >= cac[c]]
        payback[c] = int(reached[0]) if cac[c] and len(reached) else None

    spend = u.loc[u["iap"] > 0, "iap"].sort_values(ascending=False).to_numpy()
    grid = np.arange(1, 101)
    items = p.groupby("iap_item").agg(revenue=("amount_usd", "sum"), purchases=("amount_usd", "size")).sort_values("revenue", ascending=False)
    ltv = u["iap"].mean() + tracked["ad"].mean()
    return {"kpi": {"installs": len(u), "d1": curve[1], "d7": curve[7], "d30": curve[30], "ltv": ltv, "payer_rate": float((u["iap"] > 0).mean()), "revenue": u["iap"].sum(),
                    "arppu": float(spend.mean()), "ltv_cac": ltv / u["channel"].map(cac).mean()},
            "curve": curve, "heat": heat, "economics": sorted(economics, key=lambda r: -(r["ratio"] or 0)),
            "cumulative": {c: [round(v, 3) for v in cumulative[c]] for c in channels}, "payback": payback,
            "concentration": {"payers": len(spend), "share": [float(spend[:max(1, round(len(spend) * g / 100))].sum() / spend.sum()) for g in grid]},
            "items": [{"item": k, "revenue_share": r.revenue / items["revenue"].sum(), "purchase_share": r.purchases / items["purchases"].sum(), "avg": r.revenue / r.purchases} for k, r in items.iterrows()]}
