#!/usr/bin/env python3
"""Scarica da OpenF1 le sessioni concluse e le salva in data/ (eseguito da GitHub Actions).
Uso: python scripts/fetch_data.py [anno ...]   (senza argomenti: anno corrente)"""
import json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta

API = 'https://api.openf1.org/v1/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
DEADLINE = time.time() + float(os.environ.get('MAX_MINUTES', '300')) * 60
MIN_GAP = float(os.environ.get('MIN_GAP', '2.1'))   # secondi tra richieste (limite OpenF1)
last = 0.0

class OutOfTime(Exception): pass

def get(path, tries=8):
    global last
    for i in range(tries):
        time.sleep(max(0, MIN_GAP - (time.time() - last)))
        last = time.time()
        try:
            req = urllib.request.Request(API + path, headers={'User-Agent': 'f1-lab'})
            with urllib.request.urlopen(req, timeout=90) as r:
                d = json.load(r)
                return d if isinstance(d, list) else []
        except urllib.error.HTTPError as e:
            if e.code == 404: return []
            time.sleep(20 if e.code == 429 else 4 * (i + 1))
        except Exception:
            time.sleep(4 * (i + 1))
    raise RuntimeError('OpenF1 non risponde: ' + path)

parse = lambda x: datetime.fromisoformat(x.replace('Z', '+00:00'))
iso = lambda t: t.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.') + f'{t.microsecond // 1000:03d}'
ms = lambda x: int(parse(x).timestamp() * 1000)
LAPK = ['driver_number', 'lap_number', 'lap_duration', 'duration_sector_1', 'duration_sector_2', 'duration_sector_3',
        'is_pit_out_lap', 'date_start', 'i1_speed', 'i2_speed', 'st_speed']

def fetch_rc(k):
    return [{a: m.get(a) for a in ('date', 'category', 'flag', 'message', 'driver_number', 'lap_number')}
            for m in get(f'race_control?session_key={k}')]

def fetch_radio(k):
    return [{a: r.get(a) for a in ('date', 'driver_number', 'recording_url')} for r in get(f'team_radio?session_key={k}')]

def upgrade(path, s):
    """Aggiunge team radio e messaggi completi della direzione gara a sessioni già scaricate."""
    with open(path, encoding='utf-8') as f: d = json.load(f)
    if 'radio' in d: return
    k = s['session_key']
    d['race_control'] = fetch_rc(k); d['radio'] = fetch_radio(k)
    dump(d, path)

def build(s):
    k = s['session_key']
    laps = [{a: l.get(a) for a in LAPK} for l in get(f'laps?session_key={k}')]
    rc = fetch_rc(k)
    d = {'session': s, 'drivers': get(f'drivers?session_key={k}'), 'laps': laps,
         'stints': get(f'stints?session_key={k}'), 'race_control': rc,
         'result': get(f'session_result?session_key={k}'), 'radio': fetch_radio(k),
         'weather': [{a: w.get(a) for a in ('date', 'air_temperature', 'track_temperature', 'humidity', 'rainfall')}
                     for w in get(f'weather?session_key={k}')], 'tele': {}}
    deleted = {(m['driver_number'], m['lap_number']) for m in rc if 'DELETED' in (m.get('message') or '').upper() and m.get('driver_number') and m.get('lap_number')}
    for n in sorted({l['driver_number'] for l in laps}):
        if time.time() > DEADLINE: raise OutOfTime()
        ok = [l for l in laps if l['driver_number'] == n and l['lap_duration'] and l['date_start']
              and (n, l['lap_number']) not in deleted]
        if not ok: continue
        b = min(ok, key=lambda l: l['lap_duration'])
        t0 = parse(b['date_start']) - timedelta(seconds=1)
        t1 = parse(b['date_start']) + timedelta(seconds=b['lap_duration'] + 1)
        q = f'driver_number={n}&session_key={k}&date>={iso(t0)}&date<={iso(t1)}'
        car = [[ms(r['date']), r['speed'], r['throttle'], r['brake'], r['n_gear']] for r in get('car_data?' + q)]
        loc = [[ms(r['date']), r['x'], r['y']] for r in get('location?' + q) if r.get('x') or r.get('y')]
        d['tele'][str(n)] = {'lap': b['lap_number'], 'car': car, 'loc': loc}
    return d

def dump(obj, path):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, separators=(',', ':'), ensure_ascii=False)

def main():
    years = [int(a) for a in sys.argv[1:] if a.isdigit()] or [datetime.now(timezone.utc).year]
    os.makedirs(OUT, exist_ok=True)
    for y in years:
        sess = get(f'sessions?year={y}')
        if not sess:
            print('nessuna sessione per', y); continue
        dump(sess, f'{OUT}/sessions_{y}.json')
        now = datetime.now(timezone.utc)
        for s in sorted(sess, key=lambda s: s['date_start'], reverse=True):
            end = parse(s['date_end'])
            path = f"{OUT}/session_{s['session_key']}.json"
            if now < end + timedelta(minutes=45): continue
            if os.path.exists(path):
                if time.time() < DEADLINE: upgrade(path, s)
                continue
            if time.time() > DEADLINE:
                print('Tempo esaurito: si riprende al prossimo avvio.'); return
            print('scarico', y, s.get('circuit_short_name'), s['session_name'], flush=True)
            try:
                d = build(s)
            except OutOfTime:
                print('Tempo esaurito a metà sessione: si riprende al prossimo avvio.'); return
            if d['laps'] or now - end > timedelta(days=3):
                dump(d, path)

if __name__ == '__main__':
    main()
