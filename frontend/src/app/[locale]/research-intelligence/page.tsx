"use client";
import { useEffect, useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";

type IndicatorOption={code:string;name:string;unit:string;higher_is_worse:boolean;countries:number;years:number};
type Options={indicators:IndicatorOption[];default:{x:string;y:string}|null};
type IndicatorMeta={code:string;name:string;unit:string;source?:{name?:string;url?:string;license?:string};};
type BubbleCountry={iso3:string;name:string;region?:string|null;income?:string|null;points:[number,number,number][]};
type BubbleData={x:IndicatorMeta;y:IndicatorMeta;years:number[];countries:BubbleCountry[];per_year:number[];population_year?:number|null};
type Point={iso3:string;name:string;region:string;income:string;year:number;x:number;y:number};
function ranks(values:number[]){const order=values.map((v,i)=>({v,i})).sort((a,b)=>a.v-b.v);const out=Array(values.length).fill(0);let i=0;while(i<order.length){let j=i;while(j+1<order.length&&order[j+1].v===order[i].v)j++;const rank=(i+j)/2+1;for(let k=i;k<=j;k++)out[order[k].i]=rank;i=j+1;}return out;}
function corr(a:number[],b:number[]){if(a.length<3)return null;const ma=a.reduce((s,v)=>s+v,0)/a.length,mb=b.reduce((s,v)=>s+v,0)/b.length;let num=0,da=0,db=0;for(let i=0;i<a.length;i++){const x=a[i]-ma,y=b[i]-mb;num+=x*y;da+=x*x;db+=y*y;}return da&&db?num/Math.sqrt(da*db):null;}
function csvCell(v:unknown){return '"'+String(v??"").replace(/"/g,'""')+'"';}
function download(points:Point[],x:string,y:string){const rows=[["country_iso3","country","region","income_group","year",x,y],...points.map(p=>[p.iso3,p.name,p.region,p.income,p.year,p.x,p.y])];const blob=new Blob(["\\uFEFF"+rows.map(r=>r.map(csvCell).join(",")).join("\\r\\n")],{type:"text/csv;charset=utf-8"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="global-health-research-intelligence.csv";a.click();URL.revokeObjectURL(url);}
export default function ResearchIntelligencePage(){
 const {locale}=useLocale();const fa=locale==="fa";
 const opts=useApi<Options>("/viz/options",{lang:locale});
 const [x,setX]=useState("");const [y,setY]=useState("");const [year,setYear]=useState<number|null>(null);
 useEffect(()=>{if(opts.data){const d=opts.data.default;if(d){setX(d.x);setY(d.y);}else if(opts.data.indicators.length>=2){setX(opts.data.indicators[0].code);setY(opts.data.indicators[1].code);}}},[opts.data]);
 const data=useApi<BubbleData>(x&&y&&x!==y?"/viz/bubbles":null,{x,y,lang:locale});
 useEffect(()=>{if(data.data?.years.length){setYear(data.data.years[data.data.years.length-1]);}},[data.data]);
 const points=useMemo<Point[]>(()=>{if(!data.data||year===null)return[];return data.data.countries.flatMap(c=>{const p=c.points.find(v=>v[0]===year);return p?[{iso3:c.iso3,name:c.name,region:c.region??"—",income:c.income??"—",year:p[0],x:p[1],y:p[2]}]:[];});},[data.data,year]);
 const pearson=corr(points.map(p=>p.x),points.map(p=>p.y));
 const spearman=corr(ranks(points.map(p=>p.x)),ranks(points.map(p=>p.y)));
 const xs=points.map(p=>p.x),ys=points.map(p=>p.y);
 const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
 const padX=(maxX-minX||1)*.08,padY=(maxY-minY||1)*.08;
 const W=820,H=430,L=76,R=28,T=28,B=66;
 const sx=(v:number)=>L+(v-(minX-padX))/((maxX-minX)+2*padX)*(W-L-R);
 const sy=(v:number)=>H-B-(v-(minY-padY))/((maxY-minY)+2*padY)*(H-T-B);
 const fmt=(v:number,d=2)=>new Intl.NumberFormat(fa?"fa-IR":"en-US",{maximumFractionDigits:d}).format(v);
 const strength=(v:number|null)=>v===null?(fa?"قابل محاسبه نیست":"Not estimable"):Math.abs(v)<.2?(fa?"بسیار ضعیف":"Very weak"):Math.abs(v)<.4?(fa?"ضعیف":"Weak"):Math.abs(v)<.6?(fa?"متوسط":"Moderate"):Math.abs(v)<.8?(fa?"قوی":"Strong"):(fa?"بسیار قوی":"Very strong");
 const years=data.data?.years??[];
 const sorted=[...points].sort((a,b)=>b.x-a.x);
 return <main className="shell page">
  <p className="eyebrow">{fa?"آزمایشگاه هوشمندی پژوهش · تحلیل توصیفی":"RESEARCH INTELLIGENCE · DESCRIPTIVE ANALYTICS"}</p>
  <h1>{fa?"آزمایشگاه هوشمندی سلامت جهانی":"Global Health Research Intelligence"}</h1>
  <p className="lead">{fa?"ارتباط مقطعی دو شاخص را در آخرین سال مشترک و بر پایه کشورهایی که هر دو مقدار واقعی را دارند بررسی کنید. تحلیل به‌صورت توصیفی است و رابطه علّی را نشان نمی‌دهد.":"Explore the cross-sectional association between two indicators in their latest shared year, using only countries with observed values for both. This is descriptive analysis, not causal inference."}</p>
  {opts.error&&<p className="error" role="alert">{opts.error}</p>}
  <section className="card">
   <h2>{fa?"طراحی تحلیل":"Configure analysis"}</h2>
   <div className="controls">
    <label><span>{fa?"شاخص محور افقی":"X-axis indicator"}</span><select value={x} onChange={e=>setX(e.target.value)}><option value="">—</option>{(opts.data?.indicators??[]).map(i=><option key={i.code} value={i.code}>{i.name} · {i.code}</option>)}</select></label>
    <label><span>{fa?"شاخص محور عمودی":"Y-axis indicator"}</span><select value={y} onChange={e=>setY(e.target.value)}><option value="">—</option>{(opts.data?.indicators??[]).filter(i=>i.code!==x).map(i=><option key={i.code} value={i.code}>{i.name} · {i.code}</option>)}</select></label>
    <label><span>{fa?"سال مشترک":"Shared year"}</span><select value={year??""} onChange={e=>setYear(e.target.value?Number(e.target.value):null)}><option value="">—</option>{years.map(v=><option key={v} value={v}>{v}</option>)}</select></label>
   </div>
   <p className="muted small">{fa?"فقط جفت‌های شاخص دارای حداقل ۱۵ کشور مشترک در سال‌های قابل نمایش در فهرست انتخاب می‌شوند.":"Only indicator pairs with at least 15 jointly observed countries are offered by the data service."}</p>
  </section>
  {data.loading&&<p role="status" className="muted">{fa?"در حال محاسبه و دریافت داده‌های مشترک…":"Loading matched observations…"}</p>}
  {data.error&&<p className="error" role="alert">{data.error}</p>}
  {data.data&&points.length>0&&<>
   <section className="grid-cards" style={{marginTop:20}}>
    <article className="card"><h3>{fa?"کشورهای مشترک":"Countries matched"}</h3><strong>{fmt(points.length,0)}</strong></article>
    <article className="card"><h3>{fa?"سال تحلیل":"Analysis year"}</h3><strong>{fmt(year??0,0)}</strong></article>
    <article className="card"><h3>{fa?"همبستگی Pearson":"Pearson r"}</h3><strong>{pearson===null?"—":fmt(pearson,3)}</strong><span className="muted small">{strength(pearson)}</span></article>
    <article className="card"><h3>{fa?"همبستگی Spearman":"Spearman ρ"}</h3><strong>{spearman===null?"—":fmt(spearman,3)}</strong><span className="muted small">{strength(spearman)}</span></article>
   </section>
   <section className="card" style={{marginTop:20}}>
    <div style={{display:"flex",justifyContent:"space-between",gap:12,alignItems:"center",flexWrap:"wrap"}}><div><h2>{fa?"نمودار پراکنش کشورها":"Country-level scatter plot"}</h2><p className="muted small">{data.data.x.name} × {data.data.y.name} · {year}</p></div><button className="button secondary" type="button" onClick={()=>download(points,x,y)}>{fa?"خروجی CSV":"Export matched data CSV"}</button></div>
    <div style={{width:"100%",overflowX:"auto"}}>
     <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={fa?"نمودار پراکنش مقادیر دو شاخص برای کشورهای دارای داده مشترک":"Scatter plot of two indicators for countries with matched observations"} style={{width:"100%",minWidth:540,height:"auto",display:"block"}}>
      {[0,1,2,3,4].map(i=>{const v=minX-padX+((maxX-minX)+2*padX)*i/4;const yv=minY-padY+((maxY-minY)+2*padY)*i/4;return <g key={i}><line x1={L} x2={W-R} y1={sy(yv)} y2={sy(yv)} stroke="var(--border)" strokeDasharray="3 5"/><text x={L-10} y={sy(yv)+4} textAnchor="end" fontSize="11" fill="var(--muted)">{fmt(yv,1)}</text><line x1={sx(v)} x2={sx(v)} y1={T} y2={H-B} stroke="var(--border)" strokeDasharray="3 5"/><text x={sx(v)} y={H-B+22} textAnchor="middle" fontSize="11" fill="var(--muted)">{fmt(v,1)}</text></g>})}
      <line x1={L} x2={W-R} y1={H-B} y2={H-B} stroke="var(--muted)"/><line x1={L} x2={L} y1={T} y2={H-B} stroke="var(--muted)"/>
      {points.map(p=><circle key={p.iso3} cx={sx(p.x)} cy={sy(p.y)} r="5.5" fill="var(--accent)" fillOpacity=".72" stroke="var(--surface)" strokeWidth="1.5"><title>{p.name} ({p.iso3}): {data.data!.x.name} {fmt(p.x)}; {data.data!.y.name} {fmt(p.y)}</title></circle>)}
      <text x={(L+W-R)/2} y={H-12} textAnchor="middle" fontSize="13" fill="var(--text)">{data.data.x.name} ({data.data.x.unit})</text>
      <text x="18" y={(T+H-B)/2} transform={`rotate(-90 18 ${(T+H-B)/2})`} textAnchor="middle" fontSize="13" fill="var(--text)">{data.data.y.name} ({data.data.y.unit})</text>
     </svg>
    </div>
    <p className="muted small">{fa?"هر نقطه یک کشور است. مقادیر فقط از مشاهدات ثبت‌شده در همان سال مشترک گرفته شده‌اند؛ هیچ داده‌ای درون‌یابی یا جایگزین نشده است.":"Each point represents one country. Values are observed records from the same shared year; no interpolation or imputation is applied."}</p>
   </section>
   <section className="card" style={{marginTop:20}}>
    <h2>{fa?"جدول مشاهدات مشترک":"Matched country observations"}</h2>
    <div className="table-scroll"><table className="data"><thead><tr><th>{fa?"کشور":"Country"}</th><th>ISO3</th><th>{data.data.x.name}</th><th>{data.data.y.name}</th><th>{fa?"منطقه":"Region"}</th></tr></thead><tbody>{sorted.map(p=><tr key={p.iso3}><td>{p.name}</td><td>{p.iso3}</td><td>{fmt(p.x,3)}</td><td>{fmt(p.y,3)}</td><td>{p.region}</td></tr>)}</tbody></table></div>
   </section>
   <section className="card" style={{marginTop:20}}>
    <h2>{fa?"روش و محدودیت‌های تفسیر":"Methods & interpretation limits"}</h2>
    <ul>
     <li>{fa?"Pearson r سنجه ارتباط خطی و Spearman ρ سنجه ارتباط رتبه‌ای است؛ هیچ‌کدام به‌تنهایی آزمون علّیت نیستند.":"Pearson r measures linear association; Spearman ρ measures rank association. Neither establishes causality."}</li>
     <li>{fa?"تحلیل فقط آخرین سال مشترک را به کار می‌برد تا مقادیر سال‌های متفاوت با هم مخلوط نشوند.":"The analysis uses the latest shared year to avoid pooling observations from different years."}</li>
     <li>{fa?"رابطه در سطح کشور است و ممکن است تحت تأثیر ساختار جمعیت، درآمد، پوشش گزارش‌دهی، تعریف شاخص و عوامل مخدوش‌گر باشد (مغالطه بوم‌شناختی).":"This is a country-level association and may be confounded by demographics, income, reporting coverage, indicator definitions and other factors (ecological fallacy)."}</li>
     <li>{fa?"همبستگی بدون فاصله اطمینان و آزمون فرض ارائه می‌شود؛ برای استنباط آماری یا انتشار علمی، مدل‌سازی و ارزیابی روش‌شناختی مستقل لازم است.":"Correlations are shown without confidence intervals or hypothesis tests. Independent modelling and methodological review are required for statistical inference or publication."}</li>
     <li>{fa?"کیفیت، مجوز و منشأ هر شاخص را پیش از مقایسه در شناسنامه داده بررسی کنید.":"Review each indicator’s source, licence and provenance before comparing."}</li>
    </ul>
    <p className="small"><a href={`/${locale}/provenance`}>{fa?"رفتن به شناسنامه منشأ داده ←":"Open data provenance registry →"}</a></p>
   </section>
  </>}
  {data.data&&points.length===0&&<p className="muted">{fa?"برای سال انتخابی کشور مشترکی یافت نشد.":"No jointly observed countries were found for the selected year."}</p>}
  <p className="muted small" style={{marginTop:22}}>{fa?"این ابزار برای اکتشاف پژوهشی است و نباید برای تصمیم بالینی، رتبه‌بندی سیاستی یا اعلام هشدار رسمی استفاده شود.":"This tool is for research exploration and should not be used for clinical decisions, policy rankings or official alerts."}</p>
 </main>;
}
