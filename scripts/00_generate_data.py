"""
00_generate_data.py — Synthetic dataset generator for "Idle Empire" mobile idle-RPG.

Deterministic (seed=42). Regenerates data/*.csv in this repository.

Domain assumptions (documented for the README):
- Product: F2P mobile idle-RPG, 24 months of install window: 2024-01-01 .. 2025-12-31,
  ~60,000 installs. Observation window for D30/D90 metrics ends 2025-12-31, so the
  "fully observable" population is users installed by 2025-11-30.
- Acquisition channels (share of installs) and CAC ($/install, midpoint of market range):
    Organic      30%  CAC  0.00
    Apple ASA    15%  CAC  3.50   (range ~3.0-4.0)
    Google UA    20%  CAC  2.50   (range ~2.0-3.0)
    TikTok Ads   15%  CAC  2.00   (range ~1.5-2.5)
    Meta         12%  CAC  1.50   (range ~1.0-2.0)
    UGC/creator  08%  CAC  1.20   (range ~0.8-1.5)
- Retention model: each user has a latent "quality" q ~ Beta(2.0, 2.5) (mean ~0.44) and a
  channel multiplier. Retention probability on day d (d>=1):
      p_d = q * mult_channel / (d+1)**0.85
  Blended rates land at D1 ~ 25%, D7 ~ 7.6%, D30 ~ 4.1%, D90 ~ 1.0% of the users
  whose sessions are tracked (see the next item) - never divide by all 60,000 installs.
  Channel multipliers: Organic 1.25, ASA 1.10, Meta 1.00, Google 0.95, UGC 0.90, TikTok 0.75.
- Sessions: for sampled players (first 18,000 user ids, so data/ stays under 60 MB) we
  materialize a session row on every day the user is active in the first 90 days
  (max 90 active days). session_min ~ 3 + Exp(4), min 0.5; first-day sessions +50%.
- IAP: payer probability per user base ~2.2-4.3% (whales 90%, loyal 30%), whales =
  0.6% of installs. Payers make 1-8 purchases (whales 3-9). Item price grid
  [0.99, 1.99, 2.99, 4.99, 9.99, 19.99, 49.99, 199.99] with heavy-tailed spend:
  per-purchase amount = price * min(LogNormal(mu, sigma), cap), mu/sigma/cap depend
  on segment (whale 0.5/0.9/6.0, loyal 0.4/0.7/4.0, regular 0.3/0.6/3.0)
  -> the top 1% of all installs (about 23% of payers) drive ~77% of total IAP.
- Ads: daily ad events for sampled users; impressions ~ Poisson(6) for non-payers,
  Poisson(2) for payers (fewer ad slots once paying); rewarded videos ~ Poisson(1.5).
  Ad revenue assumed at $0.002 per impression and $0.005 per
  rewarded video — revenue factors used in notebooks/dashboard.
- Country mix RU/US/DE/JP/BR = 30/25/15/10/20 (RU-first market), OS iOS/Android = 45/55,
  device tier low/mid/high = 40/40/20.

Output files (repo-relative data/):
  users.csv, sessions.csv, iap_purchases.csv, ads_events.csv, cac.csv
"""
import os
import numpy as np
import pandas as pd

SEED = 42
OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

N_USERS = 60_000
OBS_END = pd.Timestamp("2025-12-31")
SESSION_SAMPLE = 18_000  # users materialized in sessions/ads tables

CHANNELS = ["Organic", "Apple ASA", "Google UA", "TikTok Ads", "Meta", "UGC"]
CHANNEL_SHARES = [0.30, 0.15, 0.20, 0.15, 0.12, 0.08]
CAC = {"Organic": 0.0, "Apple ASA": 3.50, "Google UA": 2.50,
       "TikTok Ads": 2.00, "Meta": 1.50, "UGC": 1.20}
CHAN_MULT = {"Organic": 1.25, "Apple ASA": 1.10, "Meta": 1.00,
             "Google UA": 0.95, "UGC": 0.90, "TikTok Ads": 0.75}

COUNTRIES = ["RU", "US", "DE", "JP", "BR"]
COUNTRY_SHARES = [0.30, 0.25, 0.15, 0.10, 0.20]
OS_LIST = ["iOS", "Android"]
OS_SHARES = [0.45, 0.55]
TIERS = ["low", "mid", "high"]
TIER_SHARES = [0.40, 0.40, 0.20]

