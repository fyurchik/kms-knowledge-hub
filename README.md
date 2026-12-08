# СР 12. Проєктування зіркової схеми – «Виробіток і продаж електроенергії ВДЕ»

Фенин Ю.М., ФеІ-42, варіант 21. Зерно – одна станція × одна година; виміри дата, година доби (тарифні зони),
станція (SCD2 за режимом продажу); 5 бізнес-питань → 5 запитів; чернетка схеми від LLM і 3 її недоліки.

```bash
pip install duckdb pandas numpy
python build.py                              # синтетичні дані (seed 42) + sql/ddl.sql + чернетка v0 → warehouse.duckdb
python run_queries.py                        # Q1–Q5
python run_queries.py queries/v0_flaws.sql   # недоліки чернетки LLM на тих самих даних
dot -Tpng docs/star_schema.dot -o docs/star_schema.png
```
DuckDB 2.0.1, Python 3.13. Дані синтетичні (правила G1–G7 – у заголовку build.py), ціни й тарифи умовні.
