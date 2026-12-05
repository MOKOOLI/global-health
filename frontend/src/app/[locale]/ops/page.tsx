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
type Summary = {
  generated_at: string;
  database: string;
  counts: Record<string, number>;
  source_jobs: Job[];
  signals_for_review: Signal[];
  latest_etl: null | { job: string; status: string; started_at: string; finished_at: string | null; rows_written: number };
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
    source: "Feed",
    status: "Last attempt",
    freshness: "Ingestion freshness",
    cadence: "Expected interval (h)",
    observationDate: "Latest observation date",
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
    source: "فرایند دریافت",
    status: "آخرین تلاش",
    freshness: "تازگی دریافت",
    cadence: "فاصله مورد انتظار (ساعت)",
    observationDate: "آخرین تاریخ مشاهده داده",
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
    note: "ایمنی و تفسیر",
    methods: "روش‌شناسی",
  },
};

export default function OperationsPage() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const t = fa ? labels.fa : labels.en;
  const [data, setData] = useState<Summary | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    fetch(`/api/ops/summary?lang=${fa ? "fa" : "en"}`, { cache: "no-store" })
      .then(async (r) => {
        if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
        return (await r.json()) as Summary;
      })
      .then((v) => { if (active) setData(v); })
      .catch(() => { if (active) setError(t.error); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [fa, reload, t.error]);

  const date = (value: string | null) => value ? new Intl.DateTimeFormat(fa ? "fa-IR" : "en", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(new Date(value)) : "—";
  const number = (value: number | null | undefined) => value == null ? "—" : new Intl.NumberFormat(fa ? "fa-IR" : "en").format(value);
  const status = (value: string) => value === "ok" ? t.ok : value === "failed" ? t.failed : value === "disabled" ? t.disabled : value;
  const freshness = (value?: string) => value === "fresh" ? t.fresh : value === "stale" ? t.stale : value === "failed" ? t.failed : value === "never_succeeded" ? t.never : t.unclassified;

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
              <thead><tr><th scope="col">{t.source}</th><th scope="col">{t.status}</th><th scope="col">{t.freshness}</th><th scope="col">{t.lastSuccess}</th><th scope="col">{t.age}</th><th scope="col">{t.observationDate}</th><th scope="col">{t.cadence}</th><th scope="col">{t.rows}</th></tr></thead>
              <tbody>{data.source_jobs.map((job) => <tr key={job.job}>
                <th scope="row">{job.job}</th>
                <td><span className={`ops-pill ${job.last_status === "ok" ? "ops-pill-good" : job.last_status === "failed" ? "ops-pill-bad" : ""}`}>{status(job.last_status)}</span>{job.last_failure_message && <small className="ops-error">{job.last_failure_message}</small>}</td>
                <td><span className={`ops-pill ${job.freshness_state === "fresh" ? "ops-pill-good" : job.freshness_state === "stale" || job.freshness_state === "failed" ? "ops-pill-bad" : ""}`}>{freshness(job.freshness_state)}</span></td>
                <td>{date(job.last_ok)}</td><td>{job.latest_observation_date ?? "—"}</td><td>{job.age_hours == null ? "—" : number(job.age_hours)}</td><td>{number(job.expected_interval_hours)}</td><td>{number(job.last_ok_rows)}</td>
              </tr>)}</tbody>
            </table>
          </div>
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

        <section className="ops-note" aria-labelledby="ops-note-title">
          <h2 id="ops-note-title">{t.note}</h2><p>{data.safety_note}</p>
          <a href={`/${fa ? "fa" : "en"}/methodology`}>{t.methods}</a>
        </section>
      </>}
    </main>
  );
}
