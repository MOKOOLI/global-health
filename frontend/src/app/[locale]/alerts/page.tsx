"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useLocale } from "@/lib/i18n";

type AlertItem = { title: string; url: string; source: string; published_at: string | null; country_iso3: string | null; summary: string | null };
type FeedJob = { job: string; last_status: string; freshness_state?: string; last_ok: string | null; age_hours: number | null; latest_observation_date?: string | null };

export default function AlertsPage() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [jobs, setJobs] = useState<FeedJob[]>([]);
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const [a, h] = await Promise.all([
          fetch("/api/alerts?limit=100", { cache: "no-store" }),
          fetch("/api/health/sources", { cache: "no-store" }),
        ]);
        if (!a.ok) throw new Error("alerts unavailable");
        const alertData = await a.json() as AlertItem[];
        const healthData = h.ok ? await h.json() as { jobs?: FeedJob[] } : { jobs: [] };
        if (!active) return;
        setAlerts(alertData);
        setJobs(healthData.jobs ?? []);
        setUpdatedAt(new Date().toISOString());
        setError(false);
      } catch {
        if (active) setError(true);
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    const timer = window.setInterval(() => void load(), 60_000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  const visible = useMemo(() => alerts.filter((a) => {
    const source = a.source.toLowerCase();
    const matchSource = filter === "all" || (filter === "who" ? source.includes("who") : source.includes("cdc"));
    const q = query.trim().toLowerCase();
    return matchSource && (!q || [a.title, a.summary ?? "", a.country_iso3 ?? "", a.source].join(" ").toLowerCase().includes(q));
  }), [alerts, filter, query]);

  const date = (value: string | null) => value
    ? new Intl.DateTimeFormat(fa ? "fa-IR" : "en-GB", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(new Date(value))
    : (fa ? "تاریخ انتشار ثبت نشده" : "Publication date unavailable");
  const fmt = (value: number | null) => value == null ? "—" : new Intl.NumberFormat(fa ? "fa-IR" : "en").format(value);
  const who = jobs.find((j) => j.job === "who_don");
  const cdc = jobs.find((j) => j.job === "cdc_han");
  const state = (j?: FeedJob) => j?.freshness_state ?? (j?.last_status === "failed" ? "failed" : j?.last_status === "ok" ? "unclassified" : "never_succeeded");
  const successful = (j?: FeedJob) => state(j) === "fresh";
  const stateLabel = (j?: FeedJob) => {
    const value = state(j);
    const labels: Record<string, [string, string]> = {
      fresh: ["به‌روز طبق برنامه دریافت", "On schedule"],
      stale: ["دریافت عقب‌افتاده", "Ingestion overdue"],
      failed: ["آخرین اجرا ناموفق", "Latest run failed"],
      never_succeeded: ["هنوز اجرای موفق ثبت نشده", "No successful run recorded"],
      unclassified: ["تناوب دریافت تعریف نشده", "Cadence not classified"],
    };
    return labels[value]?.[fa ? 0 : 1] ?? value;
  };
  const age = (j?: FeedJob) => j?.age_hours == null ? (fa ? "هنوز ثبت نشده" : "Not recorded") : fmt(j.age_hours) + (fa ? " ساعت قبل" : " hours ago");
  const observationDate = (j?: FeedJob) => j?.latest_observation_date
    ? new Intl.DateTimeFormat(fa ? "fa-IR" : "en-GB", { dateStyle: "medium", timeZone: "UTC" }).format(new Date(j.latest_observation_date))
    : (fa ? "تاریخ مشاهده در دسترس نیست" : "Observation date unavailable");

  return (
    <main className="page shell atlas-alerts" aria-labelledby="alerts-title">
      <section className="alerts-hero">
        <div className="alerts-hero-copy">
          <p className="eyebrow">GLOBAL HEALTH ATLAS · OFFICIAL ALERTS</p>
          <h1 id="alerts-title">{fa ? "مرکز هشدارهای سلامت جهانی" : "Global Health Alert Center"}</h1>
          <p>{fa ? "اطلاعیه‌های رسمی سلامت عمومی از منابع اولیه؛ همراه با تاریخ انتشار، پیوند منبع و وضعیت آخرین دریافت." : "Official public-health notices from primary sources, with publication dates, source links and last-ingestion status."}</p>
          <div className="alerts-hero-meta"><span>WHO · CDC</span><span>{fa ? "به‌روزرسانی خودکار هر ۶۰ ثانیه" : "Automatic status refresh every 60 seconds"}</span></div>
          <Link href={`/${locale}/alert-map`} className="button secondary" style={{ display: "inline-flex", marginTop: 16 }}>
            {fa ? "مشاهده نقشه جهانی هشدارها" : "Explore global alert map"} ↗
          </Link>
        </div>
        <div className="alerts-hero-orbit" aria-hidden="true"><span>+</span><i /><b /></div>
      </section>

      <section className="alerts-source-grid" aria-label={fa ? "وضعیت منابع" : "Source status"}>
        {[{ key: "who", title: "WHO · Disease Outbreak News", job: who }, { key: "cdc", title: "CDC · Health Alert Network", job: cdc }].map((s) => (
          <article className="alerts-source-card" key={s.key}>
            <div className={"alerts-source-top"}><strong>{s.title}</strong><span className={"alerts-source-state " + (successful(s.job) ? "is-good" : state(s.job) === "failed" || state(s.job) === "stale" ? "is-bad" : "is-wait")}>{stateLabel(s.job)}</span></div>
            <div className="alerts-source-bottom"><span>{fa ? "زمان از آخرین دریافت موفق" : "Time since last successful ingest"}</span><b>{age(s.job)}</b></div>
            <div className="alerts-source-bottom"><span>{fa ? "تاریخ آخرین مشاهده در داده منبع" : "Latest observation date in source data"}</span><b>{observationDate(s.job)}</b></div>
          </article>
        ))}
      </section>

      <section className="alerts-toolbar" aria-label={fa ? "فیلتر هشدارها" : "Alert filters"}>
        <div className="alerts-filter-tabs">
          {[["all", fa ? "همه منابع" : "All sources"], ["who", "WHO"], ["cdc", "CDC"]].map(([key, label]) => (
            <button type="button" key={key} className={filter === key ? "is-active" : ""} onClick={() => setFilter(key)}>{label}</button>
          ))}
        </div>
        <label className="alerts-search">
          <span className="sr-only">{fa ? "جستجو در هشدارها" : "Search alerts"}</span>
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={fa ? "جستجو بر اساس بیماری، کشور یا متن..." : "Search disease, country or notice..."} />
        </label>
      </section>

      <div className="alerts-list-head"><div><p className="eyebrow">{fa ? "جریان اطلاعیه‌های رسمی" : "OFFICIAL NOTICE STREAM"}</p><h2>{fa ? "آخرین اطلاعیه‌ها" : "Latest notices"}</h2></div><span>{fmt(visible.length)} {fa ? "اطلاعیه" : "notices"}</span></div>

      {loading && <p role="status">{fa ? "در حال دریافت اطلاعیه‌ها..." : "Loading official notices..."}</p>}
      {error && <div className="alerts-error" role="alert">{fa ? "دریافت اطلاعیه‌ها ناموفق بود. اتصال API را بررسی کنید." : "Could not load notices. Please check the API connection."}</div>}
      {!loading && !error && visible.length === 0 && <div className="alerts-empty">{fa ? "اطلاعیه‌ای مطابق فیلتر انتخاب‌شده یافت نشد." : "No notices match the selected filters."}</div>}

      <div className="alerts-list">
        {visible.map((alert) => (
          <article className="alerts-item" key={alert.url}>
            <div className="alerts-item-rail"><span className={alert.source.toLowerCase().includes("cdc") ? "cdc" : "who"}>{alert.source.toLowerCase().includes("cdc") ? "CDC" : "WHO"}</span></div>
            <div className="alerts-item-body">
              <div className="alerts-item-meta"><span>{alert.source}</span><time>{date(alert.published_at)}</time>{alert.country_iso3 && <span>{alert.country_iso3}</span>}</div>
              <h3>{alert.title}</h3>
              {alert.summary && <p>{alert.summary}</p>}
              <a href={alert.url} target="_blank" rel="noopener noreferrer">{fa ? "مشاهده اطلاعیه در منبع رسمی" : "Read original notice"} <span aria-hidden="true">↗</span></a>
            </div>
          </article>
        ))}
      </div>
      <footer className="alerts-footnote">
        <strong>{fa ? "نکته مهم درباره تفسیر هشدارها" : "Interpretation note"}</strong>
        <p>{fa ? "انتشار اطلاعیه به معنی اعلام وضعیت اضطراری جهانی یا تشخیص بالینی نیست. محدوده جغرافیایی، تاریخ انتشار و توصیه‌های هر اطلاعیه را در متن منبع اصلی بررسی کنید. نبود اطلاعیه نیز به معنی نبود خطر نیست." : "A published notice is not itself a declaration of a global emergency or a clinical diagnosis. Check the geographic scope, publication date and recommendations in the original notice. Absence of a notice does not mean absence of risk."}</p>
        <span>{updatedAt ? (fa ? "آخرین بررسی وضعیت: " : "Last status check: ") + date(updatedAt) : (fa ? "وضعیت در انتظار بررسی" : "Status check pending")}</span>
      </footer>
    </main>
  );
}
