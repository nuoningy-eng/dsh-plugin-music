"""FeelUOwn child process. UTF-8 framed stdio only; no HTTP listener or remote execution."""
import os, sys, json, time, threading, asyncio, logging, traceback
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import artwork, unified
import radio,taste,portrait,re,trackcache,rotation,diskbuffer
from archive import load as load_history
from catalog import Catalog, Remote, brief
from library import preferred_lists, year_of, account_id, norm

ROOT=Path(__file__).resolve().parent
from paths import DATA,PROFILE,LIBMPV
os.environ['FEELUOWN_USER_HOME']=str(PROFILE)
os.environ['MPV_DYLIB_PATH']=str(LIBMPV)
os.environ['PYTHONUTF8']='1'
port=sys.stdout
def send(**data):
    print('@music '+json.dumps(data,ensure_ascii=True,separators=(',',':')),file=port,flush=True)

class Engine:
    def __init__(self,app):
        self.app=app
        self.art=artwork.Artwork()
        self.art_owner=None
        self.cat=Catalog(DATA/'music.sqlite')
        self.audio_buffer=diskbuffer.configure(app.player._mpv)
        self.defer_artwork()
        self.worker=ThreadPoolExecutor(max_workers=1)
        self.loop=asyncio.get_event_loop()
        self.providers={'qqmusic':app.library.get('qqmusic')}
        self.archive={}
        self.track_cache=None
        self.warmed={}
        self.mode='loop'
        self.progress={};self.error={};self.lock=asyncio.Lock()
        self.last=None;self.played=0;self.lastpos=0;self.saved=False
        self.agent=None; self.closing=False; self.windows={}; self.ready=False; self.counter=0
        self.loop.create_task(self.boot())
        threading.Thread(target=self.read_input,daemon=True).start()
    def read_input(self):
        for line in sys.stdin:
            try:
                obj=json.loads(line)
                self.loop.call_soon_threadsafe(self.submit,obj)
            except (ValueError,RuntimeError):pass
        if not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.app.exit)
    def submit(self,o):
        self.loop.create_task(self.respond(o))
    async def call(self,fn,*args):
        return await self.loop.run_in_executor(self.worker,fn,*args)
    async def boot(self):
        for s,p in self.providers.items():
            if p is None:
                self.error[s]='插件未加载';continue
            self.progress[s]='正在连接'
            try:
                await self.call(p.auto_login)
            except Exception:self.error[s]='请重新登录'
            finally:self.progress.pop(s,None)
        await self.connect()
        self.ready=True
        self.loop.create_task(self.watch())
    async def connect(self):
        for s,p in self.providers.items():
            if p is None:continue
            try:
                if not p.has_current_user():
                    if s in self.cat.remote:self.cat.detach(s);self.archive={};self.agent=None;self._queue_edition=None
                    continue
                if s in self.cat.remote and self.cat.remote[s].owner==account_id(p):
                    if self.error.get(s)=='账号尚未就绪':self.error.pop(s,None)
                    continue
                self.archive={};self.agent=None
                self.cat.attach(Remote(p))
                owner=self.cat.remote[s].owner
                self.art_owner=owner if self.cat.store.get('art-enabled:'+owner)==artwork.service() and artwork.service() else None
                self.warmed.clear()
                self.track_cache=trackcache.connect_cache(p,owner)
                self.cat.remote[s].track_cache=self.track_cache
                self.archive=load_history(self.cat.store,owner)
                self.cat.store.put('profile:'+owner,taste.profile(self.cat,self.archive))
                self.setmode(self.cat.store.get('mode:'+owner,'loop'),False)
                self.error.pop(s,None)
                if not self.cat.sync[s]['at'] or time.time()-self.cat.sync[s]['at']>1800:
                    self.start_sync(s)
            except Exception:self.error[s]='账号尚未就绪'
    def warm_edition(self,edition):
        cache=self.track_cache
        remote=self.cat.remote.get('qqmusic')
        if not cache or not cache.enabled or not remote or not edition:return
        stamp=edition['created']
        if self.warmed.get(stamp,0)>time.monotonic()-1800:return
        self.warmed[stamp]=time.monotonic()
        ids=[t['id'] for t in edition['tracks']]
        async def task():
            try:await asyncio.to_thread(cache.warm,remote.p,ids)
            except Exception:self.warmed.pop(stamp,None)
        self.loop.create_task(task())
    def start_sync(self,s):
        if s not in self.cat.remote:raise ValueError('请先登录')
        if s in self.progress:return
        self.progress[s]='等候同步'
        async def task():
            try:
                async with self.lock:
                    self.error.pop(s,None)
                    await self.call(self.cat.refresh,s,lambda v:self.progress.update({s:v}))
                    self.cat.store.put('profile:'+self.cat.remote[s].owner,taste.profile(self.cat,self.archive))
                    self.agent=None
            except Exception as e:
                self.error[s]='同步失败，保留最近完整结果 · '+type(e).__name__
            finally:self.progress.pop(s,None)
        self.loop.create_task(task())
    async def watch(self):
        lastcheck=0
        while not self.closing:
            await asyncio.sleep(1)
            try:
                if not self.lock.locked():
                    await self.connect()
                    self.counter+=1
                    if self.counter%12==1:self.receipt()
                    if time.time()-lastcheck>1800:
                        lastcheck=time.time()
                        for s in self.cat.remote:
                            if 0<self.cat.sync[s]['at']<time.time()-1800:self.start_sync(s)
                t=self.player()
                k=t.get('key')
                if self.last!=k:
                    if self.last and not self.saved and 3<=self.played<25:
                        await self.call(self.cat.feedback,self.last,'skip')
                    self.played=0;self.saved=False;self.last=k;self.lastpos=0;self.heard=False
                pos=t.get('position',0)
                if k and self.saved and pos<3 and self.lastpos>=.85*t['duration']>0:
                    self.played=0;self.saved=False;self.heard=False;self.lastpos=0
                if k and t['state']=='playing' and 0<pos-self.lastpos<=2.5:
                    self.played+=pos-self.lastpos
                self.lastpos=pos
                if k and 3<=self.played<5.6 and not getattr(self,'heard',False):
                    self.heard=True;await self.call(self.cat.feedback,k,'heard')
                if k and not self.saved and t['duration']>0 and self.played>=.85*t['duration']:
                    self.saved=True;await self.call(self.cat.feedback,k,'finish')
            except Exception:pass
    def receipt(self):
        try:
            p=self.player()
            remote=self.cat.remote.get('qqmusic')
            edition=self.cat.store.get('edition:'+remote.owner,{}) if remote else {}
            lyric=self.app.live_lyric.current_lyrics[0]
            cache=self.track_cache
            buffer_bytes=0
            if getattr(self,'audio_buffer',False):
                try:buffer_bytes=(self.app.player._mpv.demuxer_cache_state or {}).get('file-cache-bytes',0)
                except Exception:pass
            data=dict(bufferBytes=buffer_bytes,playError=getattr(self,'_play_error',None),audioBuffer=getattr(self,'audio_buffer',False),detailCache=dict(enabled=bool(cache and cache.enabled),hits=cache.hits if cache else 0,misses=cache.misses if cache else 0),lastStartMs=self._timing,lyricLines=len(lyric.timestamps) if lyric else 0,lyricPending=bool(getattr(self.app.live_lyric,'_fetch_task',None)),cover=bool(p.get('cover')),editionTracks=len(edition.get('tracks',[])),pid=os.getpid(),at=int(time.time()),state=p['state'],codec=p.get('codec',''),
                      hz=p.get('hz'),source=p.get('source',''),errors=self.error,progress=self.progress,
                      historyLists=len(self.archive.get('lists',[])),policy='qq-only',providers={s:dict(lists=sum(x['source']==s for x in self.cat.lists.values()),**self.cat.sync[s]) for s in self.cat.remote})
            temp=DATA/'status.tmp'
            temp.write_text(json.dumps(data),encoding='utf8')
            temp.replace(DATA/'status.json')
        except OSError:pass
    def setmode(self,mode,persist=True):
        from feeluown.player.playlist import PlaybackMode
        if mode not in ('one_loop','loop','random','sequential'):raise ValueError('未知播放模式')
        self.app.playlist.playback_mode=PlaybackMode[mode]
        self.mode=self.app.playlist.playback_mode.name
        if persist and 'qqmusic' in self.cat.remote:
            self.cat.store.put('mode:'+self.cat.remote['qqmusic'].owner,self.mode)
    def lyrics(self,key):
        song=self.app.playlist.current_song
        if song is None or song.source!='qqmusic' or key!='qqmusic:'+str(song.identifier):
            raise ValueError('当前歌曲已切换')
        live=self.app.live_lyric
        original,translated=live.current_lyrics
        if original is None:return dict(lines=[],pending=bool(getattr(live,'_fetch_task',None)))
        trans=dict(zip(translated.timestamps,translated.lines)) if translated else {}
        lines=[(int(ms),s.strip()[:500],trans.get(ms,'')[:500]) for ms,s in zip(original.timestamps,original.lines) if s.strip()]
        return dict(lines=lines[:2000],pending=False)
    def defer_artwork(self):
        """Give mpv track identity immediately. Resolve optional artwork off the playback path."""
        manager=self.app.playlist._metadata_mgr
        prepare=manager.prepare_for_song
        self._art_task=None
        self._art_cache={}
        self._art_info=None
        self._timing={}
        self._timed_request=None
        self.app.playlist.play_model_stage_changed.connect(self._stage_elapsed)
        async def basic(song):
            request=self._timed_request
            if request and request[0]==f'{song.source}:{song.identifier}':
                self._timing['mediaPreparedMs']=round(1000*(time.monotonic()-request[1]))
            info=manager.cook_basic_metadata_for_song(song)
            remote=self.cat.remote.get(song.source)
            if self._art_task and not self._art_task.done():self._art_task.cancel()
            self._art_info=None
            if not remote:return info
            ident=(remote.owner,song.source,str(song.identifier))
            cache=getattr(self,'track_cache',None)
            if cache and cache.owner==remote.owner:
                item=cache.lookup.get(str(song.identifier))
                if request and item and item[0]>=request[1]:
                    self._timing['detailMs']=item[2]
                    self._timing['localHit']=item[1]
                cover=cache.covers.get(str(song.identifier))
                if cover:
                    self._art_info=(ident,cover)
                    return info
            cached=self._art_cache.get(ident)
            if cached and time.monotonic()-cached[0]<1800:
                self._art_info=(ident,cached[1])
                return info
            async def finish():
                try:
                    extra=await prepare(song)
                    if self.cat.remote.get(song.source) is not remote or self._art_task is not asyncio.current_task():return
                    cover=extra.get('artwork','') or ''
                    if not cover:return
                    self._art_info=(ident,cover)
                    if len(self._art_cache)>=64:self._art_cache.pop(next(iter(self._art_cache)))
                    self._art_cache[ident]=(time.monotonic(),cover)
                except asyncio.CancelledError:raise
                except Exception:pass  # Optional album lookup cannot fail playback.
            self._art_task=asyncio.create_task(finish())
            return info
        manager.prepare_for_song=basic
    def player(self):
        p=self.app.player; song=self.app.playlist.current_song
        out=dict(mode=self.app.playlist.playback_mode.name,state=p.state.name,volume=int(p.volume),position=round(p.position or 0,1),duration=round(p.duration or 0))
        if song is not None:
            out.update(key=f'{song.source}:{song.identifier}',title=song.title,artist=song.artists_name,source=song.source)
            out['album']=getattr(song,'album_name','') or ''
            meta=getattr(p,'current_metadata',{}) or {}
            cover=meta.get('artwork','') or ''
            if meta.get('title')!=song.title:cover=''
            art=getattr(self,'_art_info',None)
            remote=self.cat.remote.get(song.source)
            if art and remote and art[0]==(remote.owner,song.source,str(song.identifier)):cover=art[1]
            if re.fullmatch(r'https?://y\.gtimg\.cn/music/photo_new/T002R\d+x\d+M000[A-Za-z0-9]+\.jpg',cover):
                out['cover']=cover.replace('http://','https://')
            try:
                m=p._mpv
                out.update(codec=m.audio_codec_name or '',hz=(m.audio_params or {}).get('samplerate'),
                           kbps=round((m.audio_bitrate or 0)/1000))
            except Exception:pass
        return out
    def status(self):
        r=self.cat.remote.get('qqmusic')
        editionAt=self.cat.store.get('edition-at:'+r.owner,0) if r else 0
        p=self.player()
        active=bool(r and p.get('key') and p.get('state') in ('playing','paused'))
        return dict(player=p,queueActive=active,queueEdition=getattr(self,'_queue_edition',None) if active else None,
                    calendarDay=rotation.today(),editionAt=editionAt,version=self.cat.version,agent=self.agent,policy='qq-only',historyLists=len(self.archive.get('lists',[])),
                    providers={s:dict(connected=s in self.cat.remote,progress=self.progress.get(s),
                    error=self.error.get(s),**self.cat.sync.get(s,{})) for s in self.providers})
    def _stage_elapsed(self,stage):
        if self._timed_request and stage.name=='prepare_media':
            self._timing['beforeMediaMs']=round(1000*(time.monotonic()-self._timed_request[1]))
    async def _measure_start(self,request):
        # Passive timing only. No song identifiers are persisted with the timings.
        for _ in range(200):
            await asyncio.sleep(.075)
            if request is not self._timed_request:return
            if 'mediaPreparedMs' not in self._timing:continue
            p=self.app.player
            t=self.app.playlist.current_song
            if t and f'{t.source}:{t.identifier}'==request[0] and p.state.name=='playing' and (p.position or 0)>0:
                self._timing['positionMovingMs']=round(1000*(time.monotonic()-request[1]))
                break
        if self._timed_request is request:self._timed_request=None
    def play(self,o):
        start=time.monotonic()
        keys=o['keys']
        if not isinstance(keys,list) or not 1<=len(keys)<=3000:raise ValueError('队列长度无效')
        if any(k.partition(':')[0] not in self.cat.remote or k.startswith('netease:') for k in keys):raise ValueError('只支持 QQ 音乐播放')
        i=int(o.get('index',0))
        if not 0<=i<len(keys):raise ValueError('歌曲不在队列中')
        # A surviving browser tab may hold a mix from before a reload or a cloud sync.
        # Resolve only trusted local records, never a title/URL sent by a client.
        if any(k not in self.cat.tracks for k in keys):
            taste.restore_keys(self.cat,keys,o.get('edition'))
        if any(k not in self.cat.tracks for k in keys):
            raise ValueError('曲目列表已变更，请重新打开该歌单再播放')
        tracks=[self.cat.tracks[k] for k in keys]
        for s in {t['source'] for t in tracks}:self.cat.remote[s].guard()
        playlist=self.app.playlist
        self.cat.queued=set(keys)
        live=playlist.list() if hasattr(playlist,'list') else []
        spec=(tuple(keys),tuple(sorted((s,r.owner) for s,r in self.cat.remote.items())))
        # FeelUOwn upgrades brief models in place. During shuffle, the backing list may
        # move upgraded songs to the end while retaining the audible queue order.
        actual=[f'{t.source}:{t.identifier}' for t in live]
        same=getattr(self,'_queue_spec',None)==spec and len(actual)==len(keys) and set(actual)==self.cat.queued
        if same:
            # Keep active order but always resolve the requested recording with current provider rights.
            playlist.cancel_pending_playback()
            target=brief(tracks[i])
        else:
            songs=[brief(t) for t in tracks]
            playlist.set_models(songs)
            self._queue_spec=spec
            target=songs[i]
        if hasattr(self,'_timing'):
            self._timing={'queueMs':round(1000*(time.monotonic()-start))}
            self._timed_request=(keys[i],start)
            asyncio.create_task(self._measure_start(self._timed_request))
        playlist.play_model(target)
        self._play_error=None
        if not same or 'edition' in o:
            stamp=o.get('edition')
            self._queue_edition=stamp if type(stamp) is int and stamp>0 else None
        return {'queued':len(keys)}
    async def dispatch(self,o):
        c=self.cat; op=o['op'];s=o.get('source','')
        if op in ('pair','createYear') or any(str(o.get(field,'')).startswith('netease:') for field in ('key','target')) and op!='list':raise ValueError('只允许查看网易云历史')
        if s and s not in self.providers and not (op=='local' and s=='netease'):raise ValueError('不支持此平台')
        if op=='status':return self.status()
        if self.closing:raise ValueError('正在退出，请稍后重新打开')
        if op=='logout':
            if not self.ready or self.lock.locked() or self.progress:raise ValueError('请等待同步结束后再退出')
            if not s or o.get('confirm')!=s or s not in self.providers:raise ValueError('确认退出的平台不一致')
            if self.closing:raise ValueError('正在退出')
            if s!='qqmusic':raise ValueError('只支持 QQ 音乐账号')
            from fuo_qqmusic.login import USER_INFO_FILE as target
            base=(Path(os.environ['FEELUOWN_USER_HOME'])/'.FeelUOwn'/'data').resolve()
            f=Path(target)
            if f.is_symlink() or f.resolve().parent!=base or f.name!='qqmusic_user_info.json':
                raise ValueError('平台状态文件路径异常')
            self.art_owner=None
            self.closing=True
            self.app.player.stop()
            try:
                f.unlink(missing_ok=True)
            except OSError:
                self.closing=False
                raise ValueError('未能退出本机账号')
            self.cat.detach(s);self.archive={};self.agent=None;self._queue_edition=None
            self.loop.call_later(.35,self.app.exit)
            return {'signedOut':s}
        if op in ('agent','summary','sync','prepare') and not self.ready:
            for _ in range(120):
                if self.ready:break
                await asyncio.sleep(.1)
            if not self.ready:raise ValueError('平台正在连接，请稍候')
        if op in ('artStatus','artEnable','artRead'):
            remote=c.remote.get('qqmusic')
            owner=remote.owner if remote else None
            service=artwork.service()
            if op=='artEnable':
                if not owner or not service or type(o.get('enabled')) is not bool:raise ValueError('请连接账号并配置生图服务')
                remote.guard()
                self.art_owner=owner if o['enabled'] else None
                c.store.put('art-enabled:'+owner,service if o['enabled'] else None)
            enabled=bool(owner and self.art_owner==owner and service)
            if op=='artRead':
                stamp=o.get('edition')
                if not owner or type(stamp) is not int or not any(t['created']==stamp for t in taste.editions(c,owner)):return {}
                return dict(image=artwork.read(owner,stamp),pending=artwork.file_for(owner,stamp) in self.art.pending)
            return dict(host=service,enabled=enabled,failed=self.art.failed)
        if op in ('weeklyBind','weeklyPrepare','weeklyPublish'):
            import weekly
            if not self.ready or self.lock.locked():raise ValueError('请等待歌单同步')
            async with self.lock:
                report=await self.call(weekly.run,c,self.archive,op,o.get('payload'))
                owner=c.remote['qqmusic'].owner
                if op=='weeklyPublish' and report.get('published') and self.art_owner==owner:
                    stamps=c.store.get('week-done:'+owner+':'+report['week'],[])
                    eps=[taste.open_edition(c,i) for i in stamps]
                    self.art.enqueue(owner,eps,lambda:self.art_owner==owner and not self.closing)
                return report
        if op=='login':
            if not self.ready:raise ValueError('请等待平台初始化完成')
            if s in c.remote:raise ValueError('请先退出该平台再重新登录')
            if s not in self.windows:
                if s=='qqmusic':
                    from fuo_qqmusic.provider_ui import ProviderUI
                    self.windows[s]=ProviderUI(self.app)
            ui=self.windows.get(s)
            if not ui:raise ValueError('音源未安装')
            ui.login_or_go_home()
            d=getattr(ui,'_dialog',None)
            if d:
                d.raise_();d.activateWindow()
            return {'opened':True}
        if op=='sync':
            sources=[s] if s else list(c.remote)
            if not sources:raise ValueError('请先登录音乐平台')
            for name in sources:self.start_sync(name)
            return {'started':len(sources)}
        if op=='queue':
            keys=[f'{t.source}:{t.identifier}' for t in self.app.playlist.list()]
            return radio.decorate(c,[c.tracks[k] for k in keys if k in c.tracks])
        if op=='voteEdition':return taste.vote_edition(c,o.get('edition'),o.get('liked'))
        if op=='play':return self.play(o)
        if op=='control':
            p=self.app.player
            command=o['action']
            if o.get('key') and o['key']!=self.player().get('key'):raise ValueError('当前歌曲已切换')
            if command=='mode':self.setmode(o['value'])
            elif command=='volume':p.volume=max(0,min(100,int(o['value'])))
            elif command=='seek':p.position=max(0,min(float(o['value']),p.duration or 0))
            elif command in ('toggle','pause','stop'):getattr(p,command)()
            elif command in ('next','previous'):getattr(self.app.playlist,command)()
            else:raise ValueError('未知播放操作')
            return self.player()
        if op=='lyrics':return self.lyrics(o.get('key'))
        if op=='portrait':
            r=c.remote.get('qqmusic')
            if not r:raise ValueError('请先登录 QQ 音乐')
            return portrait.analyze(c,self.archive,r.owner)
        if op=='selection':
            keys=o.get('keys')
            if not isinstance(keys,list) or len(keys)>1000:raise ValueError('曲目数量无效')
            return radio.decorate(c,[c.tracks[k] for k in dict.fromkeys(keys) if k in c.tracks and k.startswith('qqmusic:')])
        if op=='comments':
            song=self.app.playlist.current_song
            if song is None or song.source!='qqmusic' or o.get('key')!='qqmusic:'+str(song.identifier):
                raise ValueError('当前歌曲已切换')
            return await self.call(radio.comments,c.remote['qqmusic'],song,o.get('sort','hot'))
        if op=='arrivals':
            if self.lock.locked():raise ValueError('请等待歌单同步结束')
            return c.arrivals(o['year'])
        if op=='summary':
            return dict(lists=len(c.lists),tracks=len(c.tracks),connected=len(c.remote),busy=bool(self.progress))
        if op=='home':
            series,today_stamp=rotation.schedule(taste.editions(c,c.remote['qqmusic'].owner) if 'qqmusic' in c.remote else [])
            edition=taste.open_edition(c,today_stamp)
            return dict(**self.status(),series=series,todayEdition=today_stamp,edition={k:v for k,v in edition.items() if k!='tracks'},lists=[{**{k:v for k,v in x.items() if k!='tracks'},'count':len(x['tracks'])}
                for x in preferred_lists([*c.lists.values(),*self.archive.get('lists',[])]) if x['kind']!='daily'])
        if op=='list':
            if o['key'].startswith('netease:'):
                pl=next((x for x in self.archive.get('lists',[]) if x['key']==o['key']),None)
                if not pl:raise ValueError('未找到本机历史')
                rows=[self.archive['tracks'][k] for k in pl['tracks'] if k in self.archive['tracks']]
                return unified.project(c,rows) if o.get('unified') else rows
            return radio.decorate(c,[c.tracks[k] for k in c.lists[o['key']]['tracks']])
        if op=='local':
            if o.get('recent'):
                remote=c.remote.get('qqmusic')
                return unified.recent(c,remote.owner) if remote else []
            q=norm(o.get('q',''))
            tracks=self.archive.get('tracks',{}) if s=='netease' else c.tracks
            items=[x for x in tracks.values() if q in norm(x['title']+' '+x['artist']+' '+x['album'])][:200]
            if s=='netease' and o.get('unified'):return unified.project(c,items)
            return items if s=='netease' else radio.decorate(c,items)
        if op in ('mix','agent'):
            mode=o.get('mode','daily')
            if mode not in ('focus','memory','new','daily','personal') and not year_of(mode):raise ValueError('未知场景')
            seed=int(o.get('seed') or time.time()) if op=='agent' else o.get('seed')
            if mode in ('daily','new'):
                if not self.lock.locked() and 'qqmusic' in c.remote:
                    async with self.lock:await self.call(radio.populate,c)
                result=radio.radio(c,self.archive,mode,seed)
            elif mode=='personal':
                stamp=o.get('edition')
                if not stamp and 'qqmusic' in c.remote:
                    _,stamp=rotation.schedule(taste.editions(c,c.remote['qqmusic'].owner))
                edition=taste.open_edition(c,stamp)
                self.warm_edition(edition)
                if op=='mix' and o.get('full'):return edition
                result=edition.get('tracks',[])
            else:result=radio.decorate(c,c.suggestions(mode,'qqmusic',seed))
            if op=='agent':
                self.agent=dict(mode=mode,seed=seed,source='qqmusic',count=len(result))
                return dict(count=len(result),mode=mode,ready=bool(result),fresh=sum(x.get('bucket')=='fresh' for x in result))
            return result
        if self.lock.locked():raise ValueError('正在同步，请待当前任务完成')
        async with self.lock:
            if op=='feedback':
                if o.get('event') not in ('love','less','reset'):raise ValueError('无效反馈')
                await self.call(c.feedback,o['key'],o['event']);return {'saved':True}
            if op=='search':
                if o.get('historyKey'):
                    h=self.archive.get('tracks',{}).get(o['historyKey'])
                    if not h or h['source']!='netease' or s!='qqmusic' or s not in c.remote:
                        raise ValueError('请核对当前曲库')
                    return await self.call(unified.resolve,c,h)
                results=[]
                for name in ([s] if s else list(c.remote)):
                    try:results+=await self.call(c.search,name,o['q'][:100])
                    except Exception:self.error[name]='平台搜索暂不可用'
                return radio.decorate(c,results)
            if op=='prepare':
                result=c.arrivals(o['year'])
                return dict(changes=len(result['changes']),unmatched=len(result['issues']))
            if op=='addToPlaylist':
                if not isinstance(o.get('keys'),list) or len(o['keys'])>30:raise ValueError('请选择最多 30 首')
                taste.restore_keys(c,o['keys'])
                return c.add_to_playlist(o['keys'],o['target'])
            if op=='edit':
                if o['key'] not in c.tracks:taste.restore_keys(c,[o['key']])
                return await self.call(c.edit,o['key'],o['target'],o['action'])
            if op=='commit':return await self.call(c.commit,o['token'],o['indices'])
        raise ValueError('无此操作')
    async def respond(self,o):
        try:send(id=o['id'],ok=True,data=await self.dispatch(o))
        except Exception as e:
            # Never relay provider exceptions, request URLs or original response bodies.
            msg=str(e) if type(e) is ValueError and str(e)[:1] in '需账平台曲歌未当只变预无条每目请正云不另删改确队没收暂' and len(str(e))<60 else '操作未完成，请检查平台状态或刷新页面'
            if o.get('op')=='play':
                self._play_error=type(e).__name__
                if type(e) is not ValueError:msg='播放器未能建立队列，请重新选择歌曲'
            send(id=o.get('id'),ok=False,error=msg,kind=type(e).__name__)

