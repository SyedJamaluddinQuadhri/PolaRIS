import json

import pytest

from scripts.match_environment import OUT, clean_sic, run, vector


@pytest.mark.parametrize("qa", [1,2,3,4,8,16,32,64,255])
def test_filtered_zero_is_unavailable(qa):
    assert clean_sic(0,qa,0,True) is None


def test_valid_zero_land_and_missing_vector():
    assert clean_sic(0,0,0,True) == 0
    assert clean_sic(0,0,1,True) is None
    assert clean_sic(0,0,0,False) is None
    assert vector(0,float("nan"),("m/s","m/s")) is None
    with pytest.raises(ValueError):
        vector(1,2,("knots","m/s"))


def test_replay(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        raise AssertionError("network access during replay")
    monkeypatch.setattr("scripts.acquire_c1.urlopen",offline)
    counts = run(tmp_path)
    assert counts["pairs"] == 96 and counts["exact_retrospective"] == counts["strict"] == 0
    for name in ("counts","manifest","coverage","cases"):
        assert (tmp_path/(name+".json")).read_bytes() == (OUT/(name+".json")).read_bytes()
    assert len(json.loads((tmp_path/"coverage.json").read_text())) == 80


def test_duplicate_origin_target_rejected(monkeypatch, tmp_path):
    pair = {"berg":"A23A","start":"2023-08-01","end":"2023-08-04"}
    monkeypatch.setattr("scripts.match_environment.selection",lambda: ([pair,pair],{}))
    with pytest.raises(ValueError,match="Duplicate"):
        run(tmp_path)
