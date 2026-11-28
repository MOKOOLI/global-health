"use client";

import { useEffect, useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import type { MapResp } from "@/lib/types";

type CoverageItem = {
  code: string; name: string; countries: number; country_total: number;
  year_min: number | null; year_max: number | null; observations: number;
  source: string; source_license: string | null; synthetic: boolean;
};
type CoverageResp = { items: CoverageItem[]; countries_total: number; indicator_count: number; note: string };

function median(values: number[]) {
  const a = [...values].sort((x, y) => x - y);
  if (!a.length) return null;
  const m = Math.floor(a.length / 2);
  return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
}
function csvCell(v: string | number | null) {
  return '"' + String(v ?? "").replace(/"/g, '""') + '"';
}

export default function RegionalHeatmapPage() {
  const { locale, num, label } = useLocale();
  const fa = locale === "fa";
  const coverage = useApi<CoverageResp>("/coverage", { lang: locale });
  const [indicator, setIndicator] = useState("");
  const [year, setYear] = useState("");
  const map = useApi<MapResp>(indicator ? `/indicators/${encodeURIComponent(indicator)}/map` : null,
    { year: year || undefined, lang: locale });

  useEffect(() => {
    if (!indicator && coverage.data?.items.length) {
      const best = [...coverage.data.items].filter(x => !x.synthetic).sort((a,b) => b.countries-a.countries)[0]
        ?? coverage.data.items[0];
      if (best) setIndicator(best.code);
    }
  }, [coverage.data, indicator]);

  const selected = coverage.data?.items.find(x => x.code === indicator);
  useEffect(() => { setYear(""); }, [indicator]);

  const regions = useMemo(() => {
    const rows = map.data?.data ?? [];
    const groups = new Map<string, typeof rows>();
    for (const row of rows) {
      const key = row.region?.trim() || (fa ? "منطقه نامشخص" : "Unspecified region");
      groups.set(key, [...(groups.get(key) ?? []), row]);
    }
    return [...groups.entries()].map(([name, items]) => ({
      name, n: items.length, median: median(items.map(x => x.value)),
      min: Math.min(...items.map(x => x.value)), max: Math.max(...items.map(x => x.value)),
      synthetic: items.some(x => x.quality?.toLowerCase().includes("synthetic")),
    })).sort((a,b) => (b.median ?? -Infinity) - (a.median ?? -Infinity));
  }, [map.data, fa]);

  const range = useMemo(() => {
    const values = regions.map(x => x.median).filter((x): x is number => x !== null);
    return values.length ? [Math.min(...values), Math.max(...values)] as const : [0, 0] as const;
  }, [regions]);

  const download = () => {
    if (!map.data) return;
    const rows = [
      ["indicator_code","indicator","year","country_iso3","country","region","value","low","high","quality","source","synthetic_source"],
      ...map.data.data.map(x => [indicator,map.data!.indicator.name,map.data!.year,x.iso3,x.name,x.region ?? "",x.value,x.low ?? "",x.high ?? "",x.quality,selected?.source ?? "",selected?.synthetic ? "yes" : "no"])
    ];
    const blob = new Blob(["\uFEFF" + rows.map(r => r.map(csvCell).join(",")).join("\r\n")], {type:"text/csv;charset=utf-8"});
    const url = URL.createObjectURL(blob); const a = document.createElement("a");
    a.href=url; a.download=`global-health-regional-heatmap-${indicator}-${map.data.year}.csv`; a.click(); URL.revokeObjectURL(url);
  };

  return <main className="shell page">
    <p className="eyebrow">{fa ? "تحلیل جغرافیایی سلامت" : "GEOSPATIAL HEALTH ANALYTICS"}</p>
    <h1>{fa ? "نقشه حرارتی و مقایسه منطقه‌ای" : "Global & regional health heatmap"}</h1>
    <p className="lead">{fa
      ? "مقایسه توصیفی مقادیر ثبت‌شده شاخص‌ها در مناطق جغرافیایی، همراه با تعداد کشورهای دارای داده و پوشش واقعی."
      : "Explore descriptive regional summaries from observed country data, with explicit country counts and coverage."}</p>

    {coverage.loading && <p className="muted">{fa ? "در حال دریافت فهرست شاخص‌ها…" : "Loading indicator catalogue…"}</p>}
    {coverage.error && <p className="error" role="alert">{coverage.error}</p>}
    {coverage.data && <section className="card" style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(220px,1fr))",gap:14,marginBlock:18}}>
      <label>{fa ? "شاخص سلامت" : "Health indicator"}
        <select value={indicator} onChange={e=>setIndicator(e.target.value)} style={{display:"block",width:"100%",marginTop:6}}>
          {coverage.data.items.map(x=><option key={x.code} value={x.code}>{x.name}{x.synthetic ? (fa ? " — مصنوعی" : " — synthetic") : ""}</option>)}
        </select>
      </label>
      <label>{fa ? "سال" : "Year"}
        <select value={year || (map.data ? String(map.data.year) : "")} onChange={e=>setYear(e.target.value)} style={{display:"block",width:"100%",marginTop:6}}>
          {(map.data?.years ?? []).map(y=><option key={y} value={y}>{y}</option>)}
        </select>
      </label>
    </section>}

    {map.loading && <p className="muted" role="status">{fa ? "در حال دریافت مشاهدات کشورها…" : "Loading observed country values…"}</p>}
    {map.error && <p className="error" role="alert">{map.error}</p>}
    {map.data && <>
      <section className="grid-cards">
        <article className="card"><h3>{fa ? "کشورهای دارای مشاهده" : "Countries observed"}</h3><strong>{num(map.data.n,0)} / {num(map.data.n_total ?? 0,0)}</strong></article>
        <article className="card"><h3>{fa ? "سال انتخابی" : "Selected year"}</h3><strong>{map.data.year}</strong></article>
        <article className="card"><h3>{fa ? "مقدار کمینه" : "Minimum"}</h3><strong>{num(map.data.min,2)}</strong></article>
        <article className="card"><h3>{fa ? "مقدار بیشینه" : "Maximum"}</h3><strong>{num(map.data.max,2)}</strong></article>
      </section>
      <div className="card" style={{marginTop:18}}>
        <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,flexWrap:"wrap"}}>
          <div><h2>{fa ? "مقایسه میانه منطقه‌ای" : "Regional median comparison"}</h2>
          <p className="muted small">{map.data.indicator.name} · {map.data.indicator.unit} · {map.data.year}</p></div>
          <button type="button" onClick={download} disabled={!map.data.data.length}>{fa ? "دریافت داده CSV" : "Download country data CSV"}</button>
        </div>
        <p className="muted small">{fa
          ? "رنگ فقط شدت نسبی میانه در میان مناطق همین شاخص و همین سال را نشان می‌دهد؛ این رتبه‌بندی، قضاوت درباره عملکرد یا کیفیت نظام سلامت نیست."
          : "Color encodes the relative regional median for this indicator and year only; it is not a ranking of health-system performance or data quality."}</p>
        {regions.length ? <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(190px,1fr))",gap:10,marginTop:14}}>
          {regions.map(r=>{
            const span=range[1]-range[0]; const intensity=span>0 && r.median!==null ? (r.median-range[0])/span : 0.5;
            return <article key={r.name} style={{padding:14,border:"1px solid var(--line)",borderRadius:12,background:`hsl(${205-intensity*145} 65% ${94-intensity*13}%)`,color:"#153047"}}>
              <h3 style={{margin:"0 0 8px"}}>{r.name}</h3>
              <strong style={{fontSize:"1.35rem"}}>{r.median===null ? "—" : num(r.median,2)}</strong>
              <p style={{margin:"6px 0 0",fontSize:".82rem"}}>{num(r.n,0)} {fa ? "کشور دارای داده" : "countries with data"}</p>
              <p style={{margin:"3px 0 0",fontSize:".78rem"}}>{fa ? "دامنه" : "Range"}: {num(r.min,2)}–{num(r.max,2)}</p>
            </article>;
          })}
        </div> : <p className="muted">{fa ? "برای این انتخاب داده منطقه‌ای موجود نیست." : "No regional observations for this selection."}</p>}
      </div>
      <div className="card" style={{marginTop:18}}>
        <h2>{fa ? "مشاهدات کشورها" : "Country-level observations"}</h2>
        <div className="table-scroll"><table className="data"><thead><tr>
          <th>{fa ? "کشور" : "Country"}</th><th>{fa ? "منطقه" : "Region"}</th><th>{fa ? "مقدار" : "Value"}</th><th>{fa ? "حد پایین" : "Lower bound"}</th><th>{fa ? "حد بالا" : "Upper bound"}</th><th>{fa ? "طبقه داده" : "Data class"}</th>
        </tr></thead><tbody>{[...map.data.data].sort((a,b)=>a.name.localeCompare(b.name)).map(x=><tr key={x.iso3}>
          <td><a href={`/${locale}/country/${x.iso3}`}>{x.name}</a> <small className="muted">{x.iso3}</small></td><td>{x.region || "—"}</td><td>{num(x.value,3)}</td><td>{x.low==null?"—":num(x.low,3)}</td><td>{x.high==null?"—":num(x.high,3)}</td><td>{label("data_quality",x.quality) || x.quality}</td>
        </tr>)}</tbody></table></div>
      </div>
      <p className="student-disclaimer">{selected?.synthetic
        ? (fa ? "هشدار: منبع این شاخص به‌عنوان داده مصنوعی علامت‌گذاری شده است؛ از آن برای استنتاج واقعی درباره کشورها استفاده نکنید." : "Warning: this indicator is flagged as synthetic; do not use it for real-world country inference.")
        : (fa ? "این خلاصه بر اساس مشاهدات بارگذاری‌شده در اطلس است. تفاوت سال، روش اندازه‌گیری، استانداردسازی سنی و پوشش کشورها می‌تواند مقایسه را محدود کند." : "This summary uses observations loaded in the Atlas. Differences in year, measurement methods, age standardisation and country coverage may limit comparability.")}</p>
    </>}
  </main>;
}
