# -*- coding: utf-8 -*-
"""СР 14. Пороги для двох сценаріїв і дашборд: results/measurements.json → dashboard.html, figures/trend.png
python dashboard.py"""
import json, pathlib, html
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent; (ROOT / 'figures').mkdir(exist_ok=True)
M = json.load(open(ROOT / 'results/measurements.json', encoding='utf-8'))
NAMES = {'M1': 'Повнота', 'M2': 'Валідність (SHACL)', 'M3': 'Відповідність онтології', 'M4': 'Унікальність',
         'M5': 'Актуальність (≤ 30 днів)', 'M6': 'Цілісність посилань', 'M7': 'Зрозумілість', 'M8': 'Придатність (CQ)'}
DIM = {'M1': 'повнота', 'M2': 'точність / валідність', 'M3': 'узгодженість', 'M4': 'унікальність', 'M5': 'своєчасність',
       'M6': 'цілісність / доступність', 'M7': 'інтерпретованість', 'M8': 'релевантність'}
# пороги: чат підтримки (RAG-асистент оператора) і аудит ТО
TH = {'chat':  {'M1': 0.90, 'M2': 0.95, 'M3': 0.90, 'M4': 0.98, 'M5': 0.80, 'M6': 0.98, 'M7': 0.95, 'M8': 0.90},
      'audit': {'M1': 1.00, 'M2': 1.00, 'M3': 0.95, 'M4': 1.00, 'M5': 0.30, 'M6': 1.00, 'M7': 0.80, 'M8': 0.90}}
json.dump(TH, open(ROOT / 'results/thresholds.json', 'w'), indent=1)
last = M[-1]['metrics']
status = {sc: {k: last[k] >= v - 1e-9 for k, v in th.items()} for sc, th in TH.items()}
json.dump(status, open(ROOT / 'results/status_latest.json', 'w'), indent=1)

# графік: 8 панелей, по одній на метрику (однакова шкала 0–1), лінія заміру + пороги
fig, axs = plt.subplots(2, 4, figsize=(12, 5.4), sharey=True)
x = list(range(len(M))); xl = [o['id'].replace('_', '\n') for o in M]
for ax, k in zip(axs.ravel(), NAMES):
    y = [o['metrics'][k] for o in M]
    ax.plot(x, y, color='#257de0', lw=2, marker='o', ms=7, mec='white', mew=1.5)
    ax.axhline(TH['chat'][k], color='#f47230', lw=1.2, ls='--'); ax.axhline(TH['audit'][k], color='#666666', lw=1.2, ls=':')
    for xi, yi in zip(x, y): ax.annotate(f'{yi:.2f}', (xi, yi), textcoords='offset points', xytext=(0, -14 if yi > 0.9 else 6), ha='center', fontsize=8.5, color='#191919')
    ax.set_title(f'{k} {NAMES[k]}', fontsize=9.5, loc='left', color='#191919'); ax.set_xticks(x, xl, fontsize=8)
    ax.set_ylim(0.55, 1.05); ax.grid(axis='y', color='#e7e7e7'); ax.spines[['top', 'right']].set_visible(False)
fig.legend(handles=[plt.Line2D([], [], color='#257de0', marker='o', lw=2, label='замір'),
                    plt.Line2D([], [], color='#f47230', ls='--', label='поріг «чат підтримки»'),
                    plt.Line2D([], [], color='#666666', ls=':', label='поріг «аудит»')], loc='lower center', ncol=3, frameon=False, fontsize=9)
fig.tight_layout(rect=(0, 0.05, 1, 1)); fig.savefig(ROOT / 'figures/trend.png', dpi=200); plt.close(fig)

# HTML-дашборд
mark = lambda ok: '<span class="ok">✓ так</span>' if ok else '<span class="bad">✗ ні</span>'
rows = ''.join(f"<tr><td>{k}</td><td>{NAMES[k]}</td><td>{DIM[k]}</td>" + ''.join(f"<td class='n'>{o['metrics'][k]:.3f}</td>" for o in M)
               + f"<td class='n'>{TH['chat'][k]:.2f}</td><td>{mark(status['chat'][k])}</td><td class='n'>{TH['audit'][k]:.2f}</td><td>{mark(status['audit'][k])}</td></tr>" for k in NAMES)
head = ''.join(f"<th>{html.escape(o['id'])}<br><small>{o['as_of'][:10]}</small></th>" for o in M)
info = ''.join(f"<li><b>{html.escape(o['id'])}</b> – {html.escape(o['label'])}: {o['triples']} трійок, {o['entities']} сутностей</li>" for o in M)
page = f"""<!doctype html><html lang="uk"><head><meta charset="utf-8"><title>Якість знань KMS</title><style>
body{{font-family:system-ui,sans-serif;background:#f9f9f9;color:#191919;margin:0}} main{{max-width:1150px;margin:0 auto;padding:20px 16px}}
h1{{font-size:20px;margin:0 0 4px}} p,li{{font-size:13.5px;color:#444}} table{{border-collapse:collapse;background:#fff;font-size:13px;width:100%}}
th,td{{border:1px solid #e3e3e3;padding:5px 8px;text-align:left}} th{{background:#f1f4f8}} td.n{{text-align:right;font-variant-numeric:tabular-nums}}
.ok{{color:#0a7d55;font-weight:600}} .bad{{color:#b3261e;font-weight:600}} img{{max-width:100%;background:#fff;border:1px solid #e3e3e3;margin-top:12px}}
.sum{{display:flex;gap:12px;margin:10px 0}} .card{{background:#fff;border:1px solid #e3e3e3;border-radius:8px;padding:10px 14px;font-size:14px}}
</style></head><body><main><h1>Якість знань KMS «Відновлювані ресурси»</h1>
<p>Онтологія ЛР 8 + граф знань ЛР 8 / СР 9 · 8 метрик · пороги для двох сценаріїв · останній замір {M[-1]['as_of'][:10]}</p>
<div class="sum"><div class="card">Чат підтримки: <b>{sum(status['chat'].values())}/8</b> метрик у нормі</div>
<div class="card">Аудит ТО: <b>{sum(status['audit'].values())}/8</b> метрик у нормі</div></div>
<table><tr><th>№</th><th>Метрика</th><th>Вимір якості</th>{head}<th>Поріг чат</th><th>Чат</th><th>Поріг аудит</th><th>Аудит</th></tr>{rows}</table>
<ul>{info}</ul><img src="figures/trend.png" alt="Тренд метрик"></main></body></html>"""
(ROOT / 'dashboard.html').write_text(page, encoding='utf-8')
print('чат підтримки:', sum(status['chat'].values()), '/ 8;  аудит:', sum(status['audit'].values()), '/ 8')
print('не в нормі (чат):', [k for k, v in status['chat'].items() if not v], ' (аудит):', [k for k, v in status['audit'].items() if not v])
