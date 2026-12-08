# -*- coding: utf-8 -*-
"""СР 14. Очищення графа знань за результатами заміру S2 → kb/graph_clean.ttl і kb/ontology_v1_2.ttl.
Кожне виправлення відповідає проблемі, яку показала метрика:
  M3  терміни поза онтологією: синоніми замінено термінами онтології (Company→EnergyCompany, Plant→PowerPlant, Record→MaintenanceRecord,
      taxId→schema:taxID), надлишкову res:kind видалено, нові поняття (Generator, Transformer, …) оголошено в онтології 1.2 з визначеннями;
  M7  92 вимірювання без мітки – згенеровано мітки; однакові мітки робіт доповнено датою; 35 властивостей онтології без визначень – додано;
  M8  CQ7 не мав відповіді, бо компанії не мали типу EnergyCompany – виправлено першим пунктом;
  приватність: res:email працівників видалено (мінімізація персональних даних, для задач KMS не потрібні).
python clean.py"""
import pathlib, rdflib
from rdflib import RDF, RDFS, OWL, Literal, Namespace, URIRef, XSD
ROOT = pathlib.Path(__file__).resolve().parent
RES = Namespace('https://kms.lnu.edu.ua/fenyn/res#'); SCHEMA = Namespace('https://schema.org/')
g = rdflib.Graph().parse(ROOT / 'kb/graph_sr9.ttl'); o = rdflib.Graph().parse(ROOT / 'kb/ontology.ttl')
log = []
# 1. синоніми класів → терміни онтології
for old, new in (('Company', 'EnergyCompany'), ('Plant', 'PowerPlant'), ('Record', 'MaintenanceRecord')):
    xs = list(g.subjects(RDF.type, RES[old]))
    for x in xs: g.remove((x, RDF.type, RES[old])); g.add((x, RDF.type, RES[new]))
    log.append(f'клас {old} → {new}: {len(xs)}')
# 2. властивості: синонім, надлишкова, персональні дані
n = 0
for x, v in list(g.subject_objects(RES.taxId)): g.remove((x, RES.taxId, v)); g.add((x, SCHEMA.taxID, v)); n += 1
log.append(f'res:taxId → schema:taxID: {n}')
for p, why in ((RES.kind, 'дублює rdf:type'), (RES.email, 'персональні дані, не потрібні')):
    k = len(list(g.triples((None, p, None)))); g.remove((None, p, None)); log.append(f'видалено res:{str(p).split("#")[1]} ({why}): {k}')
# 3. мітки вимірювань і робіт
k = 0
for m in g.subjects(RDF.type, RES.Measurement):
    if (m, RDFS.label, None) in g: continue
    s = str(g.value(m, RES.measuredBy)).split('/')[-1]; t = str(g.value(m, RES.observedAt))[:16].replace('T', ' ')
    g.add((m, RDFS.label, Literal(f"Вимірювання {str(m).split('/')[-1]} ({s}, {t})", lang='uk'))); k += 1
log.append(f'мітки вимірювань: {k}')
k = 0
for w in set(g.subjects(RES.startedAt, None)):
    lab = g.value(w, RDFS.label); d = str(g.value(w, RES.startedAt))[:10]
    if lab is not None and d not in str(lab):
        g.remove((w, RDFS.label, lab)); g.add((w, RDFS.label, Literal(f'{lab}, {d}', lang='uk'))); k += 1
log.append(f'мітки робіт доповнено датою: {k}')
# 4. онтологія 1.2: нові поняття й визначення властивостей
o.set((URIRef('https://kms.lnu.edu.ua/fenyn/res'), OWL.versionInfo, Literal('1.2')))
NEW_C = {'Generator': ('Component', 'генератор', 'Вузол вітрової турбіни, що перетворює механічну енергію ротора на електричну.'),
         'Transformer': ('Equipment', 'трансформатор', 'Обладнання станції, що підвищує напругу для видачі енергії в мережу.'),
         'GridNode': ('PhysicalAsset', 'вузол мережі', 'Точка електричної мережі, до якої приєднано станцію або обладнання.'),
         'Substation': ('GridNode', 'підстанція', 'Вузол мережі з трансформацією напруги, через який станція видає енергію.'),
         'SparePart': ('PhysicalAsset', 'запасна частина', 'Складова, що витрачається під час технічного обслуговування чи ремонту.')}
for c, (sup, lab, com) in NEW_C.items():
    o.add((RES[c], RDF.type, OWL.Class)); o.add((RES[c], RDFS.subClassOf, RES[sup]))
    o.add((RES[c], RDFS.label, Literal(lab, lang='uk'))); o.add((RES[c], RDFS.comment, Literal(com, lang='uk')))
