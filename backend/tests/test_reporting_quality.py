from types import SimpleNamespace

import numpy as np

from app.surveillance import reporting_quality


def series(raw, *, smoothed=False):
    values = np.asarray(raw, dtype=float)
    return SimpleNamespace(raw=values, y=values, smoothed=smoothed)


def test_complete_weekly_reporting_is_adequate():
    result = reporting_quality(series([10, 11, 12, 9, 13, 14, 12, 15]), 7)
    assert result["band"] == "adequate"
    assert result["observed_weeks"] == 8
    assert result["completeness"] == 1.0
    assert result["latest_consecutive_missing_weeks"] == 0


def test_recent_reporting_gaps_are_visible_and_limited():
    result = reporting_quality(series([10, 11, np.nan, 9, 13, np.nan, np.nan, 15]), 7)
    assert result["band"] == "limited"
    assert result["observed_weeks"] == 5
    assert result["latest_consecutive_missing_weeks"] == 0


def test_latest_missing_weeks_are_counted():
    result = reporting_quality(series([10, 11, 12, 9, 13, 14, np.nan, np.nan]), 7)
    assert result["band"] == "limited"
    assert result["latest_consecutive_missing_weeks"] == 2


def test_batch_reported_series_is_not_penalized_as_weekly_missingness():
    result = reporting_quality(series([0, 0, 0, 50, 0, 0, 0, 60], smoothed=True), 7)
    assert result["band"] == "batch_reported"
    assert "Batch reporting detected" in result["note"]
    assert "گزارش‌دهی دسته‌ای" in result["note_fa"]


def test_short_history_is_not_mislabelled_as_adequate():
    result = reporting_quality(series([5, 6, 7]), 2)
    assert result["band"] == "insufficient_history"