IAP_ITEMS = ["Starter Pack", "Gem Pack S", "Gem Pack L", "Season Pass",
             "Legendary Chest", "VIP Bundle", "Mythic Gacha", "Founder Set"]
IAP_PRICES = [0.99, 1.99, 2.99, 4.99, 9.99, 19.99, 49.99, 199.99]
IAP_ITEM_P = [0.22, 0.20, 0.15, 0.08, 0.15, 0.09, 0.07, 0.04]


def build_users(rng: np.random.Generator) -> pd.DataFrame:
    user_id = np.arange(1, N_USERS + 1)
    days = (OBS_END - pd.Timestamp("2024-01-01")).days  # 730 days
    base_dates = pd.to_datetime("2024-01-01") + pd.to_timedelta(rng.integers(0, days + 1, N_USERS), unit="D")
    install = base_dates[rng.permutation(N_USERS)]  # decouple user_id from install date
    channel = rng.choice(CHANNELS, N_USERS, p=CHANNEL_SHARES)
    return pd.DataFrame({
        "user_id": user_id,
        "install_date": install.strftime("%Y-%m-%d"),
        "install_month": install.strftime("%Y-%m"),
        "channel": channel,
        "country": rng.choice(COUNTRIES, N_USERS, p=COUNTRY_SHARES),
        "os": rng.choice(OS_LIST, N_USERS, p=OS_SHARES),
        "device_tier": rng.choice(TIERS, N_USERS, p=TIER_SHARES),
    })


def active_days_until(user_install: pd.Timestamp, days_available: int,
                      q: float, mult: float, rng: np.random.Generator) -> np.ndarray:
    """Boolean array of length min(days_available, 91): active on day d (d=0..90)."""
    d = np.arange(0, days_available)
    d = d[d < 91]
    if len(d) == 0:
        return np.zeros(0, bool)
    p = np.ones_like(d, dtype=float)
    tail = d >= 1
    p[tail] = q * mult / ((d[tail] + 1) ** 0.85)
    p = np.clip(p, 0.0, 0.98)
    active = rng.random(len(d)) < p
    # a few loyal users come back later (comeback bump on day 30/60)
    loyal = rng.random() < 0.02
    if loyal:
        for bump in (30, 60, 80):
            if bump < len(d):
                active[d == bump] = True
    return active


