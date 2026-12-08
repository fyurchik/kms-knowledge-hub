# -*- coding: utf-8 -*-
"""СР 16. Офлайн-оцінювання трьох підходів рекомендацій на відкритому наборі MovieTweetings.

Дані:   data/ratings.dat (user::movie::rating::timestamp), data/movies.dat (movie::title (year)::genres)
        https://github.com/sidooms/MovieTweetings (latest, 921 398 оцінок 2013-02-28 … 2021-11-24).
        users.dat (Twitter id користувачів) свідомо НЕ використовується – це персональні ідентифікатори.
Розбиття: часове – навчання до 2021-06-01, тест 2021-06-01 … 2021-11-24 (без перемішування).
Підходи: (1) популярність за останні 180 днів навчання; (2) контентний – TF-IDF жанрів і десятиліття,
         профіль користувача з фільмів, оцінених ≥ 7; (3) граф-базований RP3beta – випадкове блукання
         3 кроки користувач→фільм→користувач→фільм у двочастковому графі з пониженням популярних вузлів.
Метрики: precision@5, recall@10, nDCG@10, coverage@10, novelty@10; холодний старт за групами історії.
Запуск: python recsys_eval.py  →  results/metrics.json, results/*.csv, figures/*.png"""
import json, os, pathlib, sys, time
import numpy as np, pandas as pd
import scipy.sparse as sp

ROOT = pathlib.Path(__file__).resolve().parent
(ROOT / 'results').mkdir(exist_ok=True); (ROOT / 'figures').mkdir(exist_ok=True)
SPLIT = pd.Timestamp(os.environ.get('SPLIT', '2021-06-01')); END = pd.Timestamp(os.environ.get('END', '2100-01-01'))
LIKE = 7; REL = 8; K5, K10 = 5, 10; MIN_ITEM = 5
BETA = float(os.environ.get('BETA', json.load(open(ROOT / 'results/tuning.json'))['best_beta'] if (ROOT / 'results/tuning.json').exists() else 0.5))
TAG = f"_beta{BETA:g}" if 'BETA' in os.environ else ''   # явно заданий β → окремі файли результатів
TUNING = os.environ.get('TUNING') == '1'          # режим валідації: лише загальні метрики, без запису результатів

# ------------------------------------------------------------------ дані
r = pd.read_csv(ROOT / 'data/ratings.dat', sep='::', engine='python', names=['u', 'i', 'r', 'ts'])
r['t'] = pd.to_datetime(r.ts, unit='s')
mv = pd.read_csv(ROOT / 'data/movies.dat', sep='::', engine='python', names=['i', 'title', 'genres'], encoding='utf-8')
mv['year'] = mv.title.str.extract(r'\((\d{4})\)\s*$').astype(float)
mv['genres'] = mv.genres.fillna('')
n_dup_movies = int(mv.i.duplicated().sum()); mv = mv.drop_duplicates('i')   # у movies.dat є дублікати id
train, test = r[r.t < SPLIT], r[(r.t >= SPLIT) & (r.t < END)]
print(f'оцінок: {len(r):,}; навчання {len(train):,} (до {SPLIT.date()}), тест {len(test):,}')

# кандидати: фільми з ≥ MIN_ITEM оцінками в навчанні (однаково для всіх підходів – чесне порівняння)
cnt = train.groupby('i').size(); cand = np.array(sorted(cnt[cnt >= MIN_ITEM].index))
iidx = {i: k for k, i in enumerate(cand)}; n_items = len(cand)
liked = train[train.r >= LIKE]
users_tr = np.array(sorted(train.u.unique())); uidx = {u: k for k, u in enumerate(users_tr)}

# тестові користувачі: ≥ 1 релевантний (оцінка ≥ 8) фільм у тесті
rel = test[test.r >= REL].groupby('u').i.apply(set)
seen = train.groupby('u').i.apply(set)
hist_n = train.groupby('u').size()
eval_users = np.array(sorted(rel.index))
print(f'фільмів-кандидатів: {n_items:,}; тестових користувачів: {len(eval_users):,}')

