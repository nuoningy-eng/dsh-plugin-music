"""Small, discardable QQ track metadata cache. Never store playback URLs or audio."""
from pathlib import Path
from contextlib import closing
import json,os,sqlite3,time,threading,re
from library import account_id

from paths import CACHE as ROOT
MAX_BYTES=32*1024*1024
TTL=86400
NUMERIC=('size_flac','size_ape','size_320','size_320mp3','size_aac','size_192aac','size_128','size_128mp3')

def compact(raw):
    if not isinstance(raw,dict):return
    try:
        f=raw['file'];a=raw['album']
        data=dict(id=int(raw['id']),title=str(raw['title'])[:384],mid=raw['mid'],interval=float(raw['interval']),
                  album=dict(id=int(a['id']),name=str(a['name'])[:384],mid=a.get('mid','')),
                  mv={'vid':raw.get('mv',{}).get('vid') or 0},
                  singer=[dict(id=int(s['id']),name=str(s['name'])[:128]) for s in raw['singer'][:40]],
                  file=dict(media_mid=f['media_mid'],**{k:int(f.get(k) or 0) for k in NUMERIC}))
        ids=[data['mid'],data['file']['media_mid'],data['album']['mid'] or '0',str(data['mv']['vid'])]
        if not all(re.fullmatch('[A-Za-z0-9_-]{1,80}',k) for k in ids):return
        if data['id']<=0 or not any(data['file'][k]>0 for k in NUMERIC):return
        return data
    except (AttributeError,ValueError,TypeError,KeyError,OverflowError):return

class TrackCache:
    def __init__(self,owner,root=ROOT):
        self.owner=owner
        self.root=root
        self.db=root/'tracks.sqlite'
        self.hits=0;self.misses=0;self.enabled=False
        self.lookup={}
        self.covers={}
        self.lock=threading.Lock()
        try:
            for p in (root.parent,root,self.db):
                if p.is_symlink() or getattr(p,'is_junction',lambda:False)():return
            root.mkdir(parents=True,exist_ok=True)
            if root==ROOT and root.resolve()!=ROOT:return
            with closing(self.connect()) as db,db:
                db.execute('CREATE TABLE IF NOT EXISTS tracks(owner TEXT,id INTEGER,stamp INTEGER,body TEXT,PRIMARY KEY(owner,id))')
                db.execute('DELETE FROM tracks WHERE stamp<?',(time.time()-TTL,))
            self.enabled=True
        except (OSError,sqlite3.Error):pass
    def connect(self):
        db=sqlite3.connect(self.db,timeout=.12)
        size=int(db.execute('pragma page_size').fetchone()[0])
        db.execute('pragma max_page_count='+str(MAX_BYTES//size))
        return db
    def get(self,sid,count=True):
        if not self.enabled:return
        try:
            with closing(self.connect()) as db:
                row=db.execute('SELECT body FROM tracks WHERE owner=? and id=? and stamp>=?',(self.owner,int(sid),time.time()-TTL)).fetchone()
            raw=compact(json.loads(row[0])) if row else None
            if raw and raw['id']==int(sid):
                if count:self.hits+=1
                self.remember_art(raw)
                return raw
        except (sqlite3.Error,TypeError,ValueError,OSError):pass
        if count:self.misses+=1
    def remember_art(self,t):
        mid=t['album']['mid']
        if mid:
            if len(self.covers)>=128:self.covers.pop(next(iter(self.covers)),None)
            self.covers[str(t['id'])]='https://y.gtimg.cn/music/photo_new/T002R500x500M000'+mid+'.jpg'
    def put(self,tracks):
        if not self.enabled:return
        stamp=int(time.time())
        entries=[]
        for t in tracks:
            clean=compact(t)
            if clean:
                self.remember_art(clean)
                entries.append((self.owner,clean['id'],stamp,json.dumps(clean,ensure_ascii=False)))
        if not entries:return
        try:
            with closing(self.connect()) as db,db:
                db.execute('DELETE FROM tracks WHERE stamp<?',(stamp-TTL,))
                count=db.execute('SELECT count(*) FROM tracks').fetchone()[0]
                if count+len(entries)>12000:
                    db.execute('DELETE FROM tracks WHERE rowid IN (SELECT rowid FROM tracks ORDER BY stamp LIMIT ?)',(max(1000,count+len(entries)-12000),))
                db.executemany('INSERT OR REPLACE INTO tracks VALUES(?,?,?,?)',entries)
        except (sqlite3.Error,OSError):pass
    def warm(self,provider,ids):
        if not self.enabled:return
        with self.lock:
            if account_id(provider)!=self.owner:return
            missing=[int(i) for i in dict.fromkeys(ids) if str(i).isdigit() and not self.get(i,False)]
            for i in range(0,len(missing),40):
                chunk=missing[i:i+40]
                try:
                    if account_id(provider)!=self.owner:return
                    rows=provider.api.batch_song_details(chunk)
                    if account_id(provider)!=self.owner:return
                    self.put([t for t in rows if t.get('id') in chunk])
                except Exception:return

def connect_cache(provider,owner):
    """Only intercept public track detail metadata. Leave authorization and media selection to FeelUOwn."""
    if not getattr(provider,'api',None):return None
    cache=TrackCache(owner)
    api=provider.api
    original=getattr(api,'_personal_detail',api.song_detail)
    api._personal_detail=original
    def detail(sid):
        if account_id(provider)!=owner:return original(sid)
        start=time.monotonic()
        data=cache.get(sid)
        hit=data is not None
        if not hit:
            data=original(sid)
            if account_id(provider)==owner:cache.put([data])
        cache.lookup[str(sid)]=(start,hit,round((time.monotonic()-start)*1000))
        if len(cache.lookup)>128:cache.lookup.pop(next(iter(cache.lookup)),None)
        return data
    api.song_detail=detail
    return cache
