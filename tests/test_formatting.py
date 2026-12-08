import pytest

from core.formatting import fmt, hours_to_hm


@pytest.mark.parametrize("value, expected", [
    (0.5, "0.500000"),
    (2.7e-8, "2.7e-08"),
    (0.0, "0.000000"),
    (None, "—"),
])
def test_fmt(value, expected):
    assert fmt(value) == expected


def test_hours_to_hm():
    assert hours_to_hm(13.920051) == "13 h 55 min"
