"use client";

import { useEffect, useState } from "react";
import { useLocale } from "@/lib/i18n";

type Job = {
  job: string;
  last_status: string;
  last_ok: string | null;
  last_ok_rows: number | null;
  last_failure: string | null;
  last_failure_message: string | null;
  age_hours: number | null;
  freshness_state?: string;
  expected_interval_hours?: number | null;
  feed_class?: string;
  latest_observation_date?: string | null;
  observation_age_days?: number | null;
  data_freshness_state?: string;
};
type Signal = {
  disease: string;
  slug: string;
  level: string;
  as_of: string;
  weeks_behind_today: number;
  countries_to_review: number;
  note: string;
};
type EtlMetrics = {
  fetched_rows?: number | null;
  parsed_rows?: number | null;
  rejected_rows?: number;
  inserted_rows?: number;
  updated_rows?: number;
  unchanged_rows?: number;
  duplicate_rows?: number;
  skipped_rows?: number;
  attempts?: number;
  duration_ms?: number;
  source_observed_at?: string | null;
  failure_category?: string | null;
};
type EtlRun = {
  id: number;
  job: string;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  rows_written: number;
  metrics: EtlMetrics;
};
type SurveillanceSource = {
  code: string; name: string; url: string | null; license: string | null; is_synthetic: boolean;
  source_quality_state: string; data_freshness_state: string; latest_observation_date: string | null;
  first_observation_date: string | null; observation_age_days: number | null;
  countries_count: number; diseases_count: number; series_count: number; observations: number;
  observed_weeks: number; expected_weeks: number; trailing_coverage: number;
  eligible_series: number; ineligible_series: number; exclusion_reasons: Record<string, number>;
  series_with_gaps: number; max_gap_weeks: number; last_attempt_status: string | null;
  last_attempt_at: string | null; last_success_at: string | null;
};
type ProviderContract = {
  name: string; kind: string; enabled: boolean; state: string; provider: string; format: string; scope: string;
  runtime_checks: string[]; known_limits: string[];
};
type ContractInventory = {
  contract_version: number; network_probes: boolean; database_access: boolean; clinical_validation: boolean;
  feeds: ProviderContract[]; summary: { total: number; enabled: number; disabled: number }; interpretation: string;
};
type Summary = {
  generated_at: string;
  database: string;
  counts: Record<string, number>;
  source_jobs: Job[];
  signals_for_review: Signal[];
  latest_etl: null | { job: string; status: string; started_at: string; finished_at: string | null; rows_written: number; metrics?: EtlMetrics };
  observation_freshness?: Record<string, number>;
  safety_note: string;
};

