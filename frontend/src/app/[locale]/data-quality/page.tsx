"use client";
import { useMemo } from "react";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";

type Issue = { code: string; count: number; severity: string; description: string };
type Quality = { observations: number; indicators: number; sources: number; data_quality_counts: Record<string, number>; issues: Issue[]; disclaimer: string };
type Feed = { job: string; last_status: string; last_ok: string | null; last_ok_rows: number | null; last_failure_message: string | null; age_hours: number | null };
type FeedReport = { jobs: Feed[]; time: string };

function stamp(value: string | null, fa: boolean) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat(fa ? "fa-IR" : "en-US", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(date) + " UTC";
}
function state(age: number | null, fa: boolean) {
  if (age === null) return { label: fa ? "نامشخص" : "Unknown", cls: "q-modelled" };
  if (age <= 24) return { label: fa ? "به‌روز" : "Recent", cls: "q-reported" };
  if (age <= 72) return { label: fa ? "نیازمند توجه" : "Aging", cls: "q-estimated" };
  return { label: fa ? "قدیمی" : "Stale", cls: "q-estimated" };
}

export default function QualityPage() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const q = useApi<Quality>("/data-quality");
  const f = useApi<FeedReport>("/health/sources");
  const jobs = f.data?.jobs ?? [];
  const fmt = (n: number) => new Intl.NumberFormat(fa ? "fa-IR" : "en-US").format(n);
  const latest = useMemo(() => {
    const dates = jobs.map(x => x.last_ok).filter((x): x is string => !!x).map(x => new Date(x).getTime()).filter(Number.isFinite);
    return dates.length ? new Date(Math.max(...dates)).toISOString() : null;
  }, [f.data]);

  return <main className="shell page">
    <p className="eyebrow">{fa ? "شفافیت داده · پایش زیرساخت" : "DATA TRANSPARENCY · PIPELINE MONITORING"}</p>
    <h1>{fa ? "رصدخانه کیفیت و تازگی داده" : "Data quality & freshness observatory"}</h1>
    <p className="lead">{fa ? "نمای زنده از کیفیت رکوردها و آخرین اجرای فرایندهای ورود داده. تازگی داده به‌تنهایی اعتبار علمی را تأیید نمی‌کند." : "A live view of record-level screening and ingestion runs. Data freshness alone does not establish scientific validity."}</p>

    <section className="grid-cards">
      {[
        [fa ? "مشاهدات ثبت‌شده" : "Observations", q.data ? fmt(q.data.observations) : "—"],
        [fa ? "شاخص‌ها" : "Indicators", q.data ? fmt(q.data.indicators) : "—"],
        [fa ? "منابع ثبت‌شده" : "Registered sources", q.data ? fmt(q.data.sources) : "—"],
        [fa ? "خوراک‌های به‌روز" : "Recent feeds", f.data ? `${fmt(jobs.filter(x => x.last_status === "ok" && x.age_hours !== null && x.age_hours <= 72).length)}/${fmt(jobs.length)}` : "—"]
      ].map(([label, value]) => <article className="card" key={label}><h3>{label}</h3><strong>{value}</strong></article>)}
    </section>

    {(q.error || f.error) && <p className="error" role="status">{fa ? "بخشی از اطلاعات در دسترس نیست: " : "Some observatory data are unavailable: "}{[q.error, f.error].filter(Boolean).join(" · ")}</p>}

    <section className="card" style={{ marginTop: 24 }}>
      <h2>{fa ? "سلامت فرایندهای ورود داده" : "Data ingestion health"}</h2>
      <p className="muted small">{fa ? "زمان‌ها UTC هستند؛ بازه‌های ۲۴ و ۷۲ ساعت برچسب عملیاتی‌اند، نه آستانه علمی." : "Times are UTC. The 24h and 72h bands are operational labels, not scientific thresholds."}</p>
      <p className="muted small">{fa ? "آخرین اجرای موفق ثبت‌شده: " : "Latest recorded successful run: "}{stamp(latest, fa)}</p>
      {f.loading && <p>{fa ? "در حال دریافت وضعیت خوراک‌ها…" : "Loading feed status…"}</p>}
      {jobs.length > 0 && <div className="table-scroll"><table className="data">
        <thead><tr><th>{fa ? "فرایند" : "Pipeline"}</th><th>{fa ? "آخرین وضعیت" : "Latest status"}</th><th>{fa ? "آخرین موفقیت" : "Last success"}</th><th>{fa ? "سن داده (ساعت)" : "Age (hours)"}</th><th>{fa ? "ردیف‌های موفق" : "Rows written"}</th></tr></thead>
        <tbody>{jobs.map(job => { const s = state(job.age_hours, fa); return <tr key={job.job}>
          <td><strong>{job.job}</strong></td>
          <td><span className={`q ${job.last_status === "ok" ? "q-reported" : "q-estimated"}`}>{job.last_status === "ok" ? (fa ? "موفق" : "Successful") : job.last_status === "failed" ? (fa ? "ناموفق" : "Failed") : job.last_status}</span>{job.last_failure_message && <small className="muted" style={{display:"block",maxWidth:300}}>{job.last_failure_message}</small>}</td>
          <td>{stamp(job.last_ok, fa)}</td><td><span className={`q ${s.cls}`}>{job.age_hours === null ? "—" : fmt(job.age_hours)} · {s.label}</span></td><td>{job.last_ok_rows === null ? "—" : fmt(job.last_ok_rows)}</td>
        </tr>; })}</tbody>
      </table></div>}
      {f.data && <p className="muted small">{fa ? `${fmt(jobs.filter(x => x.last_status === "failed").length)} خوراک با آخرین اجرای ناموفق؛ ${fmt(jobs.filter(x => x.age_hours !== null && x.age_hours > 72).length)} خوراک با آخرین موفقیت قدیمی‌تر از ۷۲ ساعت.` : `${fmt(jobs.filter(x => x.last_status === "failed").length)} feeds with a failed latest run; ${fmt(jobs.filter(x => x.age_hours !== null && x.age_hours > 72).length)} feeds whose last success is older than 72 hours.`}</p>}
    </section>

    <section className="card" style={{ marginTop: 24 }}>
      <h2>{fa ? "طبقه‌بندی رکوردها" : "Data classification"}</h2>
      {q.loading && <p>{fa ? "در حال دریافت گزارش…" : "Loading quality report…"}</p>}
      {q.data && <>
        <div className="grid-cards">{Object.entries(q.data.data_quality_counts).map(([key, value]) => <article className="card" key={key}><h3>{key}</h3><strong>{fmt(value)}</strong></article>)}</div>
        <h2>{fa ? "غربالگری‌های خودکار" : "Automated screening checks"}</h2>
        <div className="table-scroll"><table className="data"><thead><tr><th>{fa ? "بررسی" : "Check"}</th><th>{fa ? "تعداد" : "Count"}</th><th>{fa ? "شدت" : "Severity"}</th><th>{fa ? "توضیح" : "Description"}</th></tr></thead><tbody>
          {q.data.issues.map(i => <tr key={i.code}><td><strong>{i.code}</strong></td><td>{fmt(i.count)}</td><td>{i.severity}</td><td>{i.description}</td></tr>)}
        </tbody></table></div>
        <p className="muted small">{q.data.disclaimer}</p>
      </>}
    </section>
    <p className="muted small" style={{marginTop:20}}>{fa ? "داده قدیمی لزوماً نادرست نیست و داده تازه نیز لزوماً معتبر نیست. پیش از تحلیل، منبع، مجوز، سال، تعریف شاخص و محدودیت‌ها را بررسی کنید." : "Old data are not necessarily wrong, and recent data are not necessarily valid. Review the source, licence, year, indicator definition and limitations before analysis."}</p>
  </main>;
}
