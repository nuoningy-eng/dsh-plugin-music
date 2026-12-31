"""Local taste and sync state. Keep source IDs distinct even for matching recordings."""
from collections import Counter, defaultdict
import datetime as dt
import hashlib, json, math, random, re, secrets, sqlite3, time
from matching import match, norm, choose

def year_of(name):
    s=name.strip()
    return s if re.fullmatch(r'(?:19|20)\d{2}',s) else ''

def fingerprint(items):
    return hashlib.sha256(json.dumps(items,ensure_ascii=False).encode()).hexdigest()

def account_id(p):
    if not p.has_current_user():
        raise ValueError('请先在本机登录')
    # The NetEase provider upgrades a brief model via HTTP on get_current_user().
    # Only the in-memory provider identity is needed to protect this account's cache.
    user=getattr(p,'_user',None)
    if user is None:user=p.get_current_user()
    uid=str(user.identifier)
    if uid in ('','0','None'):
        raise ValueError('未取得有效账号')
    return fingerprint([p.identifier,uid])[:20]

class Store:
    def __init__(self,path):
        self.db=sqlite3.connect(path,check_same_thread=False,timeout=10)
        self.db.execute('create table if not exists data(k text primary key, v text not null)')
        self.db.execute('''create table if not exists listens(
            id integer primary key, owner text not null, song text not null,
            started integer not null, metadata text not null, outcome text not null)''')
        self.db.execute('create index if not exists listens_owner on listens(owner,song,id)')
    def get(self,key,default=None):
        row=self.db.execute('select v from data where k=?',(key,)).fetchone()
        return json.loads(row[0]) if row else default
    def put(self,key,data):
        with self.db:
            self.db.execute('insert or replace into data values (?,?)',(key,json.dumps(data,ensure_ascii=False)))
    def play(self,owner,key,event,signature=None,track=None):
        history=self.get('taste:'+owner,{})
        h=history.setdefault(key,{})
        if signature:h['signature']=signature
        if event in ('love','less','reset'):
            h['rating']={'love':1,'less':-1,'reset':0}[event]
        elif event in ('finish','skip','heard'):
            h[event]=h.get(event,0)+1
            h['last']=int(time.time())
        else:
            raise ValueError('未知反馈')
        # Keep the timeline and cumulative counters in the same transaction.
        with self.db:
            if track and track.get('source')=='qqmusic' and event=='heard':
                meta={k:track.get(k) for k in ('source','id','key','title','artist','album','duration')}
                self.db.execute('insert into listens(owner,song,started,metadata,outcome) values(?,?,?,?,?)',
                                (owner,key,h['last'],json.dumps(meta,ensure_ascii=False),'heard'))
            elif event in ('skip','finish'):
                self.db.execute('''update listens set outcome=? where outcome='heard' and
                    id=(select max(id) from listens where owner=? and song=?)''',(event,owner,key))
            self.db.execute('insert or replace into data values (?,?)',('taste:'+owner,json.dumps(history,ensure_ascii=False)))

def by_year(lists,year):
    return [x for x in lists if x['kind']=='own' and x['year']==year and x['complete']]

def preferred_lists(lists):
    return sorted(lists,key=lambda x:(x['kind']=='likes',bool(x['year']),x['year'],x['kind']=='own'),reverse=True)

