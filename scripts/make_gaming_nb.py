#!/usr/bin/env python3
"""Build and execute the four project notebooks (Python/01..04).

    python scripts/make_gaming_nb.py

The notebooks are ordinary .ipynb files and can also be run by hand in Jupyter, in order.
"""
from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor
from nbformat.v4 import new_code_cell as code, new_markdown_cell as md, new_notebook

NB_DIR = Path(__file__).resolve().parents[1] / "Python"

SETUP = '''import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

DATA, PROC, RESULTS = Path("../data"), Path("../data/processed"), Path("../results")
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#8a8a8a"
OBS_END = pd.Timestamp("2025-12-31")      # last day of observation
plt.rcParams.update({"figure.figsize": (9, 3.8), "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e7e7e7", "axes.axisbelow": True, "axes.titleweight": "bold",
                     "axes.titlelocation": "left"})
pd.options.display.float_format = "{:,.3f}".format'''

SAVE_METRICS = '''def save_metrics(section, values):
    """Merge one section into results/metrics.json (read by the README and the dashboard)."""
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / "metrics.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[section] = {k: (round(float(v), 6) if isinstance(v, (float, np.floating)) else int(v) if isinstance(v, np.integer) else v)
                     for k, v in values.items()}
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8", newline="\\n")'''

NB = {}

NB["01_data_validation"] = [
    md("# 01. Data validation\n\nEvery check below is an assertion: if the data breaks a rule, the notebook stops."),
    code(SETUP),
    code('''users = pd.read_csv(DATA / "users.csv", parse_dates=["install_date"])
sessions = pd.read_csv(DATA / "sessions.csv", parse_dates=["date"])
purchases = pd.read_csv(DATA / "iap_purchases.csv", parse_dates=["ts"])
ads = pd.read_csv(DATA / "ads_events.csv", parse_dates=["date"])
cac = pd.read_csv(DATA / "cac.csv")
pd.DataFrame({n: {"rows": len(t), "columns": t.shape[1], "missing values": int(t.isna().sum().sum())}
              for n, t in {"users": users, "sessions": sessions, "iap_purchases": purchases, "ads_events": ads, "cac": cac}.items()}).T'''),
    code('''s = sessions.merge(users[["user_id", "install_date"]], on="user_id")
p = purchases.merge(users[["user_id", "install_date"]], on="user_id")
checks = {
    "user_id is unique": users["user_id"].is_unique,
    "sessions, purchases and ads reference known users": all(t["user_id"].isin(users["user_id"]).all() for t in (sessions, purchases, ads)),
    "one session row per user per day": not sessions.duplicated(["user_id", "date"]).any(),
    "no session or purchase before install": (s["date"] >= s["install_date"]).all() and (p["ts"] >= p["install_date"]).all(),
    "nothing after the observation end": sessions["date"].max() <= OBS_END and purchases["ts"].max() < OBS_END + pd.Timedelta(days=1),
    "purchase amounts are positive": (purchases["amount_usd"] > 0).all(),
    "every channel has a CAC": set(users["channel"]) == set(cac["channel"]),
}
report = pd.Series(checks, name="passed").to_frame()
assert report["passed"].all(), report[~report["passed"]]
report'''),
    md("## Tracking coverage: the trap in this dataset\n\nSessions and ads are recorded only for the first 18,000 user ids, while installs and purchases cover all 60,000. "
       "Dividing active users by **all** installs would understate retention by more than three times."),
    code('''covered = users["user_id"] <= 18_000
seen = users["user_id"].isin(sessions["user_id"])
assert not (seen & ~covered).any()
print(f"Users with session tracking: {covered.sum():,} of {len(users):,} ({covered.mean():.0%})")
mix = pd.DataFrame({"tracked": users[covered]["channel"].value_counts(normalize=True), "all users": users["channel"].value_counts(normalize=True)}) * 100
print("Channel mix is the same in both groups, so the tracked sample is representative:")
mix'''),
]

