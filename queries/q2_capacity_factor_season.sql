-- Q2. Який коефіцієнт використання встановленої потужності (КВВП) ВЕС і СЕС за сезонами 2025 р.?
-- КВВП неадитивний: Σ енергії / Σ (потужність × годин), а не середнє з погодинних КВВП
SELECT p.plant_type, d.season,
       ROUND(100 * SUM(f.energy_mwh) / SUM(p.installed_mw), 1) AS capacity_factor_pct     -- кожен рядок = 1 година
FROM fact_generation_hour f JOIN dim_plant p USING (plant_key) JOIN dim_date d USING (date_key)
WHERE d.year = 2025
GROUP BY p.plant_type, d.season ORDER BY p.plant_type, MIN(d.month % 12);
