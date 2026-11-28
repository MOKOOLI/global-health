"use client";
import { useState } from "react";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";

type Item={code:string;name:string;disease?:string|null;source:string;source_license?:string|null;synthetic:boolean;observations:number;countries:number;year_min:number;year_max:number};
type Catalogue={items:Item[]};
type Provenance={
 indicator:{code:string;name:string;measure:string;unit:string;external_code?:string|null;external_name?:string|null;age_standardized:boolean;higher_is_worse:boolean;disease?:string|null};
 source:{code:string;name:string;url?:string|null;citation?:string|null;license?:string|null;is_synthetic:boolean;license_recorded:boolean;url_recorded:boolean;citation_recorded:boolean};
 dataset:{observations:number;countries_with_data:number;countries_in_catalogue:number;country_coverage_pct:number;year_min:number|null;year_max:number|null;last_retrieved_at:string|null;content_fingerprint:string;fingerprint_method:string;quality_counts:Record<string,number>;sex_groups:string[];age_groups:string[]};
 country_coverage:{iso3:string;name:string;observations:number;year_min:number;year_max:number;last_retrieved_at:string|null;quality_counts:Record<string,number>}[];
 limitations:string[];
};
function dateLabel(v:string|null,fa:boolean){if(!v)return fa?"ثبت نشده":"Not recorded";const d=new Date(v);return Number.isNaN(d.getTime())?v:new Intl.DateTimeFormat(fa?"fa-IR":"en-US",{dateStyle:"medium",timeStyle:"short",timeZone:"UTC"}).format(d)+" UTC";}
function csvCell(v:unknown){return '"'+String(v??"").replace(/"/g,'""')+'"';}
function download(name:string,rows:unknown[][]){const body="\\uFEFF"+rows.map(r=>r.map(csvCell).join(",")).join("\\r\\n");const url=URL.createObjectURL(new Blob([body],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download=name;a.click();URL.revokeObjectURL(url);}
export default function ProvenancePage(){
 const {locale}=useLocale();const fa=locale==="fa";
 const cat=useApi<Catalogue>("/coverage",{lang:locale});
 const [code,setCode]=useState("");
 const [q,setQ]=useState("");
 const report=useApi<Provenance>(code?"/indicators/"+encodeURIComponent(code)+"/provenance":null,{lang:locale});
 const list=(cat.data?.items??[]).filter(x=>!q||[x.code,x.name,x.disease,x.source].join(" ").toLowerCase().includes(q.toLowerCase()));
 const p=report.data;
 const quality=Object.entries(p?.dataset.quality_counts??{}).sort((a,b)=>b[1]-a[1]);
 const fmt=(n:number)=>new Intl.NumberFormat(fa?"fa-IR":"en-US").format(n);
 return <main className="shell page">
  <p className="eyebrow">{fa?"ردیابی منبع · نسخه داده · پوشش کشور":"SOURCE TRACEABILITY · DATA VERSION · COUNTRY COVERAGE"}</p>
  <h1>{fa?"شناسنامه منشأ و نسخه داده":"Data provenance & version registry"}</h1>
  <p className="lead">{fa?"برای هر شاخص، منبع ثبت‌شده، مجوز و استناد، پوشش کشورها، تاریخ آخرین ورود داده و اثرانگشت محتوای فعلی را بررسی کنید. این شناسنامه جایگزین تأیید مستقل ناشر داده نیست.":"Inspect each indicator’s registered source, licence and citation, country coverage, latest ingestion timestamp and current-content fingerprint. This record does not independently verify the data provider."}</p>
  <section className="card">
   <h2>{fa?"انتخاب شاخص":"Select an indicator"}</h2>
   <div className="controls">
    <label><span>{fa?"جست‌وجو":"Search"}</span><input value={q} onChange={e=>setQ(e.target.value)} placeholder={fa?"نام، کد، بیماری یا منبع":"Name, code, disease or source"}/></label>
    <label><span>{fa?"شاخص":"Indicator"}</span><select value={code} onChange={e=>setCode(e.target.value)}><option value="">—</option>{list.map(x=><option key={x.code} value={x.code}>{x.name} · {x.code}</option>)}</select></label>
   </div>
   {cat.loading&&<p>{fa?"در حال دریافت کاتالوگ…":"Loading indicator catalogue…"}</p>}
   {cat.error&&<p className="error" role="status">{cat.error}</p>}
  </section>
  {report.loading&&<p role="status">{fa?"در حال دریافت شناسنامه شاخص…":"Loading provenance record…"}</p>}
  {report.error&&<p className="error" role="alert">{report.error}</p>}
  {p&&<>
   <section className="grid-cards" style={{marginTop:20}}>
    <article className="card"><h3>{fa?"تعداد مشاهدات":"Observations"}</h3><strong>{fmt(p.dataset.observations)}</strong></article>
    <article className="card"><h3>{fa?"کشورهای دارای داده":"Countries with data"}</h3><strong>{fmt(p.dataset.countries_with_data)} / {fmt(p.dataset.countries_in_catalogue)}</strong></article>
    <article className="card"><h3>{fa?"پوشش کاتالوگ":"Catalogue coverage"}</h3><strong>{p.dataset.country_coverage_pct}%</strong></article>
    <article className="card"><h3>{fa?"اثر انگشت محتوا":"Content fingerprint"}</h3><strong style={{fontSize:"1rem",overflowWrap:"anywhere"}}>{p.dataset.content_fingerprint}</strong></article>
   </section>
   <section className="card" style={{marginTop:20}}>
    <div style={{display:"flex",justifyContent:"space-between",gap:12,flexWrap:"wrap"}}><h2>{p.indicator.name}</h2><button type="button" className="button secondary" onClick={()=>download("gha-"+code+"-country-provenance.csv",[["iso3","country","observations","year_min","year_max","last_retrieved_at","quality_counts"],...p.country_coverage.map(c=>[c.iso3,c.name,c.observations,c.year_min,c.year_max,c.last_retrieved_at,JSON.stringify(c.quality_counts)])])}>{fa?"دریافت پوشش کشورها CSV":"Export country provenance CSV"}</button></div>
    <dl className="definition-list">
     <dt>{fa?"کد شاخص":"Indicator code"}</dt><dd>{p.indicator.code}</dd>
     <dt>{fa?"بیماری":"Disease"}</dt><dd>{p.indicator.disease??"—"}</dd>
     <dt>{fa?"سنجه / واحد":"Measure / unit"}</dt><dd>{p.indicator.measure} / {p.indicator.unit}</dd>
     <dt>{fa?"کد رسمی منبع":"External source code"}</dt><dd>{p.indicator.external_code??"—"}</dd>
     <dt>{fa?"نام رسمی سنجه در منبع":"External indicator name"}</dt><dd>{p.indicator.external_name??"—"}</dd>
     <dt>{fa?"استانداردسازی سنی":"Age standardized"}</dt><dd>{p.indicator.age_standardized?(fa?"بله":"Yes"):(fa?"خیر / ثبت نشده":"No / not recorded")}</dd>
     <dt>{fa?"بازه سال":"Year range"}</dt><dd>{p.dataset.year_min??"—"}–{p.dataset.year_max??"—"}</dd>
     <dt>{fa?"آخرین زمان بازیابی ثبت‌شده":"Latest recorded retrieval"}</dt><dd>{dateLabel(p.dataset.last_retrieved_at,fa)}</dd>
     <dt>{fa?"گروه‌های جنس":"Sex groups"}</dt><dd>{p.dataset.sex_groups.join(", ")||"—"}</dd>
     <dt>{fa?"گروه‌های سنی":"Age groups"}</dt><dd>{p.dataset.age_groups.join(", ")||"—"}</dd>
    </dl>
   </section>
   <section className="card" style={{marginTop:18}}>
    <h2>{fa?"شناسنامه منبع":"Source registry record"}</h2>
    <dl className="definition-list">
     <dt>{fa?"نام منبع":"Source"}</dt><dd>{p.source.name} ({p.source.code})</dd>
     <dt>{fa?"مجوز ثبت‌شده":"Recorded licence"}</dt><dd>{p.source.license??(fa?"ثبت نشده":"Not recorded")}</dd>
     <dt>{fa?"استناد منبع":"Source citation"}</dt><dd>{p.source.citation??(fa?"ثبت نشده":"Not recorded")}</dd>
     <dt>{fa?"منبع مصنوعی":"Synthetic source"}</dt><dd>{p.source.is_synthetic?(fa?"بله؛ داده آزمایشی":"Yes; demo data"):(fa?"علامت‌گذاری نشده":"Not flagged")}</dd>
     <dt>{fa?"وضعیت فیلدهای فراداده":"Metadata field completeness"}</dt><dd>{[["URL",p.source.url_recorded],["Licence",p.source.license_recorded],["Citation",p.source.citation_recorded]].map(([n,v])=>String(n)+": "+(v?(fa?"ثبت شده":"recorded"):(fa?"ثبت نشده":"not recorded"))).join(" · ")}</dd>
    </dl>
    {p.source.url&&<p><a href={p.source.url} target="_blank" rel="noreferrer">{fa?"مشاهده صفحه منبع اصلی":"Open original source"} ↗</a></p>}
   </section>
   <section className="card" style={{marginTop:18}}>
    <h2>{fa?"طبقه‌بندی کیفیت مشاهدات":"Observation quality classes"}</h2>
    <div className="grid-cards">{quality.map(([k,v])=><article className="card" key={k}><h3>{k}</h3><strong>{fmt(v)}</strong></article>)}</div>
    <p className="muted small">{fa?"این دسته‌ها همان برچسب‌های ثبت‌شده در داده هستند؛ به‌تنهایی دقت یا اعتبار را اثبات نمی‌کنند.":"These are the quality labels stored with the observations; they do not independently establish accuracy or validity."}</p>
   </section>
   <section className="card" style={{marginTop:18}}>
    <h2>{fa?"پوشش به تفکیک کشور":"Country-level provenance"}</h2>
    <div className="table-scroll"><table className="data"><thead><tr><th>{fa?"کشور":"Country"}</th><th>{fa?"مشاهدات":"Observations"}</th><th>{fa?"سال‌ها":"Years"}</th><th>{fa?"آخرین بازیابی":"Last retrieval"}</th><th>{fa?"طبقه‌بندی کیفیت":"Quality classes"}</th></tr></thead><tbody>
    {p.country_coverage.map(c=><tr key={c.iso3}><td><strong>{c.name}</strong><small style={{display:"block"}}>{c.iso3}</small></td><td>{fmt(c.observations)}</td><td>{c.year_min}–{c.year_max}</td><td>{dateLabel(c.last_retrieved_at,fa)}</td><td>{Object.entries(c.quality_counts).map(([k,v])=>k+": "+fmt(v)).join(" · ")}</td></tr>)}
    </tbody></table></div>
   </section>
   <section className="card" style={{marginTop:18}}>
    <h2>{fa?"روش نسخه‌بندی و محدودیت‌ها":"Version method & limitations"}</h2>
    <p>{p.dataset.fingerprint_method}</p>
    <p><strong>{fa?"اثر انگشت محتوا":"Content fingerprint"}:</strong> <code>{p.dataset.content_fingerprint}</code></p>
    <ul>{p.limitations.map((x,i)=><li key={i}>{x}</li>)}</ul>
   </section>
  </>}
 </main>;
}
