"""Database schema.

Design notes (important for a clinical-facing tool):
* Every observation carries its `data_quality`: reported (counted by a national
  surveillance system), estimated (modelled by WHO/UN from partial data) or
  modeled (full statistical model, e.g. GBD). Clinicians must never mistake a
  modelled number for a count.
* `Observation` is unique per (country, indicator, year, sex, age_group) so
  re-running an ETL job is idempotent.
* Diseases are anchored on ICD-10 so different sources (WHO, GBD, national
  systems) can be joined on the same disease.
"""
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Country(Base):
    __tablename__ = "country"

    iso3: Mapped[str] = mapped_column(String(3), primary_key=True)
    iso2: Mapped[str | None] = mapped_column(String(2))
    iso_numeric: Mapped[str | None] = mapped_column(String(3), index=True)
    name_en: Mapped[str] = mapped_column(String(120))
    name_fa: Mapped[str | None] = mapped_column(String(120))
    region: Mapped[str | None] = mapped_column(String(80), index=True)  # World Bank region
    who_region: Mapped[str | None] = mapped_column(String(8), index=True)  # AFRO/AMRO/EMRO/EURO/SEARO/WPRO
    income_group: Mapped[str | None] = mapped_column(String(60))
    population: Mapped[int | None] = mapped_column(BigInteger)
    population_year: Mapped[int | None] = mapped_column(Integer)


class Disease(Base):
    __tablename__ = "disease"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name_en: Mapped[str] = mapped_column(String(160))
    name_fa: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(40), index=True)
    icd10: Mapped[str | None] = mapped_column(String(120))
    icd11: Mapped[str | None] = mapped_column(String(120))
    gbd_causes: Mapped[str | None] = mapped_column(Text)  # '|' separated GBD cause names
    notifiable: Mapped[bool] = mapped_column(Boolean, default=False)
    description_en: Mapped[str | None] = mapped_column(Text)
    description_fa: Mapped[str | None] = mapped_column(Text)

    indicators: Mapped[list["Indicator"]] = relationship(back_populates="disease")


class Source(Base):
    __tablename__ = "source"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    url: Mapped[str | None] = mapped_column(String(300))
    license: Mapped[str | None] = mapped_column(String(200))
    citation: Mapped[str | None] = mapped_column(Text)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class SourceSchedule(Base):
    """Optional, curator-defined publication cadence for a source."""
    __tablename__ = "source_schedule"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("source.id"), unique=True, index=True)
    cadence_days: Mapped[int] = mapped_column(Integer)
    grace_days: Mapped[int] = mapped_column(Integer, default=14)
    cadence_label: Mapped[str] = mapped_column(String(40), default="custom")
    reference_url: Mapped[str | None] = mapped_column(String(500))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    source: Mapped[Source] = relationship()


class Indicator(Base):
    __tablename__ = "indicator"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    disease_id: Mapped[int | None] = mapped_column(ForeignKey("disease.id"), index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("source.id"))
    measure: Mapped[str] = mapped_column(String(30), index=True)
    unit: Mapped[str] = mapped_column(String(30))  # per_100k | per_1000 | count | percent | years
    name_en: Mapped[str] = mapped_column(String(300))
    name_fa: Mapped[str | None] = mapped_column(String(300))
    external_code: Mapped[str | None] = mapped_column(String(80))  # e.g. WHO GHO code
    external_name: Mapped[str | None] = mapped_column(String(400))  # official name at source
    higher_is_worse: Mapped[bool] = mapped_column(Boolean, default=True)
    age_standardized: Mapped[bool] = mapped_column(Boolean, default=False)

    disease: Mapped[Disease | None] = relationship(back_populates="indicators")
    source: Mapped[Source] = relationship()


