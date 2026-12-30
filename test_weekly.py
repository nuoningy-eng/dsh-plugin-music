from test_music import Fake,track,playlist
from catalog import Catalog
import weekly
import pytest
from taste import open_edition,editions

def test_schedule_account_boundary(monkeypatch):
    import json
    c,o,info=make()
    monkeypatch.setattr(weekly,"week",lambda:info["week"])
    with pytest.raises(ValueError):weekly.run(c,{},"weeklyPrepare")
    assert weekly.run(c,{},"weeklyBind")["bound"]
    for t in info['items'].values():t['reference']='sample'
    c.store.put('week-pool:'+o,info)
    assert len(weekly.run(c,{},"weeklyPrepare")["items"])==100
    payload=json.dumps(dict(week=info["week"],episodes=picks()))
    assert weekly.run(c,{},"weeklyPublish",payload)["unique"]==60
    assert weekly.run(c,{},"weeklyPrepare")["published"]
    assert len(editions(c,o))==5

def make():
    c=Catalog(':memory:');r=Fake('qqmusic',[]);c.attach(r)
    rows={str(i):dict(track(i),bucket='heart' if i%2 else 'fresh') for i in range(100)}
    hearts=[t for t in rows.values() if t['bucket']=='heart']
    c.merge('qqmusic',dict(lists=[playlist('qqmusic',hearts,'likes','likes')],time=1,tracks={t['key']:t for t in hearts}))
    c.persist('qqmusic')
    return c,r.owner,dict(items=rows,week='2027-01-01')

def picks(n=12):
    return [dict(title='测试'+str(i),summary='测试',insight='测试',picks=[[20*i+j,'理由'] for j in range(n)]) for i in range(5)]

@pytest.mark.parametrize('n',[10,12,20])
def test_weekly_batch(n):
    c,o,info=make()
    weekly.publish(c,o,{},info,picks(n))
    assert weekly.verify(c,o,info['week'])['unique']==5*n
    assert len(editions(c,o))==5
    for e in editions(c,o):assert len(open_edition(c,e['created'])['tracks'])==n
    with pytest.raises(ValueError):weekly.publish(c,o,{},info,picks(n))
    assert len(editions(c,o))==5

@pytest.mark.parametrize('n',[9,21])
def test_invalid(n):
    c,o,info=make()
    with pytest.raises(ValueError):weekly.publish(c,o,{},info,picks(n))
    assert not editions(c,o)

def test_bad_batch_preserves_old():
    c,o,info=make()
    p=picks()
    p[-1]['picks'][-1]=p[0]['picks'][0]
    with pytest.raises(ValueError):weekly.publish(c,o,{},info,p)
    with pytest.raises(ValueError):weekly.publish(c,o,{},info,p[:4])
    assert not editions(c,o)

@pytest.mark.parametrize('name',['自驾出行','2026'])
def test_add_to_playlist(name):
    c=Catalog(':memory:');r=Fake('qqmusic',[track(1)])
    c.attach(r);c.refresh('qqmusic')
    c.lists['qqmusic:10'].update(name=name,year=name if name.isdigit() else '')
    r.directories=lambda:[dict(c.lists['qqmusic:10'])]
    c.tracks.update({t['key']:t for t in [track(2),track(3,title='Song1')]})
    p=c.add_to_playlist(['qqmusic:1','qqmusic:2','qqmusic:2','qqmusic:3'],'qqmusic:10')
    assert len(p['changes'])==1 and len(p['issues'])==2 and not r.calls
    assert c.commit(p['token'],[0])['done']==1
    with pytest.raises(ValueError):c.add_to_playlist(['qqmusic:2'],'netease:10')
    with pytest.raises(ValueError):c.add_to_playlist(['netease:2'],'qqmusic:10')
