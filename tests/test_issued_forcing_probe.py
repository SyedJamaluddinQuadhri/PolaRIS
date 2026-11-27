import pytest

from scripts.probe_issued_forcing import get_messages


def test_wind_index_uses_both_correct_levels_and_inclusive_byte_ranges():
    lines = ["1:0:d=x:UGRD:80 m above ground:48 hour fcst:",
             "2:32:d=x:UGRD:10 m above ground:48 hour fcst:",
             "3:82:d=x:VGRD:10 m above ground:48 hour fcst:",
             "4:180:d=x:TMP:surface:48 hour fcst:"]
    index = "\n".join(lines)
    assert get_messages(index, 48) == {"UGRD": (32, 81), "VGRD": (82, 179)}
    with pytest.raises(ValueError, match="Both"):
        get_messages(index, 72)
    with pytest.raises(ValueError, match="Ambiguous"):
        get_messages(index + "\n5:200:d=x:VGRD:10 m above ground:48 hour fcst:\n6:300:d=x:TMP:surface:", 48)
