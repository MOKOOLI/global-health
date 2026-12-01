"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useLocale } from "@/lib/i18n";

type Job = { job: string; last_status: string; last_ok: string | null; last_ok_rows: number | null; age_hours: number | null; last_failure: string | null };
type Summary = {
  generated_at: string; database: string; counts: Record<string, number>;
  source_jobs: Job[]; latest_etl: null | { job: string; status: string; finished_at: string | null; rows_written: number };
};

function fmt(n: number | null | undefined, fa: boolean) {
  return n == null ? "—" : new Intl.NumberFormat(fa ? "fa-IR" : "en-US", { maximumFractionDigits: 1 }).format(n);
}
function time(v: string | null | undefined, fa: boolean) {
  return v ? new Intl.DateTimeFormat(fa ? "fa-IR" : "en-US", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(new Date(v)) : "—";
}

export default function ResiliencePage() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [data, setData] = useState<Summary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [expanded, setExpanded] = useState<string | null>("architecture");
  type LiveCheck = { component:string; label:string; status:string; http_status:number|null; latency_ms:number|null; checked_at:string; evidence:string; error_type?:string };
  type LiveData = { assessment:string; assessed_at:string; checks:LiveCheck[]; limitations:string[]; event_persistence?:string };
  type AuditEvent = { id:number; event_type:string; component:string; status:string; summary:string; details:Record<string,unknown>; created_at:string };
  const [live,setLive] = useState<LiveData|null>(null);
  const [liveLoading,setLiveLoading] = useState(false);
  const [adminToken,setAdminToken] = useState("");
  const [events,setEvents] = useState<AuditEvent[]>([]);
  const [adminMessage,setAdminMessage] = useState("");
  const [simulationLoading,setSimulationLoading] = useState<string|null>(null);
  const [simResult,setSimResult] = useState<string|null>(null);

  async function runLive() {
    setLiveLoading(true);
    try {
      const response = await fetch("/api/resilience/live",{cache:"no-store"});
      if(!response.ok) throw new Error(String(response.status));
      setLive(await response.json() as LiveData);
    } catch { setAdminMessage(fa?"ارزیابی زنده دریافت نشد؛ وضعیت را سالم فرض نکنید.":"Live assessment unavailable; do not assume healthy status."); }
    finally { setLiveLoading(false); }
  }
  async function loadEvents() {
    setAdminMessage("");
    try {
      const response = await fetch("/api/resilience/events?limit=60",{headers:{Authorization:"Bearer "+adminToken},cache:"no-store"});
      if(!response.ok) throw new Error(response.status===503?"admin_not_configured":String(response.status));
      const result=await response.json();
      setEvents(result.events as AuditEvent[]);
      setAdminMessage(fa?"تاریخچه رخدادها دریافت شد.":"Event history loaded.");
    } catch(e) { setAdminMessage(String(e).includes("admin_not_configured")?(fa?"توکن مدیریتی در تنظیمات سرور تعریف نشده است.":"Admin token is not configured on the server."):(fa?"دسترسی رد شد یا ارتباط برقرار نشد.":"Access denied or request failed.")); }
  }
  async function runSimulation(scenario:string) {
    setSimulationLoading(scenario); setSimResult(null);
    try {
      const response=await fetch("/api/resilience/simulate",{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+adminToken},body:JSON.stringify({scenario})});
      const result=await response.json();
      if(!response.ok) throw new Error(result.detail||String(response.status));
      setSimResult((fa?"تمرین رومیزی ثبت شد: ":"Tabletop exercise recorded: ")+result.title+" — "+result.response_plan);
      await loadEvents();
    } catch(e) { setSimResult((fa?"تمرین ثبت نشد: ":"Exercise not recorded: ")+String(e)); }
    finally { setSimulationLoading(null); }
  }


  useEffect(() => {
    let active = true;
    setLoading(true); setError(false);
    fetch("/api/ops/summary?lang=" + (fa ? "fa" : "en"), { cache: "no-store" })
      .then(async r => { if (!r.ok) throw new Error(String(r.status)); return await r.json() as Summary; })
      .then(v => { if (active) setData(v); })
      .catch(() => { if (active) setError(true); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [fa, refresh]);


  useEffect(() => {
    void runLive();
    const timer = window.setInterval(() => { void runLive(); }, 60000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const jobs = data?.source_jobs ?? [];
  const okJobs = jobs.filter(j => j.last_status === "ok").length;
  const failedJobs = jobs.filter(j => j.last_status === "failed").length;
  const maxAge = Math.max(1, ...jobs.map(j => j.age_hours ?? 0));
  const risks = useMemo(() => [
    { id:"R-01", severity:"high", area:fa?"محدودسازی درخواست":"Rate limiting", evidence:fa?"محدودکننده Redis در زمان قطع سرویس، درخواست‌ها را مجاز می‌کند (fail-open).":"Redis rate limiter allows requests when Redis is unavailable (fail-open).", action:fa?"تعریف سیاست fail-open/fail-closed بر اساس حساسیت مسیر؛ هشدار و محدودیت جایگزین مستقل.":"Define route-sensitive fail-open/fail-closed policy, alerting and an independent fallback limiter.", status:fa?"نیازمند اصلاح":"Remediation needed" },
    { id:"R-02", severity:"high", area:fa?"مقیاس‌پذیری محدودکننده":"Limiter scalability", evidence:fa?"محدودکننده حافظه‌ای بین چند worker یا replica شمارنده مشترک ندارد.":"In-memory limiter counters are not shared across workers or replicas.", action:fa?"استفاده از محدودکننده توزیع‌شده با رفتار مشخص هنگام قطعی Redis و آزمون بار چندنمونه‌ای.":"Use a distributed limiter with an explicit Redis-outage policy and multi-replica load tests.", status:fa?"نیازمند آزمون":"Needs validation" },
    { id:"R-03", severity:"medium", area:fa?"پایش زیرساخت ابری":"Cloud infrastructure monitoring", evidence:fa?"پروب HTTP وب و API و پرس‌وجوی دیتابیس از محیط API اکنون فعال است؛ وضعیت پنل مدیریتی ارائه‌دهندگان ابری همچنان متصل نیست.":"HTTP probes for the website and API plus a database query from the API runtime are active; cloud-provider control-plane status remains unconnected.", action:fa?"اتصال کنترل‌پنل‌های ارائه‌دهنده با دسترسی read-only و ثبت مستقل تاریخچه رخداد.":"Connect provider control planes with read-only credentials and independently recorded event history.", status:fa?"پایش جزئی":"Partially monitored" },
    { id:"R-04", severity:"medium", area:fa?"بازیابی پس از بحران":"Disaster recovery", evidence:fa?"وجود Snapshot و checksum به‌تنهایی بازیابی موفق را اثبات نمی‌کند.":"Snapshot presence and checksums alone do not prove successful restoration.", action:fa?"اجرای بازیابی دوره‌ای در محیط جداگانه و ثبت RPO/RTO اندازه‌گیری‌شده.":"Run periodic restores in an isolated environment and record measured RPO/RTO.", status:fa?"آزمون بازیابی لازم":"Restore test required" },
    { id:"R-05", severity:"medium", area:fa?"تاب‌آوری منابع داده":"Source-data resilience", evidence:fa?"منابع داده چرخه انتشار متفاوت دارند و بعضی ممکن است دیر به‌روزرسانی شوند.":"Feeds have different publication cycles and may become stale at different rates.", action:fa?"آستانه تازگی اختصاصی هر منبع، برچسب زمان داده و نمایش صریح وضعیت stale.":"Set source-specific freshness thresholds, data timestamps and explicit stale labels.", status:fa?"پایش جزئی موجود":"Partially monitored" },
  ], [fa]);

  const sections = [
    { id:"architecture", title:fa?"معماری و وابستگی سرویس‌ها":"Service architecture & dependencies", desc:fa?"مسیر منطقی داده از منبع تا کاربر؛ وضعیت عملیاتی فقط از نقاطی که واقعاً اندازه‌گیری می‌شوند نمایش داده می‌شود.":"Logical data path from providers to users. Operational state is shown only where it is actually measured." },
    { id:"risk", title:fa?"دفتر ثبت ریسک فنی":"Technical risk register", desc:fa?"یافته‌های مبتنی بر بازبینی کد، همراه با اقدام اصلاحی و وضعیت اعتبارسنجی.":"Code-review-based findings with remediation actions and validation status." },
    { id:"continuity", title:fa?"تداوم خدمت و بازیابی":"Service continuity & recovery", desc:fa?"اهداف پیشنهادی باید پس از آزمون عملی به مقادیر مصوب تبدیل شوند؛ اعداد فعلی اندازه‌گیری‌شده نیستند.":"Proposed targets must be validated by exercises before being treated as approved or measured." },
    { id:"data", title:fa?"تاب‌آوری و کیفیت داده":"Data resilience & integrity", desc:fa?"پایش تازگی ETL و وضعیت آخرین دریافت منابع از API فعلی اطلس.":"ETL freshness and latest feed status from the Atlas API." },
    { id:"controls", title:fa?"ماتریس کنترل‌های پدافند غیرعامل":"Passive-defense control matrix", desc:fa?"کنترل‌های فنی و سازمانی؛ موارد فاقد شواهد به‌صورت تأییدنشده باقی می‌مانند.":"Technical and organizational controls. Items without evidence remain unverified." },
  ];

  return (
    <main className="page shell resilience-page" dir={fa ? "rtl" : "ltr"}>
      <section className="res-hero">
        <div className="res-hero-copy">
          <p className="res-kicker">GLOBAL HEALTH ATLAS · RESILIENCE ENGINEERING</p>
          <h1>{fa ? "مرکز تاب‌آوری و پدافند غیرعامل" : "Resilience & Passive Defense Center"}</h1>
          <p>{fa ? "نمای فنی، داده‌محور و قابل ممیزی از تداوم خدمت، تاب‌آوری زیرساخت، یکپارچگی داده و آمادگی در برابر اختلال." : "An auditable, data-driven technical view of service continuity, infrastructure resilience, data integrity and disruption readiness."}</p>
          <div className="res-hero-tags"><span>BCP / DR</span><span>RPO · RTO</span><span>Risk register</span><span>Data integrity</span></div>
        </div>
        <div className="res-hero-visual" aria-hidden="true">
          <div className="res-orbit orbit-a"/><div className="res-orbit orbit-b"/><div className="res-orbit orbit-c"/>
          <div className="res-core"><b>GHA</b><span>{fa?"تاب‌آوری":"RESILIENCE"}</span></div>
          <i className="res-node node-a">API</i><i className="res-node node-b">DB</i><i className="res-node node-c">ETL</i><i className="res-node node-d">DR</i>
        </div>
      </section>

      <div className="res-toolbar">
        <div><strong>{fa?"وضعیت ارزیابی":"Assessment state"}</strong><span>{loading ? (fa?"در حال دریافت داده عملیاتی…":"Loading operational data…") : error ? (fa?"داده عملیاتی دریافت نشد":"Operational data unavailable") : (fa?"متصل به API عملیات اطلس":"Connected to Atlas operations API")}</span></div>
        <button className="btn" type="button" onClick={()=>setRefresh(x=>x+1)} disabled={loading}>{fa?"به‌روزرسانی داده‌ها":"Refresh data"}</button>
      </div>
      {error && <div className="res-alert" role="alert">{fa?"اتصال به API عملیات برقرار نشد. شاخص‌های زنده نمایش داده نمی‌شوند؛ وضعیت را سالم فرض نکنید.":"Could not reach the operations API. Live metrics are unavailable; do not interpret this as a healthy state."}</div>}
      <section className="res-section res-live-section">
        <div className="res-section-head"><div><span className="res-index">LIVE / ACTIVE TELEMETRY</span><h2>{fa?"ارزیابی زنده زیرساخت":"Live infrastructure assessment"}</h2><p>{fa?"پروب‌های واقعی HTTP از محیط API به وب‌سایت و endpoint سلامت API، به‌علاوه پرس‌وجوی واقعی دیتابیس. به‌روزرسانی خودکار هر ۶۰ ثانیه هنگام باز بودن صفحه.":"Real HTTP probes from the API runtime to the website and API health endpoint, plus a real database query. Auto-refreshes every 60 seconds while this page is open."}</p></div><button className="btn" type="button" onClick={()=>void runLive()} disabled={liveLoading}>{liveLoading?(fa?"در حال بررسی…":"Checking…"):(fa?"اجرای ارزیابی زنده":"Run live assessment")}</button></div>
        <div className="res-live-banner"><div><span className="res-live-pulse"/><b>{fa?"وضعیت کلی ارزیابی":"Overall assessment"}</b></div><strong className={live?.assessment==="healthy"?"good":live?.assessment==="degraded"?"bad":"neutral"}>{!live?(fa?"هنوز بررسی نشده":"Not assessed"):live.assessment==="healthy"?(fa?"پاسخ‌گو":"Responsive"):live.assessment==="degraded"?(fa?"اختلال مشاهده شد":"Degraded"):(fa?"نامشخص":"Unknown")}</strong><small>{live?time(live.assessed_at,fa):(fa?"بدون داده":"No data")}</small></div>
        <div className="res-live-grid">{(live?.checks??[]).map(check=><article className="res-live-card" key={check.component}><div><b>{check.label}</b><span className={"res-live-status "+(check.status==="healthy"?"is-good":check.status==="degraded"?"is-bad":"is-unknown")}>{check.status}</span></div><strong>{check.latency_ms==null?"—":fmt(check.latency_ms,fa)+(fa?" میلی‌ثانیه":" ms")}</strong><small>{check.http_status==null?(check.error_type||check.evidence):"HTTP "+check.http_status+" · "+check.evidence}</small><small>{time(check.checked_at,fa)}</small></article>)}</div>
        <ul className="res-live-limitations">{(live?.limitations??[fa?"ارزیابی هنوز اجرا نشده است.":"Assessment has not run yet."]).map((item,i)=><li key={i}>{item}</li>)}</ul><p className="res-footnote">{fa?"ثبت تغییر وضعیت در دیتابیس: ":"Database event persistence: "}{live?.event_persistence??"—"}</p>
      </section>

      <section className="res-section res-admin-section">
        <div className="res-section-head"><div><span className="res-index">ADMIN / AUDIT & EXERCISES</span><h2>{fa?"کنسول مدیریتی، تاریخچه رخداد و تمرین بحران":"Admin console, incident history & crisis exercises"}</h2><p>{fa?"جزئیات رخداد و ثبت تمرین‌ها فقط با توکن مدیریتی سمت سرور در دسترس است. توکن فقط در حافظه همین صفحه استفاده می‌شود.":"Incident history and exercise logging require a server-configured admin token. The token is used only in this page's memory."}</p></div></div>
        <div className="res-admin-auth"><label htmlFor="res-admin-token">{fa?"توکن مدیریتی":"Admin bearer token"}</label><input id="res-admin-token" type="password" autoComplete="off" value={adminToken} onChange={e=>setAdminToken(e.target.value)} placeholder={fa?"توکن تعریف‌شده در RESILIENCE_ADMIN_TOKEN":"Value configured as RESILIENCE_ADMIN_TOKEN"}/><button className="btn" type="button" disabled={!adminToken} onClick={()=>void loadEvents()}>{fa?"بارگذاری تاریخچه":"Load event history"}</button></div>
        {adminMessage&&<p className="res-admin-message" role="status">{adminMessage}</p>}
        <div className="res-scenario-grid">
          {[
            ["database_outage",fa?"قطع دیتابیس":"Database outage"],
            ["api_outage",fa?"اختلال API":"API disruption"],
            ["feed_outage",fa?"قطع منبع داده":"Data-feed outage"],
            ["backup_restore",fa?"تمرین بازیابی پشتیبان":"Backup recovery exercise"],
            ["cloud_region",fa?"اختلال منطقه ابری":"Cloud-region disruption"]
          ].map(([key,label])=><button type="button" className="res-scenario-button" key={key} disabled={!adminToken||simulationLoading!==null} onClick={()=>void runSimulation(key)}><b>{label}</b><span>{simulationLoading===key?(fa?"در حال ثبت…":"Recording…"):(fa?"اجرای تمرین رومیزی امن":"Run safe tabletop exercise")}</span></button>)}
        </div>
        {simResult&&<div className="res-simulation-result">{simResult}</div>}
        <div className="res-events-head"><b>{fa?"آخرین رخدادها و تغییر وضعیت‌ها":"Recent incidents & state transitions"}</b><span>{events.length} {fa?"رویداد":"events"}</span></div>
        {events.length===0?<p className="res-footnote">{fa?"برای مشاهده تاریخچه، توکن مدیریتی را وارد و بارگذاری کنید.":"Enter the admin token and load the event history to view records."}</p>:<div className="res-events-list">{events.map(event=><article className="res-event-row" key={event.id}><span>{event.event_type}</span><b>{event.summary}</b><strong>{event.status}</strong><small>{event.component} · {time(event.created_at,fa)}</small></article>)}</div>}
        <p className="res-footnote">{fa?"تمرین‌ها فقط سناریو را ثبت می‌کنند؛ هیچ سرویس خاموش، دیتابیسی تغییر یا failover واقعی اجرا نمی‌شود.":"Exercises record tabletop scenarios only; they do not stop services, modify databases or trigger real failover."}</p>
      </section>


      <section className="res-kpi-grid" aria-label={fa?"شاخص‌های عملیاتی":"Operational indicators"}>
        <article className="res-kpi"><span>{fa?"پایگاه داده":"Database"}</span><strong className={data?.database==="ready"?"good":data?"bad":"neutral"}>{loading?"…":data?.database==="ready"?(fa?"آماده":"Ready"):data?.database??"—"}</strong><small>{fa?"بررسی اتصال در زمان درخواست":"Connectivity at request time"}</small></article>
        <article className="res-kpi"><span>{fa?"فرایندهای موفق دریافت":"Successful ETL feeds"}</span><strong>{loading?"…":fmt(okJobs,fa)} <em>/ {fmt(jobs.length,fa)}</em></strong><small>{fa?"بر اساس آخرین وضعیت ثبت‌شده":"Based on last recorded status"}</small></article>
        <article className="res-kpi"><span>{fa?"فرایندهای ناموفق":"Failed feeds"}</span><strong className={failedJobs?"bad":"good"}>{loading?"…":fmt(failedJobs,fa)}</strong><small>{fa?"خطاهای ثبت‌شده در آخرین وضعیت":"Failures in latest recorded state"}</small></article>
        <article className="res-kpi"><span>{fa?"تعداد مشاهدات":"Observations"}</span><strong>{loading?"…":fmt(data?.counts?.observations,fa)}</strong><small>{fa?"حجم داده موجود در اطلس":"Records currently in Atlas"}</small></article>
      </section>

      <section className="res-section">
        <div className="res-section-head"><div><span className="res-index">01 / SYSTEM MODEL</span><h2>{fa?"نقشه معماری و وابستگی":"Architecture & dependency map"}</h2><p>{fa?"مدل منطقی فعلی؛ پیکان‌ها مسیر جریان داده را نشان می‌دهند، نه تضمین دسترس‌پذیری هر ارائه‌دهنده.":"Current logical model. Arrows show data flow, not guaranteed provider availability."}</p></div><span className="res-legend"><i/> {fa?"جریان داده":"Data flow"}</span></div>
        <div className="res-architecture">
          <div className="res-arch-lane">
            <div className="res-arch-node provider"><b>WHO · CDC · OWID</b><span>{fa?"منابع داده بیرونی":"External data providers"}</span><small>{fa?"وابسته به انتشار منبع":"Provider-dependent cadence"}</small></div>
            <div className="res-arrow">←</div>
            <div className="res-arch-node pipeline"><b>GitHub Actions · ETL</b><span>{fa?"دریافت، اعتبارسنجی و ورود داده":"Ingestion, validation & ETL"}</span><small>{fa?"زمان‌بندی و اجرای دستی":"Scheduled / manual runs"}</small></div>
            <div className="res-arrow">←</div>
            <div className="res-arch-node database"><b>Neon · PostgreSQL</b><span>{fa?"ذخیره‌سازی و نسخه پشتیبان":"Storage & backups"}</span><small>{fa?"سلامت اتصال از API بررسی می‌شود":"DB connectivity checked via API"}</small></div>
          </div>
          <div className="res-arch-branch"><span>{fa?"مسیر ارائه خدمت":"Serving path"}</span></div>
          <div className="res-arch-lane serving">
            <div className="res-arch-node edge"><b>Vercel · Next.js</b><span>{fa?"رابط کاربری و لایه وب":"Web UI & frontend"}</span><small>{fa?"پروب زنده از محیط API":"Live probe from API runtime"}</small></div>
            <div className="res-arrow">←</div>
            <div className="res-arch-node api"><b>Render · FastAPI</b><span>{fa?"API، محدودسازی و منطق سرویس":"API, rate limiting & service logic"}</span><small>{fa?"سلامت دیتابیس از endpoint عملیات":"DB health via operations endpoint"}</small></div>
            <div className="res-arrow">←</div>
            <div className="res-arch-node consumers"><b>{fa?"کاربران و پژوهشگران":"Users & researchers"}</b><span>{fa?"وب، خروجی داده و ابزارها":"Web, data exports & tools"}</span><small>{fa?"سطح عمومی":"Public-facing"}</small></div>
          </div>
          <div className="res-arch-caption">{fa?"نقطه شکست مهم: مسیرهای مشترک شبکه، API و دیتابیس می‌توانند چند قابلیت را هم‌زمان تحت تأثیر قرار دهند.":"Potential shared failure domains: network, API and database paths can affect multiple capabilities at once."}</div>
        </div>
      </section>

      <section className="res-section">
        <div className="res-section-head"><div><span className="res-index">02 / LIVE TELEMETRY</span><h2>{fa?"تازگی منابع و سلامت جریان داده":"Source freshness & pipeline health"}</h2><p>{fa?"نمودار بر پایه age_hours و آخرین وضعیت ثبت‌شده در API است؛ زمان قدیمی‌تر الزاماً به معنی خرابی نیست و باید با چرخه انتشار منبع سنجیده شود.":"Chart uses age_hours and last recorded API status. Older data is not automatically a failure; interpret against each provider's reporting cadence."}</p></div><Link href={`/${locale}/ops`}>{fa?"جزئیات عملیات اطلس ←":"Atlas operations →"}</Link></div>
        {!jobs.length && <div className="res-empty">{loading?(fa?"در حال بارگذاری…":"Loading…"):(fa?"داده‌ای برای نمایش وجود ندارد.":"No feed telemetry available.")}</div>}
        <div className="res-feed-list">{jobs.map(job=><div className="res-feed-row" key={job.job}><div className="res-feed-name"><b>{job.job}</b><small>{time(job.last_ok,fa)}</small></div><div className="res-feed-track"><i style={{width:`${Math.max(2,Math.min(100,((job.age_hours??0)/maxAge)*100))}%`}} className={job.last_status==="failed"?"failed":job.last_status==="ok"?"healthy":"unknown"}/></div><div className="res-feed-meta"><b className={job.last_status==="ok"?"good":job.last_status==="failed"?"bad":"neutral"}>{job.last_status}</b><span>{job.age_hours==null?"—":fmt(job.age_hours,fa)+(fa?" ساعت":" h")}</span></div></div>)}</div>
        <p className="res-footnote">{fa?"نوارها مقیاس نسبی سن داده را در همین مجموعه نشان می‌دهند؛ آستانه هشدار باید برای هر منبع جداگانه تعریف شود.":"Bars show relative data age within this feed set; alert thresholds should be configured per source."}</p>
      </section>

      <section className="res-section">
        <div className="res-section-head"><div><span className="res-index">03 / RISK ENGINEERING</span><h2>{fa?"دفتر ثبت ریسک و اقدامات اصلاحی":"Risk register & remediation"}</h2><p>{fa?"اولویت‌بندی اولیه بر اساس بازبینی کد و معماری؛ امتیاز احتمال و پیامد تا زمان ارزیابی رسمی به‌صورت عددی جعل نمی‌شود.":"Initial prioritization from code and architecture review. Likelihood and impact scores are not fabricated before a formal assessment."}</p></div></div>
        <div className="res-risk-list">{risks.map(r=><article className="res-risk-card" key={r.id}><div className="res-risk-id">{r.id}<span className={`severity ${r.severity}`}>{r.severity.toUpperCase()}</span></div><div className="res-risk-body"><h3>{r.area}</h3><p>{r.evidence}</p><div className="res-remediation"><b>{fa?"اقدام پیشنهادی":"Recommended action"}</b><span>{r.action}</span></div></div><div className="res-risk-state">{r.status}</div></article>)}</div>
      </section>

      <section className="res-section">
        <div className="res-section-head"><div><span className="res-index">04 / BUSINESS CONTINUITY</span><h2>{fa?"تداوم خدمت و اهداف بازیابی":"Business continuity & recovery objectives"}</h2><p>{fa?"این مقادیر صرفاً هدف اولیه برای طراحی تمرین هستند؛ تا زمان اجرای آزمون، RTO و RPO واقعی نامشخص‌اند.":"These are initial exercise-design targets only. Actual RTO and RPO remain unknown until measured in a restore exercise."}</p></div></div>
        <div className="res-recovery-grid">
          <article className="res-recovery-card"><span>RTO</span><strong>4h*</strong><b>{fa?"هدف پیشنهادی بازیابی خدمت":"Proposed service recovery target"}</b><p>{fa?"مدت هدف برای بازگرداندن قابلیت‌های حیاتی پس از اختلال.":"Target time to restore critical capabilities after disruption."}</p></article>
          <article className="res-recovery-card"><span>RPO</span><strong>1h*</strong><b>{fa?"هدف پیشنهادی نقطه بازیابی":"Proposed recovery point target"}</b><p>{fa?"حداکثر بازه هدف برای از دست رفتن داده؛ وابسته به برنامه پشتیبان‌گیری.":"Target maximum data-loss window, dependent on backup cadence."}</p></article>
          <article className="res-recovery-card"><span>DR</span><strong>{fa?"نیازمند آزمون":"Test required"}</strong><b>{fa?"بازیابی در محیط جداگانه":"Isolated recovery environment"}</b><p>{fa?"بازیابی دیتابیس و اعتبارسنجی داده بدون دستکاری Production.":"Restore and validate the database without touching production."}</p></article>
        </div>
        <p className="res-footnote">{fa?"* اعداد ۴ ساعت و ۱ ساعت اهداف پیشنهادی نمونه‌اند، نه SLA مصوب یا نتیجه آزمون. باید با مالک سرویس و نیازهای عملیاتی نهایی شوند.":"* 4h and 1h are illustrative proposed targets, not approved SLAs or measured results. Confirm with service owners and operational requirements."}</p>
      </section>

      <section className="res-section">
        <div className="res-section-head"><div><span className="res-index">05 / CONTROL ASSURANCE</span><h2>{fa?"ماتریس کنترل‌ها و شواهد":"Control assurance matrix"}</h2><p>{fa?"وضعیت «تأییدنشده» یعنی هنوز شواهد فنی کافی ثبت نشده است؛ نه اینکه الزاماً کنترل وجود ندارد.":"Unverified means sufficient technical evidence has not yet been recorded; it does not prove the control is absent."}</p></div></div>
        <div className="res-control-grid">
          {[
            ["SEC","MFA و حداقل دسترسی مدیران","Admin MFA & least privilege"],
            ["NET","محدودسازی و محافظت لایه شبکه","Network protection & rate limits"],
            ["BKP","پشتیبان مستقل و تغییرناپذیر","Independent immutable backups"],
            ["DR","آزمون بازیابی مستند","Documented restore exercises"],
            ["MON","پایش مستقل و هشدار خارج از باند","Independent monitoring & alerting"],
            ["IR","فرایند پاسخ به رخداد و ثبت شواهد","Incident response & evidence logging"],
            ["SUP","ارزیابی وابستگی و تأمین‌کنندگان","Supplier and dependency assurance"],
            ["DAT","کنترل تمامیت و منشأ داده","Data integrity & provenance"],
          ].map(([code,faLabel,enLabel])=><article className="res-control" key={code}><span>{code}</span><div><b>{fa?faLabel:enLabel}</b><small>{fa?"وضعیت: تأییدنشده · شواهد لازم است":"Status: Unverified · evidence required"}</small></div><i>?</i></article>)}
        </div>
      </section>

      <section className="res-section res-accordion-section">
        <div className="res-section-head"><div><span className="res-index">06 / TECHNICAL PLAYBOOK</span><h2>{fa?"راهنمای فنی و سناریوهای بحران":"Technical playbook & disruption scenarios"}</h2><p>{fa?"برای مشاهده جزئیات هر حوزه باز کنید.":"Expand each domain for technical details."}</p></div></div>
        {sections.map(s=><article className="res-accordion" key={s.id}><button type="button" aria-expanded={expanded===s.id} onClick={()=>setExpanded(expanded===s.id?null:s.id)}><span>{s.title}<small>{s.desc}</small></span><b>{expanded===s.id?"−":"+"}</b></button>{expanded===s.id&&<div className="res-accordion-content">
          {s.id==="architecture"&&<ul><li>{fa?"مرز اعتماد بین رابط عمومی، API، دیتابیس و سرویس‌های بیرونی مستند شود.":"Document trust boundaries between public UI, API, database and external services."}</li><li>{fa?"مسیر مستقیم دسترسی به مبدأ API و امکان عبور از کنترل‌های لبه بررسی شود.":"Verify direct-origin reachability and whether edge protections can be bypassed."}</li><li>{fa?"وابستگی DNS، گواهی TLS، شبکه و ارائه‌دهنده ابری در نقشه ثبت شود.":"Map DNS, TLS, network and cloud-provider dependencies."}</li></ul>}
          {s.id==="risk"&&<ul><li>{fa?"برای هر ریسک، مالک، احتمال، پیامد، سطح ریسک ذاتی و باقیمانده تعیین شود.":"Assign an owner, likelihood, impact, inherent risk and residual risk to each item."}</li><li>{fa?"هر اقدام اصلاحی باید دارای معیار پذیرش و مدرک آزمون باشد.":"Every remediation must have acceptance criteria and test evidence."}</li></ul>}
          {s.id==="continuity"&&<ul><li>{fa?"سناریو: قطع دیتابیس؛ نمایش پیام وضعیت، توقف کنترل‌شده نوشتن و بازیابی از نسخه تأییدشده.":"Scenario: database outage; show service status, stop unsafe writes and restore from a verified backup."}</li><li>{fa?"سناریو: قطع منبع داده؛ آخرین داده معتبر با برچسب تاریخ و هشدار کهنگی نمایش داده شود.":"Scenario: feed outage; retain last-known-good data with its timestamp and a stale-data warning."}</li><li>{fa?"سناریو: اختلال API؛ صفحه وضعیت و محتوای آموزشی ضروری تا حد امکان مستقل باقی بمانند.":"Scenario: API disruption; status and essential static guidance should remain independently available."}</li></ul>}
          {s.id==="data"&&<ul><li>{fa?"تازگی داده باید بر اساس تناوب واقعی هر منبع سنجیده شود، نه یک آستانه واحد.":"Measure freshness against each provider's actual publication cadence, not one global threshold."}</li><li>{fa?"نسخه داده، checksum، منشأ و زمان دریافت در هر خروجی قابل ردیابی باشد.":"Make data version, checksum, provenance and ingestion time traceable in every export."}</li><li>{fa?"داده آزمایشی یا مصنوعی از داده واقعی تفکیک آشکار داشته باشد.":"Clearly separate synthetic/demo data from observed data."}</li></ul>}
          {s.id==="controls"&&<ul><li>{fa?"برای MFA، بکاپ، بازیابی، پایش، پاسخ رخداد و مدیریت دسترسی شواهد قابل ممیزی نگهداری شود.":"Retain auditable evidence for MFA, backups, recovery, monitoring, incident response and access management."}</li><li>{fa?"کنترل‌های عمومی و اطلاعات حساس عملیاتی در دو سطح دسترسی جدا نگهداری شوند.":"Separate public controls reporting from sensitive operational details using distinct access levels."}</li></ul>}
        </div>}</article>)}
      </section>

      <div className="res-disclaimer"><b>{fa?"حدود تفسیر":"Interpretation boundary"}</b><p>{fa?"این داشبورد ابزار ارزیابی و برنامه‌ریزی تاب‌آوری است، نه گواهی امنیت، ممیزی رسمی یا تضمین دسترس‌پذیری. وضعیت‌هایی که به منبع زنده متصل نیستند صریحاً تأییدنشده نمایش داده می‌شوند. هیچ آزمون مخرب یا تغییری در Production از این صفحه اجرا نمی‌شود.":"This dashboard supports resilience assessment and planning; it is not a security certification, formal audit or availability guarantee. Controls without live evidence are explicitly unverified. No destructive test or production change is initiated from this page."}</p></div>
    </main>
  );
}
