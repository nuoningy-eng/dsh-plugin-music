import datetime as dt
from rotation import schedule

BJ = dt.timezone(dt.timedelta(hours=8))

def ts(y, m, d, h=12):
    return int(dt.datetime(y, m, d, h, tzinfo=BJ).timestamp())

def mk(week, y, m, d):
    base = ts(y, m, d)
    return [{"week": week, "number": i, "created": base - (i - 1), "title": f"{week}-{i}"} for i in range(1, 6)]

def test_timezone_day_rollover():
    b = mk("2024-01-01", 2024, 1, 1)
    now = dt.datetime(2024, 1, 1, 16, 30, tzinfo=dt.timezone.utc)
    entries, today = schedule(b, now)
    assert [e["number"] for e in entries] == [1, 2, 3, 4, 5]
    assert today == b[1]["created"]

def test_cross_year():
    b = mk("2023-12-30", 2023, 12, 30)
    now = dt.datetime(2024, 1, 2, 12, tzinfo=BJ)
    entries, today = schedule(b, now)
    assert [e["planned"] for e in entries] == [
        "2023-12-30", "2023-12-31", "2024-01-01", "2024-01-02", "2024-01-03"
    ]
    assert today == b[3]["created"]

def test_two_batches_order_and_today():
    new = mk("2024-01-08", 2024, 1, 8)
    old = mk("2024-01-01", 2024, 1, 1)
    now = dt.datetime(2024, 1, 9, 12, tzinfo=BJ)
    entries, today = schedule(new + old, now)
    assert [e["week"] for e in entries[:5]] == ["2024-01-08"] * 5
    assert [e["week"] for e in entries[5:]] == ["2024-01-01"] * 5
    assert [e["number"] for e in entries] == [1, 2, 3, 4, 5, 1, 2, 3, 4, 5]
    assert [e["planned"] for e in entries[:5]] == [
        "2024-01-08", "2024-01-09", "2024-01-10", "2024-01-11", "2024-01-12"
    ]
    assert [e["planned"] for e in entries[5:]] == [
        "2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"
    ]
    assert today == new[1]["created"]

def test_legacy_group():
    old = [{"created": ts(2024, 3, 5, d), "title": f"old-{d}"} for d in (3, 1, 5, 2, 4)]
    now = dt.datetime(2024, 3, 5, 12, tzinfo=BJ)
    entries, today = schedule(old, now)
    assert [e["created"] for e in entries] == [ts(2024, 3, 5, d) for d in range(1, 6)]
    assert [e["planned"] for e in entries] == [
        "2024-03-05", "2024-03-06", "2024-03-07", "2024-03-08", "2024-03-09"
    ]
    assert today == ts(2024, 3, 5, 1)

def test_empty():
    now = dt.datetime(2024, 1, 1, 12, tzinfo=BJ)
    assert schedule([], now) == ([], None)

def test_input_not_mutated():
    series = mk("2024-01-01", 2024, 1, 1)
    before = [dict(x) for x in series]
    entries, _ = schedule(series, dt.datetime(2024, 1, 2, 12, tzinfo=BJ))
    assert series == before
    assert all("planned" not in x for x in series)
    assert all("planned" in e for e in entries)
    assert entries[0]["planned"] == "2024-01-01"
def test_cycle_and_late_publication():
    b=mk("2024-03-01",2024,3,2)
    for d in range(2,10):
        entries, selected=schedule(b,dt.datetime(2024,3,d,0,tzinfo=BJ))
        assert selected==b[(d-2)%5]['created']
        assert entries[0]['planned']=="2024-03-02"
