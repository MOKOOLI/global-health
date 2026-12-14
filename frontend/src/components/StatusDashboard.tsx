"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { useLocale } from "@/lib/i18n";

type Check = { status: string };
type PerformanceResponse = {
  period_days: number;
  totals: { requests: number; server_errors: number; error_rate_percent: number; average_latency_ms: number };
  endpoints: { method: string; route: string; requests: number; average_latency_ms: number; max_latency_ms: number; error_rate_percent: number; p95_latency_bucket_ms: string }[];
};
type FreshnessResponse = {
  checked_at: string;
  summary: { indicators: number; fresh: number; aging: number; stale: number; unknown: number; on_schedule: number; overdue: number; late: number; unconfigured: number };
  indicators: { source_code: string; source_name: string; indicator_code: string; indicator_name: string; last_retrieved_at: string | null; retrieval_age_days: number | null; retrieval_status: "fresh" | "aging" | "stale" | "unknown"; cadence: { label: string | null; expected_interval_days: number | null; grace_days: number; status: "on_schedule" | "overdue" | "late" | "unconfigured"; reference_url: string | null }; latest_data_year: number; observation_count: number }[];
  methodology: string;
};
type QualityResponse = {
  checked_at: string;
  scope: { non_synthetic_observations: number; scanned_observations: number; scan_limit: number; truncated: boolean };
  summary: { issues_by_type: Record<string, number>; total_flagged: number; issue_examples_returned: number; examples_capped_at: number };
  issues: { observation_id: number; country_iso3: string; indicator_code: string; year: number; source_code: string; type: string; detail: string }[];
  methodology: string;
  limitations: string;
};
type StatusResponse = {
  service: string;
  status: "operational" | "degraded";
  version: string;
  checked_at: string;
  uptime_seconds: number;
  checks: { api: Check; database: Check; data_catalogue: Check };
  data: { countries: number | null; diseases: number | null; indicators: number | null; observations: number | null };
  scope_note: string;
};

function duration(seconds: number, fa: boolean) {
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return fa
    ? `${days} روز · ${hours} ساعت · ${minutes} دقیقه`
    : `${days}d · ${hours}h · ${minutes}m`;
}

