# -*- coding: utf-8 -*-
"""СР 16. Графіки з results/*.json|csv → figures/*.png"""
import json, pathlib
import pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent
M = json.load(open(ROOT / 'results/metrics.json', encoding='utf-8')); M5 = json.load(open(ROOT / 'results/metrics_beta0.5.json', encoding='utf-8'))
B = pd.read_csv(ROOT / 'results/metrics_by_bucket.csv'); T = json.load(open(ROOT / 'results/tuning.json'))
COL = {'popularity': '#257de0', 'content': '#f47230', 'graph': '#00b894'}
LAB = {'popularity': 'Популярність', 'content': 'Контентний', 'graph': f"Граф RP3β (β={M['meta']['beta']:g})"}
SHORT = {'popularity': 'Популяр-\nність', 'content': 'Контент-\nний', 'graph': 'Граф\nRP3β'}
INK, INK2, GRID = '#191919', '#666666', '#e7e7e7'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.edgecolor': '#c2c2c2', 'axes.labelcolor': INK2,
                     'xtick.color': INK2, 'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False})


def bars(ax, names, vals, title, fmt):
    b = ax.bar(names, vals, color=[COL[n] for n in names], width=0.6, edgecolor='white', linewidth=2)
    ax.set_xticks(range(len(names)), [SHORT[n] for n in names], fontsize=9)
    ax.set_title(title, fontsize=10.5, color=INK, loc='left'); ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    for r, v in zip(b, vals): ax.text(r.get_x() + r.get_width() / 2, v, fmt.format(v), ha='center', va='bottom', fontsize=9, color=INK)
    ax.set_ylim(0, max(vals) * 1.2)


# 1) чотири метрики – окремі панелі (різні шкали, без подвійної осі)
names = ['popularity', 'content', 'graph']; o = M['overall']
fig, axs = plt.subplots(1, 4, figsize=(12, 3.2))
for ax, (k, t, f) in zip(axs, [('precision@5', 'Precision@5', '{:.4f}'), ('nDCG@10', 'nDCG@10', '{:.4f}'),
                               ('coverage@10', 'Coverage@10 (частка каталогу)', '{:.3f}'), ('novelty@10', 'Novelty@10, біт', '{:.2f}')]):
    bars(ax, names, [o[n][k] for n in names], t, f)
fig.tight_layout(); fig.savefig(ROOT / 'figures/fig1_metrics.png', dpi=200); plt.close(fig)

# 2) nDCG@10 за групами історії користувача (холодний старт)
order = ['0 (новий)', '1–5', '6–20', '> 20']
fig, ax = plt.subplots(figsize=(7.5, 3.4)); w = 0.26
for j, n in enumerate(names):
    d = B[B.method == n].set_index('bucket').reindex(order)
    xs = [x + (j - 1) * w for x in range(len(order))]
    ax.bar(xs, d['nDCG@10'], w, color=COL[n], label=LAB[n], edgecolor='white', linewidth=2)
sizes = M['meta']['bucket_sizes']
ax.set_xticks(range(len(order)), [f'{b}\n(n={sizes[b]})' for b in order])
ax.set_xlabel('кількість оцінок користувача в навчальному періоді'); ax.set_ylabel('nDCG@10')
ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True); ax.legend(frameon=False, ncol=3, loc='upper left', fontsize=9)
ax.set_ylim(0, B['nDCG@10'].max() * 1.3)
fig.tight_layout(); fig.savefig(ROOT / 'figures/fig2_cold_start.png', dpi=200); plt.close(fig)

# 3) компроміс точність – покриття для β (валідація)
g = pd.DataFrame(T['grid'])
fig, ax = plt.subplots(figsize=(5.6, 3.4))
ax.plot(g['coverage@10'], g['nDCG@10'], color=COL['graph'], lw=2, marker='o', ms=8, mec='white', mew=2)
for _, rr in g.iterrows(): ax.annotate(f"β={rr.beta:g}", (rr['coverage@10'], rr['nDCG@10']), textcoords='offset points', xytext=(6, 6), fontsize=9, color=INK)
ax.set_xlabel('Coverage@10'); ax.set_ylabel('nDCG@10'); ax.grid(True, color=GRID); ax.set_axisbelow(True)
ax.set_title('RP3β на валідації (2021-01 … 2021-05)', fontsize=10.5, color=INK, loc='left')
fig.tight_layout(); fig.savefig(ROOT / 'figures/fig3_beta_tradeoff.png', dpi=200); plt.close(fig)
print('figures ok')
