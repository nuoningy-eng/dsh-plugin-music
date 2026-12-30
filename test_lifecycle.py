"""Account switch, profile separation and partial read tests use only temporary data."""
from types import SimpleNamespace as Box
from pathlib import Path
import asyncio, os
import pytest
from test_music import Fake, track, playlist
from catalog import Catalog
import engine

@pytest.mark.parametrize('platform,filename',[('netease','nem_users_info.json'),('qqmusic','qqmusic_user_info.json')])
def test_logout(tmp_path,monkeypatch,platform,filename):
    monkeypatch.setenv('FEELUOWN_USER_HOME',str(tmp_path))
    directory=tmp_path/'.FeelUOwn'/'data'
    directory.mkdir(parents=True)
    file=directory/filename
    file.write_text('synthetic fixture')
    other=directory/'other.json'
    other.write_text('untouched')
    import fuo_qqmusic.login
    monkeypatch.setattr(fuo_qqmusic.login,'USER_INFO_FILE',str(file))
    log=[]
    e=engine.Engine.__new__(engine.Engine)
    e.ready=True;e.closing=False;e.progress={};e.lock=asyncio.Lock()
    e.cat=Box(detach=lambda s:log.append(s))
    e.app=Box(player=Box(stop=lambda:log.append('stop')),exit=lambda:None)
    e.providers={platform:object()}
    e.loop=Box(call_later=lambda *a:log.append('exit'))
    args={'op':'logout','source':platform}
    with pytest.raises(ValueError):asyncio.run(e.dispatch(args))
    assert file.exists() and log==[]
    args.update(confirm=platform)
    e.progress[platform]='sync'
    with pytest.raises(ValueError):asyncio.run(e.dispatch(args))
    assert file.exists()
    e.progress.clear()
    if platform!='qqmusic':
        with pytest.raises(ValueError):asyncio.run(e.dispatch(args))
        assert file.exists() and log==[]
        return
    assert asyncio.run(e.dispatch(args))=={'signedOut':platform}
    assert not file.exists() and other.read_text()=='untouched'
    assert log==['stop',platform,'exit']

def test_queue_selection():
    e=engine.Engine.__new__(engine.Engine)
    c=e.cat=Catalog(':memory:')
    r=Fake('qqmusic',[track(1),track(2)])
    c.attach(r);c.refresh('qqmusic')
    queue=[];chosen=[]
    e.app=Box(playlist=Box(set_models=queue.extend,play_model=chosen.append))
    assert e.play({'keys':['qqmusic:1','qqmusic:2'],'index':1})=={'queued':2}
    assert len(queue)==2 and chosen[0].source=='qqmusic' and chosen[0].identifier=='2'

def test_new_likes_only(monkeypatch):
    class Likes(Fake):
        def directories(self):
            d=playlist(self.source,[],name='我喜欢',kind='likes')
            d.update(id='11',key=self.source+':11')
            return [d,playlist(self.source,[],name=str(engine.time.localtime().tm_year))]
        def read(self,x):return self.items if x['kind']=='likes' else []
    monkeypatch.setattr('catalog.time.sleep',lambda _:None)
    year=str(engine.time.localtime().tm_year)
    c=Catalog(':memory:');r=Likes('qqmusic',[track(1)])
    c.attach(r);c.refresh('qqmusic')
    assert c.arrivals(year)['changes']==[]
    r.items.append(track(2))
    c.refresh('qqmusic')
    result=c.arrivals(year)['changes']
    assert len(result)==1 and result[0]['track']['key']=='qqmusic:2'

def test_create_year_does_not_create_duplicates():
    c=Catalog(':memory:')
    for s in ('qqmusic','netease'):
        r=Fake(s,[]);c.attach(r);c.refresh(s)
    with pytest.raises(ValueError): c.create_year('2026','netease:2026')
    with pytest.raises(ValueError): c.create_year('2026','no')

def test_partial_blocks_commit():
    c=Catalog(':memory:');r=Fake('qqmusic',[track(1)])
    c.attach(r);c.refresh('qqmusic')
    token=c.edit('qqmusic:1','qqmusic:10','remove')['token']
    def short(x):
        x.update(partial=True)
        return r.items
    r.read=short
    with pytest.raises(ValueError):c.commit(token,[0])
    assert r.calls==[]

def test_idle_account_guard_is_offline():
    from library import account_id
    def must_not_fetch():
        raise AssertionError('unexpected profile request')
    v=Box(identifier='netease',has_current_user=lambda:True,get_current_user=must_not_fetch,_user=Box(identifier='1'))
    before=account_id(v)
    for _ in range(100):assert account_id(v)==before
    v._user=Box(identifier='2')
    assert account_id(v)!=before