def launch(app):
    from PyQt6.QtWidgets import QApplication
    QApplication.instance().setQuitOnLastWindowClosed(False)
    # Only provider login dialogs use Qt widgets. No desktop window or dashboard.
    app.personal_music=Engine(app)
    send(ready=True)

if __name__=='__main__':
    DATA.mkdir(parents=True,exist_ok=True)
    PROFILE.mkdir(parents=True,exist_ok=True)
    import feeluown.consts as consts
    consts.DEFAULT_RCFILE_PATH=str(ROOT/'music.fuorc')
    consts.STATE_FILE=str(DATA/'player-state.json')
    consts.LOG_FILE=str(DATA/'local.log')
    sys.argv=['feeluown','--no-server','--no-window']
    from feeluown.entry_points.run import _apply_startup_patches,create_cli_parser
    _apply_startup_patches()
    import account_adapter
    account_adapter.install()
    from feeluown.entry_points.run_app import before_start_app,start_app
    from feeluown.utils.compat import PatchedQEventLoop
    from PyQt6.QtCore import Qt,QCoreApplication
    from PyQt6.QtWidgets import QApplication
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    args,config=before_start_app(create_cli_parser().parse_args())
    gui=QApplication(['PersonalMusic'])
    gui.setQuitOnLastWindowClosed(False)
    with asyncio.Runner(loop_factory=PatchedQEventLoop) as runner:
        runner.run(start_app(args,config))
