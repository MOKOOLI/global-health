"use client";
import { useMemo, useState } from "react";
import TrendChart from "@/components/TrendChart";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import type { CountryItem, TrendResp, TrendSeries, RankingResp } from "@/lib/types";

type IndicatorRow={code:string;name:string;disease?:string|null;source:string;source_license?:string|null;synthetic:boolean;observations:number;countries:number;year_min:number;year_max:number;coverage_score:number};
type Coverage={items:IndicatorRow[]};
function csvCell(v:unknown){return '"'+String(v??"").replace(/"/g,'""')+'"';}
function exportCsv(name:string,rows:unknown[][]){const csv="\\uFEFF"+rows.map(r=>r.map(csvCell).join(",")).join("\\r\\n");const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download=name;a.click();URL.revokeObjectURL(url);}
export default function ResearchIntelligencePage(){
 const {locale}=useLocale();const fa=locale==="fa";
 const coverage=useApi<Coverage>("/coverage",{lang:locale});
 const countries=useApi<CountryItem[]>("/countries",{lang:locale});
 const [indicator,setIndicator]=useState("");
 const [selected,setSelected]=useState<string[]>(["IRN","DEU","IND"]);
 const [forecast,setForecast]=useState(true);
 const [year,setYear]=useState("");
 const [query,setQuery]=useState("");
 const indicators=coverage.data?.items??[];
 const activeCode=indicator||indicators[0]?.code||"";
 const active=indicators.find(x=>x.code===activeCode);
 const trend=useApi<TrendResp>(activeCode&&selected.length?"/indicators/"+encodeURIComponent(activeCode)+"/trend":null,{countries:selected.join(","),lang:locale,forecast:forecast&&selected.length===1});
 const ranking=useApi<RankingResp>(activeCode?"/indicators/"+encodeURIComponent(activeCode)+"/ranking":null,{year:year||undefined,lang:locale,limit:20,order:active?.synthetic?"desc":active?.coverage_score!==undefined?"desc":"desc"});
 const fmt=(n:number)=>new Intl.NumberFormat(fa?"fa-IR":"en-US",{maximumFractionDigits:2}).format(n);
 const visibleCountries=(countries.data??[]).filter(c=>!query||c.name.toLowerCase().includes(query.toLowerCase())||c.iso3.toLowerCase().includes(query.toLowerCase()));
 const addCountry=(iso:string)=>{if(iso&&!selected.includes(iso)&&selected.length<8)setSelected(s=>[...s,iso]);};
 const series=useMemo(()=>trend.data?.series??[],[trend.data]);
 const summaries=useMemo(()=>series.map(s=>{const points=[...s.points].sort((a,b)=>a.year-b.year);const first=points[0],last=points[points.length-1];return {iso3:s.iso3,name:s.name,n:points.length,first,last,change:first&&last&&first.value!==0?(last.value-first.value)/Math.abs(first.value)*100:null};}),[series]);
 const years=useMemo(()=>[...new Set(series.flatMap(s=>s.points.map(p=>p.year)))].sort((a,b)=>a-b),[series]);
 const exportData=()=>exportCsv("global-health-research-intelligence.csv",[
  ["indicator_code","indicator_name","country_iso3","country","year","value","lower_bound","upper_bound","data_quality","source","synthetic_source"],
  ...series.flatMap(s=>s.points.map(p=>[activeCode,trend.data?.indicator.name,s.iso3,s.name,p.year,p.value,p.low,p.high,p.quality,active?.source,active?.synthetic]))
 ]);
 return <main className="shell page">
  <p className="eyebrow">{fa?"تحلیل چندکشوری · روند · رتبه‌بندی · خروجی پژوهشی":"MULTI-COUNTRY ANALYSIS · TRENDS · RANKINGS · RESEARCH EXPORT"}</p>
  <h1>{fa?"میز هوشمندی پژوهش سلامت جهانی":"Global Health Research Intelligence"}</h1>
  <p className="lead">{fa?"یک فضای کاری برای بررسی روند شاخص‌ها، مقایسه کشورها، مشاهده رتبه‌بندی سالانه و دریافت داده قابل بازتحلیل. همه اعداد از API اطلس می‌آیند؛ تفسیرهای آماری باید با توجه به پوشش و کیفیت منبع انجام شوند.":"A research workspace for exploring indicator trends, comparing countries, inspecting annual rankings and exporting analysis-ready observations. Values are served by the Atlas API; statistical interpretation must account for source coverage and quality."}</p>
  <section className="card">
   <h2>{fa?"طراحی تحلیل":"Configure analysis"}</h2>
   <div className="controls">
    <label><span>{fa?"شاخص سلامت":"Health indicator"}</span><select value={activeCode} onChange={e=>setIndicator(e.target.value)}><option value="">{fa?"انتخاب شاخص":"Select indicator"}</option>{indicators.map(i=><option key={i.code} value={i.code}>{i.name} · {i.code}</option>)}</select></label>
    <label><span>{fa?"افزودن کشور (حداکثر ۸)":"Add country (up to 8)"}</span><select value="" disabled={selected.length>=8} onChange={e=>addCountry(e.target.value)}><option value="">{fa?"انتخاب کشور":"Select country"}</option>{visibleCountries.filter(c=>!selected.includes(c.iso3)).map(c=><option key={c.iso3} value={c.iso3}>{c.name} · {c.iso3}</option>)}</select></label>
    <label><span>{fa?"جست‌وجوی کشور":"Find country"}</span><input value={query} onChange={e=>setQuery(e.target.value)} placeholder={fa?"نام یا کد ISO3":"Name or ISO3"}/></label>
   </div>
   <ul className="chips">{selected.map(iso=><li key={iso}>{countries.data?.find(c=>c.iso3===iso)?.name??iso}<button type="button" onClick={()=>setSelected(s=>s.filter(x=>x!==iso))} aria-label={(fa?"حذف ":"Remove ")+iso}>×</button></li>)}</ul>
   <div className="controls">
    <label><span>{fa?"سال رتبه‌بندی":"Ranking year"}</span><select value={year} onChange={e=>setYear(e.target.value)}><option value="">{fa?"آخرین سال موجود":"Latest available"}</option>{years.map(y=><option key={y} value={y}>{y}</option>)}</select></label>
    <label className="checkbox-label"><input type="checkbox" checked={forecast} onChange={e=>setForecast(e.target.checked)}/><span>{fa?"پیش‌بینی اکتشافی (فقط یک کشور)":"Indicative forecast (single country only)"}</span></label>
   </div>
   {coverage.error&&<p className="error" role="alert">{coverage.error}</p>}
   {coverage.loading&&<p>{fa?"در حال بارگذاری شاخص‌ها…":"Loading indicators…"}</p>}
  </section>
  {active&&<section className="grid-cards" style={{marginTop:18}}>
   <article className="card"><h3>{fa?"تعداد مشاهدات":"Observations"}</h3><strong>{fmt(active.observations)}</strong></article>
   <article className="card"><h3>{fa?"کشورهای دارای داده":"Countries with data"}</h3><strong>{fmt(active.countries)}</strong></article>
   <article className="card"><h3>{fa?"بازه سالی":"Year span"}</h3><strong>{active.year_min}–{active.year_max}</strong></article>
   <article className="card"><h3>{fa?"منبع":"Source"}</h3><strong style={{fontSize:"1rem"}}>{active.source}</strong></article>
  </section>}
  <section className="card" style={{marginTop:18}}>
   <div style={{display:"flex",justifyContent:"space-between",gap:12,alignItems:"center",flexWrap:"wrap"}}><h2>{fa?"مقایسه روند کشورها":"Country trend comparison"}</h2><button type="button" className="button secondary" onClick={exportData} disabled={!series.length}>{fa?"دریافت داده CSV":"Export CSV"}</button></div>
   {trend.loading&&<p role="status">{fa?"در حال تحلیل داده‌ها…":"Loading observations…"}</p>}
   {trend.error&&<p className="error" role="alert">{trend.error}</p>}
   {series.length>0&&<TrendChart series={series as TrendSeries[]} unitLabel={trend.data?.indicator.unit??""} forecastLabel={fa?"پیش‌بینی اکتشافی":"Indicative forecast"} height={360}/>}
   {series.length===0&&!trend.loading&&!trend.error&&<p className="muted">{fa?"برای نمایش نمودار، شاخص و حداقل یک کشور انتخاب کنید.":"Choose an indicator and at least one country to display the chart."}</p>}
   {summaries.length>0&&<div className="table-scroll"><table className="data"><thead><tr><th>{fa?"کشور":"Country"}</th><th>{fa?"نقاط داده":"Points"}</th><th>{fa?"اولین مقدار":"First value"}</th><th>{fa?"آخرین مقدار":"Latest value"}</th><th>{fa?"تغییر کل":"Total change"}</th></tr></thead><tbody>{summaries.map(s=><tr key={s.iso3}><td>{s.name} <small>{s.iso3}</small></td><td>{fmt(s.n)}</td><td>{s.first?fmt(s.first.value):"—"} {s.first?.year}</td><td>{s.last?fmt(s.last.value):"—"} {s.last?.year}</td><td>{s.change===null?"—":(s.change>0?"+":"")+fmt(s.change)+"%"}</td></tr>)}</tbody></table></div>}
  </section>
  <section className="card" style={{marginTop:18}}>
   <div style={{display:"flex",justifyContent:"space-between",gap:12,flexWrap:"wrap"}}><h2>{fa?"رتبه‌بندی کشورها":"Country ranking"}</h2><span className="muted small">{ranking.data?((fa?"سال ":"Year ")+ranking.data.year):""}</span></div>
   {ranking.loading&&<p>{fa?"در حال دریافت رتبه‌بندی…":"Loading ranking…"}</p>}
   {ranking.error&&<p className="muted small">{fa?"رتبه‌بندی برای این شاخص در دسترس نیست: ":"Ranking unavailable for this indicator: "}{ranking.error}</p>}
   {ranking.data&&<div className="table-scroll"><table className="data"><thead><tr><th>#</th><th>{fa?"کشور":"Country"}</th><th>{fa?"مقدار":"Value"}</th><th>{fa?"کیفیت ثبت‌شده":"Recorded quality"}</th></tr></thead><tbody>{ranking.data.rows.map(r=><tr key={r.iso3}><td>{r.rank}</td><td>{r.name} <small>{r.iso3}</small></td><td>{fmt(r.value)} {ranking.data?.indicator.unit}</td><td>{r.quality}</td></tr>)}</tbody></table></div>}
  </section>
  {active&&<section className="card" style={{marginTop:18}}>
   <h2>{fa?"منبع و محدودیت تفسیر":"Source & interpretation safeguards"}</h2>
   <p>{fa?"منبع ثبت‌شده: ":"Registered source: "}<strong>{active.source}</strong></p>
   <p>{active.synthetic?(fa?"هشدار: منبع به‌عنوان مصنوعی علامت‌گذاری شده است؛ این داده‌ها را به‌عنوان مشاهدات واقعی جمعیت تفسیر نکنید.":"Warning: this source is flagged as synthetic; do not interpret these values as observed population data."):(fa?"این منبع به‌عنوان مصنوعی علامت‌گذاری نشده است؛ این موضوع به‌تنهایی اصالت یا اعتبار علمی را اثبات نمی‌کند.":"This source is not flagged as synthetic; that alone does not establish authenticity or scientific validity.")}</p>
   <p className="muted small">{fa?"تغییر درصدی توصیفی است و تعدیل سنی، تغییر روش گردآوری، عدم‌قطعیت و تفاوت پوشش را کنترل نمی‌کند. پیش‌بینی صرفاً اکتشافی است و نباید به‌عنوان پیش‌بینی رسمی سلامت عمومی استفاده شود.":"Percentage change is descriptive and does not adjust for age structure, methodological changes, uncertainty or coverage differences. Forecasts are exploratory and are not official public-health projections."}</p>
   <p><a href={"/"+locale+"/provenance?indicator="+encodeURIComponent(activeCode)}>{fa?"مشاهده شناسنامه و منشأ این شاخص":"View this indicator’s provenance record"} ↗</a></p>
  </section>}
 </main>;
}