NB["02_data_processing"] = [
    md("# 02. Data processing\n\nDefinitions used everywhere below:\n\n"
       "- **D-N retention** = share of tracked users active exactly on day N, among those installed at least N days before the end of observation.\n"
       "- **LTV** = in-app purchases per install (all users) + ad revenue per install (tracked users only, because ads are logged only for them).\n"
       "- **LTV on day N** counts only users observed for 90 full days, so that recent installs do not pull the curve down.\n"
       "- **Ad revenue** = impressions x $0.002 + rewarded videos x $0.005."),
    code(SETUP),
    code('''users = pd.read_csv(DATA / "users.csv", parse_dates=["install_date"])
sessions = pd.read_csv(DATA / "sessions.csv", parse_dates=["date"])
purchases = pd.read_csv(DATA / "iap_purchases.csv", parse_dates=["ts"])
ads = pd.read_csv(DATA / "ads_events.csv", parse_dates=["date"])
PROC.mkdir(exist_ok=True)

ads["ad_revenue"] = ads["impressions"] * 0.002 + ads["rewarded_videos"] * 0.005
features = users.copy()
features["is_tracked"] = features["user_id"] <= 18_000
features["days_observed"] = (OBS_END - features["install_date"]).dt.days
features["iap_revenue"] = features["user_id"].map(purchases.groupby("user_id")["amount_usd"].sum()).fillna(0).round(2)
features["purchases"] = features["user_id"].map(purchases.groupby("user_id").size()).fillna(0).astype(int)
features["ad_revenue"] = features["user_id"].map(ads.groupby("user_id")["ad_revenue"].sum()).fillna(0).round(4)
s = sessions.merge(users[["user_id", "install_date"]], on="user_id")
s["day"] = (s["date"] - s["install_date"]).dt.days
features["active_days"] = features["user_id"].map(s.groupby("user_id").size())
features["max_day_active"] = features["user_id"].map(s.groupby("user_id")["day"].max())
features.loc[features["is_tracked"], ["active_days", "max_day_active"]] = features.loc[features["is_tracked"], ["active_days", "max_day_active"]].fillna(0)
features.to_csv(PROC / "user_features.csv", index=False, lineterminator="\\n")     # empty activity = not tracked, never zero
features.head()'''),
    code('''def retention(frame, day):
    base = frame[frame["is_tracked"] & (frame["days_observed"] >= day)]
    active = s.loc[s["day"] == day, "user_id"]
    return base["user_id"].isin(active).mean() if len(base) else np.nan

curve = pd.DataFrame({"day": range(91), "retention": [retention(features, d) for d in range(91)]})
curve.round(5).to_csv(PROC / "retention_curve.csv", index=False, lineterminator="\\n")
cohort = features.groupby("install_month").agg(installs=("user_id", "count"), payers=("iap_revenue", lambda x: int((x > 0).sum())), iap_revenue=("iap_revenue", "sum")).reset_index()
for d in (1, 7, 30):
    cohort[f"d{d}_retention"] = [retention(g, d) for _, g in features.groupby("install_month")]
cohort["iap_per_install"] = cohort["iap_revenue"] / cohort["installs"]
cohort = cohort.rename(columns={"install_month": "cohort_month"})
cohort.round(4).to_csv(PROC / "cohort_analysis.csv", index=False, lineterminator="\\n")
cohort.tail(6)'''),
]