# частка релевантних тестових пар з «новими» фільмами (немає в навчанні або < MIN_ITEM оцінок)
rel_pairs = test[test.r >= REL]
new_item_share = float((~rel_pairs.i.isin(cand)).mean())
unseen_item_share = float((~rel_pairs.i.isin(cnt.index)).mean())

# ------------------------------------------------------------------ (1) популярність
recent = liked[liked.t >= SPLIT - pd.Timedelta(days=180)]
pop_recent = recent.groupby('i').size().reindex(cand, fill_value=0).values.astype(float)
pop_all = liked.groupby('i').size().reindex(cand, fill_value=0).values.astype(float)
pop_order = np.argsort(-(pop_recent + 1e-6 * pop_all))

# ------------------------------------------------------------------ (2) контентний: TF-IDF жанрів + десятиліття
feat_items = mv.set_index('i').reindex(cand)
genres = sorted({g for s in mv.genres for g in s.split('|') if g})
decades = sorted({int(y // 10 * 10) for y in mv.year.dropna()})
cols = genres + [f'dec{d}' for d in decades]
X = np.zeros((n_items, len(cols)), dtype=np.float32)
gpos = {g: k for k, g in enumerate(genres)}; dpos = {d: len(genres) + k for k, d in enumerate(decades)}
for k, (g, y) in enumerate(zip(feat_items.genres.fillna(''), feat_items.year)):
    for x in g.split('|'):
        if x in gpos: X[k, gpos[x]] = 1
    if y == y: X[k, dpos[int(y // 10 * 10)]] = 1
idf = np.log((1 + n_items) / (1 + (X > 0).sum(0))) + 1
X = X * idf; X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9

# ------------------------------------------------------------------ (3) граф: RP3beta
lk = liked[liked.i.isin(iidx)]
rows = lk.u.map(uidx).values; colsI = lk.i.map(iidx).values
A = sp.csr_matrix((np.ones(len(lk), dtype=np.float32), (rows, colsI)), shape=(len(users_tr), n_items))
A.data[:] = 1
deg_u = np.asarray(A.sum(1)).ravel(); deg_i = np.asarray(A.sum(0)).ravel()
P_ui = sp.diags(1 / np.maximum(deg_u, 1)) @ A                     # користувач → фільм
P_iu = sp.diags(1 / np.maximum(deg_i, 1)) @ A.T.tocsr()           # фільм → користувач
pen = 1 / np.power(np.maximum(deg_i, 1), BETA)                    # пониження популярних фільмів


def topk(scores, exclude, k):
    s = scores.copy()
    if exclude: s[list(exclude)] = -np.inf
    idx = np.argpartition(-s, k)[:k]
    return idx[np.argsort(-s[idx])]


def recommend(method, users):
    """Повертає {user: масив індексів кандидатів (top-10)} і позначку, чи була персоналізація."""
    out, personal = {}, {}
    graph_batch = {}
    if method == 'graph':
        warm = [u for u in users if u in uidx and deg_u[uidx[u]] > 0]
        for b in range(0, len(warm), 400):
            ub = warm[b:b + 400]; R = P_ui[[uidx[u] for u in ub]]
            S = np.asarray(((R @ P_iu) @ P_ui).todense()) * pen
            for u, row in zip(ub, S): graph_batch[u] = row
    for u in users:
        ex = {iidx[i] for i in seen.get(u, ()) if i in iidx}
        if method == 'popularity' or (method == 'content' and u not in seen) or (method == 'graph' and u not in graph_batch):
            o = [x for x in pop_order[:K10 + len(ex)] if x not in ex][:K10]
            out[u] = np.array(o); personal[u] = False
            continue
        if method == 'content':
            likes = [iidx[i] for i in train_liked.get(u, ()) if i in iidx]
            if not likes:   # немає жодного фільму з оцінкою ≥ 7 серед кандидатів → популярність
                out[u] = np.array([x for x in pop_order[:K10 + len(ex)] if x not in ex][:K10]); personal[u] = False; continue
            prof = X[likes].mean(0); sc = X @ prof + 1e-4 * np.log1p(pop_all)   # дрібний зсув – лише для розбиття нічиїх
            out[u] = topk(sc, ex, K10); personal[u] = True
        else:
            out[u] = topk(graph_batch[u], ex, K10); personal[u] = True
    return out, personal


train_liked = liked.groupby('u').i.apply(set)
item_pop_share = (pop_all + 1) / (pop_all.sum() + n_items)


def evaluate(recs, users):
    p5, r10, nd, nov, items = [], [], [], [], set()
    disc = 1 / np.log2(np.arange(2, K10 + 2))
    for u in users:
        rec = recs[u]; relset = {iidx[i] for i in rel[u] if i in iidx}
        hits = np.array([x in relset for x in rec[:K10]], dtype=float)
        p5.append(hits[:K5].mean()); r10.append(hits.sum() / max(len(rel[u]), 1))
        ideal = disc[:min(len(relset), K10)].sum()
        nd.append((hits * disc[:len(hits)]).sum() / ideal if ideal > 0 else 0.0)
        nov.append(float(np.mean(-np.log2(item_pop_share[rec[:K10]])))); items.update(rec[:K10].tolist())
    return {'users': len(users), 'precision@5': float(np.mean(p5)), 'recall@10': float(np.mean(r10)), 'nDCG@10': float(np.mean(nd)),
            'coverage@10': len(items) / n_items, 'novelty@10': float(np.mean(nov))}


def bucket(u):
    n = int(hist_n.get(u, 0))
    return '0 (новий)' if n == 0 else '1–5' if n <= 5 else '6–20' if n <= 20 else '> 20'


res, by_bucket, recs_all, pers_all = {}, [], {}, {}
for m in ('popularity', 'content', 'graph'):
    t0 = time.perf_counter(); recs, pers = recommend(m, eval_users); dt = time.perf_counter() - t0
    recs_all[m] = recs; pers_all[m] = pers
    res[m] = evaluate(recs, eval_users); res[m]['seconds'] = round(dt, 1)
    res[m]['personalised_share'] = float(np.mean([pers[u] for u in eval_users]))
    for b in ('0 (новий)', '1–5', '6–20', '> 20'):
        ub = [u for u in eval_users if bucket(u) == b]
        if ub: by_bucket.append({'method': m, 'bucket': b, **evaluate(recs, ub)})
    if m == 'popularity': print(f"\n{'підхід':12} {'P@5':>7} {'R@10':>7} {'nDCG@10':>8} {'cov@10':>7} {'novelty':>8} {'персон.':>8} {'час, с':>7}")
    x = res[m]; print(f"{m:12} {x['precision@5']:7.4f} {x['recall@10']:7.4f} {x['nDCG@10']:8.4f} {x['coverage@10']:7.4f} {x['novelty@10']:8.2f} {x['personalised_share']:8.2f} {x['seconds']:7.1f}")
if TUNING:
    print('TUNING_RESULT', json.dumps(res['graph'])); sys.exit(0)

# ------------------------------------------------------------------ холодні фільми: контентний підхід бачить і нові фільми
new_ids = sorted(set(rel_pairs.i) - set(cand)); newf = mv.set_index('i').reindex(new_ids)
Xn = np.zeros((len(new_ids), len(cols)), dtype=np.float32)
for k, (g, y) in enumerate(zip(newf.genres.fillna(''), newf.year)):
    for x in g.split('|'):
        if x in gpos: Xn[k, gpos[x]] = 1
    if y == y: Xn[k, dpos[int(y // 10 * 10)]] = 1
Xn = Xn * idf; Xn /= np.linalg.norm(Xn, axis=1, keepdims=True) + 1e-9
# скільки релевантних НОВИХ фільмів контентний підхід ставить у top-10 серед самих лише нових фільмів (без історії взаємодій)
hits_new, users_new, rand_acc = 0, 0, []
newpos = {i: k for k, i in enumerate(new_ids)}
for u in eval_users:
    rn = [newpos[i] for i in rel[u] if i in newpos]
    likes = [iidx[i] for i in train_liked.get(u, ()) if i in iidx]
    if not rn or not likes: continue
    users_new += 1; sc = Xn @ X[likes].mean(0); top = np.argsort(-sc)[:K10]
    hits_new += int(len(set(top) & set(rn)) > 0)
    N, c = len(new_ids), len(rn)                      # імовірність влучити випадковим top-10 з N нових фільмів, c релевантних
    rand_acc.append(1 - np.prod([(N - c - j) / (N - j) for j in range(K10)]))
rand_hit = float(np.mean(rand_acc))
cold_items = {'new_item_share_of_relevant_test_pairs': new_item_share, 'never_seen_item_share': unseen_item_share,
              'new_items_relevant': len(new_ids), 'users_with_relevant_new_item_and_profile': users_new,
              'content_hit@10_among_new_items': hits_new / max(users_new, 1), 'random_hit@10_among_new_items': rand_hit}
print(f"\nХолодні фільми: {cold_items['new_item_share_of_relevant_test_pairs']:.1%} релевантних тестових пар – фільми поза кандидатами "
      f"({cold_items['never_seen_item_share']:.1%} – взагалі без оцінок у навчанні); {len(new_ids)} таких фільмів")
print(f"  контентний top-10 серед нових фільмів: влучання у {cold_items['content_hit@10_among_new_items']:.1%} з {users_new} користувачів "
      f"(випадковий вибір – {rand_hit:.1%})")

# концентрація: частка рекомендацій, що припадає на 1 % найпопулярніших кандидатів; Gini за частотою показів
top1 = set(np.argsort(-pop_all)[:max(1, n_items // 100)])
conc = {}
for m, recs in recs_all.items():
    allrec = np.concatenate([recs[u][:K10] for u in eval_users]); c = np.bincount(allrec, minlength=n_items).astype(float); c.sort()
    gini = float(1 - 2 * np.sum(np.cumsum(c) / c.sum()) / n_items + 1 / n_items)
    conc[m] = {'share_top1pct_items': float(np.mean([x in top1 for x in allrec])), 'gini_exposure': gini}
print('\nКонцентрація показів:'); [print(f"  {m:12} частка топ-1 % популярних: {v['share_top1pct_items']:.3f}   Gini: {v['gini_exposure']:.3f}") for m, v in conc.items()]

# приклад пояснення рекомендації (для перевірки гіпотез LLM): один теплий користувач
ex_u = next(u for u in eval_users if bucket(u) == '> 20')
title = mv.set_index('i').title
example = {'user': int(ex_u), 'history_liked_sample': [title.get(i, str(i)) for i in list(train_liked[ex_u])[:5]],
           'test_relevant': [title.get(i, str(i)) for i in list(rel[ex_u])[:5]],
           **{m: [title.get(cand[x], '') for x in recs_all[m][ex_u][:5]] for m in recs_all}}

meta = {'duplicate_movie_rows_removed': n_dup_movies, 'dataset': 'MovieTweetings latest (GitHub sidooms/MovieTweetings)', 'ratings': len(r), 'train': len(train), 'test': len(test),
        'split': str(SPLIT.date()), 'test_end': str(r.t.max().date()), 'like_threshold': LIKE, 'relevance_threshold': REL,
        'candidates': n_items, 'min_item_ratings': MIN_ITEM, 'eval_users': len(eval_users), 'beta': BETA,
        'bucket_sizes': pd.Series([bucket(u) for u in eval_users]).value_counts().to_dict()}
json.dump({'meta': meta, 'overall': res, 'cold_items': cold_items, 'concentration': conc, 'example': example},
          open(ROOT / f'results/metrics{TAG}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
pd.DataFrame(by_bucket).to_csv(ROOT / f'results/metrics_by_bucket{TAG}.csv', index=False)
pd.DataFrame(res).T.to_csv(ROOT / f'results/metrics_overall{TAG}.csv')
print(f"\nβ = {BETA:g}; групи користувачів за історією: {meta['bucket_sizes']}")