const labels = {
  en: {
    title: "Atlas operations & data reliability",
    lead: "A transparent view of source freshness, ingestion history and statistical signals awaiting human review.",
    refresh: "Refresh status",
    database: "Database",
    ready: "Ready",
    counts: ["Countries", "Diseases", "Indicators", "Observations", "Sources", "WHO notices"],
    feeds: "Data source freshness",
    sourceIntegrity: "Surveillance provider integrity",
    contracts: "Provider adapter contracts", contractVersion: "Contract version", contractConfigured: "Configured", contractDisabled: "Disabled", contractFormat: "Payload", contractScope: "Scope", contractChecks: "Runtime checks", contractLimits: "Known limits", contractOffline: "Offline inventory · no provider probes or database access",
    provenance: "Provenance",
    synthetic: "Synthetic",
    real: "Reported provider",
    qualityState: "Quality gate",
    coverage: "Trailing 26-week coverage",
    eligibleSeries: "Eligible series",
    ineligibleSeries: "Excluded series",
    gaps: "Series with gaps",
    maxGap: "Longest gap (weeks)",
    sourceFreshness: "Observation freshness",
    noObservations: "No observations",
    futureDated: "Future-dated",
    mixed: "Mixed quality",
    insufficient: "Insufficient",
    sourceEligible: "Eligible",
    syntheticSource: "Synthetic / demo",
    source: "Feed",
    status: "Last attempt",
    freshness: "Ingestion freshness",
    cadence: "Expected interval (h)",
    observationDate: "Latest observation date",
    dataFreshness: "Data freshness",
    dataAge: "Observation age (days)",
    recentRuns: "Recent ETL executions",
    fetched: "Fetched",
    parsed: "Parsed",
    inserted: "Inserted",
    updated: "Updated",
    unchanged: "Unchanged",
    rejected: "Rejected",
    duplicates: "Duplicates",
    skipped: "Skipped",
    attempts: "Attempts",
    duration: "Duration (ms)",
    sourceObserved: "Source observation date",
    noRuns: "No recent ETL executions.",
    failureCategory: "Failure category",
    fresh: "Fresh",
    stale: "Stale",
    never: "Never succeeded",
    unclassified: "Unclassified",
    lastSuccess: "Last successful run",
    age: "Age (hours)",
    rows: "Rows",
    signals: "Signals requiring review",
    noSignals: "No current signals are listed for review.",
    signalDisclaimer: "These are statistical screening signals, not official outbreak declarations, diagnoses or forecasts. Verify the source data and reporting context before interpretation.",
    latest: "Latest ETL run",
    generated: "Generated",
    noRun: "No ETL run has been recorded.",
    failed: "Failed",
    ok: "Successful",
    disabled: "Disabled",
    loading: "Loading operational status…",
    error: "Could not load operational status.",
    retry: "Try again",
    level: "Signal level",
    dataDate: "Data through",
    weeks: "Weeks behind today",
    countries: "Countries flagged",
    diseases: "Diseases",
    note: "Safety and interpretation",
    methods: "Methodology",
  },
  fa: {
    title: "مرکز عملیات و پایایی داده اطلس",
    lead: "نمای شفاف از تازگی منابع، تاریخچه ورود داده و سیگنال‌های آماری نیازمند بررسی انسانی.",
    refresh: "به‌روزرسانی وضعیت",
    database: "پایگاه داده",
    ready: "آماده",
    counts: ["کشورها", "بیماری‌ها", "شاخص‌ها", "مشاهدات", "منابع", "اطلاعیه‌های WHO"],
    feeds: "تازگی و وضعیت منابع داده",
    sourceIntegrity: "سلامت و اعتبار منابع پایش",
    contracts: "قراردادهای فنی اتصال‌دهنده‌های داده", contractVersion: "نسخه قرارداد", contractConfigured: "پیکربندی‌شده", contractDisabled: "غیرفعال", contractFormat: "قالب داده", contractScope: "دامنه داده", contractChecks: "بررسی‌های زمان اجرا", contractLimits: "محدودیت‌های شناخته‌شده", contractOffline: "فهرست آفلاین · بدون درخواست به منابع یا اتصال به پایگاه داده",
    provenance: "ماهیت منبع",
    synthetic: "آزمایشی",
    real: "منبع گزارش‌دهنده",
    qualityState: "وضعیت فیلتر کیفیت",
    coverage: "پوشش ۲۶ هفته اخیر",
    eligibleSeries: "سری واجد شرایط",
    ineligibleSeries: "سری حذف‌شده",
    gaps: "سری دارای شکاف",
    maxGap: "طولانی‌ترین شکاف (هفته)",
    sourceFreshness: "تازگی مشاهدات",
    noObservations: "بدون مشاهده",
    futureDated: "دارای تاریخ آینده",
    mixed: "کیفیت ترکیبی",
    insufficient: "ناکافی",
    sourceEligible: "واجد شرایط",
    syntheticSource: "آزمایشی / مصنوعی",
    source: "فرایند دریافت",
    status: "آخرین تلاش",
    freshness: "تازگی دریافت",
    cadence: "فاصله مورد انتظار (ساعت)",
    observationDate: "آخرین تاریخ مشاهده داده",
    dataFreshness: "تازگی خود داده",
    dataAge: "سن داده (روز)",
    recentRuns: "اجراهای اخیر ETL",
    fetched: "دریافت‌شده",
    parsed: "پردازش‌شده",
    inserted: "درج‌شده",
    updated: "به‌روزرسانی‌شده",
    unchanged: "بدون تغییر",
    rejected: "ردشده",
    duplicates: "تکراری",
    skipped: "نادیده‌گرفته‌شده",
    attempts: "تلاش",
    duration: "مدت (میلی‌ثانیه)",
    sourceObserved: "تاریخ مشاهده در منبع",
    noRuns: "اجرای اخیر ETL ثبت نشده است.",
    failureCategory: "دسته خطا",
    fresh: "به‌روز",
    stale: "قدیمی",
    never: "بدون اجرای موفق",
    unclassified: "طبقه‌بندی‌نشده",
    lastSuccess: "آخرین اجرای موفق",
    age: "فاصله (ساعت)",
    rows: "تعداد ردیف",
    signals: "سیگنال‌های نیازمند بررسی",
    noSignals: "در حال حاضر سیگنالی برای بررسی ثبت نشده است.",
    signalDisclaimer: "این موارد صرفاً سیگنال غربالگری آماری هستند؛ نه اعلام رسمی شیوع، نه تشخیص و نه پیش‌بینی. پیش از تفسیر، منبع داده و زمینه گزارش‌دهی را بررسی کنید.",
    latest: "آخرین اجرای ETL",
    generated: "زمان تولید گزارش",
    noRun: "هنوز اجرای ETL ثبت نشده است.",
    failed: "ناموفق",
    ok: "موفق",
    disabled: "غیرفعال",
    loading: "در حال دریافت وضعیت سامانه…",
    error: "دریافت وضعیت عملیات ناموفق بود.",
    retry: "تلاش دوباره",
    level: "سطح سیگنال",
    dataDate: "آخرین تاریخ داده",
    weeks: "فاصله از امروز (هفته)",
    countries: "کشورهای علامت‌گذاری‌شده",
    diseases: "بیماری‌ها",
    note: "ایمنی و تفسیر",
    methods: "روش‌شناسی",
  },
};

