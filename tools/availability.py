#!/usr/bin/env python3
"""Vatican Glamorous (Passeggiata del Gelsomino) — notti occupate per il calendario del sito.

Legge il calendario iCal di Airbnb (indirizzo nel segreto AIRBNB_ICAL_URL, mai nel codice né nei log)
e aggiorna data/availability.json con l'elenco delle notti occupate
(dal giorno di arrivo al giorno prima della partenza):

    {"updated": "2026-12-20T01:30:00Z", "booked": ["2027-01-02", "2027-01-03", ...]}

Uso:  python3 tools/availability.py data/availability.json

- Se Airbnb non risponde, il file già pubblicato resta com'è.
- Il file viene riscritto solo se le notti occupate cambiano.
- Scrive in GITHUB_OUTPUT changed=true|false.
Adattato dallo script di Villa Brando.
"""
import datetime as dt
import json
import os
import sys
import urllib.request

UA = {'User-Agent': 'VaticanGlamorous-availability/1.0 (+https://www.vaticanglamorous.com)'}
DAYS_BACK, DAYS_AHEAD = 1, 550


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def parse_date(value):
    value = value.strip()[:8]
    return dt.date(int(value[:4]), int(value[4:6]), int(value[6:8]))


def booked_nights(ics_text):
    # "unfold": le righe che iniziano con spazio continuano la precedente
    lines = []
    for raw in ics_text.replace('\r\n', '\n').split('\n'):
        if raw.startswith((' ', '\t')) and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    if not any(l.startswith('BEGIN:VCALENDAR') for l in lines):
        raise ValueError('risposta non è un calendario iCal')
    today = dt.date.today()
    lo, hi = today - dt.timedelta(days=DAYS_BACK), today + dt.timedelta(days=DAYS_AHEAD)
    nights, start, end = set(), None, None
    for line in lines:
        if line == 'BEGIN:VEVENT':
            start = end = None
        elif line.startswith('DTSTART'):
            start = parse_date(line.split(':', 1)[1])
        elif line.startswith('DTEND'):
            end = parse_date(line.split(':', 1)[1])
        elif line == 'END:VEVENT' and start:
            end = end or start + dt.timedelta(days=1)
            d = start
            while d < end:  # la notte di partenza è libera
                if lo <= d <= hi:
                    nights.add(d.isoformat())
                d += dt.timedelta(days=1)
    return sorted(nights)


def set_output(changed):
    path = os.environ.get('GITHUB_OUTPUT')
    if path:
        with open(path, 'a') as f:
            f.write(f'changed={"true" if changed else "false"}\n')


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'data/availability.json'
    current = None
    try:
        with open(out) as f:
            current = json.load(f)
    except Exception:
        pass  # primo giro: il file non c'è ancora

    url = os.environ.get('AIRBNB_ICAL_URL', '').strip()
    if not url:
        print('::warning::Segreto AIRBNB_ICAL_URL mancante: il file pubblicato resta com’è')
        set_output(False)
        return
    try:
        booked = booked_nights(get(url))
    except Exception as e:  # solo il tipo di errore: l'indirizzo non compare mai nei log
        print(f'::warning::Calendario Airbnb non letto ({type(e).__name__}): il file pubblicato resta com’è')
        set_output(False)
        return

    print(f'Calendario Airbnb letto: {len(booked)} notti occupate')
    if current is not None and current.get('booked') == booked:
        print('Nessuna variazione')
        set_output(False)
        return
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    data = {'updated': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'booked': booked}
    with open(out, 'w') as f:
        json.dump(data, f, separators=(',', ':'))
        f.write('\n')
    print('Notti occupate cambiate')
    set_output(True)


if __name__ == '__main__':
    main()
