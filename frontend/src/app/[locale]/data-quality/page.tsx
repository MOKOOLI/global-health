"use client";
import { useMemo, useState } from "react";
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
function freshness(age: number | null, fa: boolean) {
  if (age === null) return { label: fa ? "نامشخص" : "Unknown", cls: "q-modelled" };
  if (age <= 24) return { label: fa ? "به‌روز" : "Recent", cls: "q-reported" };
  if (age <= 72) return { label: fa ? "نیازمند توجه" : "Aging", cls: "q-estimated" };
  return { label: fa ? "قدیمی" : "Stale", cls: "q-estimated" };
}
function csvCell(value: unknown) { return '"' + String(value ?? "").replace(/"/g, '""') + '"'; }
function downloadCsv(filename: string, rows: unknown[][]) {
  const text = "\uFEFF" + rows.map(row => row.map(csvCell).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a"); a.href = url; a.download = filename; a.click(); URL.revokeObjectURL(url);
}

export default function QualityPage() {
  const { locale } = useLocale(); const fa = locale === "fa";
  const q = useApi<Quality>("/data-quality"); const f = useApi<FeedReport>("/health/sources");
  const [severity, setSeverity] = useState("all"); const [search, setSearch] = useState("");
  const jobs = f.data?.jobs ?? []; const issues = q.data?.issues ?? [];
  const fmt = (n: number) => new Intl.NumberFormat(fa ? "fa-IR" : "en-US").format(n);
  const latest = useMemo(() => {
    const dates = jobs.map(x => x.last_ok).filter((x): x is string => !!x).map(x => new Date(x).getTime()).filter(Number.isFinite);
    return dates.length ? new Date(Math.max(...dates)).toISOString() : null;
  }, [f.data]);
  const filteredIssues = useMemo(() => issues.filter(i =>
    (severity === "all" || i.severity.toLowerCase() === severity) &&
    (!search || (i.code + " " + i.description).toLowerCase().includes(search.toLowerCase()))
  ), [issues, severity, search]);
  const qualityCounts = Object.entries(q.data?.data_quality_counts ?? {}).sort((a,b)=>b[1]-a[1]);
  const maxQuality = Math.max(1, ...qualityCounts.map(([,n])=>n));
  const failed = jobs.filter(x=>x.last_status==="failed").length;
  const stale = jobs.filter(x=>x.age_hours!==null && x.age_hours>72).length;
  const issueExport = () => downloadCsv("global-health-data-quality-issues.csv", [
    ["check_code","count","severity","description"],
    ...filteredIssues.map(i=>[i.code,i.count,i.severity,i.description])
  ]);
  const feedExport = () => downloadCsv("global-health-ingestion-status.csv", [
    ["pipeline","last_status","last_success_utc","age_hours","last_success_rows","last_failure_message"],
    ...jobs.map(j=>[j.job,j.last_status,j.last_ok,j.age_hours,j.last_ok_rows,j.last_failure_message])
  ]);

  return <main className="shell page">
    <p className="eyebrow">{fa ? "شفافیت داده · پایش زیرساخت · قابلیت ردیابی" : "DATA TRANSPARENCY · PIPELINE MONITORING · TRACEABILITY"}</p>
    <h1>{fa ? "رصدخانه کیفیت و تازگی داده" : "Data quality & freshness observatory"}</h1>
    <p className="lead">{fa ? "نمای عملیاتی از طبقه‌بندی رکوردها، بررسی‌های خودکار و آخرین اجرای فرایندهای ورود داده. این گزارش برای شفافیت است و جایگزین ارزیابی علمی منبع نیست." : "An operational view of record classifications, automated screening checks and ingestion runs. This report supports transparency; it does not replace scientific source appraisal."}</p>

    <section className="grid-cards">
      {[
        [fa ? "مشاهدات ثبت‌شده" : "Observations", q.data ? fmt(q.data.observations) : "—"],
        [fa ? "شاخص‌ها" : "Indicators", q.data ? fmt(q.data.indicators) : "—"],
        [fa ? "منابع ثبت‌شده" : "Registered sources", q.data ? fmt(q.data.sources) : "—"],
        [fa ? "خوراک‌های نیازمند توجه" : "Feeds needing attention", f.data ? fmt(failed + stale) : "—"]
      ].map(([label,value])=><article className="card" key={label}><h3>{label}</h3><strong>{value}</strong></article>)}
    </section>

    {(q.error || f.error) && <p className="error" role="status">{fa ? "بخشی از اطلاعات در دسترس نیست: " : "Some observatory data are unavailable: "}{[q.error,f.error].filter(Boolean).join(" · ")}</p>}

    <section className="card" style={{marginTop:24}}>
      <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,flexWrap:"wrap"}}>
        <h2>{fa ? "سلامت فرایندهای ورود داده" : "Data ingestion health"}</h2>
        <button type="button" className="button secondary" onClick={feedExport} disabled={!jobs.length}>{fa?"خروجی CSV وضعیت خوراک‌ها":"Export feed status CSV"}</button>
      </div>
      <p className="muted small">{fa ? "زمان‌ها UTC هستند؛ برچسب‌های ۲۴ و ۷۲ ساعت صرفاً وضعیت عملیاتی‌اند، نه آستانه علمی." : "Times are UTC. The 24h and 72h labels are operational indicators, not scientific thresholds."}</p>
      <p className="muted small">{fa ? "آخرین اجرای موفق ثبت‌شده: " : "Latest recorded successful run: "}{stamp(latest,fa)}</p>
      {f.loading && <p>{fa?"در حال دریافت وضعیت خوراک‌ها…":"Loading feed status…"}</p>}
      {jobs.length>0 && <div className="table-scroll"><table className="data">
        <thead><tr><th>{fa?"فرایند":"Pipeline"}</th><th>{fa?"آخرین وضعیت":"Latest status"}</th><th>{fa?"آخرین موفقیت":"Last success"}</th><th>{fa?"سن داده (ساعت)":"Age (hours)"}</th><th>{fa?"ردیف‌های موفق":"Rows written"}</th></tr></thead>
        <tbody>{jobs.map(job=>{const s=freshness(job.age_hours,fa);return <tr key={job.job}>
          <td><strong>{job.job}</strong></td>
          <td><span className={`q ${job.last_status==="ok"?"q-reported":"q-estimated"}`}>{job.last_status==="ok"?(fa?"موفق":"Successful"):job.last_status==="failed"?(fa?"ناموفق":"Failed"):job.last_status}</span>{job.last_failure_message&&<small className="muted" style={{display:"block",maxWidth:320,whiteSpace:"normal"}}>{job.last_failure_message}</small>}</td>
          <td>{stamp(job.last_ok,fa)}</td><td><span className={`q ${s.cls}`}>{job.age_hours===null?"—":fmt(job.age_hours)+" · "+s.label}</span></td><td>{job.last_ok_rows===null?"—":fmt(job.last_ok_rows)}</td>
        </tr>})}</tbody>
      </table></div>}
      {f.data && <p className="muted small">{fa?`${fmt(failed)} فرایند با آخرین اجرای ناموفق و ${fmt(stale)} فرایند با آخرین موفقیت قدیمی‌تر از ۷۲ ساعت.`:`${fmt(failed)} pipelines with a failed latest run; ${fmt(stale)} with last success older than 72 hours.`}</p>}
    </section>

    <section className="card" style={{marginTop:24}}>
      <h2>{fa?"توزیع طبقه‌بندی کیفیت":"Data quality classification distribution"}</h2>
      {q.loading&&<p>{fa?"در حال دریافت گزارش…":"Loading quality report…"}</p>}
      {q.data&&<>
        <div style={{display:"grid",gap:12,marginBlock:"18px"}}>
          {qualityCounts.map(([name,count])=><div key={name}>
            <div style={{display:"flex",justifyContent:"space-between",gap:12,marginBottom:5}}><strong>{name}</strong><span>{fmt(count)}</span></div>
            <div role="img" aria-label={`${name}: ${count}`} style={{height:12,background:"var(--ground)",border:"1px solid var(--line)",borderRadius:20,overflow:"hidden"}}>
              <div style={{height:"100%",width:`${Math.max(1,count/maxQuality*100)}%`,background:"var(--ui)",borderRadius:20}}/>
            </div>
          </div>)}
        </div>
        <p className="muted small">{q.data.disclaimer}</p>
      </>}
    </section>

    <section className="card" style={{marginTop:24}}>
      <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,flexWrap:"wrap"}}>
        <div><h2>{fa?"غربالگری‌های خودکار":"Automated screening checks"}</h2><p className="muted small">{fa?"فیلتر و دریافت فهرست بررسی‌ها برای بازبینی بیشتر.":"Filter and export screening checks for further review."}</p></div>
        <button type="button" className="button secondary" onClick={issueExport} disabled={!filteredIssues.length}>{fa?"خروجی CSV بررسی‌ها":"Export checks CSV"}</button>
      </div>
      <div className="controls">
        <label><span>{fa?"جست‌وجو":"Search"}</span><input type="search" value={search} onChange={e=>setSearch(e.target.value)} placeholder={fa?"کد یا توضیح بررسی":"Check code or description"}/></label>
        <label><span>{fa?"شدت":"Severity"}</span><select value={severity} onChange={e=>setSeverity(e.target.value)}><option value="all">{fa?"همه موارد":"All severities"}</option>{[...new Set(issues.map(i=>i.severity.toLowerCase()))].map(s=><option key={s} value={s}>{s}</option>)}</select></label>
      </div>
      {q.data&&<div className="table-scroll"><table className="data"><thead><tr><th>{fa?"کد بررسی":"Check"}</th><th>{fa?"تعداد":"Count"}</th><th>{fa?"شدت":"Severity"}</th><th>{fa?"توضیح":"Description"}</th></tr></thead><tbody>
        {filteredIssues.map(i=><tr key={i.code}><td><strong>{i.code}</strong></td><td>{fmt(i.count)}</td><td><span className={`q ${i.severity.toLowerCase()==="high"||i.severity.toLowerCase()==="critical"?"q-estimated":"q-modelled"}`}>{i.severity}</span></td><td style={{whiteSpace:"normal",minWidth:240}}>{i.description}</td></tr>)}
      </tbody></table>{filteredIssues.length===0&&<p className="muted">{fa?"موردی با این فیلتر پیدا نشد.":"No checks match these filters."}</p>}</div>}
    </section>
    <p className="muted small" style={{marginTop:20}}>{fa?"داده قدیمی لزوماً نادرست نیست و داده تازه نیز لزوماً معتبر نیست. تعداد یک بررسی به‌تنهایی نشان‌دهنده تعداد رکوردهای نامعتبر نیست مگر تعریف همان بررسی چنین چیزی را تصریح کند.":"Older data are not necessarily wrong, and recent data are not necessarily valid. A check count alone does not mean the same number of invalid records unless the check definition explicitly says so."}</p>
  </main>;
}
