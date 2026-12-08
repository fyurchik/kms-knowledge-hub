-- Демонстрація трьох недоліків чернетки LLM (таблиці v0_*) на тих самих даних
-- Н1. Змішане зерно: добова виручка в погодинному факті – SUM дає виручку × 24
SELECT 'Н1 виручка жовтень 2026, млн грн' AS check_, ROUND(SUM(revenue_uah_day) / 1e6, 2) AS v0_draft,
       (SELECT ROUND(SUM(revenue_uah) / 1e6, 2) FROM fact_generation_hour JOIN dim_date USING (date_key) WHERE year_month = '2026-10') AS fixed_schema
FROM v0_fact_generation WHERE strftime(date, '%Y-%m') = '2026-10'
UNION ALL
-- Н2. Неадитивні міри як адитивні: «середня ціна» = AVG(price) по годинах замість Σ виручки / Σ енергії
--     (ВЕС «Карпатська» на ринку, 2026-04 … 2026-11: ціна години різна, виробіток – теж)
SELECT 'Н2 ціна Карпатської на РДН, грн/МВт·год', ROUND(AVG(price_uah_mwh)),
       (SELECT ROUND(SUM(revenue_uah) / SUM(energy_mwh)) FROM fact_generation_hour JOIN dim_plant USING (plant_key)
        WHERE plant_id = 'wf-karpatska' AND market_regime = 'ринок (РДН)')
FROM v0_fact_generation WHERE plant_name = 'ВЕС «Карпатська»' AND date >= DATE '2026-04-01'
UNION ALL
SELECT 'Н2 КВВП усіх станцій 2026, % (AVG vs Σ/Σ)', ROUND(100 * AVG(capacity_factor), 1),
       (SELECT ROUND(100 * SUM(energy_mwh) / SUM(installed_mw), 1) FROM fact_generation_hour JOIN dim_plant USING (plant_key)
        JOIN dim_date USING (date_key) WHERE year = 2026)
FROM v0_fact_generation WHERE year(date) = 2026
UNION ALL
-- Н3. Натуральний ключ + SCD1: режим продажу перезаписано, «до переходу» вже не відрізнити (годин Карпатської на зеленому тарифі)
SELECT 'Н3 годин Карпатської на «зеленому тарифі»', COUNT(*) FILTER (WHERE p.market_regime = 'зелений тариф'),
       (SELECT COUNT(*) FROM fact_generation_hour JOIN dim_plant USING (plant_key) WHERE plant_id = 'wf-karpatska' AND market_regime = 'зелений тариф')
FROM v0_fact_generation v JOIN v0_dim_plant p USING (plant_name) WHERE p.plant_name = 'ВЕС «Карпатська»';
