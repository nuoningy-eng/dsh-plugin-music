import asyncio
from types import SimpleNamespace as Box
import datetime
import pytest
from archive import load,freeze
from radio import radio,signature,populate
from test_music import Fake,track,playlist
from catalog import Catalog
from engine import Engine

def snapshot(s,rows,n=1):
    return dict(lists=[playlist(s,rows,'Liked','likes')],tracks={t['key']:t for t in rows},time=n)

def test_archive_is_account_bound_and_frozen():
    c=Catalog(':memory:')
    for s in ['qqmusic','netease']:
        c.store.put('cloud:'+s,snapshot(s,[track(1,s)]))
    proof={'providers':{s:{'at':1} for s in ['qqmusic','netease']}}
    freeze(c.store,proof)
    assert not load(c.store,'other')
    c.store.put('cloud:netease',snapshot('netease',[track(2,'netease')],2))
    assert load(c.store,'qqmusic')['lists'][0]['tracks']==['netease:1']

def test_archive_dispatch_is_read_only():
    e=Engine.__new__(Engine);e.cat=Catalog(':memory:');e.providers={'qqmusic':None}
    e.closing=False;e.archive=snapshot('netease',[track(1,'netease')])
    def request(**kw):return asyncio.run(e.dispatch(kw))
    assert len(request(op='list',key='netease:10'))==1
    assert len(request(op='local',source='netease',q='Song1'))==1
    for op in ['login','sync','search','logout','agent']:
        with pytest.raises(ValueError):request(op=op,source='netease')
    for op in ['pair','createYear','edit','feedback','play']:
        with pytest.raises(ValueError):request(op=op,target='netease:10',key='netease:1')
    with pytest.raises(ValueError):request(op='play',keys=['netease:1'])

def test_mix_prevents_known_tracks_and_repeat_plays():
    c=Catalog(':memory:');r=Fake('qqmusic',[]);c.attach(r)
    rows=[track(i,artist='a'+str(i)) for i in range(72)]
    c.merge('qqmusic',snapshot('qqmusic',rows[:24]))
    c.candidates={t['key']:dict(t,origin='QQ') for t in rows}
    c.tracks.update(c.candidates)
    arch=snapshot('netease',[track(24,'netease',artist='a24')])
    c.feedback(rows[25]['key'],'heard')
    c.feedback(rows[26]['key'],'less')
    c.feedback(rows[0]['key'],'less')
    result=radio(c,arch,'daily',101)
    assert len(result)==30 and sum(x['liked'] for x in result)==12
    assert [x['bucket'] for x in result[:5]]==['fresh','heart','fresh','heart','fresh']
    assert not any(x['id'] in ('0','24','25','26') for x in result)
    assert all(int(x['id'])>26 for x in radio(c,arch,'new'))
    c.candidates={}
    assert not radio(c,arch,'new') and all(t['liked'] for t in radio(c,arch,'daily'))

def test_discovery_cache_and_isolation():
    c=Catalog(':memory:');r=Fake('qqmusic',[]);c.attach(r)
    calls=[]
    r.p=Box(rec_list_daily_songs=lambda:calls.append(1) or [Box(source='qqmusic',identifier='42',title='x',artists_name='A',album_name='')])
    populate(c);populate(c)
    assert len(calls)==1 and len(c.candidates)==1
    c.detach('qqmusic')
    assert not c.candidates and not c.tracks

def test_manual_qq_heart_is_an_annual_arrival():
    class Likes(Fake):
        def directories(self):
            pl=playlist(self.source,[],'Likes','likes')
            return [dict(pl,key='qqmusic:heart'),playlist(self.source,[],str(datetime.date.today().year))]
        def read(self,x):return self.items[:] if x['kind']=='likes' else []
    c=Catalog(':memory:');r=Likes('qqmusic',[]);c.attach(r)
    c.refresh('qqmusic')
    c.tracks['qqmusic:1']=track(1)
    p=c.edit('qqmusic:1','qqmusic:heart','add')
    assert c.commit(p['token'],[0])['done']==1
    assert len(c.arrivals(str(datetime.date.today().year))['changes'])==1


def test_personal_edition_isolated_and_feedback():
    from taste import save_edition,open_edition
    c=Catalog(':memory:');r=Fake('qqmusic',[])
    c.attach(r);c.merge('qqmusic',snapshot('qqmusic',[track(1)]))
    def save(x):save_edition(c,r.owner,{},'test','test',['test'],x)
    with pytest.raises(ValueError):save([(track(1),'fresh','known')])
    with pytest.raises(ValueError):save([(track(2,'netease'),'fresh','archived')])
    save([(track(2),'fresh','new'),(track(1),'heart','heart')])
    assert [x['liked'] for x in open_edition(c)['tracks']]==[False,True]
    c.feedback('qqmusic:2','less')
    assert len(open_edition(c)['tracks'])==1
    c.detach('qqmusic')
    assert not open_edition(c)
    r.owner='other';c.attach(r)
    assert not open_edition(c)


def test_stage_reads_player_lines_only_for_current_song():
    from feeluown.player.lyric import Lyric
    e=Engine.__new__(Engine)
    main=Lyric.from_content('[00:01.00]Sample one\n[00:05.50]Sample two')
    translation=Lyric.from_content('[00:05.50]第二行')
    e.app=Box(playlist=Box(current_song=Box(source='qqmusic',identifier='10')),
              live_lyric=Box(current_lyrics=(main,translation)))
    assert e.lyrics('qqmusic:10')['lines']==[(1000,'Sample one',''),(5500,'Sample two','第二行')]
    with pytest.raises(ValueError):e.lyrics('qqmusic:11')
    e.app.live_lyric=Box(current_lyrics=(None,None),_fetch_task=object())
    assert e.lyrics('qqmusic:10')==dict(pending=True,lines=[])

def test_portrait_dedup_and_account_boundary():
    import portrait
    from library import fingerprint
    from radio import signature
    t=track(2)
    c=Catalog(':memory:');c.merge('qqmusic',snapshot('qqmusic',[t]))
    c.store.put('portrait-labels:mine',{fingerprint(signature(t)):{'style':'sample'}})
    archive=snapshot('netease',[track(2,'netease')])
    report=portrait.analyze(c,archive,'mine')
    assert report['labeled']==report['both']==report['total']==1
    assert report['axes']['style'][0]['keys']==['qqmusic:2']
    assert portrait.analyze(c,archive,'other')['labeled']==0
    c.history[t['key']]={'rating':-1}
    assert portrait.analyze(c,archive,'mine')['total']==0
