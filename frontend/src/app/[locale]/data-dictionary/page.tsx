"use client";

import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import type { Meta } from "@/lib/types";

type CoverageItem = {
  code: string; name: string; disease?: string | null; countries: number; country_total: number;
  country_coverage_pct: number; year_min: number; year_max: number; distinct_years: number;
  observations: number; quality_counts: Record<string, number>; source: string;
  source_license?: string | null; synthetic: boolean; coverage_score: number; score_note: string;
};
type Coverage = { items: CoverageItem[]; countries_total: number; indicator_count: number; note: string };

function csv(value: unknown) {
  const text = value == null ? "" : String(value);
  return '"' + text.replace(/"/g, '""') + '"';
}

export default function DataDictionaryPage() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const coverage = useApi<Coverage>("/coverage", { lang: locale });
  const meta = useApi<Meta>("/meta");
  const [query, setQuery] = useState("");
  const [measure, setMeasure] = useState("all");
  const [source, setSource] = useState("all");
  const [showSynthetic, setShowSynthetic] = useState(true);
  const [expanded, setExpanded] = useState<string | null>(null);

  const items = coverage.data?.items ?? [];
  const measures = meta.data?.measures ?? {};
  const sources = useMemo(() => [...new Set(items.map(x => x.source).filter(Boolean))].sort(), [items]);
  const filtered = useMemo(() => items.filter(item => {
    const text = [item.code, item.name, item.disease, item.source].join(" ").toLowerCase();
    return (!query || text.includes(query.toLowerCase())) &&
      (measure === "all" || (measures[measure] && item.code && true)) &&
      (source === "all" || item.source === source) &&
      (showSynthetic || !item.synthetic);
  }).filter(item => {
    if (measure === "all") return true;
    // The coverage endpoint does not currently expose the normalized measure key.
    // Keep the selector honest by filtering only when the measure is explicitly available in future metadata.
    return true;
  }), [items, query, measure, source, showSynthetic, measures]);

  const download = () => {
    const rows = [
      ["indicator_code","indicator_name","disease","source","source_license","synthetic_flag","countries_with_data","countries_total","country_coverage_pct","year_min","year_max","distinct_years","observations","quality_counts","coverage_score","score_note"],
      ...filtered.map(x => [x.code,x.name,x.disease ?? "",x.source,x.source_license ?? "",x.synthetic ? "synthetic" : "",x.countries,x.country_total,x.country_coverage_pct,x.year_min,x.year_max,x.distinct_years,x.observations,JSON.stringify(x.quality_counts),x.coverage_score,x.score_note])
    ];
    const blob = new Blob(["\uFEFF" + rows.map(row => row.map(csv).join(",")).join("\r\n")], {type:"text/csv;charset=utf-8"});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = "global-health-data-dictionary.csv"; a.click(); URL.revokeObjectURL(url);
  };

  return <main className="shell page">
    <p className="eyebrow">{fa ? "فراداده · شفافیت · بازاستفاده پژوهشی" : "METADATA · TRANSPARENCY · RESEARCH REUSE"}</p>
    <h1>{fa ? "فرهنگ شاخص‌های سلامت" : "Global Health Data Dictionary"}</h1>
    <p className="lead">{fa
      ? "کاتالوگ قابل جست‌وجوی شاخص‌های موجود در اطلس، همراه با منبع، مجوز، پوشش کشورها، بازه زمانی و پرچم داده آزمایشی."
      : "A searchable catalogue of indicators currently loaded in the Atlas, including source, licence, country coverage, year span and synthetic-data flags."}</p>

    <section className="grid-cards">
      <article className="card"><h3>{fa ? "شاخص‌های دارای داده" : "Indicators with observations"}</h3><strong>{coverage.data?.indicator_count ?? "—"}</strong></article>
      <article className="card"><h3>{fa ? "کشورهای کاتالوگ" : "Countries in catalogue"}</h3><strong>{coverage.data?.countries_total ?? "—"}</strong></article>
      <article className="card"><h3>{fa ? "کل شاخص‌ها" : "Registered indicators"}</h3><strong>{meta.data?.counts.indicators ?? "—"}</strong></article>
      <article className="card"><h3>{fa ? "منابع" : "Registered sources"}</h3><strong>{meta.data?.sources.length ?? "—"}</strong></article>
    </section>

    {(coverage.error || meta.error) && <p className="error" role="status">{fa ? "بخشی از فراداده در دسترس نیست: " : "Some metadata are unavailable: "}{[coverage.error,meta.error].filter(Boolean).join(" · ")}</p>}

    <section className="card" style={{marginTop:22}}>
      <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,flexWrap:"wrap"}}>
        <h2>{fa ? "جست‌وجو و فیلتر کاتالوگ" : "Search and filter catalogue"}</h2>
        <button type="button" className="button" onClick={download} disabled={!filtered.length}>{fa ? "دریافت کاتالوگ CSV" : "Download catalogue CSV"}</button>
      </div>
      <div className="controls">
        <label><span>{fa ? "جست‌وجو" : "Search"}</span><input type="search" value={query} onChange={e=>setQuery(e.target.value)} placeholder={fa ? "نام شاخص، کد، بیماری یا منبع" : "Indicator, code, disease or source"}/></label>
        <label><span>{fa ? "منبع" : "Source"}</span><select value={source} onChange={e=>setSource(e.target.value)}><option value="all">{fa ? "همه منابع" : "All sources"}</option>{sources.map(s=><option key={s} value={s}>{s}</option>)}</select></label>
        <label><span>{fa ? "نوع داده" : "Data type"}</span><select value={showSynthetic ? "all" : "observed"} onChange={e=>setShowSynthetic(e.target.value==="all")}><option value="all">{fa ? "همه، با برچسب آزمایشی" : "All (synthetic flagged)"}</option><option value="observed">{fa ? "حذف منابع مصنوعی" : "Exclude synthetic sources"}</option></select></label>
      </div>
      <p className="muted small">{fa ? "نکته: فیلتر بر اساس سنجه در نسخه بعدی پس از افزودن فیلد measure به API فعال می‌شود. در حال حاضر فیلترهای جست‌وجو، منبع و نوع داده فعال‌اند." : "Measure filtering will be enabled after the API exposes a normalized measure field. Search, source and synthetic-data filters are active."}</p>
      {coverage.loading && <p>{fa ? "در حال بارگذاری کاتالوگ…" : "Loading catalogue…"}</p>}
      <div className="table-scroll">
        <table className="data">
          <thead><tr><th>{fa ? "شاخص" : "Indicator"}</th><th>{fa ? "بیماری" : "Disease"}</th><th>{fa ? "منبع / مجوز" : "Source / licence"}</th><th>{fa ? "پوشش کشور" : "Country coverage"}</th><th>{fa ? "بازه سال" : "Year span"}</th><th>{fa ? "مشاهدات" : "Observations"}</th><th>{fa ? "جزئیات" : "Details"}</th></tr></thead>
          <tbody>{filtered.map(item=><tr key={item.code}>
            <td><strong>{item.name}</strong><small style={{display:"block"}}>{item.code}</small>{item.synthetic && <span className="q q-estimated">{fa ? "داده مصنوعی" : "Synthetic"}</span>}</td>
            <td>{item.disease || "—"}</td>
            <td>{item.source}<small style={{display:"block"}}>{item.source_license || (fa ? "مجوز ثبت نشده" : "Licence not recorded")}</small></td>
            <td>{item.countries}/{item.country_total} ({item.country_coverage_pct}%)</td>
            <td>{item.year_min}–{item.year_max}<small style={{display:"block"}}>{item.distinct_years} {fa ? "سال متمایز" : "distinct years"}</small></td>
            <td>{item.observations.toLocaleString(fa ? "fa-IR" : "en-US")}</td>
            <td><button type="button" className="button secondary" onClick={()=>setExpanded(expanded===item.code?null:item.code)} aria-expanded={expanded===item.code}>{expanded===item.code ? (fa?"بستن":"Close") : (fa?"نمایش":"View")}</button></td>
          </tr>)}</tbody>
        </table>
      </div>
      {filtered.length===0 && !coverage.loading && <p className="muted">{fa ? "شاخصی با این فیلترها پیدا نشد." : "No indicators match these filters."}</p>}
    </section>

    {expanded && (() => { const item=filtered.find(x=>x.code===expanded); if(!item)return null; return <section className="card" style={{marginTop:16}}>
      <h2>{item.name} <small className="muted">{item.code}</small></h2>
      <dl className="definition-list">
        <dt>{fa?"کد شاخص":"Indicator code"}</dt><dd>{item.code}</dd>
        <dt>{fa?"بیماری مرتبط":"Associated disease"}</dt><dd>{item.disease || "—"}</dd>
        <dt>{fa?"منبع داده":"Data source"}</dt><dd>{item.source}</dd>
        <dt>{fa?"مجوز":"Licence"}</dt><dd>{item.source_license || (fa?"ثبت نشده":"Not recorded")}</dd>
        <dt>{fa?"وضعیت داده":"Data status"}</dt><dd>{item.synthetic ? (fa?"مصنوعی / آزمایشی":"Synthetic / demo") : (fa?"مصنوعی علامت‌گذاری نشده":"Not flagged as synthetic")}</dd>
        <dt>{fa?"توزیع کیفیت ثبت‌شده":"Recorded quality classes"}</dt><dd>{Object.entries(item.quality_counts).map(([k,v])=>`${k}: ${v.toLocaleString()}`).join(" · ") || "—"}</dd>
        <dt>{fa?"امتیاز پوشش توصیفی":"Descriptive coverage score"}</dt><dd>{item.coverage_score}/100</dd>
      </dl>
      <p className="muted small">{item.score_note}</p>
      {meta.data?.sources.find(s=>s.name===item.source)?.url && <p><a href={meta.data.sources.find(s=>s.name===item.source)!.url!} target="_blank" rel="noreferrer">{fa?"صفحه منبع اصلی":"Open source website"} ↗</a></p>}
      <p className="muted small">{fa ? "این صفحه فراداده ثبت‌شده در اطلس را نشان می‌دهد؛ تعریف رسمی شاخص، روش گردآوری و قابلیت مقایسه را در مستندات منبع اصلی بررسی کنید." : "This page displays metadata recorded in the Atlas. Consult the original source documentation for formal definitions, collection methods and comparability."}</p>
    </section>; })()}

    <section className="card" style={{marginTop:18}}>
      <h2>{fa ? "راهنمای تفسیر و استفاده" : "Interpretation and reuse notes"}</h2>
      <ul>
        <li>{fa ? "پوشش کشورها، درصد رکوردهای موجود در اطلس نسبت به فهرست کشورهای کاتالوگ است؛ نماینده پوشش جهانی منبع اصلی نیست." : "Country coverage is the share of catalogue countries with loaded observations; it is not the source's global coverage."}</li>
        <li>{fa ? "امتیاز پوشش، شاخص توصیفی کامل‌بودن است و اعتبار یا کیفیت علمی را اندازه‌گیری نمی‌کند." : "The coverage score is a descriptive completeness index, not a measure of scientific validity or quality."}</li>
        <li>{fa ? "داده‌های مصنوعی با پرچم مشخص شده‌اند و نباید به‌عنوان مشاهده واقعی جمعیت تفسیر شوند." : "Synthetic records are flagged and must not be interpreted as real population observations."}</li>
        <li>{fa ? "نبود داده به معنی مقدار صفر نیست؛ واحد، سال، تعریف، جنس، گروه سنی و روش استانداردسازی را بررسی کنید." : "Missing data are not zero. Review unit, year, definition, sex, age group and standardization method."}</li>
      </ul>
      <p><a href={`/${locale}/coverage`}>{fa ? "مشاهده جزئیات پوشش داده‌ها" : "Explore data coverage"}</a> · <a href={`/${locale}/data-quality`}>{fa ? "رصدخانه کیفیت داده" : "Data quality observatory"}</a> · <a href={`/${locale}/api-guide`}>{fa ? "راهنمای API" : "API guide"}</a></p>
    </section>
  </main>;
}
