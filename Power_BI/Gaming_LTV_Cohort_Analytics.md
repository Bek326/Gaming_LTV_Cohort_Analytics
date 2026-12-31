# Модель и страницы отчёта Power BI

## Таблицы

`users`, `sessions`, `purchases`, `channels`, `retention_curve`, `dim_date`. Их создают запросы из [`pq_queries.m`](pq_queries.m).

## Связи

Все связи «многие к одному», направление фильтра одностороннее.

| Многие | Один |
|---|---|
| `sessions.user_id` | `users.user_id` |
| `purchases.user_id` | `users.user_id` |
| `users.channel` | `channels.channel` |
| `users.install_date` | `dim_date.date` |

## Страницы

1. **Окупаемость.** Полосы по `users[channel]`. Меры: `LTV to CAC`, `LTV`, `CAC`, `Ad Spend`.
2. **Удержание.** Линия `retention_curve`, матрица `users[channel]` на дни. Меры: `D1 Retention`, `D7 Retention`, `D30 Retention`.
3. **Монетизация.** Полосы по `purchases[iap_item]`: доход и число покупок. Меры: `IAP Revenue`, `Payer Rate`, `ARPPU`, `Top 10% Payers Share`, `Purchase Revenue`, `Purchase Count`.

## Проверка

Без фильтров меры должны показать такие значения. Они посчитаны в ноутбуках, SQL и дашборде.

| Мера | Значение |
|---|---|
| `Installs` | 60 000 |
| `IAP Revenue` | $229 539 |
| `Payer Rate` | 4,27 % |
| `ARPPU` | $89,59 |
| `LTV` | $3,90 |
| `LTV to CAC` | 2,43 |
| `D1 Retention` | 25,2 % |
| `D7 Retention` | 7,6 % |
| `D30 Retention` | 4,1 % |
| `Top 10% Payers Share` | 54,2 % |
