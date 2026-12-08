# -*- coding: utf-8 -*-
"""СР 14. Перевірка чутливості метрик: на свідомо зіпсованих даних метрики мають ПАДАТИ.
Контроль 1: граф ЛР 8 + invalid-examples.ttl (порушення SHACL з ЛР 8) → M2 < 1.
Контроль 2: граф ЛР 8 з видаленими мітками й доданим дублікатом турбіни → M4 < 1, M7 падає.
python test_sensitivity.py"""
import json, pathlib, tempfile, rdflib
from rdflib import RDFS, URIRef
import kms_quality as kq
ROOT = pathlib.Path(__file__).resolve().parent
base = {'ontology': 'kb/ontology.ttl', 'shapes': 'kb/shapes.ttl', 'as_of': '2026-11-12T00:00:00', 'label': 'контроль'}
g = rdflib.Graph().parse(ROOT / 'kb/data.ttl') + rdflib.Graph().parse(ROOT / 'kb/invalid-examples.ttl')
g.serialize(ROOT / 'kb/_ctrl1.ttl', format='turtle')
r1 = kq.measure({**base, 'id': 'ctrl1', 'data': 'kb/_ctrl1.ttl'})
g = rdflib.Graph().parse(ROOT / 'kb/data.ttl'); ID = 'https://kms.lnu.edu.ua/fenyn/res/id/'
for x in list(g.subjects(RDFS.label, None))[:6]: g.remove((x, RDFS.label, None))
for p, o in list(g.predicate_objects(URIRef(ID + 'wt-k01'))): g.add((URIRef(ID + 'wt-k01-copy'), p, o))
g.serialize(ROOT / 'kb/_ctrl2.ttl', format='turtle')
r2 = kq.measure({**base, 'id': 'ctrl2', 'data': 'kb/_ctrl2.ttl'})
print('контроль 1 (invalid-examples):  M2 =', round(r1['metrics']['M2'], 3), '| порушень:', r1['details']['M2']['violations'], r1['details']['M2']['top_messages'][:2])
print('контроль 2 (дублікат, без міток): M4 =', round(r2['metrics']['M4'], 3), '| M7 =', round(r2['metrics']['M7'], 3), '| M1 =', round(r2['metrics']['M1'], 3))
for f in ('_ctrl1.ttl', '_ctrl2.ttl'): (ROOT / 'kb' / f).unlink()
json.dump({'ctrl1': r1['metrics'], 'ctrl2': r2['metrics']}, open(ROOT / 'results/sensitivity.json', 'w'), indent=1)
