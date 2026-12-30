import pytest, copy
from catalog import Catalog, song_row,brief
from library import *
from matching import match,choose
def track(i=1,s='qqmusic',title=None,artist='A',duration=200):
    return dict(id=str(i),key=s+':'+str(i),title=title or 'Song'+str(i),artist=artist,album='',duration=duration,source=s)
def playlist(s,items,name='2026',kind='own'):
    return dict(key=s+':10',name=name,id='10',year=year_of(name),kind=kind,source=s,complete=True,tracks=[x['key'] for x in items])
class Fake:
    def __init__(self,s,items):
        self.owner='owner-'+s;self.source=s;self.items=items;self.calls=[];self.fail=False;self.bad=False
    def guard(self):pass
    def directories(self):return [playlist(self.source,[])]
    def read(self,x):
        if self.bad:raise ValueError('broken')
        return self.items[:]
    def search(self,q):
        title=q.rsplit(' ',1)[0];return [track(8,self.source,title)]
    def write(self,x,t,action):
        self.calls.append((action,t['key']))
        if self.fail:raise TimeoutError()
        if action=='add':self.items.append(t)
        else:self.items.remove(t)
        return True
@pytest.fixture()
def pair():
    c=Catalog(':memory:')
    for s,items in [('qqmusic',[track(1),track(2)]),('netease',[track(1,'netease'),track(3,'netease')])]:
        c.attach(Fake(s,items));c.refresh(s)
    return c
def test_incoming_and_outgoing(pair):
    p=pair.pair('2026')
    assert len(p['changes'])==2 and all(x['op']=='add' for x in p['changes'])
    assert not any(r.calls for r in pair.remote.values())
    assert pair.commit(p['token'],[0,1])['done']==2
    assert not pair.pair('2026')['changes']
    pair.remote['qqmusic'].items.pop(0)
    pair.refresh('qqmusic')
    p=pair.pair('2026')
    assert len(p['changes'])==1 and p['changes'][0]['op']=='remove'
    assert pair.commit(p['token'],[0])['done']==1
    assert len(pair.remote['netease'].items)==2
def test_duplicate_and_stale(pair):
    p=pair.pair('2026')
    pair.remote['qqmusic'].items.reverse()
    with pytest.raises(ValueError):pair.commit(p['token'],[0])
    with pytest.raises(ValueError):pair.commit(p['token'],[0])
    assert not any(r.calls for r in pair.remote.values())
def test_failed_result_no_retry(pair):
    p=pair.edit('qqmusic:1','qqmusic:10','remove')
    r=pair.remote['qqmusic'];r.fail=True
    assert pair.commit(p['token'],[0])['uncertain']
    with pytest.raises(ValueError):pair.commit(p['token'],[0])
    assert len(r.calls)==1 and not pair.lists['qqmusic:10']['complete']
def test_snapshot_preserved(pair):
    pair.remote['qqmusic'].bad=True;pair.refresh('qqmusic')
    assert len(pair.lists['qqmusic:10']['tracks'])==2
    with pytest.raises(ValueError):pair.pair('2026')
def test_incoming_changes(pair):
    r=pair.remote['qqmusic'];r.items.append(track(5));pair.refresh('qqmusic')
    assert 'qqmusic:5' in pair.lists['qqmusic:10']['tracks']
    pair.lists['qqmusic:10']['kind']='fav'
    with pytest.raises(ValueError):pair.edit('qqmusic:1','qqmusic:10','remove')
def test_wrong_account(pair):
    p=pair.pair('2026')
    pair.remote['qqmusic'].owner='someone_else'
    with pytest.raises(ValueError):pair.commit(p['token'],[0])
def test_different_years(pair):
    pair.lists['qqmusic:10']['year']='2025'
    with pytest.raises(ValueError):pair.pair('2026')
    assert not year_of('2025 Live') and not year_of('2025-2026') and year_of('2025')=='2025'
def test_personal(pair):
    assert len(pair.suggestions('2026'))==3
    pair.feedback('qqmusic:1','less')
    assert len(pair.suggestions('daily'))==2
    assert len(pair.suggestions('daily','netease'))==1
    pair.feedback('qqmusic:1','reset')
    assert len(pair.suggestions('daily'))==3
    pair.detach('qqmusic')
    assert all(t['source']=='netease' for t in pair.suggestions())
def test_ambiguous():
    assert choose(track(),[track(1,'netease'),track(2,'netease','Song1')])==('review',None)
    assert match(track(),track(1,'netease',duration=217))!='exact'
    assert match(track(),track(1,'netease',artist='B'))!='exact'
    assert match({**track(),'isrc':'A'},{**track(1,'netease'),'isrc':'B'})!='exact'
@pytest.mark.parametrize('v',['Live','Cover','Remix','现场版','翻唱','伴奏','Acoustic','重制版'])
def test_versions(v):
    assert match(track(),track(1,'netease','Song1 ('+v+')'))!='exact'
def test_taste_persistence(tmp_path):
    path=tmp_path/'test.db'
    a=Store(path);a.play('user','q:1','finish');b=Store(path)
    assert b.get('taste:user')['q:1']['finish']==1 and b.get('taste:other') is None

def test_search_batches_do_not_starve_later_titles(pair):
    left=pair.remote['qqmusic'];right=pair.remote['netease']
    left.items=[track(i) for i in range(13)]
    right.items=[]
    seen=[]
    right.search=lambda q:(seen.append(q) or [])
    for s in pair.remote:pair.refresh(s)
    assert pair.pair('2026')['pending']==5 and len(seen)==8
    assert pair.pair('2026')['pending']==0 and len(set(seen))==13

def test_renamed_playlist_rejected(pair):
    plan=pair.edit('qqmusic:1','qqmusic:10','remove')
    remote=pair.remote['qqmusic']
    remote.directories=lambda:[playlist('qqmusic',[],name='renamed')]
    with pytest.raises(ValueError):pair.commit(plan['token'],[0])
    assert not remote.calls

def test_confirmed_link_is_immediately_bidirectional(pair):
    p=pair.pair('2026')
    pair.commit(p['token'],[0,1])
    created=next(x for x in pair.remote['netease'].items if x['id']=='8')
    pair.remote['netease'].items.remove(created)
    pair.refresh('netease')
    next_plan=pair.pair('2026')
    assert [(x['op'],x['source']) for x in next_plan['changes']]==[('remove','qqmusic')]
