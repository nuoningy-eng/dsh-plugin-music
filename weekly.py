"""Local metadata only. Preview, validate and atomically publish a weekly set of five."""
import datetime as dt,json,time,random
from collections import Counter
from taste import liked_themes,editions,profile,known_signatures
from radio import signature,hearts
from library import fingerprint

def week():
    day=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    return str(day-dt.timedelta(days=(day.weekday()-4)%7))

def recent(c,owner):
    seen=set()
    for item in editions(c,owner)[:20]:
        data=c.store.get('past:'+owner+':'+str(item['created'])) or c.store.get('edition:'+owner,{})
        seen.update(signature(t) for t in data.get('tracks',[]))
    return seen

def eligible(c,a,owner):
    known=known_signatures(c,a)
    previous=recent(c,owner)
    forbidden={tuple(h.get('signature',())) for h in c.history.values() if h.get('rating')==-1}
    def allowed(t,new):
        key=t['key'];sig=signature(t)
        if t['source']!='qqmusic' or not all(sig) or sig in previous or sig in forbidden or c.history.get(key,{}).get('rating')==-1:return False
        return not new or (sig not in known and key not in c.history and key not in hearts(c))
    return allowed

def prepare(c,a,owner,day):
    cache='week-pool:'+owner
    info=c.store.get(cache,{})
    if info.get('week')==day and info.get('format')==2:return info
    from catalog import brief,song_row
    remote=c.remote['qqmusic']
    remote.guard()
    provider=remote.p
    if remote.owner!=owner:raise ValueError('QQ 账号已切换')
    allowed=eligible(c,a,owner)
    anchor=[c.tracks[k] for k in sorted(hearts(c)) if allowed(c.tracks[k],False)]
    random.Random(day).shuffle(anchor)
    anchor.sort(key=lambda t:3*c.history.get(t['key'],{}).get('rating',0)+min(3,c.history.get(t['key'],{}).get('finish',0))-min(4,c.history.get(t['key'],{}).get('skip',0)),reverse=True)
    tracks={};seen=set();artists=Counter()
    def take(t,kind,reason):
        sig=signature(t)
        if sig in seen or not allowed(t,kind=='fresh') or artists[(kind,sig[1])]>=4:return
        seen.add(sig);artists[kind,sig[1]]+=1
        tracks[str(len(tracks)+1)]=dict(t,bucket=kind,reference=reason)
    # Interleave artists before sampling so less frequent styles also seed discovery.
    groups={}
    for t in anchor:groups.setdefault(signature(t)[1],[]).append(t)
    diverse=[g[i] for i in range(4) for g in groups.values() if len(g)>i]
    for t in diverse:
        if len(tracks)>=135:break
        years=[p['name'] for p in c.lists.values() if p['kind']=='own' and t['key'] in p['tracks']][:3]
        take(t,'heart','/'.join(years) or 'QQ红心')
    count=len(tracks)
    try:
        for song in list(provider.rec_list_daily_songs())[:50]:take(song_row(song),'fresh','QQ日推')
    except Exception:pass
    used=set()
    # Balance familiar anchors with a rotating sample from the long tail.
    seeds=[g[0] for g in groups.values()]
    tail=seeds[8:]
    random.Random(day+'-discovery').shuffle(tail)
    for t in seeds[:8]+tail:
        if len(used)>=40 or len(tracks)-count>=180:break
        if t['artist'] in used:continue
        used.add(t['artist'])
        time.sleep(.25)
        try:
            before=len(tracks)
            for song in provider.song_list_similar(brief(t))[:30]:
                take(song_row(song),'fresh',t['title'])
                if len(tracks)-before>=6:break
        except Exception:continue
    remote.guard()
    if count<5 or len(tracks)-count<5 or len(tracks)<140:raise ValueError('可用候选不足，未发布')
    info=dict(week=day,items=tracks,format=2)
    c.store.put(cache,info)
    return info

