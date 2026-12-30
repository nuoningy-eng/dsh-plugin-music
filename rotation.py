"""Account-local edition calendar. Dates use China Standard Time."""
import datetime as dt
from itertools import groupby

BJ = dt.timezone(dt.timedelta(hours=8))

def today():
    return dt.datetime.now(BJ).date().isoformat()

def schedule(series, now=None):
    date = (now or dt.datetime.now(BJ)).astimezone(BJ).date()
    entries, selected = [], None
    for week, group in groupby(series, key=lambda e: e.get('week')):
        items = sorted(group, key=lambda e: e['number'] if week else e['created'])
        first = dt.datetime.fromtimestamp(max(e['created'] for e in items), BJ).date()
        if selected is None:
            selected = items[max(0, (date-first).days) % len(items)]['created']
        for i, ep in enumerate(items):
            entries.append(dict(ep, number=ep.get('number') or i+1,
                                planned=(first+dt.timedelta(days=i)).isoformat()))
    return entries, selected
