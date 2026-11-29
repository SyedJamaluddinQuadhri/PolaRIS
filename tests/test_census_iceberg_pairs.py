from datetime import UTC, datetime, timedelta

import pytest

from scripts.census_iceberg_pairs import disjoint, location, timing


def test_calendar_dates_cannot_verify_timed_forecasts():
    t = datetime(2020, 1, 1, tzinfo=UTC)
    target = t + timedelta(days=1)
    assert timing(True, None, None, None, 24) == (False, False)
    assert timing(True, t, target, None, 24) == (True, False)
    assert timing(True, t, target, t, 24) == (True, True)
    assert timing(True, t, target, target, 24) == (True, False)
    assert timing(False, t, target, t, 24) == (False, False)
    with pytest.raises(ValueError):
        timing(True, t.replace(tzinfo=None), target, t, 24)


def test_nonoverlap_and_geographic_scope():
    assert disjoint([("A",0,1),("A",1,2),("A",2,3),("B",0,1)]) == 3
    assert location(-55, -64) is not None
    assert location(170,-77) is None
    assert location(0,0) is None
