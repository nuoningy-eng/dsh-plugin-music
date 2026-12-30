import re
import unicodedata
from difflib import SequenceMatcher

_VER = [
    (re.compile(r'(?<![a-z])(?:翻唱|cover(?:ed)?)(?![a-z])'), 'cover'),
    (re.compile(r'(?<![a-z])(?:伴奏|纯音乐|instrumental|karaoke|ktv|inst)(?![a-z])'), 'instrumental'),
    (re.compile(r'(?<![a-z])(?:现场|live)(?![a-z])'), 'live'),
    (re.compile(r'(?<![a-z])(?:混音|remix|rmx|dj)(?![a-z])'), 'remix'),
    (re.compile(r'(?<![a-z])(?:重制|重置|remaster[a-z]*)(?![a-z])'), 'remaster'),
    (re.compile(r'(?<![a-z])(?:原版|original)(?![a-z])'), 'original'),
    (re.compile(r'(?<![a-z])(?:acoustic[a-z]*|unplugged)(?![a-z])'), 'acoustic'),
    (re.compile(r'(?<![a-z])(?:demo[a-z]*)(?![a-z])'), 'demo'),
    (re.compile(r'(?<![a-z])(?:sped\s+up|slowed|nightcore)(?![a-z])'), 'speed'),
    (re.compile(r'(?<![a-z])(?:extended)(?![a-z])'), 'extended'),
    (re.compile(r'(?<![a-z])(?:radio\s+edit|edit)(?![a-z])'), 'edit'),
]
_GEN = re.compile(r'(?<![a-z])(?:version|ver|mix)(?![a-z])')


def norm(text):
    if text is None:
        return ''
    s = unicodedata.normalize('NFKC', str(text)).casefold()
    return ' '.join(''.join(ch if ch.isalnum() else ' ' for ch in s).split())


def _ver(title):
    t = norm(title)
    flags = set()
    for rx, tag in _VER:
        if rx.search(t):
            flags.add(tag)
            t = rx.sub(' ', t)
    t = _GEN.sub(' ', t).replace('版本', ' ').replace('版', ' ')
    return ' '.join(t.split()), frozenset(flags)


def _s(x):
    return '' if x is None else str(x).strip()


def _code(x):
    s = unicodedata.normalize('NFKC', _s(x)).casefold()
    return ''.join(ch for ch in s if ch.isalnum())


def _dur(x):
    if x is None or x == '':
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def _sim(a, b):
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.9
    return SequenceMatcher(None, a, b).ratio()


def match(a, b):
    if not isinstance(a, dict) or not isinstance(b, dict):
        return 'no'
    sa, sb = norm(a.get('source')), norm(b.get('source'))
    ia, ib = _s(a.get('id')), _s(b.get('id'))
    if sa and ia and sa == sb and ia == ib:
        return 'exact'
    ba, va = _ver(a.get('title'))
    bb, vb = _ver(b.get('title'))
    aa, ab = norm(a.get('artist')), norm(b.get('artist'))
    da, db = _dur(a.get('duration')), _dur(b.get('duration'))
    isa, isb = _code(a.get('isrc')), _code(b.get('isrc'))
    same_isrc = bool(isa and isa == isb)
    conflict = va != vb
    artist_conflict = bool(aa and ab and aa != ab)
    title_exact = bool(ba and bb and ba == bb)
    similar = _sim(ba, bb) >= 0.78
    if conflict:
        return 'review' if same_isrc else 'no'
    if artist_conflict:
        return 'review' if same_isrc else 'no'
    dur_ok = da is not None and db is not None and abs(da - db) <= 2.0
    artist_ok = bool(aa and ab and aa == ab)
    title_ok = title_exact or (same_isrc and similar)
    if isa and isb and not same_isrc:
        return 'review' if title_exact else 'no'
    if artist_ok and dur_ok and title_ok:
        return 'exact'
    if same_isrc or similar or (title_exact and (not artist_ok or not dur_ok)):
        return 'review'
    return 'no'


def choose(a, candidates):
    exact = []
    saw_review = False
    for c in (candidates or ()):
        r = match(a, c)
        if r == 'exact':
            exact.append(c)
        elif r == 'review':
            saw_review = True
    if len(exact) == 1:
        return ('exact', exact[0])
    if len(exact) > 1:
        return ('review', None)
    if saw_review:
        return ('review', None)
    return ('no', None)


if __name__ == "__main__":
    assert norm("  Ａ，B!  ") == "a b"
    assert norm(None) == ""
    base = {"title": "晴天", "artist": "周杰伦", "duration": 269,
            "source": "s1", "id": "1", "album": "", "isrc": None}
    assert match(base, {**base, "source": "s2", "id": "2"}) == "exact"
    assert match(base, {**base, "title": "别曲", "source": "s1", "id": "1"}) == "exact"
    assert match(base, {**base, "artist": "别人", "source": "s2", "id": "2"}) == "no"
    assert match(base, {**base, "title": "晴天 (Live)", "source": "s2", "id": "2"}) == "no"
    assert match(base, {**base, "title": "晴天 (翻唱)", "source": "s2", "id": "2"}) == "no"
    assert match(base, {**base, "title": "晴天 (伴奏)", "source": "s2", "id": "2"}) == "no"
    assert match(base, {**base, "title": "晴天 (Remix)", "source": "s2", "id": "2"}) == "no"
    assert match(base, {**base, "duration": 273, "source": "s2", "id": "2"}) == "review"
    assert match(base, {**base, "duration": None, "source": "s2", "id": "2"}) == "review"
    assert match({**base, "isrc": "US-ABC-123"},
                 {**base, "source": "s2", "id": "2", "isrc": "USABC123"}) == "exact"
    assert match({**base, "isrc": "US-ABC-123"},
                 {**base, "title": "晴天 (Live)", "source": "s2", "id": "2",
                  "isrc": "USABC123"}) == "review"
    assert match({**base, "title": "晴天 (原版)"},
                 {**base, "title": "晴天 (重制版)", "source": "s2", "id": "2"}) == "no"
    c1 = {**base, "source": "s2", "id": "2"}
    c2 = {**base, "source": "s3", "id": "3"}
    assert choose(base, [c1]) == ("exact", c1)
    assert choose(base, [c1, c2]) == ("review", None)
    assert choose(base, [{**base, "duration": 280, "source": "s2", "id": "2"}]) == ("review", None)
    assert choose(base, []) == ("no", None)
    before = repr(base)
    choose(base, [c1])
    assert repr(base) == before
    print("ok")
