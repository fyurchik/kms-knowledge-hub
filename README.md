# СР 16. Оцінювання рекомендаційної системи – Фенин Ю.М., ФеІ-42

Відкритий набір MovieTweetings (оцінки фільмів з твітів IMDb, 2013–2021), часове розбиття, три підходи
(популярність, контентний за жанрами й десятиліттям, граф-базований RP3β), метрики precision@5, recall@10,
nDCG@10, coverage@10, novelty@10, аналіз холодного старту й концентрації показів.

```bash
pip install pandas numpy scipy matplotlib
mkdir -p data && for f in ratings.dat movies.dat; do \
  curl -sL -o data/$f https://raw.githubusercontent.com/sidooms/MovieTweetings/master/latest/$f; done
python tune_beta.py          # підбір β на валідації 2021-01 … 2021-05  → results/tuning.json
python recsys_eval.py        # тест 2021-06-01 … 2021-11-24              → results/metrics*.json|csv
BETA=0.5 python recsys_eval.py   # варіант з пониженням популярних фільмів → results/*_beta0.5.*
python make_figures.py       # → figures/*.png
```
`users.dat` (Twitter id) свідомо не завантажується – це персональні ідентифікатори, для оцінювання не потрібні.
Детермінований розрахунок (без випадковості), Python 3.13, pandas 3.0, scipy 1.18.
