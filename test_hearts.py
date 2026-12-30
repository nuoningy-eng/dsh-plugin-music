"""All cloud effects here use in-memory fakes."""
import pytest
from types import SimpleNamespace as Box
from test_music import Fake,track,playlist
from catalog import Catalog,Remote

class Likes(Fake):
    def directories(self):return [playlist('qqmusic',[],'我喜欢','likes')]
    def set_heart(self,x,t,desired):
        self.calls.append((desired,t['key']))
        if self.behavior=='reject':return False
        if self.behavior=='delay':self.pending=[self.items[:],self.items[:]]
        if self.behavior=='unknown':raise TimeoutError()
        if desired:self.items.append(t)
        else:self.items.remove(t)
        if self.behavior=='lost':raise TimeoutError()
        return True
    def read(self,x):
        if self.pending:return self.pending.pop(0)
        return super().read(x)

@pytest.fixture
def library(monkeypatch):
    monkeypatch.setattr('catalog.time.sleep',lambda x:None)
    c=Catalog(':memory:')
    r=Likes('qqmusic',[track(1)])
    r.pending=[];r.behavior='normal'
    c.attach(r);c.refresh('qqmusic')
    c.tracks['qqmusic:2']=track(2)
    return c,r

def preview(c,remove=False):
    return c.edit('qqmusic:2','qqmusic:10','remove' if remove else 'add')['token']

@pytest.mark.parametrize('case',['normal','lost','delay'])
def test_cloud_membership_is_authoritative(library,case):
    c,r=library;r.behavior=case
    for remove in (False,True):
        token=preview(c,remove)
        assert not c.commit(token,[0])['uncertain']
        with pytest.raises(ValueError):c.commit(token,[0])
        assert ('qqmusic:2' in c.store.get('cloud:'+r.owner)['lists'][0]['tracks'])== (not remove)
    assert len(r.calls)==2

@pytest.mark.parametrize('case',['unknown','reject'])
def test_no_blind_retry_or_false_heart(library,case):
    c,r=library;r.behavior=case
    result=c.commit(preview(c),[0])
    assert result['done']==0 and result['uncertain']==(case=='unknown')
    assert len(r.calls)==1 and c.lists['qqmusic:10']['complete']
    assert 'qqmusic:2' not in c.lists['qqmusic:10']['tracks']

def test_already_changed_on_other_device(library):
    c,r=library;token=preview(c)
    r.items.append(track(2))
    assert c.commit(token,[0])['liked']
    assert r.calls==[]

def test_no_writes_after_concurrent_change(library):
    c,r=library;token=preview(c)
    r.items.append(track(3))
    with pytest.raises(ValueError):c.commit(token,[0])
    assert r.calls==[] and 'qqmusic:3' in c.lists['qqmusic:10']['tracks']

def test_use_favorite_interface_only():
    calls=[]
    p=Box(identifier='qqmusic',has_current_user=lambda:True,get_current_user=lambda:Box(identifier='synthetic'),
          _model_cache_get_or_fetch=lambda u,k:'10',
          current_user_fav_add_song=lambda t:calls.append(('like',t.identifier)) or True,
          current_user_fav_remove_song=lambda t:calls.append(('unlike',t.identifier)) or True)
    r=Remote(p);pl=playlist('qqmusic',[],'我喜欢','likes')
    assert r.write(pl,track(42),'add') and r.write(pl,track(42),'remove')
    assert calls==[('like','42'),('unlike','42')]
    with pytest.raises(ValueError):r.write(dict(pl,id='11'),track(42),'remove')
    assert len(calls)==2