class Observation(Base):
    __tablename__ = "observation"
    __table_args__ = (
        UniqueConstraint(
            "country_iso3", "indicator_id", "year", "sex", "age_group", name="uq_observation"
        ),
        Index("ix_obs_indicator_year", "indicator_id", "year"),
        Index("ix_obs_country_indicator", "country_iso3", "indicator_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    country_iso3: Mapped[str] = mapped_column(ForeignKey("country.iso3"))
    indicator_id: Mapped[int] = mapped_column(ForeignKey("indicator.id"))
    year: Mapped[int] = mapped_column(Integer)
    sex: Mapped[str] = mapped_column(String(8), default="ALL")  # ALL | M | F
    age_group: Mapped[str] = mapped_column(String(24), default="ALL")
    value: Mapped[float] = mapped_column(Float)
    low: Mapped[float | None] = mapped_column(Float)
    high: Mapped[float | None] = mapped_column(Float)
    data_quality: Mapped[str] = mapped_column(String(12), default="estimated")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OutbreakAlert(Base):
    __tablename__ = "outbreak_alert"
    __table_args__ = (UniqueConstraint("url", name="uq_alert_url"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(400))
    url: Mapped[str] = mapped_column(String(500))
    source: Mapped[str] = mapped_column(String(60))
    published_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    country_iso3: Mapped[str | None] = mapped_column(ForeignKey("country.iso3"), index=True)
    disease_id: Mapped[int | None] = mapped_column(ForeignKey("disease.id"), index=True)
    summary: Mapped[str | None] = mapped_column(Text)


class EtlRun(Base):
    __tablename__ = "etl_run"

    id: Mapped[int] = mapped_column(primary_key=True)
    job: Mapped[str] = mapped_column(String(60))
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    rows_written: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="running")
    message: Mapped[str | None] = mapped_column(Text)


class SurveillanceSeries(Base):
    """One weekly time series: (disease, country, source, metric).

    Annual burden estimates live in `Observation`; sub-annual surveillance counts
    (reported cases per week) live here and feed the early-warning engine.
    """

    __tablename__ = "surveillance_series"
    __table_args__ = (
        UniqueConstraint("disease_id", "country_iso3", "source_id", "metric", name="uq_surv_series"),
        Index("ix_surv_disease", "disease_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    disease_id: Mapped[int] = mapped_column(ForeignKey("disease.id"))
    country_iso3: Mapped[str] = mapped_column(ForeignKey("country.iso3"))
    source_id: Mapped[int] = mapped_column(ForeignKey("source.id"))
    metric: Mapped[str] = mapped_column(String(30), default="new_cases")  # new_cases | new_deaths | ili_pct
    unit: Mapped[str] = mapped_column(String(20), default="count")  # count | percent
    note: Mapped[str | None] = mapped_column(String(300))  # e.g. "confirmed cases only"

    disease: Mapped[Disease] = relationship()
    source: Mapped[Source] = relationship()


class SurveillanceWeekly(Base):
    __tablename__ = "surveillance_weekly"
    __table_args__ = (
        UniqueConstraint("series_id", "week_start", name="uq_surv_week"),
        Index("ix_surv_week_series", "series_id", "week_start"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    series_id: Mapped[int] = mapped_column(ForeignKey("surveillance_series.id"))
    week_start: Mapped[date] = mapped_column(Date)  # first day of the reporting week
    value: Mapped[float] = mapped_column(Float)



class SurveillanceSourceSnapshot(Base):
    """Point-in-time operational metadata captured after a surveillance ETL load."""

    __tablename__ = "surveillance_source_snapshot"
    __table_args__ = (
        Index("ix_source_snapshot_lookup", "disease_id", "source_id", "captured_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    disease_id: Mapped[int] = mapped_column(ForeignKey("disease.id"), index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("source.id"), index=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    country_count: Mapped[int] = mapped_column(Integer, default=0)
    observed_points: Mapped[int] = mapped_column(Integer, default=0)
    expected_points: Mapped[int] = mapped_column(Integer, default=0)
    latest_observation: Mapped[date | None] = mapped_column(Date)
    completeness: Mapped[float | None] = mapped_column(Float)
    metadata_fingerprint: Mapped[str] = mapped_column(String(64))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class SourceAlertAudit(Base):
    """Append-only lifecycle audit for operational source alerts."""
    __tablename__ = "source_alert_audit"
    __table_args__ = (
        Index("ix_source_alert_audit_lookup", "alert_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[str] = mapped_column(String(64), index=True)
    disease_slug: Mapped[str] = mapped_column(String(80), index=True)
    source_code: Mapped[str] = mapped_column(String(80), index=True)
    alert_code: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(16))
    actor: Mapped[str] = mapped_column(String(120), default="admin")
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class ApiKey(Base):
    """API keys are stored only as SHA-256 hashes; the plain key is shown once at creation."""
    __tablename__ = "api_key"

    id: Mapped[int] = mapped_column(primary_key=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    prefix: Mapped[str] = mapped_column(String(12))      # first chars, to identify a key in listings
    owner: Mapped[str] = mapped_column(String(200))      # e-mail or organisation
    tier: Mapped[str] = mapped_column(String(16), default="free")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime)


class ApiUsageDaily(Base):
    """Daily request counters keyed by a one-way API-key hash; never stores secrets."""
    __tablename__ = "api_usage_daily"
    __table_args__ = (
        UniqueConstraint("key_hash", "usage_date", name="uq_api_usage_key_day"),
        Index("ix_api_usage_date", "usage_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    key_hash: Mapped[str] = mapped_column(String(64), index=True)
    usage_date: Mapped[date] = mapped_column(Date)
    request_count: Mapped[int] = mapped_column(Integer, default=0)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)


class ApiAccessRequest(Base):
    """Research API access applications; no API secret is stored in this workflow."""
    __tablename__ = "api_access_request"
    __table_args__ = (
        Index("ix_api_access_status_created", "status", "created_at"),
        Index("ix_api_access_email_created", "email", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), index=True)
    institution: Mapped[str] = mapped_column(String(180))
    research_area: Mapped[str] = mapped_column(String(120))
    purpose: Mapped[str] = mapped_column(Text)
    expected_volume: Mapped[str] = mapped_column(String(40), default="unknown")
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    admin_note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)


class ResilienceEvent(Base):
    """Auditable status transitions and explicitly simulated exercises."""
    __tablename__ = "resilience_event"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    component: Mapped[str] = mapped_column(String(80), index=True)
    status: Mapped[str] = mapped_column(String(24), index=True)
    summary: Mapped[str] = mapped_column(String(500))
    details_json: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class ApiPerformanceDaily(Base):
    """Privacy-preserving daily API latency aggregates; stores route templates, never URLs or payloads."""
    __tablename__ = "api_performance_daily"
    __table_args__ = (
        UniqueConstraint("route", "method", "usage_date", name="uq_api_performance_route_day"),
        Index("ix_api_performance_date", "usage_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    route: Mapped[str] = mapped_column(String(180))
    method: Mapped[str] = mapped_column(String(8))
    usage_date: Mapped[date] = mapped_column(Date)
    request_count: Mapped[int] = mapped_column(Integer, default=0)
    server_error_count: Mapped[int] = mapped_column(Integer, default=0)
    total_latency_ms: Mapped[float] = mapped_column(Float, default=0)
    max_latency_ms: Mapped[float] = mapped_column(Float, default=0)
    le_100_ms: Mapped[int] = mapped_column(Integer, default=0)
    le_300_ms: Mapped[int] = mapped_column(Integer, default=0)
    le_1000_ms: Mapped[int] = mapped_column(Integer, default=0)
    gt_1000_ms: Mapped[int] = mapped_column(Integer, default=0)
