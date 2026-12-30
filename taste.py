"""Rebuild an account-local profile from QQ, the linked archive and personal feedback."""
from collections import Counter
from catalog import Catalog
from archive import load
from radio import decorate,hearts
from radio import signature
import json,os,time
from pathlib import Path

def profile(c,archive):
    groups={}
    for prefix,lists,tracks in [('QQ',c.lists.values(),c.tracks),('历史',archive.get('lists',[]),archive.get('tracks',{}))]:
        for pl in lists:
            if pl['kind'] not in ('likes','own'):continue
            label=prefix+('红心' if pl['kind']=='likes' else pl['name'])
            rows=[tracks[k] for k in pl['tracks'] if k in tracks]
            artists=Counter(t['artist'] for t in rows if t['artist'])
            groups[label]={'total':len(rows),'artists':artists.most_common(12),'examples':[(t['artist'],t['title']) for t in rows[:8]]}
    events={k:sum(h.get(k,0) for h in c.history.values()) for k in ['heard','finish','skip']}
    return dict(groups=groups,events=events,updated=int(time.time()))


def known_signatures(c,archive):
    known={signature(t) for t in archive.get('tracks',{}).values()}
    for pl in c.lists.values():
        if pl['kind']!='daily':
            known.update(signature(c.tracks[k]) for k in pl['tracks'] if k in c.tracks)
    known.update(tuple(h['signature']) for h in c.history.values() if h.get('signature'))
    return known

def save_edition(c,owner,archive,title,summary,insights,picks):
    # Picks are selected by the personal agent, never generated from an unverified track ID.
    if not 1<=len(picks)<=30:raise ValueError('曲目数量无效')
    liked=hearts(c)
    known=known_signatures(c,archive)
    rows=[];seen=set()
    for t,kind,reason in picks:
        k=t['key'];sig=signature(t)
        if t['source']!='qqmusic' or k!='qqmusic:'+str(t['id']) or not all(sig) or sig in seen:raise ValueError('曲目重复或来源不符')
        if kind not in ('heart','fresh') or (kind=='heart')!=(k in liked):raise ValueError('红心状态已变化')
        if kind=='fresh' and (k in c.history or sig in known):raise ValueError('新发现已在历史中')
        if c.history.get(k,{}).get('rating')==-1:raise ValueError('已减少推荐')
        seen.add(sig)
        rows.append(dict(t,bucket=kind,reason=reason))
    data=dict(title=title,summary=summary,insights=insights,tracks=rows,created=int(time.time()))
    snap=profile(c,archive)
    c.store.put('profile:'+owner,snap)
    record(c,owner,data)
    return data

def editions(c,owner):
    index=c.store.get('editions:'+owner,[])
    if not index:
        old=c.store.get('edition:'+owner)
        if old:return [dict(title=old['title'],created=old['created'])]
    return index

def record(c,owner,data):
    index=editions(c,owner)
    old=c.store.get('edition:'+owner)
    if old:
        if data['created']<=old['created']:raise ValueError('已有相同或更新的期次')
        c.store.put('past:'+owner+':'+str(old['created']),old)
    c.store.put('edition:'+owner,data)
    c.store.put('editions:'+owner,[dict(title=data['title'],created=data['created'])]+index)
    c.store.put('edition-at:'+owner,data['created'])

def vote_edition(c,stamp,liked):
    remote=c.remote.get('qqmusic')
    if not remote:raise ValueError('请先连接 QQ 音乐')
    remote.guard()
    owner=remote.owner
    if type(stamp) is not int or type(liked) is not bool or not any(
            ep['created']==stamp for ep in editions(c,owner)):
        raise ValueError('未找到这期私选')
    key='edition-votes:'+owner
    votes=set(c.store.get(key,[]))
    if liked:votes.add(stamp)
    else:votes.discard(stamp)
    c.store.put(key,sorted(votes))
    return dict(created=stamp,upvoted=liked)

def liked_themes(c,owner):
    votes=set(c.store.get('edition-votes:'+owner,[]))
    result=[]
    for i,ep in enumerate(editions(c,owner)):
        if ep['created'] not in votes:continue
        key='past:'+owner+':'+str(ep['created']) if i else 'edition:'+owner
        data=c.store.get(key,{})
        if data.get('created')!=ep['created']:continue
        result.append(dict(title=data['title'][:70],summary=data.get('summary','')[:180]))
        if len(result)==8:break
    return result

def restore_keys(c,keys,preferred=None):
    remote=c.remote.get('qqmusic')
    if not remote:return
    missing=set(keys)-c.tracks.keys()
    if not missing:return
    remote.guard()
    owner=remote.owner
    index=editions(c,owner)
    for ep in sorted(index,key=lambda ep:ep['created']!=preferred):
        stamp=ep['created']
        key='edition:'+owner if stamp==index[0]['created'] else 'past:'+owner+':'+str(stamp)
        for t in c.store.get(key,{}).get('tracks',[]):
            if t['key'] in missing and t['source']=='qqmusic':
                c.tracks.setdefault(t['key'],t)
                missing.discard(t['key'])
        if not missing:break

def open_edition(c,stamp=None):
    remote=c.remote.get('qqmusic')
    if not remote:return {}
    data=c.store.get('edition:'+remote.owner,{})
    if stamp and data and str(stamp)!=str(data['created']):
        data=c.store.get('past:'+remote.owner+':'+str(int(stamp)),{})
    if not data:return {}
    rows=[]
    for t in data['tracks']:
        k=t['key']
        if c.history.get(k,{}).get('rating')==-1:continue
        c.tracks.setdefault(k,t)
        rows.append(t)
    return dict(data,tracks=decorate(c,rows),upvoted=data['created'] in c.store.get('edition-votes:'+remote.owner,[]))
