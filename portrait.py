"""Evidence from liked recordings and year lists, with private per-account annotations."""
from collections import Counter,defaultdict
import re
from library import fingerprint
from radio import signature

AXES=('style','sound','mood','theme','language','version')
def group(rows,axis):
    buckets=defaultdict(list)
    for t in rows:
        name=t.get('tags',{}).get(axis,'').strip()
        if name:buckets[name].append(t)
    items=[]
    for name,tracks in buckets.items():
        artists=set();ex=[]
        for t in tracks:
            if t['artist'] not in artists:
                ex.append(t);artists.add(t['artist'])
        ex.extend(t for t in tracks if t not in ex)
        items.append(dict(name=name,count=len(tracks),examples=[dict(title=t['title'],artist=t['artist']) for t in ex[:5]]))
    return sorted(items,key=lambda item:-item['count'])

def analyze(c,archive,owner):
    labels=c.store.get('portrait-labels:'+owner,{})
    songs={}
    for source,lists,tracks in [('qq',c.lists.values(),c.tracks),('ne',archive.get('lists',[]),archive.get('tracks',{}))]:
        for p in lists:
            if p['kind'] not in ('likes','own'):continue
            for k in p['tracks']:
                t=tracks.get(k)
                if not t:continue
                sig=signature(t)
                if not all(sig):continue
                if sig not in songs:
                    tags=dict(labels.get(fingerprint(sig),{}))
                    for pattern,name in [(r'\blive\b|演唱会|现场版','现场'),(r'\bremix\b|混音','混音'),(r'\bdemo\b|小样','小样'),(r'\bacoustic\b|不插电','不插电'),(r'\bcover\b|翻唱|カバー','翻唱')]:
                        if re.search(pattern,t['title'],re.I):
                            tags['version']=name;break
                    songs[sig]=dict(title=t['title'],artist=t['artist'],tags=tags,years=[],qq='',ne=False,rating=0)
                row=songs[sig]
                if source=='qq':
                    row['qq']=row['qq'] or k
                    h=c.history.get(k,{})
                    if h.get('rating')==-1 or row['rating']!=-1:row['rating']=h.get('rating',row['rating'])
                    row['done']=max(row.get('done',0),h.get('finish',0))
                    row['skips']=max(row.get('skips',0),h.get('skip',0))
                else:row['ne']=True
                y=p.get('year')
                if y and y not in row['years']:row['years'].append(y)
    allrows=list(songs.values())
    rows=[t for t in allrows if t['rating']!=-1]
    rows.sort(key=lambda t:(t['rating'],t.get('done',0)-t.get('skips',0),bool(t['qq'] and t['ne']),bool(t['years']),bool(t['qq'])),reverse=True)
    axes={}
    for axis in AXES:
        groups=group(rows,axis)
        for g in groups:
            members=[r for r in rows if r['tags'].get(axis)==g['name']]
            g['keys']=[r['qq'] for r in members if r['qq']]
            g['years']=sorted({y for t in members for y in t['years']})
            g['both']=sum(bool(t['qq'] and t['ne']) for t in members)
        axes[axis]=groups
    years=[]
    for year in sorted({y for r in rows for y in r['years']},reverse=True):
        period=[r for r in rows if year in r['years']]
        styles=group(period,'style')
        years.append(dict(name=year,count=len(period),styles=styles[:3],coverage=sum(x['count'] for x in styles),
                         keys=[r['qq'] for r in period if r['qq']],examples=[dict(title=r['title'],artist=r['artist']) for r in period[:5]]))
    axes['year']=years
    events={e:sum(h.get(e,0) for h in c.history.values()) for e in ['finish','skip']}
    events['positive']=sum(h.get('rating')==1 for h in c.history.values())
    return dict(total=len(rows),both=sum(bool(t['qq'] and t['ne']) for t in rows),
                labeled=sum('style' in t['tags'] for t in rows),excluded=len(allrows)-len(rows),axes=axes,events=events)

def brief(c,archive,owner):
    result=analyze(c,archive,owner)
    return dict(total=result['total'],labeled=result['labeled'],
                signals={a:[(g['name'],g['count'],[x['title'] for x in g['examples'][:2]]) for g in result['axes'][a][:8]] for a in AXES},
                years={p['name']:[g['name'] for g in p['styles'][:2]] for p in result['axes']['year']})
