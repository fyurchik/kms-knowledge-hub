# -*- coding: utf-8 -*-
"""СР 14. Вісім метрик якості знань для KMS «Відновлювані ресурси» (онтологія ЛР 8 + граф знань ЛР 8 / СР 9).

Заміри (snapshots.json): кожен – файл даних, онтологія, SHACL-форми й дата заміру.
Метрики (формули – у METRICS нижче й у звіті):
  M1 повнота обов'язкових властивостей     M5 актуальність подій і вимірювань
  M2 валідність (SHACL)                    M6 цілісність посилань (немає «висячих» IRI)
  M3 відповідність онтології               M7 зрозумілість (мітки й визначення)
  M4 унікальність сутностей                M8 придатність: частка питань компетентності з відповіддю
Запуск: python kms_quality.py → results/measurements.json, results/measurements.csv"""
import json, pathlib, sys, datetime as dt
from collections import defaultdict
import rdflib
from rdflib import RDF, RDFS, OWL, Namespace, Literal, URIRef
from pyshacl import validate

ROOT = pathlib.Path(__file__).resolve().parent
RES = Namespace('https://kms.lnu.edu.ua/fenyn/res#'); SKOS = Namespace('http://www.w3.org/2004/02/skos/core#')
SNAP = json.load(open(ROOT / 'snapshots.json', encoding='utf-8'))

# M1: профіль обов'язкових властивостей для ключових класів (задача KMS – експлуатація та ТО)
REQUIRED = {
    'WindTurbine': ['label', 'model', 'ratedPowerKW', 'installedAt'],
    'Measurement': ['value', 'unit', 'observedAt', 'measuredBy'],
    'Event':       ['label', 'occurredAt', 'severity', 'affects'],
    'MaintenanceWork': ['label', 'performedBy', 'targets', 'costEUR'],
    'Employee':    ['label', 'position', 'employedBy'],
}
EVENT_CLASSES = {'Event', 'AlarmEvent', 'FailureEvent', 'CurtailmentEvent'}
WORK_CLASSES = {'MaintenanceWork', 'PlannedMaintenance', 'CorrectiveRepair'}   # MaintenanceRecord – документ (акт), не робота
# M8: питання компетентності (що має вміти відповісти KMS) – SPARQL у словнику онтології
CQ = {
    'CQ1 обладнання зі станом < 80 %': 'SELECT ?x WHERE { ?x res:stateOfHealth ?h FILTER(?h < 80) }',
    'CQ2 турбіни і станції, де вони встановлені': 'SELECT ?t ?p WHERE { ?t a res:WindTurbine ; res:installedAt ?p . ?p a res:WindFarm }',
    'CQ3 події з обладнанням і станцією': 'SELECT ?e ?x ?p WHERE { ?e res:affects ?x . ?x res:installedAt ?p }',
    'CQ4 витрати на роботи за станціями': 'SELECT ?p (SUM(?c) AS ?s) WHERE { ?w res:targets ?x ; res:costEUR ?c . ?x res:installedAt ?p } GROUP BY ?p',
    'CQ5 хто виконав роботи і в якій компанії': 'SELECT ?w ?e ?co WHERE { ?w res:performedBy ?e . ?e res:employedBy ?co }',
    'CQ6 вузли турбін': 'SELECT ?t ?c WHERE { ?t a res:WindTurbine ; res:hasPart ?c }',
    'CQ7 оператор станцій – енергокомпанія': 'SELECT ?p ?co WHERE { ?p res:operatedBy ?co . ?co a res:EnergyCompany }',
    'CQ8 вимірювання й датчик, що його зробив': 'SELECT ?m ?s WHERE { ?m a res:Measurement ; res:measuredBy ?s ; res:value ?v ; res:unit ?u }',
}
PROPS = {'label': RDFS.label}


def prop(local): return PROPS.get(local, RES[local])


def local(u): return str(u).split('#')[-1].split('/')[-1]


