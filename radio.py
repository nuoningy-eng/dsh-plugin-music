"""Select QQ metadata locally. No audio, credentials, or model requests."""
from collections import Counter
import datetime, random, time, math
from matching import norm
from catalog import brief,song_row


def signature(t):
    return norm(t['title']),norm(t['artist'])

def hearts(c):
    return {k for x in c.lists.values() if x['source']=='qqmusic' and x['kind']=='likes' for k in x['tracks']}

def decorate(c,rows):
    liked=hearts(c)
    return [dict(t,liked=t['key'] in liked,rating=c.history.get(t['key'],{}).get('rating',0)) for t in rows]

def populate(c):
    r=c.remote.get('qqmusic')
    if not r:return
    today=datetime.date.today().isoformat()
    if getattr(c,'discovery',None)==(r.owner,today,c.version) and time.time()<c.retry_after:return
    r.guard()
    pool={}
    def collect(songs,why):
        for song in songs:
            t=song_row(song)
            if t['source']=='qqmusic' and t['title'] and t['artist']:
                pool.setdefault(t['key'],dict(t,origin=why))
    # Rotate anchors daily. Only already-liked QQ identifiers go to QQ.
    anchors=[c.tracks[k] for k in sorted(hearts(c)) if c.history.get(k,{}).get('rating')!=-1]
    random.Random(today).shuffle(anchors)
    anchors.sort(key=lambda t: min(4,c.history.get(t['key'],{}).get('finish',0))+3*c.history.get(t['key'],{}).get('rating',0)-c.history.get(t['key'],{}).get('skip',0),reverse=True)
    used=set()
    for a in anchors:
        if a['artist'] in used:continue
        used.add(a['artist'])
        try:collect(r.p.song_list_similar(brief(a))[:40],'相似于《'+a['title']+'》')
        except Exception:pass
        if len(used)>=2:break
    try:collect(list(r.p.rec_list_daily_songs())[:80],'QQ 每日推荐')
    except Exception:pass
    r.guard()
    for key,t in pool.items():c.tracks.setdefault(key,t)
    c.candidates=pool
    c.discovery=(r.owner,today,c.version)
    c.retry_after=time.time()+(21600 if pool else 300)

def radio(c,archive,mode,seed=None):
    rng=random.Random(seed if seed is not None else datetime.date.today().isoformat()+mode)
    known=set()
    artists=Counter()
    liked=hearts(c)
    for lists,tracks,scale in [(c.lists.values(),c.tracks,1),(archive.get('lists',[]),archive.get('tracks',{}),.35)]:
        for pl in lists:
            if pl['kind']=='daily':continue
            weight=scale*{'likes':5,'own':2,'fav':.3}[pl['kind']]
            for key in set(pl['tracks']):
                if key not in tracks:continue
                sig=signature(tracks[key])
                known.add(sig)
                artists[sig[1]]+=weight
    blocked=set()
    for key,h in c.history.items():
        sig=tuple(h.get('signature',())) or (signature(c.tracks[key]) if key in c.tracks else ())
        if not sig:continue
        known.add(sig)
        if h.get('rating')==-1:blocked.add(sig)
        artists[sig[1]]+=h.get('rating',0)*7+min(8,h.get('finish',0)*2)-min(6,h.get('skip',0)*2)
    ranked=[]
    for k,t in getattr(c,'candidates',{}).items():
        sig=signature(t)
        if k in c.history or k in liked or sig in known:continue
        score=math.log1p(max(0,artists[sig[1]]))+rng.random()*4
        ranked.append((score,k,dict(t,reason='新发现 · '+t['origin'],bucket='fresh')))
    fresh=[t for _,_,t in sorted(ranked,reverse=True)]
    classics=[]
    if mode!='new':
        for k in sorted(liked):
            t=c.tracks[k];sig=signature(t);h=c.history.get(k,{})
            if sig in blocked:continue
            score=math.log1p(max(0,artists[sig[1]]))+rng.random()*6+3*h.get('rating',0)+min(4,h.get('finish',0))-min(8,h.get('skip',0)*3)
            if time.time()-h.get('last',0)<43200:score-=9
            classics.append((score,k,dict(t,reason='红心回听 · QQ 我喜欢',bucket='heart')))
    old=[t for _,_,t in sorted(classics,reverse=True)]
    result=[];seen=set();cap=Counter()
    for i in range(30):
        first,second=(fresh,old) if i%5 in (0,2,4) else (old,fresh)
        for pool in (first,second):
            while pool:
                t=pool.pop(0); sig=signature(t)
                if sig in seen or cap[sig[1]]>=3:continue
                seen.add(sig);cap[sig[1]]+=1;result.append(t)
                break
            else:continue
            break
        else:break
    return decorate(c,result)

def comments(remote,song,sort):
    if sort not in ('hot','latest','recommended'):raise ValueError('未知评论排序')
    remote.guard()
    try:
        rows=remote.p.song_list_comments(song,sort=sort,limit=20)
    except Exception:
        if sort!='hot':raise ValueError('暂时无法读取评论')
        rows=remote.p.song_list_hot_comments(song)
    remote.guard()
    return [dict(name=str(x.user.name or 'QQ 音乐用户')[:100],text=str(x.content or '')[:4000],
                 likes=int(x.liked_count or 0),time=int(x.time or 0)) for x in rows[:20]]
