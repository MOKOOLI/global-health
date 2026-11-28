"use client";

import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import type { CountryItem, DiseaseDetail, DiseaseItem, TrendResp } from "@/lib/types";
import TrendChart from "@/components/TrendChart";

function saveText(filename: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], {type}));
  const a = document.createElement("a"); a.href=url; a.download=filename; a.click(); URL.revokeObjectURL(url);
}
export default function ResearchReportPage() {
  const { locale } = useLocale(); const fa = locale === "fa";
  const diseases = useApi<DiseaseItem[]>("/diseases", {lang:locale,only_with_data:true});
  const countries = useApi<CountryItem[]>("/countries", {lang:locale});
  const [disease,setDisease] = useState(""); const [indicator,setIndicator] = useState("");
  const [iso,setIso] = useState("IRN"); const [from,setFrom] = useState(""); const [to,setTo] = useState("");
  const [author,setAuthor] = useState(""); const [accessed,setAccessed] = useState(new Date().toISOString().slice(0,10));
  const detail = useApi<DiseaseDetail>(disease ? "/diseases/"+disease : null,{lang:locale});
  const trend = useApi<TrendResp>(indicator ? "/indicators/"+indicator+"/trend" : null,{countries:iso,lang:locale});
  const selected = detail.data?.indicators.find(x=>x.code===indicator) ?? trend.data?.indicator;
  const series = useMemo(()=> (trend.data?.series ?? []).map(s=>({...s,points:s.points.filter(p=>(!from||p.year>=Number(from))&&(!to||p.year<=Number(to)))})),[trend.data,from,to]);
  const points = series.flatMap(s=>s.points); const sorted=[...points].sort((a,b)=>a.year-b.year);
  const first=sorted[0]; const last=sorted[sorted.length-1];
  const countryName = countries.data?.find(c=>c.iso3===iso)?.name ?? iso;
  const title = (fa ? "گزارش پژوهشی اطلس سلامت جهانی: " : "Global Health Atlas research report: ") + (selected?.name ?? "indicator") + " — " + countryName;
  const citation = selected?.source.citation || "Global Health Atlas. (n.d.). "+(selected?.name ?? "Indicator")+" — "+countryName+" [Data dashboard]. Retrieved "+accessed+", from https://global-health-nu.vercel.app/"+locale+"/research-report";
  const ris = "TY  - DATA\\nTI  - "+(selected?.name ?? "Health indicator")+" — "+countryName+"\\nAU  - Global Health Atlas\\nPY  - n.d.\\nDA  - "+accessed+"\\nUR  - https://global-health-nu.vercel.app/"+locale+"/research-report\\nN1  - Indicator code: "+indicator+"; country ISO3: "+iso+"; source: "+(selected?.source.name ?? "not recorded")+"; licence: "+(selected?.source.license ?? "not recorded")+"\\nER  -";
  const sourceUrl = selected?.source.url;
  const reportAuthor = author.trim();
  const bibtex = "@misc{globalhealthatlas_"+(indicator||"indicator")+"_"+iso.toLowerCase()+",\n  title = {"+title.replace(/[{}]/g,"")+"},\n  author = {{Global Health Atlas}},\n  year = {n.d.},\n  url = {https://global-health-nu.vercel.app/"+locale+"/research-report},\n  note = {Retrieved "+accessed+"; indicator code: "+indicator+"; country ISO3: "+iso+"; source: "+(selected?.source.name ?? "not recorded")+"}\n}";
  const downloadBib = ()=>saveText("global-health-atlas-citation.bib",bibtex,"text/plain");
  return <main className="shell page">
    <p className="eyebrow">{fa?"گزارش پژوهشی · استنادپذیری · بازتولیدپذیری":"RESEARCH REPORT · CITATION · REPRODUCIBILITY"}</p>
    <h1>{fa?"سازنده گزارش پژوهشی":"Research report builder"}</h1>
    <p className="lead">{fa?"گزارش توصیفی از داده‌های موجود اطلس بسازید، نمودار و فراداده را همراه کنید و برای PDF یا استناد پژوهشی آماده کنید.":"Build a descriptive report from Atlas observations, include charts and provenance metadata, and prepare it for PDF printing and citation."}</p>
    <section className="card no-print">
      <h2>{fa?"۱. تنظیم گزارش":"1. Configure report"}</h2>
      <div className="controls">
        <label><span>{fa?"بیماری":"Disease"}</span><select value={disease} onChange={e=>{setDisease(e.target.value);setIndicator("");}}><option value="">—</option>{(diseases.data??[]).map(d=><option key={d.slug} value={d.slug}>{d.name}</option>)}</select></label>
        <label><span>{fa?"شاخص":"Indicator"}</span><select value={indicator} onChange={e=>setIndicator(e.target.value)} disabled={!detail.data}><option value="">—</option>{(detail.data?.indicators??[]).map(i=><option key={i.code} value={i.code}>{i.name} ({i.code})</option>)}</select></label>
        <label><span>{fa?"کشور":"Country"}</span><select value={iso} onChange={e=>setIso(e.target.value)}>{(countries.data??[]).map(c=><option key={c.iso3} value={c.iso3}>{c.name} ({c.iso3})</option>)}</select></label>
        <label><span>{fa?"از سال":"From year"}</span><input type="number" value={from} onChange={e=>setFrom(e.target.value)} /></label>
        <label><span>{fa?"تا سال":"To year"}</span><input type="number" value={to} onChange={e=>setTo(e.target.value)} /></label>
        <label><span>{fa?"نام نویسنده (اختیاری)":"Author (optional)"}</span><input value={author} onChange={e=>setAuthor(e.target.value)} /></label>
        <label><span>{fa?"تاریخ دسترسی":"Access date"}</span><input type="date" value={accessed} onChange={e=>setAccessed(e.target.value)}/></label>
      </div>
      <div style={{display:"flex",gap:10,flexWrap:"wrap",marginTop:14}}>
        <button type="button" className="button" onClick={()=>window.print()} disabled={!indicator||!trend.data}>{fa?"چاپ / ذخیره PDF":"Print / Save as PDF"}</button>
        <button type="button" className="button secondary" onClick={downloadBib} disabled={!indicator}>{fa?"دریافت BibTeX":"Download BibTeX"}</button>
        <button type="button" className="button secondary" onClick={()=>saveText("global-health-atlas-citation.txt",citation,"text/plain")} disabled={!indicator}>{fa?"دریافت استناد":"Download citation"}</button>\n        <button type="button" className="button secondary" onClick={()=>saveText("global-health-atlas-citation.ris",ris,"application/x-research-info-systems")} disabled={!indicator}>{fa?"دریافت RIS":"Download RIS"}</button>
      </div>
      <p className="muted small">{fa?"برای PDF در پنجره چاپ مرورگر، مقصد Save as PDF را انتخاب کنید؛ این صفحه PDF را مستقیماً روی سرور تولید نمی‌کند.":"Choose “Save as PDF” in your browser print dialog. This page does not generate a server-side PDF."}</p>
    </section>
    {indicator && trend.loading && <p role="status">{fa?"در حال دریافت مشاهدات…":"Loading observations…"}</p>}
    {trend.error && <p className="error" role="alert">{trend.error}</p>}
    {indicator && trend.data && <article className="card research-print" style={{marginTop:20}}>
      <p className="eyebrow">GLOBAL HEALTH ATLAS · RESEARCH OUTPUT</p><h2>{title}</h2>
      <p className="muted small">{fa?"تاریخ تهیه":"Prepared"}: {accessed} · {fa?"کشور":"Country"}: {countryName} ({iso})</p><hr/>
      <h3>{fa?"خلاصه داده":"Data summary"}</h3>
      <p>{fa?"این گزارش مشاهدات موجود برای شاخص ":"This report summarizes available observations for "}“{selected?.name ?? indicator}” {fa?"در ":"in "}{countryName}. {fa?"تعداد مشاهدات: ":"Observations: "}{points.length}.</p>
      <div className="grid-cards">
        <section className="card"><h3>{fa?"تعداد مشاهدات":"Observations"}</h3><strong>{points.length}</strong></section>
        <section className="card"><h3>{fa?"اولین مقدار":"First value"}</h3><strong>{first ? first.value+" ("+first.year+")" : "—"}</strong></section>
        <section className="card"><h3>{fa?"آخرین مقدار":"Last value"}</h3><strong>{last ? last.value+" ("+last.year+")" : "—"}</strong></section>
        <section className="card"><h3>{fa?"واحد":"Unit"}</h3><strong>{selected?.unit ?? "—"}</strong></section>
      </div>
      <h3>{fa?"نمودار روند":"Trend chart"}</h3>
      {series.some(s=>s.points.length) ? <TrendChart series={series.filter(s=>s.points.length)} unitLabel={selected?.unit??""} forecastLabel="" height={360} fontFamily="Vazirmatn Variable, system-ui, sans-serif"/> : <p>{fa?"در بازه انتخاب‌شده مشاهده‌ای وجود ندارد.":"No observations in the selected time window."}</p>}
      <h3>{fa?"روش و فراداده":"Methods and provenance"}</h3>
      <dl className="definition-list">
        <dt>{fa?"کد شاخص":"Indicator code"}</dt><dd>{indicator}</dd><dt>{fa?"سنجه":"Measure"}</dt><dd>{selected?.measure??"—"}</dd>
        <dt>{fa?"منبع":"Source"}</dt><dd>{selected?.source.name??"—"}</dd><dt>{fa?"مجوز":"Licence"}</dt><dd>{selected?.source.license??(fa?"ثبت نشده":"Not recorded")}</dd>
        <dt>{fa?"داده مصنوعی":"Synthetic data"}</dt><dd>{selected?.source.is_synthetic?(fa?"بله؛ داده آزمایشی":"Yes; demo data"):(fa?"طبق فراداده منبع علامت‌گذاری نشده":"Not flagged by source metadata")}</dd>
        <dt>{fa?"سال‌های مشاهده‌شده":"Observed years"}</dt><dd>{points.length?Math.min(...points.map(p=>p.year))+"–"+Math.max(...points.map(p=>p.year)):"—"}</dd>
      </dl>
      <h3>{fa?"محدودیت‌ها":"Limitations"}</h3>
      <p>{fa?"این خروجی توصیفی است. تغییر اولین تا آخرین مقدار، آزمون معناداری آماری یا رابطه علّی نیست. تفاوت تعریف‌ها، پوشش، ساختار سنی، استانداردسازی و کیفیت منبع می‌تواند مقایسه را محدود کند. داده مفقود صفر نیست. مستندات منبع اصلی را بررسی کنید.":"This is descriptive output. First-to-last change is not a significance test or causal relationship. Differences in definitions, coverage, age structure, standardization and source quality may limit comparability. Missing data are not zero. Consult original source documentation."}</p>
      <h3>{fa?"استناد منبع":"Source citation"}</h3><p>{citation}</p>{sourceUrl&&<p><a href={sourceUrl} target="_blank" rel="noreferrer">{fa?"مشاهده منبع اصلی":"Open original source"} ↗</a></p>}<h3>{fa?"فراداده نویسنده گزارش":"Report metadata"}</h3><p>{reportAuthor || (fa?"نام نویسنده وارد نشده":"No report author supplied")}</p><h3>RIS</h3><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{ris}</pre><h3>BibTeX</h3><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{bibtex}</pre>
      <p className="muted small">{fa?"تهیه‌شده با Global Health Atlas":"Generated with Global Health Atlas"} · https://global-health-nu.vercel.app</p>
    </article>}
  </main>;
}
