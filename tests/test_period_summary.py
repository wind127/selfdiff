import pytest
from selfdiff.comparison import compare_periods
from selfdiff.errors import AppError


def test_period_summary_preserves_order_and_accounts_for_offset(monkeypatch):
    monkeypatch.setattr("selfdiff.comparison.create_run", lambda repo, scope, kind: scope)
    a = dict(start="2026-04-03T09:30:00+08:00", end="2026-04-03T10:30:00+08:00")
    b = dict(start="2026-04-03T00:00:00Z", end="2026-04-03T01:00:00Z")
    assert compare_periods(None, {}, a, b, "")["period_summary"] == {
        "a_seconds": 3600, "b_seconds": 3600, "gap_seconds": 1800, "earlier": "B"}
    for invalid in (None, dict(start=False, end=1)):
        with pytest.raises(AppError):
            compare_periods(None, {}, invalid, b, "")
