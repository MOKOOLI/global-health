from etl.annual_csv import parse_annual_rows


def test_annual_csv_metrics_distinguish_fetched_parsed_rejected_and_filtered_rows():
    payload = """iso2,year,value,low,high,sex,scope
US,2020,10,8,12,both,global
US,not-a-year,10,8,12,both,global
US,2021,-1,0,2,both,global
XX,2022,4,3,5,both,global
US,2023,5,4,6,unknown,global
US,2024,5,4,6,both,national
"""
    metrics = {}
    rows, unmatched = parse_annual_rows(
        payload, country_col="iso3", year_col="year", value_col="value",
        low_col="low", high_col="high", sex_col="sex",
        filters={"scope": "global"}, country_kind="iso2", lookup={"US": "USA"}, metrics=metrics,
    )
    assert len(rows) == 1
    assert unmatched == ["ZZZ"]
    assert metrics == {
        "fetched_rows": 6, "parsed_rows": 1, "rejected_rows": 4, "skipped_rows": 1,
    }


def test_annual_csv_metrics_count_unmatched_iso2_and_reject_bad_intervals():
    payload = """code,year,value,low,high
US,2020,10,8,12
US,2021,10,12,14
XX,2022,2,1,3
"""
    metrics = {}
    rows, unmatched = parse_annual_rows(
        payload, country_col="code", year_col="year", value_col="value",
        low_col="low", high_col="high", country_kind="iso2",
        lookup={"US": "USA"}, metrics=metrics,
    )
    assert len(rows) == 1
    assert unmatched == ["XX"]
    assert metrics == {"fetched_rows": 3, "parsed_rows": 1, "rejected_rows": 2, "skipped_rows": 0}
