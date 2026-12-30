"""Bind a pre-existing NetEase snapshot to the matching personal QQ library. No provider calls."""
import json
from pathlib import Path
from library import Store

def freeze(store,receipt):
    ids={}
    for key,data in store.db.execute("select k,v from data where k like 'cloud:%'"):
        snapshot=json.loads(data)
        if not snapshot.get('lists'):continue
        s=snapshot['lists'][0]['source']
        if s not in ('netease','qqmusic') or snapshot['time']!=receipt['providers'].get(s,{}).get('at'):continue
        if s in ids:raise ValueError('同一时间有多个账号，未绑定')
        ids[s]=key
    if set(ids)!={'netease','qqmusic'}:raise ValueError('找不到当前账号的记录')
    key='history:'+ids['qqmusic']
    archived=store.get(key)
    ref={'key':ids['netease'],'at':receipt['providers']['netease']['at']}
    if archived and archived!=ref:raise ValueError('历史归属已存在')
    if not store.get('frozen:'+key):
        store.put('frozen:'+key,store.get(ref['key']))
    store.put(key,ref)
    return load(store,ids['qqmusic'].split(':',1)[1])

def load(store,owner):
    ref=store.get('history:cloud:'+owner)
    if not ref:return {}
    snap=store.get('frozen:history:cloud:'+owner)
    if not snap or snap['time']!=ref['at']:return {}
    if any(x['source']!='netease' for x in snap['lists']):return {}
    return snap
