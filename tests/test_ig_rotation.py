"""scripts/ig_rotation.py: the day's Instagram list is the same every time for a given date."""
import base64
import datetime as dt
import json

import pytest

from conftest import ROOT, load_script, run


@pytest.fixture
def ig(tmp_path, monkeypatch):
    mod = load_script("ig_rotation")
    (tmp_path / "content").mkdir()
    handles = [f"shop{i:02d}" for i in range(12)]
    directory = [{"name": h, "instagram": "@" + h.upper()} for h in handles] + [{"name": "no ig"}]
    (tmp_path / "content/directory.json").write_text(json.dumps(directory))
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    return mod


CFG = {"flyer": ["@FlyerOne", "flyertwo"], "missed": ["shop05"], "frequent_posts_7d": 5, "daily_cap": 80,
       "skip": {"shop07": "21+ restricted profile (2026-11-29)"},
       "activity": {"shop01": {"posts_7d": 6, "checked": "2027-01-04"},           # frequent poster: daily
                    "shop02": {"posts_7d": 4, "checked": "2027-01-04"},           # under the bar of 5
                    "shop03": {"zero_streak": 2, "checked": "2026-12-20"}}}       # quiet, weekly check is due


def test_same_date_same_list(ig):
    day = dt.date(2027, 1, 5)
    first = ig.todays_list(day, json.loads(json.dumps(CFG)))
    for _ in range(3):
        assert ig.todays_list(day, json.loads(json.dumps(CFG))) == first


def test_list_order_and_tiers(ig):
    day = dt.date(2027, 1, 5)
    lst, group, n = ig.todays_list(day, CFG)
    assert n == 12 and group == day.toordinal() % 3
    rest = [h for i, h in enumerate(f"shop{i:02d}" for i in range(12)) if i % 3 == group]
    assert lst[:2] == ["flyerone", "flyertwo"]          # flyer accounts first, normalized
    assert lst[2] == "shop01"                           # then frequent posters
    assert lst[3] == "shop05"                           # then last run's missed accounts
    assert "shop07" not in lst                          # skip tier never listed
    assert "shop02" not in lst[:4]                      # 4 posts is under the frequent bar
    assert lst[-1] == "shop03"                          # weekly (quiet) account, due again, goes last
    expected = [h for h in rest if h not in ("shop01", "shop05", "shop07", "shop03")]
    assert [h for h in lst[4:-1]] == expected
    assert len(lst) == len(set(lst))


def test_three_days_cover_every_handle(ig):
    cfg = {"flyer": [], "activity": {}}
    seen = set()
    for k in range(3):
        seen |= set(ig.todays_list(dt.date(2027, 1, 5) + dt.timedelta(days=k), cfg)[0])
    assert seen == {f"shop{i:02d}" for i in range(12)}


def test_daily_cap(ig):
    cfg = {"flyer": [f"f{i}" for i in range(10)], "daily_cap": 4}
    assert len(ig.todays_list(dt.date(2027, 1, 5), cfg)[0]) == 4


def test_shortcode_date_round_trip(ig):
    ms = int(dt.datetime(2026, 11, 27, 18, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
    n = (ms - 1314220021721) << 23
    enc = base64.urlsafe_b64encode(n.to_bytes(9, "big")).decode()  # 12 chars; the first holds 6 zero bits
    assert enc[0] == "A"
    assert ig.shortcode_date(enc[1:]) == dt.date(2026, 11, 27)


def test_real_list_is_deterministic():
    """The command the daily run uses, on the real repo data (read only: printing the list writes nothing)."""
    before = (ROOT / "content/ig_rotation.json").read_bytes()
    a = run([ROOT / "scripts/ig_rotation.py", "2027-01-05"], cwd=ROOT)
    b = run([ROOT / "scripts/ig_rotation.py", "2027-01-05"], cwd=ROOT)
    assert a.returncode == 0, a.stderr
    assert a.stdout == b.stdout
    assert a.stdout.startswith("Instagram list for 2027-01-05")
    assert (ROOT / "content/ig_rotation.json").read_bytes() == before
