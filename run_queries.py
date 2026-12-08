# -*- coding: utf-8 -*-
"""СР 12. Виконує 5 запитів, що відповідають на бізнес-питання, і демонстрацію недоліків чернетки. python run_queries.py"""
import sys, pathlib, duckdb
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
ROOT = pathlib.Path(__file__).resolve().parent
con = duckdb.connect(str(ROOT / 'warehouse.duckdb'), read_only=True)
files = sys.argv[1:] or sorted(str(p) for p in (ROOT / 'queries').glob('q*.sql'))
for f in files:
    t = pathlib.Path(f).read_text(encoding='utf-8')
    print(next(l for l in t.splitlines() if l.startswith('-- ')))
    con.sql(t).show(max_width=160)