export default function StatusDashboard() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [data, setData] = useState<StatusResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [checkedAt, setCheckedAt] = useState<Date | null>(null);
  const [performance, setPerformance] = useState<PerformanceResponse | null>(null);
  const [freshness, setFreshness] = useState<FreshnessResponse | null>(null);
  const [quality, setQuality] = useState<QualityResponse | null>(null);
  const lastQualityCheck = useRef(0);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const result = await api<StatusResponse>("/status");
      setData(result);
      try { setPerformance(await api<PerformanceResponse>("/metrics/performance?days=7")); }
      catch { setPerformance(null); }
      try { setFreshness(await api<FreshnessResponse>("/data-freshness")); }
      catch { setFreshness(null); }
      if (Date.now() - lastQualityCheck.current >= 10 * 60 * 1000) {
        try {
          setQuality(await api<QualityResponse>("/data-quality", { limit: 10000 }));
          lastQualityCheck.current = Date.now();
        } catch { /* Keep the last successful quality snapshot; retry on the next refresh. */ }
      }
      setCheckedAt(new Date());
    } catch (e) {
      setError(e instanceof Error ? e.message : (fa ? "دریافت وضعیت سرویس ناموفق بود." : "Could not retrieve service status."));
    } finally {
      setLoading(false);
    }
  }, [fa]);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => { void refresh(); }, 60000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const checkLabels = fa
    ? { api: "سرویس API", database: "اتصال پایگاه داده", data_catalogue: "کاتالوگ داده" }
    : { api: "API process", database: "Database connection", data_catalogue: "Data catalogue" };
  const stateLabel = (state: string) => {
    if (state === "operational") return fa ? "عملیاتی" : "Operational";
    if (state === "no_data") return fa ? "بدون داده" : "No data loaded";
    if (state === "unavailable") return fa ? "در دسترس نیست" : "Unavailable";
    return state;
  };

  return <main className="shell page status-page">
    <p className="eyebrow">GLOBAL HEALTH ATLAS · SERVICE TRANSPARENCY</p>
    <div className="row-between status-heading">
      <div>
        <h1>{fa ? "وضعیت سرویس API" : "API service status"}</h1>
        <p className="muted">{fa ? "وضعیت عملیاتی API و اتصال پایگاه داده، به‌صورت شفاف و قابل بررسی." : "Live operational checks for the API process and its database connection."}</p>
      </div>
      <button className="btn-quiet" type="button" onClick={() => void refresh()} disabled={loading}>
        {loading ? (fa ? "در حال بررسی…" : "Checking…") : (fa ? "بررسی دوباره" : "Refresh status")}
      </button>
    </div>

    {error && <div className="warn-box" role="alert">{fa ? "وضعیت فعلاً قابل دریافت نیست: " : "Status could not be retrieved: "}{error}</div>}
    {loading && !data && <p role="status">{fa ? "در حال اتصال به سرویس…" : "Connecting to the service…"}</p>}

    {data && <>
      <section className={`status-overview ${data.status === "operational" ? "is-operational" : "is-degraded"}`}>
        <span className="status-dot" aria-hidden="true" />
        <div>
          <strong>{data.status === "operational" ? (fa ? "همه بررسی‌های پایه موفق‌اند" : "Core services operational") : (fa ? "اختلال یا محدودیت شناسایی شد" : "Service degradation detected")}</strong>
          <p>{fa ? "آخرین بررسی" : "Last check"}: <time dateTime={data.checked_at}>{new Date(data.checked_at).toLocaleString(fa ? "fa-IR" : "en-GB")}</time></p>
        </div>
      </section>

      <section className="status-check-grid" aria-label={fa ? "بررسی اجزای سرویس" : "Service component checks"}>
        {(Object.entries(data.checks) as [keyof StatusResponse["checks"], Check][]).map(([key, check]) =>
          <article className="status-check-card" key={key}>
            <span className={`status-check-indicator state-${check.status}`} />
            <div><small>{checkLabels[key]}</small><strong>{stateLabel(check.status)}</strong></div>
          </article>
        )}
      </section>

      <section className="status-data-card">
        <h2>{fa ? "نمای کلی داده‌های بارگذاری‌شده" : "Loaded data overview"}</h2>
        <p className="muted small">{fa ? "این اعداد شمارنده‌های پایگاه داده فعلی هستند، نه شاخص کیفیت علمی یا پوشش کامل منابع." : "These are current database row counts, not a scientific quality score or a claim of complete source coverage."}</p>
        <div className="status-metrics">
          <div><small>{fa ? "کشورها" : "Countries"}</small><strong>{data.data.countries?.toLocaleString(fa ? "fa-IR" : "en-US") ?? "—"}</strong></div>
          <div><small>{fa ? "بیماری‌ها" : "Diseases"}</small><strong>{data.data.diseases?.toLocaleString(fa ? "fa-IR" : "en-US") ?? "—"}</strong></div>
          <div><small>{fa ? "شاخص‌ها" : "Indicators"}</small><strong>{data.data.indicators?.toLocaleString(fa ? "fa-IR" : "en-US") ?? "—"}</strong></div>
          <div><small>{fa ? "مشاهدات" : "Observations"}</small><strong>{data.data.observations?.toLocaleString(fa ? "fa-IR" : "en-US") ?? "—"}</strong></div>
        </div>
      </section>

      <section className="status-runtime">
        <div><small>{fa ? "زمان فعالیت این پردازه" : "Process uptime"}</small><strong>{duration(data.uptime_seconds, fa)}</strong></div>
        <div><small>{fa ? "نسخه API" : "API version"}</small><strong>{data.version}</strong></div>
        <div><small>{fa ? "آخرین بررسی در مرورگر" : "Browser checked"}</small><strong>{checkedAt ? checkedAt.toLocaleTimeString(fa ? "fa-IR" : "en-GB") : "—"}</strong></div>
      </section>
      <section className="status-data-card status-performance-card">
        <h2>{fa ? "عملکرد API · هفت روز اخیر" : "API performance · last 7 days"}</h2>
        <p className="muted small">{fa ? "تجمیع زمان پاسخ و خطاهای سرور؛ بدون ثبت IP، پارامترهای درخواست یا محتوای کاربران." : "Aggregated latency and server errors; no IP addresses, query parameters or user payloads are stored."}</p>
        {performance ? <>
          <div className="status-metrics">
            <div><small>{fa ? "درخواست‌ها" : "Requests"}</small><strong>{performance.totals.requests.toLocaleString(fa ? "fa-IR" : "en-US")}</strong></div>
            <div><small>{fa ? "میانگین پاسخ" : "Average latency"}</small><strong>{performance.totals.average_latency_ms.toLocaleString(fa ? "fa-IR" : "en-US")} ms</strong></div>
            <div><small>{fa ? "خطای سرور" : "Server error rate"}</small><strong>{performance.totals.error_rate_percent}%</strong></div>
          </div>
          <div className="status-slowest-list">
            <h3>{fa ? "مسیرهای کندتر ثبت‌شده" : "Slowest observed routes"}</h3>
            {performance.endpoints.slice(0, 5).map((endpoint) => <div className="status-slowest-row" key={endpoint.method + ":" + endpoint.route}>
              <code>{endpoint.method} {endpoint.route}</code>
              <span>{endpoint.average_latency_ms} ms {fa ? "میانگین" : "avg"} · p95 ≈ {endpoint.p95_latency_bucket_ms} ms</span>
            </div>)}
            {performance.endpoints.length === 0 && <p className="muted small">{fa ? "هنوز داده عملکردی ثبت نشده است." : "No performance samples have been recorded yet."}</p>}
          </div>
          <p className="muted small">{fa ? "p95 به‌صورت بازه تقریبی محاسبه می‌شود، نه صدک دقیق. این آمار شاخص SLA یا تضمین دسترس‌پذیری نیست." : "p95 is a coarse latency bucket, not an exact percentile or an SLA guarantee."}</p>
        </> : <p className="muted small">{fa ? "آمار عملکرد هنوز در دسترس نیست یا داده‌ای ثبت نشده است." : "Performance metrics are not available yet or no samples have been recorded."}</p>}
      </section>
      <section className="status-data-card status-performance-card">
        <h2>{fa ? "تازگی داده‌های منابع" : "Source data freshness"}</h2>
        <p className="muted small">{fa ? "زمان دریافت داده از منبع، جدا از سالی که داده به آن مربوط است، ارزیابی می‌شود. داده‌های مصنوعی در این گزارش نیستند." : "Ingestion recency is assessed separately from the year represented by the observation. Synthetic data is excluded. Cadence status is shown only when a source schedule has been configured."}</p>
        {freshness ? <>
          <div className="status-metrics">
            <div><small>{fa ? "شاخص‌ها" : "Indicators"}</small><strong>{freshness.summary.indicators}</strong></div>
            <div><small>{fa ? "تازه · تا ۳۰ روز" : "Fresh · ≤30 days"}</small><strong>{freshness.summary.fresh}</strong></div>
            <div><small>{fa ? "در حال کهنگی" : "Aging"}</small><strong>{freshness.summary.aging}</strong></div>
            <div><small>{fa ? "قدیمی · بیش از ۹۰ روز" : "Stale · >90 days"}</small><strong>{freshness.summary.stale}</strong></div>
            <div><small>{fa ? "طبق برنامه" : "On schedule"}</small><strong>{freshness.summary.on_schedule}</strong></div>
            <div><small>{fa ? "عقب‌افتاده" : "Overdue"}</small><strong>{freshness.summary.overdue}</strong></div>
            <div><small>{fa ? "با تأخیر زیاد" : "Late"}</small><strong>{freshness.summary.late}</strong></div>
            <div><small>{fa ? "برنامه تعریف‌نشده" : "Unconfigured"}</small><strong>{freshness.summary.unconfigured}</strong></div>
          </div>
          <div className="status-slowest-list">
            <h3>{fa ? "آخرین شاخص‌های به‌روزشده" : "Recently ingested indicators"}</h3>
            {freshness.indicators.slice().sort((a, b) => (a.retrieval_age_days ?? 999999) - (b.retrieval_age_days ?? 999999)).slice(0, 6).map((item) =>
              <div className="status-slowest-row" key={item.indicator_code}>
                <code>{item.indicator_name} · {item.source_name}</code>
                <span>{item.retrieval_age_days === null ? (fa ? "زمان دریافت نامشخص" : "Retrieval time unknown") : item.retrieval_age_days + (fa ? " روز قبل" : " days ago")} · {fa ? "آخرین سال داده" : "latest data year"}: {item.latest_data_year} · {fa ? "تناوب" : "cadence"}: {item.cadence.expected_interval_days === null ? (fa ? "تعریف‌نشده" : "not configured") : `${item.cadence.expected_interval_days} ${fa ? "روز" : "days"}`} · {item.cadence.status}</span>
              </div>
            )}
            {freshness.indicators.length === 0 && <p className="muted small">{fa ? "هنوز داده واقعی منبعی برای ارزیابی وجود ندارد." : "No non-synthetic source observations are available to assess yet."}</p>}
          </div>
          <p className="muted small">{fa ? "این شاخص زمان دریافت را نشان می‌دهد، نه تضمین به‌روزرسانی منبع یا اعتبار علمی داده." : freshness.methodology}</p>
        </> : <p className="muted small">{fa ? "گزارش تازگی داده فعلاً در دسترس نیست." : "Freshness report is currently unavailable."}</p>}
      </section>
      <section className="status-data-card status-performance-card">
        <h2>{fa ? "هوشمندی کیفیت داده" : "Data quality intelligence"}</h2>
        <p className="muted small">{fa ? "غربالگری غیرمخرب برای شناسایی مقادیر خارج از دامنه، بازه‌های نامعتبر و نقاط پرت آماری؛ پرچم‌ها نیازمند بازبینی انسانی هستند." : "Non-destructive screening for domain violations, invalid intervals and statistical outliers. Flags require human review."}</p>
        {quality ? <>
          <div className="status-metrics">
            <div><small>{fa ? "مشاهدات بررسی‌شده" : "Observations scanned"}</small><strong>{quality.scope.scanned_observations.toLocaleString()}</strong></div>
            <div><small>{fa ? "موارد پرچم‌گذاری‌شده" : "Flags detected"}</small><strong>{quality.summary.total_flagged.toLocaleString()}</strong></div>
            <div><small>{fa ? "مقادیر غیرمعتبر" : "Non-finite values"}</small><strong>{quality.summary.issues_by_type.non_finite_value ?? 0}</strong></div>
            <div><small>{fa ? "مقادیر منفی" : "Negative values"}</small><strong>{quality.summary.issues_by_type.negative_value ?? 0}</strong></div>
            <div><small>{fa ? "درصد خارج از دامنه" : "Percent out of range"}</small><strong>{quality.summary.issues_by_type.percentage_out_of_range ?? 0}</strong></div>
            <div><small>{fa ? "بازه نامعتبر" : "Invalid intervals"}</small><strong>{quality.summary.issues_by_type.invalid_interval ?? 0}</strong></div>
            <div><small>{fa ? "خارج از بازه اطمینان" : "Outside supplied interval"}</small><strong>{quality.summary.issues_by_type.value_outside_interval ?? 0}</strong></div>
            <div><small>{fa ? "نقاط پرت آماری" : "Statistical outliers"}</small><strong>{quality.summary.issues_by_type.statistical_outlier ?? 0}</strong></div>
          </div>
          <div className="status-slowest-list">
            <h3>{fa ? "نمونه موارد نیازمند بازبینی" : "Examples requiring review"}</h3>
            {quality.issues.slice(0, 8).map((issue) =>
              <div className="status-slowest-row" key={issue.observation_id + "-" + issue.type}>
                <code>{issue.indicator_code} · {issue.country_iso3} · {issue.year}</code>
                <span>{issue.type.replaceAll("_", " ")} · {issue.detail}</span>
              </div>
            )}
            {quality.issues.length === 0 && <p className="muted small">{fa ? "در محدوده بررسی‌شده موردی پرچم‌گذاری نشد." : "No issues were flagged in the scanned observations."}</p>}
          </div>
          <p className="muted small">{fa ? "این بررسی داده‌ها را حذف یا اصلاح نمی‌کند. دامنه بررسی" : "No observations are modified or deleted. Scan coverage"}: {quality.scope.scanned_observations.toLocaleString()} / {quality.scope.non_synthetic_observations.toLocaleString()} {fa ? "مشاهده" : "observations"}{quality.scope.truncated ? (fa ? "؛ نتایج محدود به سقف اسکن است." : "; scan limit reached.") : "."} {quality.methodology}</p>
        </> : <p className="muted small">{fa ? "گزارش کیفیت داده فعلاً در دسترس نیست." : "Data quality report is currently unavailable."}</p>}
      </section>
      <p className="muted small status-scope">{fa ? "محدوده بررسی: این صفحه پردازه API و اتصال پایگاه داده را بررسی می‌کند؛ دسترس‌پذیری سرویس‌های بالادستی مانند WHO یا به‌روزبودن داده‌ها را آزمایش نمی‌کند و کیفیت علمی داده را تأیید نمی‌کند." : data.scope_note}</p>
    </>}
    <p className="status-footer-links"><a href={`/${locale}/api-guide`}>{fa ? "راهنمای توسعه‌دهندگان" : "Developer API guide"}</a> · <a href="https://github.com/MOKOOLI/global-health" target="_blank" rel="noreferrer">GitHub</a></p>
  </main>;
}
