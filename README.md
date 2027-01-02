# Idle Empire: retention, LTV and ad payback

[Русская версия](README.ru.md)

A free-to-play mobile game: 60,000 installs over 2024–2025 from six acquisition channels. This project shows which ads pay off, where the game loses players, and who generates the revenue.

**[Open the interactive dashboard](https://Bek326.github.io/Gaming_LTV_Cohort_Analytics/)** · [All projects](https://Bek326.github.io/DA_Portfolio/)

<a href="https://Bek326.github.io/Gaming_LTV_Cohort_Analytics/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/dashboard_dark.png">
    <img src="images/dashboard.png" alt="Dashboard: findings, metrics, LTV to CAC by channel, retention curve, payback period" width="900">
  </picture>
</a>

## Key findings

| Finding | Numbers | What to do |
|---|---|---|
| Influencers and Meta return three times their cost; Apple ASA has not yet proven that it pays off | LTV:CAC of 3.2 and 3.0 versus 1.18 (95% interval 0.93–1.43) | Increase the influencer and Meta budgets; get the Apple ASA cost per install below $3 |
| Ad spend pays back quickly | Influencers in 5 days, Meta in 6, Google UA in 11, TikTok in 13, Apple ASA in 23 | Decide on the budget a month after launch |
| Three quarters of players do not return the next day | Retention of 25.2% on day 1, 7.6% on day 7, 4.1% on day 30 | Start with the first session and the tutorial |
| Revenue depends on a small group | 4.3% of players pay; 10% of payers generate 54% of purchase revenue; the Founder Set brings in 52% of revenue from 4% of purchases | Look after the biggest payers and offer low-priced bundles to the rest |
| Channels differ in cost per install, not in revenue per player | The difference in revenue between channels is not statistically significant (p = 0.45) | Lower the cost per install instead of looking for a "channel with rich players" |

## What's inside

| Folder | Contents |
|---|---|
| [`Python/`](Python) | Data validation, processing, analysis and churn prediction |
| [`sql/`](sql) | Schema, data loading and analytical queries for PostgreSQL |
| [`docs/`](docs) | HTML dashboard with filters, tooltips and a dark theme |
| [`app/`](app) | Streamlit dashboard (in Russian) |
| [`Power_BI/`](Power_BI), [`Tableau/`](Tableau) | Files for BI tools |
| [`scripts/`](scripts) | Data generation, notebook and dashboard builds |
| [`results/`](results) | Final metrics and model results |

The data is synthetic. [`scripts/00_generate_data.py`](scripts/00_generate_data.py) creates it with a fixed `seed=42`, so running it again gives the same files. The numbers demonstrate the method of analysis, not the results of a real company.

| File | Rows | Contents |
|---|---:|---|
| `data/users.csv` | 60,000 | Installs: date, channel, country, platform, device class |
| `data/sessions.csv` | 66,328 | Active days of the first 18,000 players |
| `data/iap_purchases.csv` | 7,844 | In-app purchases |
| `data/ads_events.csv` | 66,206 | Ad impressions and rewarded views |
| `data/cac.csv` | 6 | Cost per install by channel |

## How to run

Tested on Python 3.10. Run the commands from the project root.

```powershell
pip install -r requirements.txt
python -m streamlit run app/streamlit_dashboard.py
```

The HTML dashboard needs no installation: open `docs/index.html` in a browser.

To rebuild everything from scratch:

```powershell
python scripts/00_generate_data.py
python scripts/make_gaming_nb.py
python scripts/build_dashboard.py
```

The second command runs the notebooks and updates `data/processed/` and `results/`. The third builds the dashboard in English (`docs/index.html`) and Russian (`docs/ru.html`).

### SQL in PostgreSQL

```powershell
createdb -U postgres gaming
psql -U postgres -d gaming -f sql/01_create_tables.sql -f sql/02_load_data.sql -f sql/03_analysis_queries.sql
```

The first file recreates the project schemas. The second loads the CSV files and works only through `psql`. You can run the queries in the third file one at a time in pgAdmin or DBeaver.

Eight queries: retention by channel, LTV versus CAC, payback day, revenue concentration, monthly cohorts, share of payers, device class, and product sales.

### Power BI and Tableau

- [`Power_BI/HOWTO.md`](Power_BI/HOWTO.md): ready-made Power Query queries, DAX measures, relationships and control totals for checking (in Russian).
- [`Tableau/Gaming_LTV_Cohort_Analytics.twbx`](Tableau/Gaming_LTV_Cohort_Analytics.twbx): a workbook with the dashboard and its data, which opens in the free Tableau Public.

## Method

- **Day N retention** is the share of players who opened the game exactly N days after installing it. Only players observed for at least N days are counted.
- **LTV** is purchase revenue per install plus ad revenue. Sessions and ad impressions are recorded for the first 18,000 players, so ad revenue has its own denominator.
- **Intervals for LTV:CAC** are bootstrapped: revenue has a long tail, and the average alone is misleading.
- **Churn prediction** uses only the first week and predicts whether a player will return on days 8–30. ROC AUC is 0.60, almost the same as the simple rule "fewer active days, higher risk" (0.59).

## Limitations

- The churn model is weak. It separates risk groups (24% leave in the safest group and 54% in the riskiest), but not individual players.
- Small spikes in the retention curve come from the data generator and mean nothing for the game.
- CAC is constant over the whole period. In practice it rises with the budget, so it is better to increase spending gradually.

## Author

Beksultan Valiev, data analyst. [MIT](LICENSE) license.
