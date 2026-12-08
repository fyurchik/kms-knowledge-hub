-- СР 12. ПЕРША ВЕРСІЯ схеми, запропонована LLM (Claude) на запит:
-- «Запропонуй зіркову схему DuckDB для аналізу виробітку й продажу електроенергії ВЕС і СЕС
--  (виробіток, виручка, ціна, КВВП, небаланси, зелений тариф)».
-- Збережено без змін для аналізу недоліків (див. docs/review.md). НЕ використовується як фінальна.
CREATE TABLE v0_dim_date  (date DATE PRIMARY KEY, month INTEGER, year INTEGER, season VARCHAR);
CREATE TABLE v0_dim_plant (plant_name VARCHAR PRIMARY KEY, plant_type VARCHAR, region VARCHAR,
                           installed_mw DOUBLE, market_regime VARCHAR);          -- режим продажу перезаписується
CREATE TABLE v0_fact_generation (
    ts               TIMESTAMP,                   -- година
    plant_name       VARCHAR REFERENCES v0_dim_plant(plant_name),
    date             DATE    REFERENCES v0_dim_date(date),
    energy_mwh       DOUBLE,                      -- за годину
    revenue_uah_day  DOUBLE,                      -- виручка станції за ДОБУ (з добового звіту)
    price_uah_mwh    DOUBLE,                      -- ціна години
    capacity_factor  DOUBLE                       -- КВВП години
);
