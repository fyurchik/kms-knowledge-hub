-- Q1. Скільки енергії виробила кожна станція за жовтень 2026 р. і яка її виручка?
-- адитивні міри: SUM за датою і годиною
SELECT p.plant_name, ROUND(SUM(f.energy_mwh), 1) AS energy_mwh, ROUND(SUM(f.revenue_uah) / 1e6, 2) AS revenue_mln_uah
FROM fact_generation_hour f JOIN dim_plant p USING (plant_key) JOIN dim_date d USING (date_key)
WHERE d.year_month = '2026-10'
GROUP BY p.plant_name ORDER BY energy_mwh DESC;