def build_sessions(users: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    sampled = users[users["user_id"] <= SESSION_SAMPLE].copy()
    sampled = sampled[sampled["install_date"].map(pd.Timestamp) <= OBS_END]
    q = rng.beta(2.0, 2.5, len(sampled))  # latent user quality, mean ~0.44
    mult = sampled["channel"].map(CHAN_MULT).to_numpy()
    install = sampled["install_date"].map(pd.Timestamp).to_numpy()

    rows = []
    for i in range(len(sampled)):
        days_available = (OBS_END - install[i]).days + 1
        act = active_days_until(install[i], days_available, q[i], mult[i], rng)
        if len(act) == 0:
            continue
        d = np.where(act)[0]
        base_min = 3.0 + rng.exponential(4.0, len(d))
        base_min[d == 0] *= 1.5
        dates = install[i] + pd.to_timedelta(d, unit="D")
        rows.append(pd.DataFrame({
            "user_id": int(sampled.loc[i, "user_id"]),
            "date": dates.astype("datetime64[ns]").astype(str),
            "session_min": np.round(np.maximum(base_min, 0.5), 2),
            "is_first_day": (d == 0).astype(int),
        }))
    out = pd.concat(rows, ignore_index=True)
    out["date"] = out["date"].map(pd.Timestamp)
    return out[["user_id", "date", "session_min", "is_first_day"]]


def build_iap(users: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    is_whale = rng.random(N_USERS) < 0.006     # ~0.6% of all users are whales
    is_loyal = (~is_whale) & (rng.random(N_USERS) < 0.02)
    payer_p = np.where(is_whale, 0.9, np.where(is_loyal, 0.30, 0.022))
    is_payer = rng.random(N_USERS) < payer_p
    # tier boost: high-tier devices pay a bit more
    tier_boost = users["device_tier"].map({"low": 0.8, "mid": 1.0, "high": 1.3})
    is_payer = is_payer | (rng.random(N_USERS) < 0.012 * tier_boost.to_numpy() * (1 - is_payer.astype(int)))

    install = users["install_date"].map(pd.Timestamp).to_numpy()
    n_purch = np.zeros(N_USERS, int)
    n_purch[is_payer & is_whale] = rng.integers(3, 9, int((is_payer & is_whale).sum()))
    mid = is_payer & is_loyal & ~is_whale
    n_purch[mid] = rng.integers(2, 7, int(mid.sum()))
    regular = is_payer & ~is_loyal & ~is_whale
    n_purch[regular] = rng.integers(1, 5, int(regular.sum()))

    # per-user spend tail: whales get the fatter multiplier
    user_mult_mu = np.where(is_whale, 0.5, np.where(is_loyal, 0.4, 0.3))[np.where(n_purch > 0)[0]]
    user_mult_sigma = np.where(is_whale, 0.9, np.where(is_loyal, 0.7, 0.6))[np.where(n_purch > 0)[0]]
    user_mult_cap = np.where(is_whale, 6.0, np.where(is_loyal, 4.0, 3.0))[np.where(n_purch > 0)[0]]
    price_lookup = {item: price for item, price in zip(IAP_ITEMS, IAP_PRICES)}

    rows = []
    for k, i in enumerate(np.where(n_purch > 0)[0]):
        n = int(n_purch[i])
        day_off = np.sort(rng.exponential(12.0, n))
        day_off = np.minimum(day_off, (OBS_END - install[i]).days).astype(int)
        keep = day_off >= 0
        day_off = day_off[keep]
        n = len(day_off)
        if n == 0:
            continue
        items = rng.choice(IAP_ITEMS, n, p=IAP_ITEM_P)
        mult = np.minimum(rng.lognormal(user_mult_mu[k], user_mult_sigma[k], n), user_mult_cap[k])
        base_prices = np.array([price_lookup[it] for it in items])
        amounts = np.round(np.minimum(base_prices * mult, 4000.0), 2)
        ts = install[i] + pd.to_timedelta(day_off, unit="D") + pd.to_timedelta(
            rng.integers(0, 86400, n), unit="s")
        rows.append(pd.DataFrame({
            "user_id": int(users.loc[i, "user_id"]),
            "ts": ts.astype("datetime64[ns]").astype(str),
            "amount_usd": amounts,
            "iap_item": items,
        }))
    out = pd.concat(rows, ignore_index=True)
    out["ts"] = out["ts"].map(pd.Timestamp)
    return out[["user_id", "ts", "amount_usd", "iap_item"]]


def build_ads(users: pd.DataFrame, sessions: pd.DataFrame,
              payer_ids: set, rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for uid in sessions["user_id"].unique():
        days = sessions.loc[sessions["user_id"] == uid, "date"]
        per_day = 2 if uid in payer_ids else 6   # payers see fewer interstitials
        imp = rng.poisson(per_day, len(days))
        rw = rng.poisson(1.5, len(days))
        m = (imp > 0) | (rw > 0)
        rows.append(pd.DataFrame({
            "user_id": int(uid),
            "date": days[m].astype("datetime64[ns]").astype(str),
            "impressions": imp[m],
            "rewarded_videos": rw[m],
        }))
    out = pd.concat(rows, ignore_index=True)
    out["date"] = out["date"].map(pd.Timestamp)
    return out[["user_id", "date", "impressions", "rewarded_videos"]]


def main() -> None:
    rng = np.random.default_rng(SEED)
    os.makedirs(OUT_DIR, exist_ok=True)

    users = build_users(rng)
    sessions = build_sessions(users, rng)
    purchases = build_iap(users, rng)
    payer_ids = set(purchases["user_id"].unique())
    ads = build_ads(users, sessions, payer_ids, rng)

    cac_df = pd.DataFrame({"channel": list(CAC), "cac": [CAC[c] for c in CAC]})

    users.to_csv(os.path.join(OUT_DIR, "users.csv"), index=False, lineterminator="\n")
    sessions.to_csv(os.path.join(OUT_DIR, "sessions.csv"), index=False, lineterminator="\n")
    purchases.to_csv(os.path.join(OUT_DIR, "iap_purchases.csv"), index=False, lineterminator="\n")
    ads.to_csv(os.path.join(OUT_DIR, "ads_events.csv"), index=False, lineterminator="\n")
    cac_df.to_csv(os.path.join(OUT_DIR, "cac.csv"), index=False, lineterminator="\n")

    pay_rate = len(payer_ids) / len(users)
    print(f"users={len(users)} sessions={len(sessions)} purchases={len(purchases)} ads={len(ads)}")
    print(f"payer_rate={pay_rate:.3%}")


if __name__ == "__main__":
    main()
