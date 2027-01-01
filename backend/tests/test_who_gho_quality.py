import pytest

from etl.who_gho import parse_rows


def _row(**overrides):
    row = {
        "TimeDimType": "YEAR", "TimeDim": "2020", "NumericValue": "12.5",
        "SpatialDim": "USA", "Dim1": "SEX_BTSX", "Dim2": None, "Dim3": None,
        "Low": "10", "High": "15",
    }
    row.update(overrides)
    return row


def test_who_parser_keeps_valid_country_year_observation():
    rows = parse_rows([_row()], "reported")
    assert rows == [{
        "country_iso3": "USA", "year": 2020, "sex": "ALL", "age_group": "ALL",
        "value": 12.5, "low": 10.0, "high": 15.0, "data_quality": "reported",
    }]


@pytest.mark.parametrize("field,value", [
    ("TimeDim", "nan"), ("TimeDim", "inf"), ("TimeDim", "2020.5"),
    ("TimeDim", "1799"), ("TimeDim", "2101"), ("TimeDim", "not-a-year"),
    ("NumericValue", "nan"), ("NumericValue", "inf"), ("NumericValue", "-inf"),
    ("NumericValue", "not-a-number"), ("Low", "nan"), ("Low", "inf"),
    ("High", "nan"), ("High", "inf"), ("Low", "20"), ("High", "5"),
    ("SpatialDim", "US"), ("SpatialDim", "Atlantis"), ("SpatialDim", None),
    ("TimeDimType", "MONTH"),
])
def test_who_parser_rejects_malformed_observation_fields(field, value):
    assert parse_rows([_row(**{field: value})], "reported") == []


@pytest.mark.parametrize("sex", ["SEX_BTSX", "SEX_MLE", "SEX_FMLE"])
def test_who_parser_preserves_known_sex_strata(sex):
    rows = parse_rows([_row(Dim1=sex)], "estimated")
    assert len(rows) == 1
    assert rows[0]["sex"] == {"SEX_BTSX": "ALL", "SEX_MLE": "M", "SEX_FMLE": "F"}[sex]


def test_who_parser_skips_non_target_dimensions():
    assert parse_rows([_row(Dim1="SEX_UNKNOWN")], "reported") == []
    assert parse_rows([_row(Dim2="AGE_5_9")], "reported") == []
    assert parse_rows([_row(Dim3="URBAN")], "reported") == []
    assert parse_rows([_row(Dim2="AGE_5_9")], "reported", dim2="AGE_5_9")[0]["value"] == 12.5
