"""Read-only projection of a linked snapshot onto QQ recordings."""
from collections import defaultdict
import json
import re
import taste
from matching import norm, match
from radio import decorate
from library import fingerprint

# Album-only version labels are common even when song titles are identical.
VERSION=re.compile(r'现场|演唱会|翻唱|伴奏|重制|重录|混音|不插电|纯音乐|加速|降速|\b(live|remaster\w*|cover|remix|demo|instrumental|acoustic|unplugged)\b',re.I)

def version(t):
    return {m.group().casefold() for m in VERSION.finditer(t.get('album') or '')}

def identity(t):
    return norm(t.get('title')),norm(t.get('artist'))

def select(history,candidates):
    """Only accept a unique, version-compatible match, with measured duration."""
    sig=identity(history)
    if not all(sig):return None
    hits={t['key']:t for t in candidates if t.get('source')=='qqmusic' and
          t.get('key')=='qqmusic:'+str(t.get('id')) and identity(t)==sig and
          match(history,t)=='exact' and version(t)==version(history)}
    if len(hits)>1 and norm(history.get('album')):
        hits={k:t for k,t in hits.items() if norm(t.get('album'))==norm(history.get('album'))}
    return next(iter(hits.values())) if len(hits)==1 else None

def cached_key(c,t):
    return 'resolved:'+c.remote['qqmusic'].owner+':'+fingerprint([t['key'],identity(t),t.get('album'),t.get('duration')])

def resolve(c,history):
    """Use only recording metadata for a search explicitly requested in the UI."""
    remote=c.remote['qqmusic']
    result=c.search('qqmusic',(history['title']+' '+history['artist'])[:100])
    remote.guard()
    selected=select(history,result)
    if selected:
        c.store.put(cached_key(c,history),selected)
        return decorate(c,[dict(selected,historyKey=history['key'])])[0]
    return None

def project(c,history):
    by_song=defaultdict(list)
    for t in c.tracks.values():
        if t['source']=='qqmusic':by_song[identity(t)].append(t)
    rows=[]
    for h in history:
        if h['source']!='netease':continue
        song=select(h,by_song.get(identity(h),()))
        if not song and 'qqmusic' in c.remote:
            saved=c.store.get(cached_key(c,h))
            if saved:
                song=select(h,[c.tracks.get(saved['key'],saved)])
                if song:c.tracks.setdefault(song['key'],song)
        rows.append(dict(song,historyKey=h['key']) if song else h)
    return decorate(c,rows)

def recent(c,owner):
    # Keep every listening event in SQLite. The view shows each recording once.
    remote=c.remote.get('qqmusic')
    if not remote or remote.owner!=owner:return []
    tracks={}
    for key,at,meta in c.store.db.execute(
            'select song,max(started),metadata from listens where owner=? group by song order by max(started) desc',(owner,)):
        tracks[key]=(at,json.loads(meta))
    # Earlier versions kept counts and the latest timestamp only.
    missing=[key for key,h in c.history.items() if h.get('last') and key not in tracks and key not in c.tracks]
    if missing:taste.restore_keys(c,missing)
    for key,h in c.history.items():
        if h.get('last') and key not in tracks and key in c.tracks:tracks[key]=(h['last'],c.tracks[key])
    out=[]
    for key,(at,t) in sorted(tracks.items(),key=lambda pair:-pair[1][0]):
        if t.get('source')!='qqmusic' or t.get('key')!=key or not key.startswith('qqmusic:'):continue
        c.tracks.setdefault(key,t)
        out.append(dict(c.tracks[key],listenedAt=at,plays=c.history.get(key,{}).get('heard',0)))
    return decorate(c,out)
