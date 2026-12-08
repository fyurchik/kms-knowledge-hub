-- СР 12. Зіркова схема «Виробіток і продаж електроенергії ВДЕ» (DuckDB), виправлена версія.
-- Зерно fact_generation_hour: ОДНА станція × ОДНА година (погодинні дані комерційного лічильника в точці приєднання
-- + результат продажу цієї години). Усі міри – саме цього зерна.

CREATE TABLE dim_date (
    date_key   INTEGER PRIMARY KEY,               -- YYYYMMDD
    date       DATE NOT NULL UNIQUE,
    day        TINYINT NOT NULL, month TINYINT NOT NULL, quarter TINYINT NOT NULL, year SMALLINT NOT NULL,
    year_month VARCHAR NOT NULL,                  -- рік → квартал → місяць → день
    season     VARCHAR NOT NULL,                  -- зима / весна / літо / осінь
    is_weekend BOOLEAN NOT NULL
);

CREATE TABLE dim_hour (                           -- окремий вимір часу доби (рольова ієрархія тарифних зон)
    hour_key   TINYINT PRIMARY KEY,               -- 0..23 (година, що починається)
    hour_label VARCHAR NOT NULL,                  -- '18:00–19:00'
    day_part   VARCHAR NOT NULL,                  -- ніч / ранок / день / вечір
    tariff_zone VARCHAR NOT NULL                  -- пік / напівпік / ніч   (зона → частина доби → година)
);

CREATE TABLE dim_plant (                          -- SCD тип 2 за режимом продажу
    plant_key     INTEGER PRIMARY KEY,            -- сурогатний ключ ВЕРСІЇ
    plant_id      VARCHAR NOT NULL,               -- природний ключ
    plant_name    VARCHAR NOT NULL,
    plant_type    VARCHAR NOT NULL,               -- ВЕС / СЕС
    region        VARCHAR NOT NULL,               -- регіон → станція
    company       VARCHAR NOT NULL,
    installed_mw  DECIMAL(7,2) NOT NULL,
    market_regime VARCHAR NOT NULL,               -- «зелений тариф» / «ринок (РДН)» – атрибут SCD2
    valid_from    DATE NOT NULL,
    valid_to      DATE NOT NULL,                  -- 9999-12-31 – поточна версія
    is_current    BOOLEAN NOT NULL,
    UNIQUE (plant_id, valid_from)
);

CREATE TABLE fact_generation_hour (
    date_key           INTEGER NOT NULL REFERENCES dim_date(date_key),
    hour_key           TINYINT NOT NULL REFERENCES dim_hour(hour_key),
    plant_key          INTEGER NOT NULL REFERENCES dim_plant(plant_key),
    energy_mwh         DECIMAL(9,3) NOT NULL,     -- адитивна
    forecast_mwh       DECIMAL(9,3) NOT NULL,     -- адитивна (заявлений графік)
    imbalance_mwh      DECIMAL(9,3) NOT NULL,     -- адитивна: |факт − прогноз|
    revenue_uah        DECIMAL(12,2) NOT NULL,    -- адитивна
    imbalance_cost_uah DECIMAL(12,2) NOT NULL,    -- адитивна
    price_uah_mwh      DECIMAL(9,2) NOT NULL,     -- НЕадитивна: ціна години (лише середньозважено)
    available_mw       DECIMAL(7,2) NOT NULL,     -- НАПІВадитивна: Σ за станціями, не за годинами
    PRIMARY KEY (date_key, hour_key, plant_key)
);
