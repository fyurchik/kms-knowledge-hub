# СР 14. Метрики якості знань для KMS – Фенин Ю.М., ФеІ-42

KMS «Відновлювані ресурси»: онтологія ЛР 8 (kb/ontology.ttl), SHACL-форми ЛР 8 (kb/shapes.ttl), граф знань ЛР 8 (kb/data.ttl)
і розширений граф СР 9 (kb/graph_sr9.ttl). 8 метрик, 3 заміри, пороги для двох сценаріїв, дашборд.

```bash
pip install rdflib pyshacl matplotlib
python clean.py              # очищення графа СР 9 за результатами заміру → kb/graph_clean.ttl, kb/ontology_v1_2.ttl
python kms_quality.py        # 3 заміри (snapshots.json) → results/measurements.json|csv
python test_sensitivity.py   # контроль: на зіпсованих даних метрики падають
python dashboard.py          # пороги + dashboard.html + figures/trend.png
```
rdflib 7.6, pyshacl 0.40, Python 3.13. Детерміновано, без випадковості.
