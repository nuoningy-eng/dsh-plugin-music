import asyncio
import copy
import pytest
from types import SimpleNamespace
from catalog import Catalog
from engine import Engine
from test_music import Fake, playlist, track
import unified
import portrait


def library(path=':memory:'):
    c=Catalog(path)
    r=Fake('qqmusic',[])
    c.attach(r)
    return c,r


@pytest.mark.parametrize('change',[
    dict(title='Track (Live)'),dict(title='Track (Remastered)'),
    dict(artist='Different'),dict(album='2025 演唱会'),dict(duration=204),
    dict(duration=0),dict(title='Track (翻唱)'),dict(title='Track (伴奏)')])
def test_recording_boundaries(change):
    h=track(1,'netease','Track')
    q=track(2,title='Track')
    assert unified.select(h,[q])==q
    assert unified.select(h,[dict(q,**change)]) is None
    assert unified.select(h,[q,track(3,title='Track')]) is None


def test_archive_never_sets_hearts_or_writes():
    c,r=library()
    tracks=[track(1),track(2)]
    c.merge('qqmusic',dict(tracks={x['key']:x for x in tracks},time=1,
                           lists=[playlist('qqmusic',tracks[:1],'QQ','likes')]))
    history=[dict(track(i,'netease'),liked=True) for i in (1,2,3)]
    original=copy.deepcopy(history)
    result=unified.project(c,history)
    assert [t['key'] for t in result]==['qqmusic:1','qqmusic:2','netease:3']
    assert [t['liked'] for t in result]==[True,False,False]
    assert history==original and not r.calls and not c.plans
    remote=unified.resolve(c,history[-1])
    assert remote['key']=='qqmusic:8'
    c.tracks.pop(remote['key'])
    assert unified.project(c,history)[-1]['key']==remote['key']
    r.owner='other'
    c.tracks.pop(remote['key'])
    assert unified.project(c,history)[-1]['source']=='netease'
    assert history==original and not r.calls


def test_timeline_and_aggregate_survive_restart(tmp_path):
    path=tmp_path/'history.sqlite'
    c,r=library(path)
    t=track(14)
    c.tracks[t['key']]=t
    for e in ('heard','finish','heard','finish','heard','skip'):
        c.feedback(t['key'],e)
    c.store.db.close()
    c,r=library(path)
    assert unified.recent(c,'different')==[]
    rows=unified.recent(c,r.owner)
    assert len(rows)==1 and rows[0]['plays']==3 and rows[0]['key']==t['key']
    assert [x[0] for x in c.store.db.execute('select outcome from listens order by id')]==['finish','finish','skip']
    brief=portrait.brief(c,{},r.owner)['listening']
    assert brief['repeated']==1 and brief['heard']==3 and brief['replays'][0][2]==2
    assert not rows[0]['liked'] and not r.calls


def test_engine_uses_only_linked_archive():
    c,r=library()
    t=track(1,'netease','historical')
    archive=dict(tracks={t['key']:t},lists=[playlist('netease',[t])])
    async def call(fn,*args):
        return fn(*args)
    e=SimpleNamespace(cat=c,providers={'qqmusic':r},closing=False,
                      archive=archive,lock=asyncio.Lock(),call=call)
    def run(**params):
        return asyncio.run(Engine.dispatch(e,params))
    assert run(op='list',key='netease:10',unified=True)[0]['source']=='netease'
    with pytest.raises(ValueError):run(op='search',source='qqmusic',historyKey='netease:9')
    with pytest.raises(ValueError):run(op='edit',key=t['key'],target='qqmusic:10',action='add')
    with pytest.raises(ValueError):run(op='sync',source='netease')
    assert run(op='search',source='qqmusic',historyKey=t['key'])['source']=='qqmusic'
    assert run(op='local',source='netease',q='historical',unified=True)[0]['source']=='qqmusic'
    assert not r.calls
