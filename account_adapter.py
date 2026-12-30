"""Normalize ambiguous QQ favorites metadata before the provider picks a list."""
from functools import wraps

def favorites_first(data):
    rows=data.get('mymusic') if isinstance(data,dict) else None
    if not isinstance(rows,list) or not rows:return data
    valid=[r for r in rows if isinstance(r,dict) and str(r.get('id','')).isascii()
           and str(r.get('id','')).isdigit() and int(r['id'])>0]
    candidates=[r for r in valid if r.get('title') in ('我喜欢','我喜欢的音乐')]
    if not candidates:candidates=[r for r in valid if str(r.get('type'))=='1' and not r.get('title')]
    if not candidates and len(rows)==len(valid)==1 and not {'type','title'}.intersection(valid[0]):
        candidates=valid
    if len(candidates)!=1:raise ValueError('未能唯一识别我喜欢歌单')
    first=candidates[0]
    return dict(data,mymusic=[first]+[row for row in rows if row is not first])

def install():
    from fuo_qqmusic.provider import API
    original=API.user_detail
    if getattr(original,'_music_adapter',False):return
    @wraps(original)
    def detail(*args,**kwargs):
        return favorites_first(original(*args,**kwargs))
    detail._music_adapter=True
    API.user_detail=detail
