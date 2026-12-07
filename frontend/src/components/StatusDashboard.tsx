"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useLocale } from "@/lib/i18n";

type Check = { status: string };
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

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const result = await api<StatusResponse>("/status");
      setData(result);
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
      <p className="muted small status-scope">{fa ? "محدوده بررسی: این صفحه پردازه API و اتصال پایگاه داده را بررسی می‌کند؛ دسترس‌پذیری سرویس‌های بالادستی مانند WHO یا به‌روزبودن داده‌ها را آزمایش نمی‌کند و کیفیت علمی داده را تأیید نمی‌کند." : data.scope_note}</p>
    </>}
    <p className="status-footer-links"><a href={`/${locale}/api-guide`}>{fa ? "راهنمای توسعه‌دهندگان" : "Developer API guide"}</a> · <a href="https://github.com/MOKOOLI/global-health" target="_blank" rel="noreferrer">GitHub</a></p>
  </main>;
}
