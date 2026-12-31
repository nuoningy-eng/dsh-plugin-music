import time, datetime, random
from library import Store, account_id, recommend, year_plan, year_of, preferred_lists, fingerprint, preview_token, by_year
from matching import choose, norm

def song_row(song):
    return dict(source=song.source,id=str(song.identifier),key=f'{song.source}:{song.identifier}',
                title=song.title or '',artist=song.artists_name or '',album=song.album_name or '',
                duration=round((getattr(song,'duration',0) or 0)/1000,2))

def brief(t):
    from feeluown.library import BriefSongModel
    return BriefSongModel(identifier=t['id'],source=t['source'],title=t['title'],artists_name=t['artist'],album_name=t['album'])

class Remote:
    def __init__(self,p):
        self.p=p
        self.source=p.identifier
        self.owner=account_id(p)
        self.models={}; self.meta={}
    def guard(self):
        if account_id(self.p)!=self.owner: raise ValueError('账号变化，请重新同步')
    def directories(self):
        self.guard()
        if self.source=='qqmusic':
            # Refresh the cloud profile instead of trusting the in-memory login snapshot.
            u=self.p.user_get(self.p.get_current_user().identifier)
            fav=self.p._model_cache_get_or_fetch(u,'fav_pid')
            from feeluown.library import BriefPlaylistModel
            own=[BriefPlaylistModel(identifier=str(fav),name='我喜欢',source=self.source)]
            own+=list(self.p._model_cache_get_or_fetch(u,'playlists'))
            other=list(self.p.current_user_fav_create_playlists_rd())
            if len(other)>=100:raise ValueError('收藏目录可能未读全，保留上次快照')
        else:
            own,other=self.p.current_user_playlists()
            if len(own)+len(other)>=200:raise ValueError('网易云目录达到上限，暂停写入')
            if not own:raise ValueError('网易云未返回个人歌单')
        result=[]
        for group,rows in [('own',own),('fav',other)]:
            for i,x in enumerate(rows):
                pid=str(x.identifier)
                key=f'{self.source}:{pid}'
                if not pid.isdigit() or int(pid)<=0:raise ValueError('平台返回的歌单标识无效')
                if any(v['key']==key for v in result):continue
                self.models[key]=x
                kind='likes' if group=='own' and not i else group
                result.append(dict(key=key,id=pid,name=x.name,year=year_of(x.name) if kind=='own' else '',
                                   kind=kind,source=self.source,tracks=[],complete=False))
        return result
    def read(self,pl):
        self.guard()
        if self.source=='qqmusic':
            from fuo_qqmusic.schemas import QQPlaylistSchema
            ids=None; songs=[]
            while True:
                d=self.p.api.playlist_detail(int(pl['id']),offset=len(songs),limit=1000)
                count=int(d['total_song_num'])
                order=[x for x in (d.get('songids') or '').split(',') if x]
                if count!=len(order) or (ids is not None and order!=ids):
                    raise ValueError('歌单数量或版本不一致')
                ids=order
                if not count:return []
                if not d.get('songlist'):raise ValueError('平台未返回完整曲目')
                if pl['kind'] in ('own','likes') and getattr(self,'track_cache',None):
                    self.track_cache.put(d['songlist'])
                model=QQPlaylistSchema().load(d)
                more=self.p.playlist_create_songs_rd(model).readall()
                if not more or [str(x.identifier) for x in more]!=ids[len(songs):len(songs)+len(more)]:
                    raise ValueError('曲目顺序不一致')
                songs.extend(more)
                if len(songs)==count:break
                time.sleep(.4)
        else:
            raise ValueError('只支持网易云本机历史')
        return [song_row(x) for x in songs]
    def search(self,q):
        self.guard()
        from feeluown.library import SearchType
        return [song_row(s) for s in self.p.search(q,type_=SearchType.so).songs[:30]]
    def set_heart(self,pl,song,desired):
        self.guard()
        if self.source!='qqmusic' or song['source']!=self.source or pl['kind']!='likes':
            raise ValueError('只能修改当前账号的 QQ 红心')
        uid=self.p.get_current_user()
        target=self.p._model_cache_get_or_fetch(uid,'fav_pid')
        if str(target)!=str(pl['id']):raise ValueError('我的喜欢歌单已变化，请同步')
        action=self.p.current_user_fav_add_song if desired else self.p.current_user_fav_remove_song
        return action(brief(song))
    def write(self,pl,song,op):
        self.guard()
        if pl['kind'] not in ('own','likes') or song['source']!=self.source:
            raise ValueError('不能修改收藏的他人歌单或写入其他平台曲目')
        if self.source=='qqmusic' and pl['kind']=='likes':
            return self.set_heart(pl,song,op=='add')
        if self.source=='qqmusic':
            info=self.p.api.playlist_detail(int(pl['id']),limit=1)
            if not info.get('owndir'): raise ValueError('平台未确认歌单所有权')
        if pl['key'] not in self.models:
            self.directories()
        if pl['key'] not in self.models:raise ValueError('平台歌单已变化，请刷新')
        fn=self.p.playlist_add_song if op=='add' else self.p.playlist_remove_song
        return fn(self.models[pl['key']],brief(song))

