import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/concordance.db"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Country, Disease, Indicator, Observation, Source  # noqa: E402
from etl.reference import seed_all  # noqa: E402


@pytest.fixture(scope="module")
def client():
    init_db()
    with SessionLocal() as db:
        seed_all(db, with_world_bank=False)
    with TestClient(app) as test_client:
        yield test_client


def test_concordance_candidates_require_matching_strata_and_exclude_synthetic(client):
    with SessionLocal() as db:
        country = db.scalar(select(Country).where(Country.iso3 == "DEU"))
        disease = db.scalar(select(Disease).where(Disease.slug == "tuberculosis"))
        sources = [
            Source(code="concordance-a", name="Concordance A", is_synthetic=False),
            Source(code="concordance-b", name="Concordance B", is_synthetic=False),
            Source(code="concordance-demo", name="Concordance demo", is_synthetic=True),
        ]
        db.add_all(sources)
        db.flush()
        indicators = [
            Indicator(
                code=f"concordance-indicator-{index}", source_id=source.id,
                disease_id=disease.id, measure="incidence", unit="per_100k",
                name_en=f"Concordance indicator {index}", age_standardized=False,
            )
            for index, source in enumerate(sources)
        ]
        db.add_all(indicators)
        db.flush()
        # A provider may publish multiple indicators with matching strata.
        # The API must retain both rather than silently selecting one row.
        second_a = Indicator(
            code="concordance-indicator-a2", source_id=sources[0].id,
            disease_id=disease.id, measure="incidence", unit="per_100k",
            name_en="Concordance indicator A2", age_standardized=False,
        )
        db.add(second_a)
        db.flush()
        for indicator, value in zip(indicators, (12.0, 15.0, 999.0)):
            db.add(Observation(
                country_iso3=country.iso3, indicator_id=indicator.id,
                year=2099, sex="ALL", age_group="ALL", value=value,
                data_quality="estimated",
            ))
        db.add(Observation(
            country_iso3=country.iso3, indicator_id=second_a.id,
            year=2099, sex="ALL", age_group="ALL", value=13.0,
            data_quality="estimated",
        ))
        db.commit()

    response = client.get("/api/concordance/candidates", params={"country": "DEU"})
    assert response.status_code == 200
    body = response.json()
    match = next(
        item for item in body["candidates"]
        if item["disease"]["slug"] == "tuberculosis"
        and item["stratum"]["year"] == 2099
    )
    assert match["source_count"] == 2
    assert {item["source_code"] for item in match["sources"]} == {
        "concordance-a", "concordance-b"
    }
    assert len(match["sources"]) == 3
    assert {item["indicator_code"] for item in match["sources"]} >= {
        "concordance-indicator-0", "concordance-indicator-1", "concordance-indicator-a2"
    }
    assert match["requires_curator_confirmation"] is True
    assert "do not prove identical" in body["interpretation"]


def test_concordance_candidates_validate_scan_limit(client):
    assert client.get("/api/concordance/candidates", params={"limit": 99}).status_code == 422
    assert client.get("/api/concordance/candidates", params={"country": "DE"}).status_code == 422
