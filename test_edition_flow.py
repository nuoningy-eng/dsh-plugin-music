from types import SimpleNamespace as Box
from catalog import Catalog
from engine import Engine
import taste
import pytest

def setup_library():
    c=Catalog(':memory:')
    c.remote['qqmusic']=Box(owner='person',guard=lambda:None)
    for i in (1,2):
        row=dict(key=f'qqmusic:{i}',source='qqmusic',title='fixture',album='',artist='artist',id=str(i),duration=45)
        taste.record(c,'person',dict(created=i,title=f'group{i}',summary='fixture',tracks=[row]))
    return c

def test_local_votes_and_weekly_input():
    c=setup_library()
    assert taste.liked_themes(c,'person')==[]
    for _ in range(2):assert taste.vote_edition(c,1,True)['upvoted']
    assert taste.open_edition(c,1)['upvoted'] and not taste.open_edition(c,2)['upvoted']
    assert taste.liked_themes(c,'person')==[dict(title='group1',summary='fixture')]
    assert not c.history and not c.plans
    assert not taste.liked_themes(c,'other')
    with pytest.raises(ValueError):taste.vote_edition(c,3,True)
    with pytest.raises(ValueError):taste.vote_edition(c,1,'yes')
    assert not taste.vote_edition(c,1,False)['upvoted']
    assert not taste.liked_themes(c,'person')

def test_restore_older_mix_after_sync():
    c=setup_library()
    assert not c.tracks
    e=Engine.__new__(Engine)
    played=[]
    e.cat=c
    e.app=Box(playlist=Box(set_models=lambda songs:None,play_model=lambda t:played.append(t.identifier)))
    assert e.play(dict(keys=['qqmusic:1'],index=0,edition=1))['queued']==1
    assert e._queue_edition==1
    c.tracks.clear()
    assert e.play(dict(keys=['qqmusic:2'],index=0))['queued']==1
    assert e._queue_edition is None
    c.remote['qqmusic'].owner='other'
    c.tracks.clear()
    with pytest.raises(ValueError,match='曲目列表'):e.play(dict(keys=['qqmusic:1'],index=0,edition=1))
    assert played==['1','2']

def test_bad_cache_destination_keeps_memory(tmp_path):
    import diskbuffer
    path=tmp_path/'unavailable'
    path.write_text('fixture')
    player=Box(cache_on_disk=False)
    assert not diskbuffer.configure(player,path)
    assert not player.cache_on_disk