NB["03_analysis"] = [
    md("# 03. Retention, unit economics and concentration of revenue"),
    code(SETUP), code(SAVE_METRICS),
    code('''from scipy import stats

features = pd.read_csv(PROC / "user_features.csv", parse_dates=["install_date"])
sessions = pd.read_csv(DATA / "sessions.csv", parse_dates=["date"])
purchases = pd.read_csv(DATA / "iap_purchases.csv", parse_dates=["ts"])
cac = pd.read_csv(DATA / "cac.csv").set_index("channel")["cac"]
curve = pd.read_csv(PROC / "retention_curve.csv").set_index("day")["retention"]
s = sessions.merge(features[["user_id", "install_date", "channel", "days_observed"]], on="user_id")
s["day"] = (s["date"] - s["install_date"]).dt.days
tracked = features[features["is_tracked"]]
save_metrics("kpi", {"installs": len(features), "tracked_users": len(tracked), "sessions": len(sessions), "purchases": len(purchases),
    "payers": int((features["iap_revenue"] > 0).sum()), "payer_rate": (features["iap_revenue"] > 0).mean(), "iap_revenue": features["iap_revenue"].sum(),
    "arppu": features.loc[features["iap_revenue"] > 0, "iap_revenue"].mean(), "iap_per_install": features["iap_revenue"].mean(), "ad_per_install": tracked["ad_revenue"].mean(),
    "ltv": features["iap_revenue"].mean() + tracked["ad_revenue"].mean(), "d1": curve[1], "d7": curve[7], "d30": curve[30], "d90": curve[90]})
print(f"D1 {curve[1]:.1%}, D7 {curve[7]:.1%}, D30 {curve[30]:.1%}, D90 {curve[90]:.1%}")'''),
    md("## 1. Retention"),
    code('''DAYS = [1, 3, 7, 14, 30, 60, 90]
def by_channel(day):
    base = tracked[tracked["days_observed"] >= day]
    active = set(s.loc[s["day"] == day, "user_id"])
    return base["user_id"].isin(active).groupby(base["channel"]).mean()
matrix = pd.DataFrame({f"D{d}": by_channel(d) for d in DAYS}).sort_values("D1", ascending=False)
save_metrics("retention_by_channel", {f"{c}_{d}": matrix.loc[c, d] for c in matrix.index for d in ("D1", "D7", "D30")})
plt.plot(curve.index[1:], 100 * curve[1:], color=BLUE, lw=2); plt.ylim(0); plt.title("Retention, % of tracked users active on day N"); plt.xlabel("days since install"); plt.show()
(100 * matrix).round(1)'''),
    md("The bumps on days 30, 60 and 80 come from a small group of loyal players that the generator brings back on those days."),
    md("## 2. LTV against acquisition cost\n\nPurchases are extremely uneven, so the average alone is misleading. A bootstrap shows how far the channel LTV could move by chance."),
    code('''rng = np.random.default_rng(42)
ad_ltv = tracked.groupby("channel")["ad_revenue"].mean()
rows = {}
for channel, group in features.groupby("channel"):
    x = group["iap_revenue"].to_numpy()
    boot = np.array([x[rng.integers(0, len(x), len(x))].mean() for _ in range(1000)]) + ad_ltv[channel]
    low, high = np.percentile(boot, [2.5, 97.5])
    c = cac[channel]
    rows[channel] = {"installs": len(x), "ltv": x.mean() + ad_ltv[channel], "ltv_low": low, "ltv_high": high, "cac": c, "ltv_cac": (x.mean() + ad_ltv[channel]) / c if c else np.nan,
                     "ltv_cac_low": low / c if c else np.nan, "ltv_cac_high": high / c if c else np.nan, "profit_per_install": x.mean() + ad_ltv[channel] - c, "payer_rate": (x > 0).mean()}
economics = pd.DataFrame(rows).T.sort_values("ltv_cac", ascending=False)
economics["total_profit"] = economics["profit_per_install"] * economics["installs"]
economics.round(5).to_csv(RESULTS / "channel_economics.csv", index_label="channel", lineterminator="\\n")
paid = economics[economics["cac"] > 0]
blended = (features["iap_revenue"].sum() + tracked["ad_revenue"].mean() * len(features)) / (features["channel"].map(cac).sum())
save_metrics("economics", {**{f"{c}_{k}": economics.loc[c, k] for c in economics.index for k in ("ltv", "cac")}, **{f"{c}_{k}": paid.loc[c, k] for c in paid.index for k in ("ltv_cac", "ltv_cac_low", "ltv_cac_high")},
    "total_spend": features["channel"].map(cac).sum(), "blended_ltv_cac": blended})
economics'''),
    code('''p = purchases.merge(features[["user_id", "install_date", "channel", "days_observed"]], on="user_id")
p["day"] = (p["ts"].dt.normalize() - p["install_date"]).dt.days
mature = features[features["days_observed"] >= 90]
grid = range(91)
cum = pd.DataFrame({c: p[(p["days_observed"] >= 90) & (p["channel"] == c)].groupby("day")["amount_usd"].sum().reindex(grid, fill_value=0).cumsum() / (mature["channel"] == c).sum() for c in economics.index})
payback = {c: (int((cum[c] >= cac[c]).idxmax()) if (cum[c] >= cac[c]).any() else None) for c in paid.index}
save_metrics("payback_days", payback)
fig, axes = plt.subplots(1, len(paid), figsize=(13, 3), sharey=True)
for ax, c in zip(axes, paid.index):
    ax.plot(cum[c], color=BLUE, lw=2); ax.axhline(cac[c], color=GRAY, ls="--", lw=1.2); ax.set_title(f"{c}: " + (f"day {payback[c]}" if payback[c] is not None else "not in 90 days"), fontsize=10)
fig.suptitle("Purchases per install by day (blue) against CAC (dashed), $", x=0.01, ha="left"); plt.tight_layout(); plt.show()'''),
    md("## 3. Is there a real difference between channels and platforms?"),
    code('''groups = [g["iap_revenue"].to_numpy() for _, g in features.groupby("channel")]
p_channel = stats.kruskal(*groups).pvalue
ios, android = (features.loc[features["os"] == o, "iap_revenue"] for o in ("iOS", "Android"))
p_os = stats.ttest_ind(ios, android, equal_var=False).pvalue
tier = features.groupby("device_tier")["iap_revenue"].agg(payer_rate=lambda x: (x > 0).mean(), iap_per_install="mean").loc[["low", "mid", "high"]]
p_tier = stats.chi2_contingency(pd.crosstab(features["device_tier"], features["iap_revenue"] > 0))[1]
r = tracked[tracked["days_observed"] >= 7]
p_ret = stats.chi2_contingency(pd.crosstab(r["channel"], r["user_id"].isin(s.loc[s["day"] == 7, "user_id"])))[1]
save_metrics("tests", {"p_revenue_by_channel": p_channel, "p_revenue_by_os": p_os, "p_payer_rate_by_tier": p_tier, "p_d7_by_channel": p_ret, **{f"payer_rate_{t}": tier.loc[t, "payer_rate"] for t in tier.index}})
print(f"Revenue per user: channels p = {p_channel:.2f}, iOS vs Android p = {p_os:.2f}")
print(f"D7 retention by channel p = {p_ret:.2g}; payer rate by device tier p = {p_tier:.2g}")
tier'''),
    md("## 4. Concentration of revenue\n\nThe base matters: the top 1% of **payers** is 26 people, the top 1% of **all installs** is 600 people, almost a quarter of everyone who ever paid."),
    code('''payers = features.loc[features["iap_revenue"] > 0, "iap_revenue"].sort_values(ascending=False).to_numpy()
share = lambda n: payers[:n].sum() / payers.sum()
n1, n10 = round(len(payers) * 0.01), round(len(payers) * 0.10)
save_metrics("concentration", {"payers": len(payers), "top1pct_payers_n": n1, "top1pct_payers_share": share(n1), "top10pct_payers_n": n10, "top10pct_payers_share": share(n10),
                               "top1pct_installs_n": 600, "top1pct_installs_share": share(600), "median_payer": float(np.median(payers))})
plt.plot(np.arange(1, len(payers) + 1) / len(payers) * 100, payers.cumsum() / payers.sum() * 100, color=BLUE, lw=2); plt.title("Cumulative share of purchases, %"); plt.xlabel("top payers, %"); plt.ylim(0); plt.show()
print(f"Top 1% of payers ({n1}): {share(n1):.1%}; top 10% ({n10}): {share(n10):.1%}; top 1% of installs (600): {share(600):.1%}")'''),
]

