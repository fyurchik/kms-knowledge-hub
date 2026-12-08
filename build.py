# -*- coding: utf-8 -*-
"""СР 12. Генерує синтетичні погодинні дані виробітку й продажу, створює схему (sql/ddl.sql) у DuckDB і завантажує її.
Також будує «чернетку LLM» (sql/llm_draft_v0.sql) на тих самих даних – для демонстрації її недоліків.
Правила генерації (seed = 42):
  G1  період 2025-01-01 … 2026-11-30; станція дає дані лише з дати введення в експлуатацію;
  G2  СЕС: дзвоноподібний профіль 6–20 год, висота залежить від сезону, хмарність – випадкова за добу;
  G3  ВЕС: швидкість вітру – AR(1) процес, взимку вища; потужність – крива турбіни (3–12 м/с, номінал > 12 м/с);
  G4  ціна РДН: добовий профіль (ніч ≈ 3 000, ранковий пік ≈ 6 500, вечірній пік ≈ 8 500 грн/МВт·год) + шум,
      вдень у сонячні години ціна знижена (ефект СЕС);
  G5  зелений тариф – фіксована ціна (ВЕС 4 300, СЕС 5 100 грн/МВт·год, умовні значення), небаланси не оплачує;
      ринковий режим – ціна години РДН, небаланс 0,15 × ціна × |факт − прогноз|;
  G6  SCD2: ВЕС «Карпатська» з 2026-04-01 переходить із зеленого тарифу на продаж на ринку (РДН);
  G7  прогноз = факт × (1 + похибка), похибка σ = 12 % для ВЕС, 7 % для СЕС.
Запуск: python build.py → warehouse.duckdb"""
import pathlib, math
import numpy as np, pandas as pd, duckdb
ROOT = pathlib.Path(__file__).resolve().parent
rng = np.random.default_rng(42)
REGION = {'wf-karpatska': ('Львівська область', 'ТОВ «Захід ВДЕ»'), 'wf-sambir': ('Львівська область', 'ТОВ «Захід ВДЕ»'),
          'wf-uzhok': ('Закарпатська область', 'ТОВ «Карпати Енерджі»'), 'sp-halych': ('Івано-Франківська область', 'ТОВ «Галич Солар»'),
          'sp-kolomyia': ('Івано-Франківська область', 'ТОВ «Галич Солар»'), 'sp-mukachevo': ('Закарпатська область', 'ТОВ «Карпати Енерджі»'),
          'wf-skole': ('Львівська область', 'ТОВ «Захід ВДЕ»'), 'wf-rakhiv': ('Закарпатська область', 'ТОВ «Карпати Енерджі»'),
          'sp-sniatyn': ('Івано-Франківська область', 'ТОВ «Галич Солар»'), 'sp-berehove': ('Закарпатська область', 'ТОВ «Карпати Енерджі»')}
GREEN = {'ВЕС': 4300.0, 'СЕС': 5100.0}; SWITCH = pd.Timestamp('2026-04-01')
pl = pd.read_csv(ROOT / 'data/plants_source.csv')
pl['type'] = np.where(pl.kind == 'WindFarm', 'ВЕС', 'СЕС')
days = pd.date_range('2025-01-01', '2026-11-30', freq='D')
season = {12: 'зима', 1: 'зима', 2: 'зима', 3: 'весна', 4: 'весна', 5: 'весна', 6: 'літо', 7: 'літо', 8: 'літо', 9: 'осінь', 10: 'осінь', 11: 'осінь'}

# ---------- ціна РДН (спільна для всіх станцій)
base = np.array([3000, 2900, 2850, 2850, 2950, 3400, 4800, 6500, 6200, 5000, 4200, 3600, 3300, 3300, 3600, 4300, 5500, 7200, 8500, 8300, 7000, 5600, 4300, 3500], float)
hours = pd.DataFrame([(d, h) for d in days for h in range(24)], columns=['date', 'hour'])
doy = hours.date.dt.dayofyear.values
sun_season = 0.55 + 0.45 * np.sin((doy - 80) / 365 * 2 * math.pi)        # 0.1 взимку … 1.0 влітку
solar_dip = np.where((hours.hour >= 10) & (hours.hour <= 15), 1 - 0.35 * sun_season, 1.0)
hours['price'] = np.round(base[hours.hour] * solar_dip * rng.lognormal(0, 0.12, len(hours)), 2)

rows = []
for p in pl.itertuples():
    start = max(pd.Timestamp(p.commissioningDate), days[0]); m = hours.date >= start; h = hours[m].copy(); n = len(h)
    cap = p.installedCapacityMW
    if p.type == 'СЕС':
        cloud = pd.Series(rng.beta(2.2, 1.6, len(days)), index=days).reindex(h.date).values
        shape = np.clip(np.sin((h.hour.values + 0.5 - 6) / 14 * math.pi), 0, None) ** 1.3
        energy = cap * 0.85 * shape * sun_season[m.values] * cloud
        err = 0.07
    else:
        wind = np.zeros(n); w = 7.0
        winter = 1 + 0.35 * np.cos((doy[m.values] - 15) / 365 * 2 * math.pi)
        for k in range(n):
            w = 0.92 * w + 0.08 * 7.0 * winter[k] + rng.normal(0, 1.1); w = max(w, 0); wind[k] = w
        pc = np.clip((wind - 3) / 9, 0, 1) ** 2.2; pc[wind > 24] = 0
        energy = cap * 0.97 * pc
        err = 0.12
    avail = np.where(rng.random(n) < 0.012, cap * rng.choice([0.6, 0.8], n), cap)   # рідкісні часткові простої
    energy = np.minimum(energy, avail)
    forecast = np.maximum(energy * (1 + rng.normal(0, err, n)) + rng.normal(0, 0.02 * cap, n) * (energy > 0), 0)
    regime = np.where((p.id == 'wf-karpatska') & (h.date >= SWITCH).values, 'ринок (РДН)', 'зелений тариф')
    price = np.where(regime == 'зелений тариф', GREEN[p.type], h.price.values)
    imb = np.abs(energy - forecast)
    rows.append(pd.DataFrame({'date': h.date.values, 'hour': h.hour.values, 'plant_id': p.id, 'energy': energy.round(3), 'forecast': forecast.round(3),
                              'imbalance': imb.round(3), 'price': price.round(2), 'revenue': (energy * price).round(2),
                              'imb_cost': np.where(regime == 'ринок (РДН)', 0.15 * h.price.values * imb, 0).round(2), 'available': avail.round(2), 'regime': regime}))