export default function OperationsPage() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const t = fa ? labels.fa : labels.en;
  const [data, setData] = useState<Summary | null>(null);
  const [runs, setRuns] = useState<EtlRun[]>([]);
  const [surveillanceSources, setSurveillanceSources] = useState<SurveillanceSource[]>([]);
  const [contractInventory, setContractInventory] = useState<ContractInventory | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    Promise.all([
      fetch(`/api/ops/summary?lang=${fa ? "fa" : "en"}`, { cache: "no-store" }),
      fetch("/api/ops/etl-runs?limit=20", { cache: "no-store" }),
      fetch("/api/ops/surveillance-sources", { cache: "no-store" }),
      fetch("/api/ops/provider-contracts", { cache: "no-store" }),
    ])
      .then(async ([summaryResponse, runsResponse, sourcesResponse, contractsResponse]) => {
        if (!summaryResponse.ok || !runsResponse.ok || !sourcesResponse.ok || !contractsResponse.ok) throw new Error("Operations data unavailable");
        return Promise.all([
          summaryResponse.json() as Promise<Summary>,
          runsResponse.json() as Promise<{ runs: EtlRun[] }>,
          sourcesResponse.json() as Promise<{ sources: SurveillanceSource[] }>,
          contractsResponse.json() as Promise<ContractInventory>,
        ]);
      })
      .then(([summary, history, sourceHealth, contracts]) => {
        if (active) { setData(summary); setRuns(history.runs); setSurveillanceSources(sourceHealth.sources); setContractInventory(contracts); }
      })
      .catch(() => { if (active) setError(t.error); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [fa, reload, t.error]);

  const date = (value: string | null) => value ? new Intl.DateTimeFormat(fa ? "fa-IR" : "en", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(new Date(value)) : "—";
  const number = (value: number | null | undefined) => value == null ? "—" : new Intl.NumberFormat(fa ? "fa-IR" : "en").format(value);
  const status = (value: string) => value === "ok" ? t.ok : value === "failed" ? t.failed : value === "disabled" ? t.disabled : value;
  const freshness = (value?: string) => value === "fresh" ? t.fresh : value === "stale" ? t.stale : value === "failed" ? t.failed : value === "never_succeeded" ? t.never : value === "no_observations" ? t.noObservations : value === "future_dated" ? t.futureDated : t.unclassified;
  const qualityState = (value: string) => value === "eligible" ? t.sourceEligible : value === "synthetic" ? t.syntheticSource : value === "mixed" ? t.mixed : value === "no_observations" ? t.noObservations : t.insufficient;

  return (
    <main className="page shell atlas-ops" aria-labelledby="ops-title">
      <div className="ops-hero">
        <div>
          <p className="eyebrow">GLOBAL HEALTH ATLAS · OPERATIONS</p>
          <h1 id="ops-title">{t.title}</h1>
          <p>{t.lead}</p>
        </div>
        <button className="btn" type="button" onClick={() => setReload((x) => x + 1)} disabled={loading}>{t.refresh}</button>
      </div>

      {loading && <p role="status" aria-live="polite">{t.loading}</p>}
      {error && <div className="notice" role="alert">{error} <button type="button" className="ops-inline-button" onClick={() => setReload((x) => x + 1)}>{t.retry}</button></div>}

      {data && <>
        <section className="ops-status-grid" aria-label={t.database}>
          <article className="ops-status-card">
            <span>{t.database}</span>
            <strong className={data.database === "ready" ? "ops-good" : "ops-bad"}>{data.database === "ready" ? t.ready : data.database}</strong>
          </article>
          {t.counts.map((label, i) => {
            const key = ["countries", "diseases", "indicators", "observations", "sources", "outbreak_notices"][i];
            return <article className="ops-status-card" key={key}><span>{label}</span><strong>{number(data.counts[key])}</strong></article>;
          })}
        </section>

        <section className="ops-section" aria-labelledby="ops-feeds">
          <div className="ops-section-heading"><h2 id="ops-feeds">{t.feeds}</h2><span>{t.generated}: {date(data.generated_at)}</span></div>
          <div className="ops-table-wrap">
            <table className="ops-table">
              <thead><tr><th scope="col">{t.source}</th><th scope="col">{t.status}</th><th scope="col">{t.freshness}</th><th scope="col">{t.dataFreshness}</th><th scope="col">{t.lastSuccess}</th><th scope="col">{t.age}</th><th scope="col">{t.observationDate}</th><th scope="col">{t.dataAge}</th><th scope="col">{t.cadence}</th><th scope="col">{t.rows}</th></tr></thead>
              <tbody>{data.source_jobs.map((job) => <tr key={job.job}>
                <th scope="row">{job.job}</th>
                <td><span className={`ops-pill ${job.last_status === "ok" ? "ops-pill-good" : job.last_status === "failed" ? "ops-pill-bad" : ""}`}>{status(job.last_status)}</span>{job.last_failure_message && <small className="ops-error">{job.last_failure_message}</small>}</td>
                <td><span className={`ops-pill ${job.freshness_state === "fresh" ? "ops-pill-good" : job.freshness_state === "stale" || job.freshness_state === "failed" ? "ops-pill-bad" : ""}`}>{freshness(job.freshness_state)}</span></td>
                <td><span className={`ops-pill ${job.data_freshness_state === "fresh" ? "ops-pill-good" : job.data_freshness_state === "stale" || job.data_freshness_state === "future_dated" ? "ops-pill-bad" : ""}`}>{freshness(job.data_freshness_state)}</span></td><td>{date(job.last_ok)}</td><td>{job.age_hours == null ? "—" : number(job.age_hours)}</td><td>{job.latest_observation_date ?? "—"}</td><td>{number(job.observation_age_days)}</td><td>{number(job.expected_interval_hours)}</td><td>{number(job.last_ok_rows)}</td>
              </tr>)}</tbody>
            </table>
          </div>
        </section>

        {contractInventory && <section className="ops-section" aria-labelledby="ops-contracts">
          <div className="ops-section-heading"><h2 id="ops-contracts">{t.contracts}</h2><span>{t.contractVersion} {number(contractInventory.contract_version)} · {number(contractInventory.summary.enabled)} / {number(contractInventory.summary.total)}</span></div>
          <p className="ops-disclaimer">{t.contractOffline}</p>
          <div className="ops-signal-grid">{contractInventory.feeds.map((feed) => <article className="ops-signal-card" key={feed.name}>
            <div className="ops-signal-top"><strong>{feed.name}</strong><span className={`ops-pill ${feed.enabled ? "ops-pill-good" : ""}`}>{feed.enabled ? t.contractConfigured : t.contractDisabled}</span></div>
            <p><strong>{feed.provider}</strong></p>
            <dl><div><dt>{t.contractFormat}</dt><dd>{feed.format}</dd></div><div><dt>{t.contractScope}</dt><dd>{feed.scope}</dd></div></dl>
            <details><summary>{t.contractChecks} ({number(feed.runtime_checks.length)})</summary><ul>{feed.runtime_checks.map((item, index) => <li key={index}>{item}</li>)}</ul></details>
            <details><summary>{t.contractLimits} ({number(feed.known_limits.length)})</summary><ul>{feed.known_limits.map((item, index) => <li key={index}>{item}</li>)}</ul></details>
          </article>)}</div>
          <p className="ops-muted">{contractInventory.interpretation}</p>
        </section>}
        <section className="ops-section" aria-labelledby="ops-source-integrity">
          <div className="ops-section-heading"><h2 id="ops-source-integrity">{t.sourceIntegrity}</h2><span>{number(surveillanceSources.length)}</span></div>
          {surveillanceSources.length === 0 ? <p>{t.noObservations}</p> : <div className="ops-table-wrap">
            <table className="ops-table">
              <thead><tr>
                <th scope="col">{t.source}</th><th scope="col">{t.provenance}</th><th scope="col">{t.qualityState}</th>
                <th scope="col">{t.sourceFreshness}</th><th scope="col">{t.coverage}</th><th scope="col">{t.eligibleSeries}</th>
                <th scope="col">{t.ineligibleSeries}</th><th scope="col">{t.countries}</th><th scope="col">{t.diseases}</th>
                <th scope="col">{t.gaps}</th><th scope="col">{t.maxGap}</th><th scope="col">{t.observationDate}</th><th scope="col">{t.dataAge}</th>
              </tr></thead>
              <tbody>{surveillanceSources.map((source) => <tr key={source.code}>
                <th scope="row">{source.url ? <a href={source.url} target="_blank" rel="noreferrer">{source.name}</a> : source.name}<small className="ops-muted">{source.code}{source.license ? ` · ${source.license}` : ""}</small></th>
                <td>{source.is_synthetic ? t.synthetic : t.real}</td>
                <td><span className={`ops-pill ${source.source_quality_state === "eligible" ? "ops-pill-good" : "ops-pill-bad"}`}>{qualityState(source.source_quality_state)}</span></td>
                <td><span className={`ops-pill ${source.data_freshness_state === "fresh" ? "ops-pill-good" : "ops-pill-bad"}`}>{freshness(source.data_freshness_state)}</span></td>
                <td>{number(source.trailing_coverage * 100)}%</td>
                <td>{number(source.eligible_series)} / {number(source.series_count)}</td>
                <td>{number(source.ineligible_series)}</td>
                <td>{number(source.countries_count)}</td><td>{number(source.diseases_count)}</td>
                <td>{number(source.series_with_gaps)}</td><td>{number(source.max_gap_weeks)}</td>
                <td>{source.latest_observation_date ?? "—"}</td><td>{number(source.observation_age_days)}</td>
              </tr>)}</tbody>
            </table>
          </div>}
        </section>

        <section className="ops-section" aria-labelledby="ops-signals">
          <div className="ops-section-heading"><h2 id="ops-signals">{t.signals}</h2><span>{number(data.signals_for_review.length)}</span></div>
          <p className="ops-disclaimer">{t.signalDisclaimer}</p>
          {data.signals_for_review.length === 0 ? <p>{t.noSignals}</p> : <div className="ops-signal-grid">{data.signals_for_review.map((signal) => <article className="ops-signal-card" key={signal.slug}>
            <div className="ops-signal-top"><strong>{signal.disease}</strong><span className="ops-pill">{signal.level.replaceAll("_", " ")}</span></div>
            <dl><div><dt>{t.dataDate}</dt><dd>{signal.as_of}</dd></div><div><dt>{t.weeks}</dt><dd>{number(signal.weeks_behind_today)}</dd></div><div><dt>{t.countries}</dt><dd>{number(signal.countries_to_review)}</dd></div></dl>
            <a href={`/${fa ? "fa" : "en"}/surveillance`}>{fa ? "مشاهده پایش" : "Open surveillance"}</a>
          </article>)}</div>}
        </section>

        <section className="ops-section" aria-labelledby="ops-latest">
          <h2 id="ops-latest">{t.latest}</h2>
          {data.latest_etl ? <p><strong>{data.latest_etl.job}</strong> · {status(data.latest_etl.status)} · {date(data.latest_etl.finished_at)} · {number(data.latest_etl.rows_written)} {t.rows}</p> : <p>{t.noRun}</p>}
        </section>

        <section className="ops-section" aria-labelledby="ops-history">
          <div className="ops-section-heading"><h2 id="ops-history">{t.recentRuns}</h2><span>{number(runs.length)}</span></div>
          {runs.length === 0 ? <p>{t.noRuns}</p> : <div className="ops-table-wrap">
            <table className="ops-table">
              <thead><tr>
                <th scope="col">{t.source}</th><th scope="col">{t.status}</th><th scope="col">{t.fetched}</th><th scope="col">{t.parsed}</th>
                <th scope="col">{t.inserted}</th><th scope="col">{t.updated}</th><th scope="col">{t.unchanged}</th>
                <th scope="col">{t.rejected}</th><th scope="col">{t.duplicates}</th><th scope="col">{t.skipped}</th><th scope="col">{t.attempts}</th><th scope="col">{t.duration}</th>
                <th scope="col">{t.sourceObserved}</th><th scope="col">{t.failureCategory}</th>
              </tr></thead>
              <tbody>{runs.map((run) => <tr key={run.id}>
                <th scope="row">{run.job}</th>
                <td><span className={`ops-pill ${run.status === "ok" ? "ops-pill-good" : run.status === "failed" ? "ops-pill-bad" : ""}`}>{status(run.status)}</span></td>
                <td>{number(run.metrics.fetched_rows)}</td><td>{number(run.metrics.parsed_rows)}</td><td>{number(run.metrics.inserted_rows)}</td>
                <td>{number(run.metrics.updated_rows)}</td><td>{number(run.metrics.unchanged_rows)}</td>
                <td>{number(run.metrics.rejected_rows)}</td><td>{number(run.metrics.duplicate_rows)}</td><td>{number(run.metrics.skipped_rows)}</td><td>{number(run.metrics.attempts)}</td>
                <td>{number(run.metrics.duration_ms)}</td><td>{run.metrics.source_observed_at ?? "—"}</td>
                <td>{run.metrics.failure_category ?? "—"}</td>
              </tr>)}</tbody>
            </table>
          </div>}
        </section>

        <section className="ops-note" aria-labelledby="ops-note-title">
          <h2 id="ops-note-title">{t.note}</h2><p>{data.safety_note}</p>
          <a href={`/${fa ? "fa" : "en"}/methodology`}>{t.methods}</a>
        </section>
      </>}
    </main>
  );
}