class Catalog:
    def __init__(self,path):
        self.store=Store(path)
        self.remote={}; self.tracks={}; self.lists={}; self.sync={}; self.plans={}; self.history={}
        self.version=0; self.current_mix=None
    def attach(self,r):
        s=r.source
        self.detach(s)
        self.remote[s]=r
        self.history.update(self.store.get('taste:'+r.owner,{}))
        cached=self.store.get('cloud:'+r.owner)
        if cached:
            self.merge(s,cached)
            if s=='netease':r.meta={t['id']:t for t in cached['tracks'].values()}
    def detach(self,s):
        self.plans.clear(); self.current_mix=None
        self.candidates={};self.discovery=None
        self.remote.pop(s,None)
        for key in list(self.history):
            if key.startswith(s+':'):self.history.pop(key)
        self.merge(s,dict(lists=[],tracks={},time=0))
    def merge(self,s,snap):
        self.lists={k:x for k,x in self.lists.items() if x['source']!=s}
        self.tracks={k:x for k,x in self.tracks.items() if x['source']!=s}
        self.lists.update({x['key']:x for x in snap['lists']})
        self.tracks.update(snap['tracks'])
        self.sync[s]={'at':snap['time'],'errors':sum(not x['complete'] for x in snap['lists'])}
        self.version+=1
    def persist(self,s):
        remote=self.remote[s];remote.guard()
        lists=[x for x in self.lists.values() if x['source']==s and x['kind']!='daily']
        ids={k for x in lists for k in x['tracks']}
        snap=dict(lists=lists,tracks={k:self.tracks[k] for k in ids},time=self.sync[s]['at'])
        self.store.put('cloud:'+remote.owner,snap)
    def refresh(self,s,progress=lambda x:None):
        r=self.remote[s]; r.guard()
        items=r.directories()
        if not items and any(x['source']==s for x in self.lists.values()):
            raise ValueError('目录意外为空，保留原数据')
        tracks={}; stamp=int(time.time())
        for i,x in enumerate(items):
            progress(f'{i+1} / {len(items)}')
            if i:time.sleep(1 if s=='netease' else .5)
            try:
                rows=r.read(x)
                x.update(complete=not x.get('partial'),tracks=[t['key'] for t in rows])
                prev=self.lists.get(x['key'])
                if not x['complete'] and prev and len(prev['tracks'])>len(x['tracks']):
                    x['tracks']=prev['tracks'][:]
                    tracks.update({k:self.tracks[k] for k in x['tracks']})
                tracks.update({t['key']:t for t in rows})
            except Exception:
                prev=self.lists.get(x['key'])
                if prev:
                    x['tracks']=prev['tracks'][:]
                    tracks.update({k:self.tracks[k] for k in x['tracks']})
                x['complete']=False
                if sum(1 for e in items[:i+1] if not e['complete'])>=3 and all(not e['complete'] for e in items[i-2:i+1]):
                    raise ValueError('连续读取失败，停止同步')
        r.guard()
        previous=next((y for y in self.lists.values() if y['source']==s and y['kind']=='likes' and y['complete']),None)
        likes=next((y for y in items if y['kind']=='likes' and y['complete']),None)
        if previous and likes and previous['key']==likes['key']:
            key='arrivals:'+r.owner
            entries=self.store.get(key,{})
            previous_keys=set(previous['tracks'])
            for k in likes['tracks']:
                if k not in previous_keys:entries[k]=str(datetime.date.today().year)
            self.store.put(key,{k:entries[k] for k in likes['tracks'] if k in entries})
        # A refresh must not invalidate a running queue or today's discovery results.
        for k,t in self.tracks.items():
            if t['source']==s and (k in getattr(self,'candidates',{}) or k in getattr(self,'queued',set())):tracks.setdefault(k,t)
        self.merge(s,dict(lists=items,tracks=tracks,time=stamp))
        self.plans.clear();self.current_mix=None
        self.persist(s)
        return self.sync[s]
    def feedback(self,key,event):
        t=self.tracks.get(key)
        if not t:return
        r=self.remote[t['source']]
        r.guard();self.store.play(r.owner,key,event,(norm(t['title']),norm(t['artist'])),t)
        self.history.update(self.store.get('taste:'+r.owner,{}))
    def suggestions(self,mode='daily',source='',seed=None):
        return recommend(self.lists.values(),self.tracks,self.history,mode,source,seed)
    def discover(self,s):
        r=self.remote[s];r.guard()
        rows=[song_row(x) for x in r.p.rec_list_daily_songs()][:80]
        self.tracks.update({t['key']:t for t in rows})
        self.lists[s+':daily']=dict(key=s+':daily',kind='daily',name='今日发现',source=s,year='',complete=True,tracks=[x['key'] for x in rows])
    def search(self,source,q):
        rows=self.remote[source].search(q)
        self.tracks.update({t['key']:t for t in rows})
        return rows
    def create_year(self,year,confirm):
        if not year_of(year) or confirm!='netease:'+year:raise ValueError('需确认创建年份歌单')
        if not any(x['source']=='qqmusic' and x['year']==year and x['complete'] for x in self.lists.values()):
            raise ValueError('需要对应的 QQ 年份歌单')
        r=self.remote.get('netease')
        if not r:raise ValueError('请先登录网易云')
        r.guard()
        if any(x['year']==year for x in r.directories()):raise ValueError('已有同名歌单，请刷新目录')
        stamp='creating:'+r.owner+':'+year
        if self.store.get(stamp):raise ValueError('已发起过创建，请先在平台确认结果')
        self.store.put(stamp,True)
        try:
            created=r.p.playlist_create_by_name(year)
            entry=next((x for x in r.directories() if x['year']==year and x['id']==str(created.identifier)),None)
            if not entry:raise ValueError('创建结果尚未确认，请稍后同步')
            if r.read(entry) or entry.get('partial'):raise ValueError('云端歌单有变化，请先同步')
        except Exception:
            raise ValueError('创建结果待核实，请先同步，不要重复创建')
        self.store.put(stamp,False)
        entry['complete']=True
        self.lists[entry['key']]=entry
        self.persist('netease');self.version+=1
        return dict(created=year)
    def arrivals(self,year):
        if not year_of(year):raise ValueError('年份需要四位数字')
        changes=[];valid=[]
        for x in by_year(self.lists.values(),year):
            r=self.remote[x['source']]
            entries=self.store.get('arrivals:'+r.owner,{})
            valid.append(x)
            likes=next((p for p in self.lists.values() if p['source']==x['source'] and p['kind']=='likes' and p['complete']),None)
            if not likes:continue
            valid.append(likes)
            for k in likes['tracks']:
                if entries.get(k)==year and k in self.tracks and k not in x['tracks']:
                    changes.append(dict(list=x['key'],key=k,op='add'))
        return self.plan(changes,[],valid,year)
    def pair(self,year):
        if not year_of(year):raise ValueError('年份需要四位数字')
        targets=by_year(self.lists.values(),year)
        if len(targets)!=2 or len({p['source'] for p in targets})!=2:
            raise ValueError('需要两端各有一张完整且同名的年份歌单')
        l,r=sorted(targets,key=lambda x:x['source'])
        pairid='pair:'+fingerprint([(self.remote[x['source']].owner,x['key']) for x in [l,r]])
        known=self.store.get(pairid,[])
        cachekey='search:'+pairid
        missed={k:at for k,at in self.store.get(cachekey,{}).items() if time.time()-at<86400}
        budget=8
        pending=set()
        def lookup(s,t):
            nonlocal budget
            if t['key'] in missed:return []
            if budget<=0:
                pending.add(t['key'])
                return []
            budget-=1
            try:
                candidates=self.search(s,t['title']+' '+t['artist'])
            except Exception:
                pending.add(t['key'])
                return []
            if choose(t,candidates)[0]!='exact':missed[t['key']]=time.time()
            return candidates
        pairs,changes,issues=year_plan(l,r,self.tracks,known,lookup,limit=len(l['tracks'])+len(r['tracks']))
        for item in issues:
            if item['key'] in pending:item['why']='平台待检索'
        self.store.put(cachekey,missed)
        # Only membership found on both platforms becomes a deletion baseline.
        self.store.put(pairid,pairs+[p for p in known if p not in pairs and (p[0] in l['tracks'] or p[1] in r['tracks'])])
        result=self.plan(changes,issues,[l,r],year)
        result['pending']=len(pending)
        self.plans[result['token']]['link']=(pairid,l['key'])
        return result
    def add_to_playlist(self,keys,target):
        x=self.lists.get(target)
        if not x or x['source']!='qqmusic' or x['kind']!='own' or not x['complete']:
            raise ValueError('请选择完整的 QQ 自建歌单')
        if not isinstance(keys,list) or not 1<=len(keys)<=30:raise ValueError('每次选择 1 至 30 首')
        def sig(k):
            t=self.tracks[k]
            return norm(t['title']),norm(t['artist'])
        known={sig(k) for k in x['tracks']}
        changes=[];issues=[]
        for k in dict.fromkeys(keys):
            if k not in self.tracks or self.tracks[k]['source']!='qqmusic':raise ValueError('曲目不在当前 QQ 曲库')
            if sig(k) in known:
                issues.append(dict(key=k,why='已在歌单或同名同歌手，已跳过'));continue
            known.add(sig(k));changes.append(dict(key=k,list=target,op='add'))
        result=self.plan(changes,issues,[x],x['name'])
        return dict(result,batch=True)
    def edit(self,key,target,op):
        x=self.lists.get(target);t=self.tracks.get(key)
        if not x or not t or not x['complete'] or x['kind'] not in ('own','likes'):
            raise ValueError('需要本人的完整歌单')
        if op not in ('add','remove'):raise ValueError('无效操作')
        if t['source']!=x['source']:
            if op!='add':raise ValueError('删除需选择原平台条目')
            status,cand=choose(t,self.search(x['source'],t['title']+' '+t['artist']))
            if status!='exact':raise ValueError('未找到唯一相同录音，已保留原平台')
            key=cand['key']
        count=x['tracks'].count(key)
        if (op=='add' and count) or (op=='remove' and count!=1):
            raise ValueError('条目已存在或不是唯一记录')
        return self.plan([dict(key=key,list=target,op=op)],[],[x],x['year'])
    def plan(self,changes,issues,lists,year):
        token=preview_token()
        self.plans={token:dict(changes=changes,expires=time.time()+600,
            base={x['key']:fingerprint(x['tracks']) for x in lists},
            owners={x['source']:self.remote[x['source']].owner for x in lists})}
        return dict(token=token,year=year,changes=[dict(index=i,op=c['op'],target=self.lists[c['list']]['name'],
                    source=self.lists[c['list']]['source'],track=self.tracks[c['key']]) for i,c in enumerate(changes)],
                    issues=[dict(track=self.tracks[x['key']],why=x['why']) for x in issues])
    def commit_heart(self,plan,change,x,r):
        # A cloud write is never retried. Only retry the read to allow for propagation.
        key=change['key'];desired=change['op']=='add'
        owner=plan['owners'].get('qqmusic')
        if r.owner!=owner or not x['complete'] or fingerprint(x['tracks'])!=plan['base'][x['key']]:
            raise ValueError('账号或红心状态已变化，请刷新')
        song=self.tracks.get(key)
        if not song or song['source']!='qqmusic':raise ValueError('曲目已变化，请刷新')
        before=set(x['tracks'])
        def read_cloud():
            r.guard()
            pl=dict(x)
            rows=r.read(pl)
            r.guard()
            keys=[row['key'] for row in rows]
            if pl.get('partial') or len(keys)!=len(set(keys)) or any(t['source']!='qqmusic' for t in rows):
                raise ValueError('平台返回不完整')
            if not keys and len(before)>1:raise ValueError('平台未返回原有红心')
            return rows,keys
        def update(rows,keys):
            r.guard()
            self.tracks.update({t['key']:t for t in rows})
            x['tracks']=keys;x['complete']=True
            stamp='arrivals:'+owner
            arrivals=self.store.get(stamp,{})
            for k in set(keys)-before:arrivals[k]=str(datetime.date.today().year)
            self.store.put(stamp,{k:arrivals[k] for k in keys if k in arrivals})
            self.sync['qqmusic']['errors']=sum(not p['complete'] for p in self.lists.values() if p['source']=='qqmusic')
            self.persist('qqmusic');self.version+=1
        try:
            rows,keys=read_cloud()
        except Exception:
            raise ValueError('未能读取 QQ 红心，未提交。请稍后同步')
        label='已加入 QQ「我喜欢」' if desired else '已取消 QQ 红心'
        if (key in keys)==desired:
            update(rows,keys)
            return dict(done=0,liked=desired,uncertain=False,message=label+'，已核对')
        if set(keys)!=before:
            update(rows,keys)
            raise ValueError('云端红心有变动，已刷新，请重新确认')
        ack=None
        try:
            ack=r.set_heart(x,song,desired)
        except Exception:
            # Transport failure does not tell us whether the server applied the request.
            pass
        last=None
        for wait in (0,.65,1.6):
            if wait:time.sleep(wait)
            try:
                rows,keys=read_cloud()
            except Exception:continue
            last=rows,keys
            if (key in keys)==desired:
                update(rows,keys)
                return dict(done=1,liked=desired,uncertain=False,message=label)
        if last:
            update(*last)
            if ack is False:
                return dict(done=0,liked=not desired,uncertain=False,rejected=True,message='QQ 未接受这次变更，红心状态未改变。请检查登录状态')
        else:
            x['complete']=False
            self.sync['qqmusic']['errors']=sum(not p['complete'] for p in self.lists.values() if p['source']=='qqmusic')
            self.version+=1;self.persist('qqmusic')
        return dict(done=0,uncertain=True,message='未能确认 QQ 红心状态，请稍后同步核对。没有重复提交')
    def commit(self,token,indices):
        plan=self.plans.pop(token,None)
        if not plan or time.time()>plan['expires']:raise ValueError('预览已失效，请重新生成')
        if not indices or len(indices)>30 or len(set(indices))!=len(indices) or any(type(i)!=int or not 0<=i<len(plan['changes']) for i in indices):
            raise ValueError('每次确认 1 至 30 条不同变更')
        if len(plan['changes'])==1 and indices==[0]:
            change=plan['changes'][0]
            x=self.lists.get(change['list'])
            remote=self.remote.get('qqmusic')
            if x and x['kind']=='likes' and x['source']=='qqmusic' and hasattr(remote,'set_heart'):
                return self.commit_heart(plan,change,x,remote)
        for s,owner in plan['owners'].items():
            r=self.remote[s];r.guard()
            if owner!=r.owner:raise ValueError('账号已变更')
            live={x['key']:x for x in r.directories()}
            for key in plan['base']:
                x=self.lists[key]
                if x['source']!=s:continue
                if key not in live or live[key]['kind']!=x['kind'] or live[key]['name']!=x['name']:
                    raise ValueError('歌单归属或名称已变更，请重新同步')
        def read(x):
            temp=dict(x)
            rows=self.remote[x['source']].read(temp)
            if temp.get('partial'):raise ValueError('平台返回的歌单不完整，暂停写入')
            return [t['key'] for t in rows]
        for k,digest in plan['base'].items():
            if fingerprint(read(self.lists[k]))!=digest:raise ValueError('云端已变更，请重新同步并确认')
        done=0
        for i in indices:
            c=plan['changes'][i];x=self.lists[c['list']];s=x['source'];k=c['key']
            before=x['tracks'][:]
            try:
                if done and read(x)!=before:raise ValueError('云端已变更')
                ok=self.remote[s].write(x,self.tracks[k],c['op'])
                after=read(x)
                expected=before+[k] if c['op']=='add' else [t for t in before if t!=k]
                if not ok or sorted(after)!=sorted(expected):raise ValueError('结果不确定')
                x['tracks']=after
                if x['kind']=='likes':
                    key='arrivals:'+self.remote[s].owner
                    entries=self.store.get(key,{})
                    if c['op']=='add':entries[k]=str(datetime.date.today().year)
                    else:entries.pop(k,None)
                    self.store.put(key,entries)
                self.persist(s);done+=1; self.version+=1
                if 'link' in plan:
                    pairid,leftkey=plan['link']
                    pairs=self.store.get(pairid,[])
                    if c['op']=='add':
                        entry=[k,c['origin']] if c['list']==leftkey else [c['origin'],k]
                        if entry not in pairs:pairs.append(entry)
                    else:
                        pairs=[p for p in pairs if k not in p]
                    self.store.put(pairid,pairs)
            except Exception:
                x['complete']=False;self.sync[s]['errors']+=1;self.persist(s);self.version+=1
                return dict(done=done,uncertain=True,message='已停止。当前变更未能核实，请同步后再检查，不要重复提交')
        return dict(done=done,uncertain=False,message=f'{done} 项已逐条写入并读回核对')
