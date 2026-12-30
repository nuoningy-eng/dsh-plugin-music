import copy
from portrait import group


def by_name(xs):
    return {x["name"]: x for x in xs}


def pairs(x):
    return {(e["title"], e["artist"]) for e in x["examples"]}


def test_empty():
    assert group([], "style") == []
    assert group([], "mood") == []


def test_missing_empty():
    rows = [{"title":"A","artist":"X","tags":{}},
            {"title":"B","artist":"Y","tags":{"style":"","mood":"calm"}},
            {"title":"C","artist":"Z","tags":{"style":"rock","mood":""}},
            {"title":"D","artist":"W","tags":{"style":"rock"}}]
    s = by_name(group(rows, "style"))
    assert set(s) == {"rock"} and s["rock"]["count"] == 2
    assert pairs(s["rock"]) == {("C","Z"),("D","W")}
    m = by_name(group(rows, "mood"))
    assert set(m) == {"calm"} and m["calm"]["count"] == 1
    assert pairs(m["calm"]) == {("B","Y")}


def test_same_artist():
    rows = [{"title":"One","artist":"Same","tags":{"style":"pop"}},
            {"title":"Two","artist":"Same","tags":{"style":"pop"}},
            {"title":"Three","artist":"Other","tags":{"style":"pop"}}]
    r = group(rows, "style")
    assert len(r) == 1 and r[0]["count"] == 3
    assert pairs(r[0]) == {("One","Same"),("Two","Same"),("Three","Other")}


def test_sorting():
    rows = [{"title":f"a{i}","artist":"A","tags":{"style":"alpha"}} for i in range(3)]
    rows += [{"title":f"b{i}","artist":"B","tags":{"style":"beta"}} for i in range(2)]
    rows += [{"title":"c0","artist":"C","tags":{"style":"gamma"}}]
    r = group(rows, "style")
    assert [x["count"] for x in r] == [3,2,1]
    assert [x["name"] for x in r] == ["alpha","beta","gamma"]


def test_example_limit():
    rows = [{"title":f"T{i}","artist":f"Art{i}","tags":{"mood":"happy"}} for i in range(8)]
    r = group(rows, "mood")
    assert len(r) == 1 and r[0]["count"] == 8 and len(r[0]["examples"]) == 5
    assert pairs(r[0]) <= {(f"T{i}",f"Art{i}") for i in range(8)}


def test_axes_immutable():
    rows = [{"title":"S1","artist":"A","tags":{"style":"rock","mood":"calm"}},
            {"title":"S2","artist":"B","tags":{"style":"jazz","mood":"calm"}},
            {"title":"S3","artist":"C","tags":{"style":"rock","mood":"energetic"}}]
    old = copy.deepcopy(rows)
    s, m = by_name(group(rows,"style")), by_name(group(rows,"mood"))
    assert set(s) == {"rock","jazz"} and s["rock"]["count"] == 2 and s["jazz"]["count"] == 1
    assert set(m) == {"calm","energetic"} and m["calm"]["count"] == 2 and m["energetic"]["count"] == 1
    assert rows == old


def test_non_ascii():
    rows = [{"title":"示例曲目","artist":"测试艺人甲","tags":{"style":"流行","mood":"忧伤"}},
            {"title":"あいう","artist":"测试艺人乙","tags":{"style":"流行","mood":"开心"}}]
    s = by_name(group(rows, "style"))
    assert s["流行"]["count"] == 2
    assert pairs(s["流行"]) == {("示例曲目","测试艺人甲"),("あいう","测试艺人乙")}
    m = by_name(group(rows, "mood"))
    assert set(m) == {"忧伤","开心"}