raw = pd.concat(rows, ignore_index=True)
raw.to_csv(ROOT / 'data/raw_hourly.csv.gz', index=False)

# ---------- вимірювання
dd = pd.DataFrame({'date': days}); dd['date_key'] = dd.date.dt.strftime('%Y%m%d').astype(int)
dd = dd.assign(day=dd.date.dt.day, month=dd.date.dt.month, quarter=dd.date.dt.quarter, year=dd.date.dt.year,
               year_month=dd.date.dt.strftime('%Y-%m'), season=dd.date.dt.month.map(season), is_weekend=dd.date.dt.dayofweek >= 5)
part = lambda h: 'ніч' if h < 6 or h >= 23 else 'ранок' if h < 11 else 'день' if h < 17 else 'вечір'
zone = lambda h: 'пік' if h in (7, 8, 9, 17, 18, 19, 20, 21) else 'ніч' if h < 6 or h >= 23 else 'напівпік'
dh = pd.DataFrame({'hour_key': range(24)}); dh['hour_label'] = [f'{h:02d}:00–{(h + 1) % 24:02d}:00' for h in range(24)]
dh['day_part'] = dh.hour_key.map(part); dh['tariff_zone'] = dh.hour_key.map(zone)
dp = []
for p in pl.itertuples():
    reg, comp = REGION[p.id]
    versions = [('зелений тариф', p.commissioningDate, '9999-12-31')]
    if p.id == 'wf-karpatska': versions = [('зелений тариф', p.commissioningDate, '2026-03-31'), ('ринок (РДН)', '2026-04-01', '9999-12-31')]
    for reg_, vf, vt in versions:
        dp.append({'plant_key': len(dp) + 1, 'plant_id': p.id, 'plant_name': p.name, 'plant_type': p.type, 'region': reg, 'company': comp,
                   'installed_mw': p.installedCapacityMW, 'market_regime': reg_, 'valid_from': vf, 'valid_to': vt, 'is_current': vt == '9999-12-31'})
dp = pd.DataFrame(dp)

# ---------- завантаження
db = ROOT / 'warehouse.duckdb'; db.unlink(missing_ok=True)
con = duckdb.connect(str(db)); con.execute((ROOT / 'sql/ddl.sql').read_text(encoding='utf-8'))
con.register('dd', dd); con.register('dh', dh); con.register('dp', dp); con.register('raw', raw)
con.execute("INSERT INTO dim_date SELECT date_key, date, day, month, quarter, year, year_month, season, is_weekend FROM dd")
con.execute("INSERT INTO dim_hour SELECT * FROM dh")
con.execute("INSERT INTO dim_plant SELECT plant_key, plant_id, plant_name, plant_type, region, company, installed_mw, market_regime, CAST(valid_from AS DATE), CAST(valid_to AS DATE), is_current FROM dp")
con.execute("""INSERT INTO fact_generation_hour
    SELECT CAST(strftime(r.date, '%Y%m%d') AS INTEGER), r.hour, p.plant_key, r.energy, r.forecast, r.imbalance, r.revenue, r.imb_cost, r.price, r.available
    FROM raw r JOIN dim_plant p ON p.plant_id = r.plant_id AND CAST(r.date AS DATE) BETWEEN p.valid_from AND p.valid_to""")
# чернетка LLM на тих самих даних
con.execute((ROOT / 'sql/llm_draft_v0.sql').read_text(encoding='utf-8'))
con.execute("INSERT INTO v0_dim_date SELECT date, month, year, season FROM dd")
con.execute("INSERT INTO v0_dim_plant SELECT plant_name, plant_type, region, installed_mw, market_regime FROM dp WHERE is_current")   # SCD1: лише останнє значення
con.execute("""INSERT INTO v0_fact_generation
    SELECT r.date + r.hour * INTERVAL 1 HOUR, p.plant_name, CAST(r.date AS DATE), r.energy,
           SUM(r.revenue) OVER (PARTITION BY r.plant_id, r.date), r.price, r.energy / p.installed_mw
    FROM raw r JOIN (SELECT DISTINCT plant_id, plant_name, installed_mw FROM dp) p USING (plant_id)""")
for t in ('dim_date', 'dim_hour', 'dim_plant', 'fact_generation_hour', 'v0_fact_generation'):
    print(f'{t:22} {con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]:>8,} рядків')
orph = con.execute("SELECT count(*) FROM fact_generation_hour f LEFT JOIN dim_plant p USING (plant_key) WHERE p.plant_key IS NULL").fetchone()[0]
dup = con.execute("SELECT count(*) - count(DISTINCT (date_key, hour_key, plant_key)) FROM fact_generation_hour").fetchone()[0]
print(f'перевірки: сироти = {orph}, дублікати зерна = {dup}, рядків у сирих даних = {len(raw):,}')
con.close()
