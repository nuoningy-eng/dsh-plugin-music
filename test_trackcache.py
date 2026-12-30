from trackcache import compact,TrackCache,connect_cache
from library import account_id
import sqlite3
from types import SimpleNamespace as Box

def sample(i):
    return dict(id=i,mid='mid',title='synthetic',album={'name':'sample','id':3,'mid':'test'},interval=30,
                singer=[{'id':34,'name':'sample'}],file={'media_mid':'a','size_flac':1,'secretField':'ignored'},mv={},url='do not save',account='test')

def test_only_metadata(tmp_path):
    c=TrackCache('A',tmp_path)
    assert c.enabled
    c.put([sample(1)])
    data=c.get(1)
    assert 'url' not in data and 'secretField' not in data['file'] and 'account' not in data
    assert 'test.jpg' in c.covers['1']
    assert not TrackCache('B',tmp_path).get(1)
    assert TrackCache('A',tmp_path).get(1)
    with sqlite3.connect(c.db) as db:db.execute('update tracks set stamp=1')
    assert not c.get(1)
    assert not compact(dict(sample(2),file={}))
    assert not compact(dict(sample(3),mid='http://unknown.invalid/'))

def test_metadata_on_demand_and_expiry(tmp_path,monkeypatch):
    import trackcache
    calls=[]
    def fetch(sid):calls.append(sid);return sample(sid)
    api=Box(song_detail=fetch)
    p=Box(api=api,identifier='qqmusic',has_current_user=lambda:True,_user=Box(identifier='A'))
    monkeypatch.setattr(trackcache,'TrackCache',lambda o:TrackCache(o,tmp_path))
    cache=connect_cache(p,account_id(p))
    assert api.song_detail(23)['title']=='synthetic'
    assert api.song_detail(23)['title']=='synthetic' and calls==[23]
    assert cache.hits==cache.misses==1
    p._user.identifier='B'
    assert api.song_detail(23) and calls==[23,23]

def test_bad_disk_does_not_break_music(tmp_path):
    blocked=tmp_path/'file'
    blocked.write_text('sample')
    c=TrackCache('user',blocked/'music')
    assert not c.enabled
    c.put([sample(3)])
    assert c.get(3) is None