def recommend(lists,tracks,history,mode='daily',source='',seed=None):
    """Build an explainable, diversified queue without sending the library to a model."""
    now=time.time()
    rand=random.Random(seed if seed is not None else dt.date.today().isoformat()+mode)
    weights=Counter()
    artists=Counter()
    reasons={}
    years=defaultdict(set)
    likes=set()
    for pl in preferred_lists(lists):
        yr=pl['year']
        for key in set(pl['tracks']):
            if key not in tracks: continue
            if yr: years[key].add(yr)
            if pl['kind']=='likes': likes.add(key)
            w={'likes':5,'own':3,'fav':0.6,'daily':0.25}[pl['kind']]
            weights[key]+=w
            artists[norm(tracks[key]['artist'])]+=w
            reasons.setdefault(key, (yr+' 年歌单') if yr else {'likes':'我喜欢','own':'常听歌单','fav':'收藏歌单','daily':'平台新推荐'}[pl['kind']])
    for k,h in history.items():
        if k in tracks:
            artists[norm(tracks[k]['artist'])]+=h.get('rating',0)*6+min(6,h.get('finish',0))-min(4,h.get('skip',0))
    skip_recordings={(norm(tracks[k]['title']),norm(tracks[k]['artist'])) for k,h in history.items() if k in tracks and h.get('rating')==-1}
    ranked=[]
    for key,w in weights.items():
        t=tracks[key]
        if source and t['source']!=source: continue
        a=norm(t['artist'])
        if (norm(t['title']),a) in skip_recordings: continue
        h=history.get(key,{})
        bonus=0
        if mode=='focus':
            instrumental=bool(re.search(r'纯音乐|伴奏|instrumental|piano|钢琴|ost\b|原声|ambient',t['title']+' '+t['album'],re.I))
            bonus=10*instrumental
            if instrumental: reasons[key]='曲名或专辑含器乐标记'
        elif mode=='memory':
            ys=years[key]
            if not ys: continue
            bonus=max(0,dt.date.today().year-int(min(ys)))*1.6
            reasons[key]=min(ys)+' 年的收藏'
        elif mode=='new':
            if key in likes or years[key] or h.get('finish'):continue
            bonus=6 if reasons[key]=='平台新推荐' else 2
        elif year_of(mode):
            if mode not in years[key]:continue
            reasons[key]=mode+' 年歌单'
        if h.get('rating')==1: reasons[key]='你标记过喜欢'
        score=min(w,9)+math.log1p(max(0,artists[a]))+bonus+4*h.get('rating',0)+min(3,h.get('finish',0))-3*min(4,h.get('skip',0))
        if now-h.get('last',0)<43200: score-=8
        ranked.append((score+rand.random()*5,key))
    result=[]; seen=defaultdict(list); cap=Counter()
    for _,key in sorted(ranked,reverse=True):
        t=tracks[key]; a=norm(t['artist']); sig=(a,norm(t['title']))
        if cap[a]>=3 or any(match(t,other)=='exact' for other in seen[sig]):continue
        seen[sig].append(t); cap[a]+=1
        result.append(dict(t,reason=reasons[key]))
        if len(result)>=30:break
    return result

def year_plan(left,right,tracks,known,lookup=None,limit=8):
    """Two-way membership reconciliation. Only previously shared IDs can propose removals."""
    if not left['year'] or left['year']!=right['year'] or left['source']==right['source']:
        raise ValueError('请选择同一年份的两个平台')
    if any(not x['complete'] or x['kind']!='own' or len(set(x['tracks']))!=len(x['tracks']) for x in (left,right)):
        raise ValueError('歌单不完整、含重复条目或不可编辑')
    A,B=map(lambda x:set(x['tracks']),(left,right))
    done=set(); paired=[]; changes=[]; issues=[]
    def add(src,dest,k,other,action):
        changes.append(dict(list=dest['key'],key=other,op=action,origin=k,sourceList=src['key']))
    for a,b in known:
        if a in A and b in B:paired.append([a,b]);done.update([a,b])
        elif a in A or b in B:
            still,missing,keep,gone=(left,right,a,b) if a in A else (right,left,b,a)
            if any(norm(tracks[k]['title'])==norm(tracks[keep]['title']) for k in missing['tracks']):
                issues.append(dict(key=keep,why='另一端版本变化，需人工检查'))
            else: add(missing,still,gone,keep,'remove')
            done.update([a,b])
    for l,r in [(left,right),(right,left)]:
        for k in l['tracks']:
            if k in done: continue
            t=tracks[k]
            candidates=[tracks[q] for q in r['tracks'] if norm(tracks[q]['title'])==norm(t['title'])]
            status,cand=choose(t,candidates)
            if status=='exact':
                if cand['key'] in done:
                    issues.append(dict(key=k,why='多首对应同一录音'));continue
                paired.append([k,cand['key']] if l is left else [cand['key'],k])
                done.update([k,cand['key']]);continue
            if candidates:
                issues.append(dict(key=k,why='同名或版本不同'));continue
            pool=[v for v in tracks.values() if v['source']==r['source'] and norm(v['title'])==norm(t['title'])]
            status,cand=choose(t,pool)
            if status=='no' and lookup and limit>0:
                limit-=1
                status,cand=choose(t,lookup(r['source'],t))
            if status!='exact' or cand['key'] in done or cand['key'] in r['tracks']:
                issues.append(dict(key=k,why='未唯一匹配，保留原平台'));continue
            tracks[cand['key']]=cand
            add(l,r,k,cand['key'],'add')
            done.update([k,cand['key']])
    return paired,changes,issues

def preview_token():
    return secrets.token_urlsafe(24)