def measure(s):
    g = rdflib.Graph().parse(ROOT / s['data']); onto = rdflib.Graph().parse(ROOT / s['ontology'])
    shapes = rdflib.Graph().parse(ROOT / s['shapes'])
    as_of = dt.datetime.fromisoformat(s['as_of'])
    full = g + onto
    types = defaultdict(set)
    for x, c in g.subject_objects(RDF.type): types[x].add(local(c))
    entities = [x for x in types if isinstance(x, URIRef)]
    m, det = {}, {}

    # M1 повнота: Σ наявних обов'язкових (сутність, властивість) / Σ очікуваних
    exp = got = 0; miss = defaultdict(int)
    for x, ts in types.items():
        cls = next((c for c in REQUIRED if c in ts or (c == 'Event' and ts & EVENT_CLASSES) or (c == 'MaintenanceWork' and ts & WORK_CLASSES)), None)
        if not cls: continue
        for p in REQUIRED[cls]:
            exp += 1
            if (x, prop(p), None) in g: got += 1
            else: miss[f'{cls}.{p}'] += 1
    m['M1'] = got / exp if exp else None; det['M1'] = {'expected': exp, 'present': got, 'top_missing': sorted(miss.items(), key=lambda k: -k[1])[:4]}

    # M2 валідність: частка цільових вузлів SHACL без порушень (виведення RDFS над даними+онтологією)
    conforms, rg, _ = validate(g, shacl_graph=shapes, ont_graph=onto, inference='rdfs', allow_warnings=True)
    SH = Namespace('http://www.w3.org/ns/shacl#')
    bad = {o for o in rg.objects(None, SH.focusNode)}
    focus = set()
    for shp in shapes.subjects(RDF.type, SH.NodeShape):
        for c in shapes.objects(shp, SH.targetClass):
            focus |= {x for x in full.subjects(RDF.type, c)} | {x for sc in onto.transitive_subjects(RDFS.subClassOf, c) for x in g.subjects(RDF.type, sc)}
        for p in shapes.objects(shp, SH.targetSubjectsOf): focus |= set(g.subjects(p, None))
    focus = {x for x in focus if x in types}
    m['M2'] = 1 - len(bad & focus) / len(focus) if focus else None
    msgs = defaultdict(int)
    for r in rg.subjects(RDF.type, SH.ValidationResult): msgs[str(rg.value(r, SH.resultMessage))] += 1
    det['M2'] = {'focus_nodes': len(focus), 'nodes_with_violations': len(bad & focus), 'violations': len(set(rg.subjects(RDF.type, SH.ValidationResult))),
                 'top_messages': sorted(msgs.items(), key=lambda k: -k[1])[:3]}

    # M3 відповідність онтології: частка використаних у даних класів і властивостей, оголошених в онтології
    o_cls = {local(c) for c in onto.subjects(RDF.type, OWL.Class)}
    o_prop = {local(p) for t in (OWL.ObjectProperty, OWL.DatatypeProperty) for p in onto.subjects(RDF.type, t)}
    used_c = {local(c) for c in g.objects(None, RDF.type)}
    used_p = {local(p) for p in g.predicates() if str(p).startswith(str(RES))}
    ok = len(used_c & o_cls) + len(used_p & o_prop); tot = len(used_c) + len(used_p)
    m['M3'] = ok / tot; det['M3'] = {'used_classes': len(used_c), 'undeclared_classes': sorted(used_c - o_cls), 'used_props': len(used_p), 'undeclared_props': sorted(used_p - o_prop)}

    # M4 унікальність: 1 − частка сутностей-дублікатів. Дублікат = інший IRI з тим самим набором типів, міткою,
    # часом (occurredAt / startedAt / observedAt) і об'єктом (targets / affects / measuredBy).
    # Перша версія порівнювала лише мітку й тип і давала хибні дублікати (різні роботи з однаковою міткою).
    key = defaultdict(list)
    for x in entities:
        lab = g.value(x, RDFS.label)
        if lab is None: continue
        when = next((str(v) for p in (RES.occurredAt, RES.startedAt, RES.observedAt) for v in g.objects(x, p)), '')
        obj = next((str(v) for p in (RES.targets, RES.affects, RES.measuredBy) for v in g.objects(x, p)), '')
        key[(str(lab).strip().lower(), frozenset(types[x]), when, obj)].append(x)
    lab_key = defaultdict(int)
    for x in entities:
        lab = g.value(x, RDFS.label)
        if lab is not None: lab_key[(str(lab).strip().lower(), frozenset(types[x]))] += 1
    ambiguous = sum(v for v in lab_key.values() if v > 1)
    dups = sum(len(v) - 1 for v in key.values() if len(v) > 1)
    m['M4'] = 1 - dups / len(entities); det['M4'] = {'entities': len(entities), 'duplicates': dups, 'same_label_different_entities': ambiguous, 'examples': [[local(i) for i in v] for v in key.values() if len(v) > 1][:3]}

    # M5 актуальність: частка подій і вимірювань, не старших за 30 днів на дату заміру
    ts_p = [RES.occurredAt, RES.observedAt]; ages = []
    for p in ts_p:
        for _, v in g.subject_objects(p):
            try: ages.append((as_of - dt.datetime.fromisoformat(str(v))).days)
            except ValueError: pass
    m['M5'] = sum(a <= 30 for a in ages) / len(ages) if ages else None
    det['M5'] = {'dated_facts': len(ages), 'median_age_days': sorted(ages)[len(ages) // 2] if ages else None, 'as_of': s['as_of']}

    # M6 цілісність посилань: частка об'єктних посилань на ресурси, що описані (мають тип) у графі
    links = [(x, o) for x, p, o in g if isinstance(o, URIRef) and p != RDF.type and str(o).startswith('https://kms.lnu.edu.ua/fenyn/res/id/')]
    dangling = [o for _, o in links if o not in types]
    isolated = [x for x in entities if not any(isinstance(o, URIRef) and p != RDF.type for p, o in g.predicate_objects(x)) and (None, None, x) not in g]
    m['M6'] = 1 - len(dangling) / len(links) if links else None
    det['M6'] = {'links': len(links), 'dangling': len(dangling), 'dangling_examples': sorted({local(o) for o in dangling})[:4], 'isolated_entities': len(isolated)}

    # M7 зрозумілість: середнє з (частка сутностей з міткою @uk; частка термінів онтології з визначенням; частка унікальних міток)
    lab_uk = sum(any(isinstance(l, Literal) and l.language == 'uk' for l in g.objects(x, RDFS.label)) for x in entities) / len(entities)
    terms = [t for k in (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty) for t in onto.subjects(RDF.type, k) if isinstance(t, URIRef)]
    defined = sum(bool(list(onto.objects(t, RDFS.comment)) or list(onto.objects(t, SKOS.definition))) for t in terms) / len(terms)
    labeled = [x for x in entities if g.value(x, RDFS.label) is not None]
    cnt = defaultdict(int)
    for x in labeled: cnt[str(g.value(x, RDFS.label)).strip().lower()] += 1
    distinct = sum(cnt[str(g.value(x, RDFS.label)).strip().lower()] == 1 for x in labeled) / len(labeled)
    m['M7'] = (lab_uk + defined + distinct) / 3
    det['M7'] = {'entities_with_uk_label': round(lab_uk, 3), 'onto_terms_defined': round(defined, 3), 'onto_terms': len(terms), 'distinct_labels': round(distinct, 3)}

    # M8 придатність: частка питань компетентності, що повертають непорожню відповідь
    ans = {k: len(list(full.query(q, initNs={'res': RES}))) for k, q in CQ.items()}
    m['M8'] = sum(v > 0 for v in ans.values()) / len(ans); det['M8'] = ans
    return {'id': s['id'], 'label': s['label'], 'as_of': s['as_of'], 'triples': len(g), 'entities': len(entities), 'metrics': m, 'details': det}


if __name__ == '__main__':
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
    out = [measure(s) for s in SNAP]
    (ROOT / 'results').mkdir(exist_ok=True)
    json.dump(out, open(ROOT / 'results/measurements.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    names = ['M1 повнота', 'M2 валідність', 'M3 відп. онтології', 'M4 унікальність', 'M5 актуальність', 'M6 цілісність', 'M7 зрозумілість', 'M8 придатність']
    with open(ROOT / 'results/measurements.csv', 'w', encoding='utf-8') as f:
        f.write('metric,' + ','.join(o['id'] for o in out) + '\n')
        for k, n in zip([f'M{i}' for i in range(1, 9)], names): f.write(n + ',' + ','.join(f"{o['metrics'][k]:.3f}" for o in out) + '\n')
    print(f"{'метрика':20}" + ''.join(f"{o['id']:>12}" for o in out))
    print(f"{'трійок / сутностей':20}" + ''.join(f"{str(o['triples']) + '/' + str(o['entities']):>12}" for o in out))
    for k, n in zip([f'M{i}' for i in range(1, 9)], names):
        print(f'{n:20}' + ''.join(f"{o['metrics'][k]:12.3f}" for o in out))
