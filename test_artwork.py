"""Mocked image transport. No external API or model charges."""
import base64, json
import artwork
from account_adapter import favorites_first
import pytest

def test_no_account_in_brief(monkeypatch):
    monkeypatch.setenv("DSH_MUSIC_IMAGE_URL","https://example.invalid/v1/images/generations")
    monkeypatch.setenv("DSH_MUSIC_IMAGE_MODEL","test")
    monkeypatch.setenv("DSH_MUSIC_IMAGE_KEY","fixture")
    class Response:
        status_code=200
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def iter_content(self,_):
            png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
            yield json.dumps({'data':[{'b64_json':png}]}).encode()
    def mock(url,**kw):
        assert kw['allow_redirects'] is False
        assert set(kw['json'])=={'prompt','n','model','size'}
        assert not any(x in kw['json']['prompt'] for x in ('private-title','fixture'))
        return Response()
    monkeypatch.setattr(artwork.requests,'post',mock)
    theme=artwork.scene(dict(title='private-title',scene='road',created=1))
    assert artwork.render(theme).startswith(bytes([255,216]))
    assert artwork.file_for('A',7)!=artwork.file_for('B',7)

def test_off_by_default(monkeypatch):
    monkeypatch.delenv('DSH_MUSIC_IMAGE_URL',raising=False)
    assert not artwork.service()
    monkeypatch.setenv('DSH_MUSIC_IMAGE_URL','http://example.invalid/v1/images')
    monkeypatch.setenv('DSH_MUSIC_IMAGE_MODEL','test')
    assert not artwork.service()
    assert artwork.scene(dict(created=13,scene='not allowed')) in artwork.SCENES

def test_favorites_first():
    original={'mymusic':[{'id':3,'title':'sample'},{'id':4,'title':'我喜欢'}]}
    assert favorites_first(original)['mymusic'][0]['id']==4
    assert original['mymusic'][0]['id']==3
    with pytest.raises(ValueError):favorites_first({'mymusic':[{'id':1,'title':'我喜欢'},{'id':2,'title':'我喜欢'}]})
