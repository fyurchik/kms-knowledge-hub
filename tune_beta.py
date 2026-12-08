# -*- coding: utf-8 -*-
"""СР 16. Підбір β для RP3beta на ВАЛІДАЦІЙНОМУ періоді (навчання до 2021-01-01, валідація 2021-01-01 … 2021-06-01).
Тестовий період (з 2021-06-01) у підборі не використовується. python tune_beta.py → results/tuning.json"""
import json, os, subprocess, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent; out = []
for b in (0.0, 0.25, 0.5, 0.75):
    env = {**os.environ, 'SPLIT': '2021-01-01', 'END': '2021-06-01', 'BETA': str(b), 'TUNING': '1'}
    txt = subprocess.run([sys.executable, str(ROOT / 'recsys_eval.py')], env=env, capture_output=True, text=True).stdout
    m = json.loads(next(l for l in txt.splitlines() if l.startswith('TUNING_RESULT'))[14:])
    out.append({'beta': b, 'nDCG@10': round(m['nDCG@10'], 4), 'precision@5': round(m['precision@5'], 4), 'coverage@10': round(m['coverage@10'], 4)})
    print(out[-1])
best = max(out, key=lambda x: x['nDCG@10'])['beta']
json.dump({'validation': '2021-01-01 … 2021-06-01', 'grid': out, 'best_beta': best}, open(ROOT / 'results/tuning.json', 'w'), indent=1)
print('найкраще β =', best)
