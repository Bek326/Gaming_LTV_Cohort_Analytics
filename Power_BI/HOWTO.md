# Как собрать отчёт Power BI

Файл `.pbix` создаёт только сам Power BI Desktop, поэтому здесь лежат готовые запросы, меры и описание страниц.

1. Создайте данные: `python scripts/00_generate_data.py`, затем `python scripts/make_gaming_nb.py`.
2. Откройте Power BI Desktop и создайте текстовый параметр `ProjectFolder` с полным путём к папке проекта.
3. Добавьте запросы из [`pq_queries.m`](pq_queries.m): **Пустой запрос > Расширенный редактор**, по одному на таблицу. Нажмите **Закрыть и применить**.
4. В представлении модели создайте связи из [`Gaming_LTV_Cohort_Analytics.md`](Gaming_LTV_Cohort_Analytics.md). Таблицу `dim_date` отметьте как таблицу дат по столбцу `date`.
5. Добавьте меры из [`dax_measures.dax`](dax_measures.dax).
6. Сравните меры с таблицей «Проверка» в [`Gaming_LTV_Cohort_Analytics.md`](Gaming_LTV_Cohort_Analytics.md). Если числа совпали, модель собрана верно.
7. Соберите страницы и сохраните отчёт как `Gaming_LTV_Cohort_Analytics.pbix`.