NB["04_churn_prediction"] = [
    md("# 04. Who will not come back after the first week\n\n"
       "**Why not `max_day_active <= 7`.** If the label is built from `max_day_active` and the same column is a feature, the model reads the answer and scores AUC 1.0. Untracked users (70% of the base) would also be labelled as churned.\n\n"
       "Here the features come from days 0-7 only, and the label is about days **8-30**: churn = no session in that window. Only tracked users with at least 30 days of observation are included."),
    code(SETUP), code(SAVE_METRICS),
    code('''features = pd.read_csv(PROC / "user_features.csv", parse_dates=["install_date"])
sessions = pd.read_csv(DATA / "sessions.csv", parse_dates=["date"])
ads = pd.read_csv(DATA / "ads_events.csv", parse_dates=["date"])
purchases = pd.read_csv(DATA / "iap_purchases.csv", parse_dates=["ts"])
base = features[features["is_tracked"] & (features["days_observed"] >= 30)].set_index("user_id")

def with_day(t, column):
    t = t[t["user_id"].isin(base.index)].copy()
    t["day"] = (t[column].dt.normalize() - t["user_id"].map(base["install_date"])).dt.days
    return t
s, a, p = with_day(sessions, "date"), with_day(ads, "date"), with_day(purchases, "ts")
week_s, week_a, week_p = s[s["day"] <= 7], a[a["day"] <= 7], p[p["day"] <= 7]
X = pd.DataFrame(index=base.index)
X["active_days"] = week_s.groupby("user_id").size()
X["last_active_day"] = week_s.groupby("user_id")["day"].max()
X["total_minutes"] = week_s.groupby("user_id")["session_min"].sum()
X["avg_minutes"] = week_s.groupby("user_id")["session_min"].mean()
X["rewarded_videos"] = week_a.groupby("user_id")["rewarded_videos"].sum()
X["impressions"] = week_a.groupby("user_id")["impressions"].sum()
X["spend"] = week_p.groupby("user_id")["amount_usd"].sum()
X = X.fillna(0).join(pd.get_dummies(base[["channel", "os", "device_tier", "country"]], dtype=float))
y = (~X.index.isin(s.loc[s["day"].between(8, 30), "user_id"])).astype(int)
print(f"{len(X):,} users, {y.mean():.1%} never return on days 8-30")'''),
    code('''from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

test = (base["install_date"] >= "2025-06-01").to_numpy()        # learn on earlier cohorts, test on later ones
models = {"Rule: active days in week 1": None, "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.3)),
          "Random forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=30, random_state=42, n_jobs=-1)}
scores = {}
for name, m in models.items():
    scores[name] = -X.loc[test, "active_days"].to_numpy() if m is None else m.fit(X[~test], y[~test]).predict_proba(X[test])[:, 1]
auc = pd.Series({k: roc_auc_score(y[test], v) for k, v in scores.items()}, name="ROC AUC")
print(f"Train {(~test).sum():,} users, test {test.sum():,}")
auc.to_frame()'''),
    code('''best = auc.drop("Rule: active days in week 1").idxmax()
rng = np.random.default_rng(42); yt, score = y[test], scores[best]
boot = [roc_auc_score(yt[i], score[i]) for i in (rng.integers(0, len(yt), len(yt)) for _ in range(500))]
low, high = np.percentile(boot, [2.5, 97.5])
rank = pd.Series(score).rank(method="first")
decile = pd.DataFrame({"decile": pd.qcut(rank, 10, labels=range(1, 11)).astype(int), "actual": yt, "predicted": score}).groupby("decile").agg(users=("actual", "size"), actual=("actual", "mean"), predicted=("predicted", "mean"))
decile.round(5).to_csv(RESULTS / "churn_deciles.csv", lineterminator="\\n")
coef = pd.Series(models["Logistic regression"][-1].coef_[0], X.columns).sort_values(key=np.abs, ascending=False).head(8)
coef.rename("weight").round(5).to_csv(RESULTS / "churn_drivers.csv", index_label="feature", lineterminator="\\n")
save_metrics("churn_model", {"best_model": best, "roc_auc": auc[best], "roc_auc_low": low, "roc_auc_high": high, "auc_rule": auc.iloc[0], "churn_rate": yt.mean(), "test_users": int(test.sum()), "train_users": int((~test).sum()),
    "safest_decile_churn": decile["actual"].iloc[0], "riskiest_decile_churn": decile["actual"].iloc[-1]})
print(f"{best}: ROC AUC {auc[best]:.3f}, 95% interval {low:.3f}-{high:.3f}")
decile'''),
    code('''fig, axes = plt.subplots(1, 2, figsize=(12, 3.6))
axes[0].bar(decile.index, 100 * decile["actual"], color=BLUE, width=0.7); axes[0].set_title("Actual churn by predicted risk decile, %"); axes[0].set_xlabel("1 = lowest risk, 10 = highest"); axes[0].grid(axis="x", visible=False)
coef[::-1].plot.barh(ax=axes[1], color=[ORANGE if v > 0 else BLUE for v in coef[::-1]], title="What raises (orange) and lowers (blue) churn"); axes[1].grid(axis="y", visible=False)
plt.tight_layout(); plt.show()'''),
]


def main() -> None:
    NB_DIR.mkdir(exist_ok=True)
    for name, cells in NB.items():
        nb = new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                                                 "language_info": {"name": "python"}})
        for i, cell in enumerate(nb.cells):
            cell["id"] = f"{name[:2]}-{i:02d}"
        ExecutePreprocessor(timeout=600, kernel_name="python3").preprocess(nb, {"metadata": {"path": str(NB_DIR)}})
        for cell in nb.cells:
            cell.metadata.pop("execution", None)
        (NB_DIR / f"{name}.ipynb").write_text(nbformat.writes(nb) + "\n", encoding="utf-8", newline="\n")
        print("executed", name, flush=True)


if __name__ == "__main__":
    main()