NEW_P = {'causedBy': (OWL.ObjectProperty, 'спричинено подією', 'Подія-причина, що викликала дану подію (ланцюг відмов).', 'Event', 'Event'),
         'dependsOn': (OWL.ObjectProperty, 'залежить від', 'Обладнання, без якого дана одиниця не може працювати (для аналізу впливу).', 'PhysicalAsset', 'PhysicalAsset'),
         'usesPart': (OWL.ObjectProperty, 'використовує запчастину', 'Запасна частина, витрачена під час роботи з обслуговування.', 'MaintenanceWork', 'SparePart'),
         'startedAt': (OWL.DatatypeProperty, 'час початку', 'Дата й час початку роботи з обслуговування.', 'MaintenanceWork', XSD.dateTime),
         'date': (OWL.DatatypeProperty, 'дата документа', 'Дата складання акта чи іншого документа.', 'MaintenanceRecord', XSD.date),
         'number': (OWL.DatatypeProperty, 'номер документа', 'Реєстраційний номер акта виконаних робіт.', 'MaintenanceRecord', XSD.string),
         'irradianceWm2': (OWL.DatatypeProperty, 'сонячна радіація, Вт/м²', 'Інтенсивність сонячного випромінювання в погодних даних.', 'WeatherData', XSD.decimal),
         'unitCostEUR': (OWL.DatatypeProperty, 'ціна одиниці, EUR', 'Вартість однієї одиниці запасної частини.', 'SparePart', XSD.decimal),
         'voltageKV': (OWL.DatatypeProperty, 'напруга, кВ', 'Номінальна напруга вузла мережі чи підстанції.', 'GridNode', XSD.decimal)}
for p, (t, lab, com, dom, rng) in NEW_P.items():
    o.add((RES[p], RDF.type, t)); o.add((RES[p], RDFS.label, Literal(lab, lang='uk'))); o.add((RES[p], RDFS.comment, Literal(com, lang='uk')))
    o.add((RES[p], RDFS.domain, RES[dom])); o.add((RES[p], RDFS.range, rng if isinstance(rng, URIRef) and str(rng).startswith(str(XSD)) else RES[rng]))
DEF = {'affects': 'Обладнання, якого стосується подія.', 'basedOn': 'Погодні дані, на основі яких побудовано прогноз.',
       'controls': 'Обладнання, яким керує правило.', 'documentedIn': 'Акт, у якому задокументовано подію та її усунення.',
       'employedBy': 'Компанія, у якій працює працівник.', 'forecastFor': 'Станція, для якої складено прогноз виробітку.',
       'hasPart': 'Складова частина фізичного об’єкта (обернена до partOf).', 'installedAt': 'Станція, на якій встановлено обладнання.',
       'locatedIn': 'Регіон, у якому розташована станція.', 'measuredBy': 'Датчик, який виконав вимірювання.',
       'observes': 'Обладнання, стан якого контролює датчик.', 'operatedBy': 'Енергокомпанія, що експлуатує станцію.',
       'partOf': 'Об’єкт, частиною якого є даний (транзитивна).', 'performedBy': 'Працівник, який виконав роботу.',
       'targets': 'Обладнання, на якому виконується робота.', 'triggeredBy': 'Подія, що стала причиною ремонту.',
       'capacityMWh': 'Енергоємність накопичувача.', 'commissioningDate': 'Дата введення об’єкта в експлуатацію.',
       'conditionText': 'Умова спрацювання правила керування природною мовою.', 'costEUR': 'Вартість виконаної роботи.',
       'durationH': 'Тривалість події в годинах.', 'forecastDate': 'Дата, на яку складено прогноз.',
       'forecastMWh': 'Прогнозований виробіток за добу.', 'hubHeightM': 'Висота башти турбіни до осі ротора.',
       'installedCapacityMW': 'Сумарна встановлена потужність станції.', 'model': 'Модель обладнання за паспортом виробника.',
       'observedAt': 'Момент часу, якому відповідає вимірювання.', 'occurredAt': 'Момент виникнення події.',
       'position': 'Посада працівника.', 'ratedPowerKW': 'Номінальна потужність одиниці обладнання.',
       'severity': 'Критичність події за шкалою 1 (низька) … 5 (аварійна).', 'stateOfHealth': 'Оцінка технічного стану у відсотках від нового.',
       'unit': 'Одиниця вимірювання значення.', 'value': 'Числове значення вимірювання.', 'windSpeedMS': 'Швидкість вітру в погодних даних.'}
k = 0
for p, d in DEF.items():
    if (RES[p], RDFS.comment, None) not in o: o.add((RES[p], RDFS.comment, Literal(d, lang='uk'))); k += 1
log.append(f'визначення властивостей додано: {k}; нових класів: {len(NEW_C)}, властивостей: {len(NEW_P)}')
o.bind('res', RES); g.bind('res', RES); g.bind('schema', SCHEMA)
g.serialize(ROOT / 'kb/graph_clean.ttl', format='turtle'); o.serialize(ROOT / 'kb/ontology_v1_2.ttl', format='turtle')
print('\n'.join(log)); print(f'граф: {len(g)} трійок; онтологія 1.2: {len(o)} трійок')
