-- Q4. Наскільки точні прогнози і скільки коштували небаланси в кожному регіоні у 2026 р.?
SELECT p.region, ROUND(SUM(f.imbalance_mwh)) AS imbalance_mwh,
       ROUND(100 * SUM(f.imbalance_mwh) / SUM(f.energy_mwh), 1) AS imbalance_pct_of_energy,
       ROUND(SUM(f.imbalance_cost_uah) / 1e3) AS imbalance_cost_thousand_uah
FROM fact_generation_hour f JOIN dim_plant p USING (plant_key) JOIN dim_date d USING (date_key)
WHERE d.year = 2026
GROUP BY p.region ORDER BY imbalance_cost_thousand_uah DESC;
