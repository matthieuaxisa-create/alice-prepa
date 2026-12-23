import json, sys
from datetime import datetime, timezone
from functools import cmp_to_key

URL = 'https://competitions.ffbb.com/competitions/nfu18-elite-b'
# Les deux phases de la saison : la poule A de la 1re phase (sept. – déc. 2026), puis celle de la 2e phase (janv. – mai 2027).
# La FFBB les appelle toutes les deux « Poule A » : on les reconnaît à leur identifiant.
POULES = {'200000003054419': 1, '200000003068879': 2}
PHASE = 2   # le classement publié est celui de cette phase
KEYS = {'LA SEYNE BASKET - 1': 'LSB', 'LA SEYNE BASKET': 'LSB', 'UNION SPORTIVE ASM BEAUMONT BASKET-BALL': 'BEA', 'ST CHAMOND BASKET VALLEE DU GIER': 'STC',
        'CANET RBC': 'CRB', 'MONACO BASKET ASSOCIATION': 'MON', 'ST GENIS OULLINS STE FOY FEMININ': 'SGO',
        'TOULOUSE METROPOLE BASKET SAS': 'TMB', 'BLMA': 'BLM', 'BC LA TRONCHE MEYLAN': 'LTM'}
TEAMS = {1: {'LSB', 'BEA', 'STC', 'CRB', 'MON', 'SGO'}, 2: {'LSB', 'CRB', 'MON', 'TMB', 'BLM', 'LTM'}}

html = sys.stdin.read()
chunks = [p.split('"])')[0] for p in html.split('self.__next_f.push([1,"')[1:]]
flight = ''.join(chunks).encode('latin-1', 'ignore').decode('unicode_escape')
dec = json.JSONDecoder()

def arrays(key):
    out, i, tag = [], 0, '"' + key + '":['
    while True:
        i = flight.find(tag, i)
        if i < 0:
            return out
        out.append(dec.raw_decode(flight, i + len(tag) - 1)[0])
        i += len(tag)

matches = {}
for arr in arrays('rencontres'):
    for r in arr:
        ph = POULES.get((r.get('idPoule') or {}).get('id'))
        if not ph:
            continue
        s1, s2 = r.get('resultatEquipe1'), r.get('resultatEquipe2')
        played = bool(r.get('joue')) and s1 not in (None, '') and s2 not in (None, '')
        matches[r['id']] = {'ph': ph, 'd': r['date_rencontre'][:16], 'h': KEYS.get(r['nomEquipe1']), 'a': KEYS.get(r['nomEquipe2']), 'sh': int(s1) if played else None, 'sa': int(s2) if played else None}

count = {ph: sum(1 for v in matches.values() if v['ph'] == ph) for ph in (1, 2)}
bad = [v for v in matches.values() if v['h'] not in TEAMS[v['ph']] or v['a'] not in TEAMS[v['ph']]]
if count != {1: 30, 2: 30} or bad:
    sys.exit('ERREUR : ' + str(count[1]) + ' + ' + str(count[2]) + ' matchs trouvés (30 + 30 attendus)' + (' ; équipe inconnue' if bad else ''))

# Le classement de la phase en cours : le tableau FFBB dont toutes les équipes sont de cette poule
# (le widget n'en montre parfois que 5 : les manquantes sont recalculées à partir des résultats).
cur = TEAMS[PHASE]
standings, rank = {}, {}
for arr in arrays('classements'):
    ks = [KEYS.get((t.get('idEngagement') or {}).get('nom', '')) for t in arr]
    known = [k for k in ks if k]
    if not known or any(k not in cur for k in known) or not (set(known) - TEAMS[3 - PHASE]):
        continue
    for i, (t, k) in enumerate(zip(arr, ks)):
        if k:
            rank[k] = i
            standings[k] = {'t': k, 'pts': int(t['points']), 'j': int(t['matchJoues']), 'v': int(t['gagnes']), 'd': int(t['perdus']), 'pm': int(t['paniersMarques']), 'pe': int(t['paniersEncaisses'])}
    break

for k in cur - set(standings):
    row = {'t': k, 'pts': 0, 'j': 0, 'v': 0, 'd': 0, 'pm': 0, 'pe': 0}
    for v in matches.values():
        if v['ph'] != PHASE or v['sh'] is None or k not in (v['h'], v['a']):
            continue
        us, them = (v['sh'], v['sa']) if v['h'] == k else (v['sa'], v['sh'])
        row['j'] += 1
        row['pm'] += us
        row['pe'] += them
        if us > them:
            row['v'] += 1
            row['pts'] += 2
        else:
            row['d'] += 1
            row['pts'] += 1
    standings[k] = row

# Ordre : les points, puis l'ordre de la FFBB (qui départage les égalités au match particulier), sinon l'écart.
def cmp(a, b):
    if a['pts'] != b['pts']:
        return b['pts'] - a['pts']
    if a['t'] in rank and b['t'] in rank:
        return rank[a['t']] - rank[b['t']]
    return (b['pm'] - b['pe']) - (a['pm'] - a['pe'])
rows = sorted(standings.values(), key=cmp_to_key(cmp))

doc = {'asOf': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'source': URL, 'phase': PHASE,
       'matches': {i: {'d': v['d'], 'sh': v['sh'], 'sa': v['sa']} for i, v in matches.items()}, 'standings': rows}
json.dump(doc, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
mine = [v for v in matches.values() if v['ph'] == PHASE]
played = sum(1 for v in mine if v['sh'] is not None)
canet = sorted([m for m in matches.values() if 'CRB' in (m['h'], m['a']) and m['sh'] is not None], key=lambda m: m['d'])
last = canet[-1] if canet else None
print('OK : phase ' + str(PHASE) + ', ' + str(played) + ' matchs joués sur 30 ; classement : ' + ', '.join(r['t'] + ' ' + str(r['pts']) for r in rows) + (' ; dernier match Canet : ' + last['h'] + ' ' + str(last['sh']) + '-' + str(last['sa']) + ' ' + last['a'] if last else ''))
