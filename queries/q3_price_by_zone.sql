-- Q3. Яка середньозважена ціна продажу за тарифними зонами доби для станцій на ринку і на зеленому тарифі (2026)?
-- ціна неадитивна: Σ виручки / Σ енергії; ієрархія виміру години: зона → частина доби → година
SELECT p.market_regime, h.tariff_zone, ROUND(SUM(f.revenue_uah) / NULLIF(SUM(f.energy_mwh), 0)) AS wavg_price_uah_mwh,
       ROUND(SUM(f.energy_mwh)) AS energy_mwh
FROM fact_generation_hour f JOIN dim_plant p USING (plant_key) JOIN dim_hour h USING (hour_key) JOIN dim_date d USING (date_key)
WHERE d.year = 2026
GROUP BY ROLLUP (p.market_regime, h.tariff_zone) ORDER BY 1 NULLS LAST, 2 NULLS LAST;