def build(c,owner,a,info,episodes):
    if not isinstance(episodes,list) or len(episodes)!=5:raise ValueError('每周恰好五期')
    allowed=eligible(c,a,owner)
    used=set();ids=set();titles=set();liked=hearts(c);batch=[]
    now=int(time.time())
    def clean(x,n):
        if not isinstance(x,str) or not x.strip() or len(x)>n:raise ValueError('文本缺失或过长')
        return x.strip()
    for number,ep in enumerate(episodes,1):
        title=clean(ep['title'],50)
        if title in titles:raise ValueError('主题重复')
        titles.add(title)
        if not 28<=len(ep['picks'])<=32:raise ValueError('每期须有 28 至 32 首歌')
        rows=[]
        for ident,reason in ep['picks']:
            t=info['items'][str(ident)]
            sig=signature(t);k=t['key']
            if sig in used or k in ids:raise ValueError('同周重复')
            if k!='qqmusic:'+str(t['id']) or not allowed(t,t['bucket']=='fresh') or (k in liked)!=(t['bucket']=='heart'):raise ValueError('候选已变化，请重新选择')
            used.add(sig);ids.add(k)
            rows.append(dict(t,reason=clean(reason,160)))
        if max(Counter(signature(t)[1] for t in rows).values())>2:raise ValueError('每期同一歌手最多两首')
        if {t['bucket'] for t in rows}!={'fresh','heart'}:raise ValueError('每期需有新发现和红心')
        import artwork
        scene=ep.get('scene')
        if not isinstance(scene,str) or scene not in artwork.SCENES:scene=list(artwork.SCENES)[number-1]
        batch.append(dict(title=title,scene=scene,summary=clean(ep['summary'],120),insights=[clean(ep['insight'],260)],
                          tracks=rows,week=info['week'],number=number,created=now+5-number))
    return batch

def publish(c,owner,a,info,episodes):
    key='week-done:'+owner+':'+info['week']
    batch=build(c,owner,a,info,episodes)
    db=c.store.db
    def put(k,obj):
        db.execute('insert or replace into data values(?,?)',(k,json.dumps(obj,ensure_ascii=False)))
    with db:
        db.execute('BEGIN IMMEDIATE')
        if c.store.get(key):raise ValueError('本周已发布')
        snap=c.store.get('cloud:'+owner)
        if not snap or snap['time']!=c.sync['qqmusic']['at'] or c.store.get('taste:'+owner,{})!=c.history:
            raise ValueError('资料已更新，请重新校验')
        old=c.store.get('edition:'+owner)
        index=editions(c,owner)
        if old:
            if old['created']>=batch[-1]['created']:raise ValueError('期次冲突')
            put('past:'+owner+':'+str(old['created']),old)
        for item in batch[1:]:put('past:'+owner+':'+str(item['created']),item)
        put('edition:'+owner,batch[0])
        put('edition-at:'+owner,batch[0]['created'])
        put('editions:'+owner,[dict(week=t['week'],title=t['title'],created=t['created'],number=t['number'],count=len(t['tracks'])) for t in batch]+index)
        put('profile:'+owner,profile(c,a))
        put(key,[t['created'] for t in batch])
    return batch

def verify(c,owner,day):
    stamps=c.store.get('week-done:'+owner+':'+day,[])
    items=[c.store.get('past:'+owner+':'+str(i)) or c.store.get('edition:'+owner) for i in stamps]
    if not stamps:return {'week':day,'published':False}
    sizes=[len(x['tracks']) for x in items]
    assert len(stamps)==5 and all(10<=n<=20 or 28<=n<=32 for n in sizes)
    assert all(t['created']==i and t['week']==day for t,i in zip(items,stamps))
    assert len({signature(t) for x in items for t in x['tracks']})==sum(sizes)
    return dict(week=day,published=True,sizes=sizes,unique=sum(sizes))

def run(c,archive,op,payload=None):
    remote=c.remote.get('qqmusic')
    if not remote:raise ValueError('请先登录 QQ 音乐')
    remote.guard()
    owner=remote.owner
    if op=='weeklyBind':
        c.store.put('weekly-owner',owner)
        return {'bound':True}
    if c.store.get('weekly-owner')!=owner:raise ValueError('请在账号页重新绑定私选任务')
    if not c.sync.get('qqmusic',{}).get('at'):raise ValueError('请等待歌单同步')
    day=week()
    report=verify(c,owner,day)
    if report['published']:return report
    if op=='weeklyPrepare':
        info=prepare(c,archive,owner,day)
        p=profile(c,archive)
        rows=[]
        for i,t in info['items'].items():
            h=c.history.get(t['key'],{})
            rows.append([i,t['bucket'],t['title'][:65],t['artist'][:50],t['reference'][:40],
                         h.get('finish',0),h.get('skip',0),h.get('rating',0)])
        import portrait
        return dict(week=day,likedEditions=liked_themes(c,owner),
                    artists={k:v['artists'][:5] for k,v in p['groups'].items()},
                    events=p['events'],portrait=portrait.brief(c,archive,owner),items=rows)
    if op!='weeklyPublish' or not isinstance(payload,str) or len(payload)>100000:
        raise ValueError('请提交有效的私选 JSON')
    info=c.store.get('week-pool:'+owner)
    if not info or info.get('week')!=day:raise ValueError('请先获取本周候选')
    try:
        request=json.loads(payload)
        if request['week']!=day:raise ValueError('请检查周次')
        remote.guard()
        publish(c,owner,archive,info,request['episodes'])
    except (KeyError,TypeError,json.JSONDecodeError) as exc:
        raise ValueError('请检查私选格式和候选编号') from exc
    return verify(c,owner,day)
