-- Q5. Як змінилися середня ціна, виручка й витрати на небаланси ВЕС «Карпатська» після переходу із зеленого тарифу на ринок?
-- SCD2: кожна година віднесена до версії станції, чинної на ту дату; порівнюємо однакові місяці (квітень–листопад) 2025 і 2026
SELECT p.market_regime, d.year, MIN(p.valid_from) AS version_from,
       ROUND(SUM(f.energy_mwh)) AS energy_mwh,
       ROUND(SUM(f.revenue_uah) / SUM(f.energy_mwh)) AS wavg_price_uah_mwh,
       ROUND(SUM(f.revenue_uah) / 1e6, 2) AS revenue_mln_uah,
       ROUND(SUM(f.imbalance_cost_uah) / 1e6, 2) AS imbalance_cost_mln_uah
FROM fact_generation_hour f JOIN dim_plant p USING (plant_key) JOIN dim_date d USING (date_key)
WHERE p.plant_id = 'wf-karpatska' AND d.month BETWEEN 4 AND 11
GROUP BY p.market_regime, d.year ORDER BY d.year;
