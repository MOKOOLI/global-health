"use client";

import { useEffect, useMemo, useState } from "react";
import TrendChart from "@/components/TrendChart";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import type { CountryItem, DiseaseDetail, DiseaseItem, TrendResp, TrendSeries } from "@/lib/types";

function csvCell(value: string | number | null | undefined) {
  const text = value == null ? "" : String(value);
  return '"' + text.replace(/"/g, '""') + '"';
}

function downloadComparison(indicator: string, series: TrendSeries[], indicatorName: string, ageGroup: string) {
  const rows = [
    ["indicator", "indicator_name", "age_group", "country_iso3", "country", "year", "value", "lower_bound", "upper_bound", "data_quality"],
    ...series.flatMap((country) => country.points.map((point) => [
      indicator, indicatorName, ageGroup, country.iso3, country.name, point.year, point.value,
      point.low ?? "", point.high ?? "", point.quality
    ]))
  ];
  const csv = "\uFEFF" + rows.map((row) => row.map(csvCell).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `global-health-comparison-${indicator || "data"}-${ageGroup}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export default function ComparePage() {
  const { locale, t, num, label } = useLocale();
  const fa = locale === "fa";
  const [slug, setSlug] = useState("");
  const [indicator, setIndicator] = useState("");
  const [isos, setIsos] = useState<string[]>(["IRN", "DEU", "IND"]);
  const [fromYear, setFromYear] = useState("");
  const [toYear, setToYear] = useState("");
  const [ageGroup, setAgeGroup] = useState("ALL");

  const diseases = useApi<DiseaseItem[]>("/diseases", { lang: locale, only_with_data: true });
  const countries = useApi<CountryItem[]>("/countries", { lang: locale });
  const detail = useApi<DiseaseDetail>(slug ? `/diseases/${slug}` : null, { lang: locale });

  useEffect(() => {
    if (!slug && diseases.data?.length) setSlug(diseases.data[0].slug);
  }, [slug, diseases.data]);
  useEffect(() => {
    if (detail.data) {
      setIndicator(detail.data.default_indicator ?? "");
      setAgeGroup("ALL");
    }
  }, [detail.data]);

  const trend = useApi<TrendResp>(indicator && isos.length ? `/indicators/${indicator}/trend` : null, {
    countries: isos.join(","), age: ageGroup, lang: locale,
  });
  useEffect(() => {
    const groups = trend.data?.indicator.code === indicator ? trend.data.age_groups : [];
    if (groups.length && !groups.includes(ageGroup)) {
      setAgeGroup(groups.includes("ASR") ? "ASR" : groups[0]);
    }
  }, [trend.data?.age_groups, ageGroup]);

  const nameOf = (iso: string) => countries.data?.find((c) => c.iso3 === iso)?.name ?? iso;
  const unitLabel = trend.data ? label("units", trend.data.indicator.unit) : "";
  const years = useMemo(() => [...new Set((trend.data?.series ?? []).flatMap(s => s.points.map(p => p.year)))].sort((a,b) => a-b), [trend.data]);
  const selectedSeries = useMemo(() => (trend.data?.series ?? []).map(series => ({
    ...series,
    points: series.points.filter(point =>
      (!fromYear || point.year >= Number(fromYear)) && (!toYear || point.year <= Number(toYear))
    )
  })), [trend.data, fromYear, toYear]);
  const summaries = useMemo(() => selectedSeries.map(series => {
    const points = [...series.points].sort((a,b) => a.year-b.year);
    const first = points[0];
    const last = points[points.length-1];
    const change = first && last && first.value !== 0 ? ((last.value-first.value)/Math.abs(first.value))*100 : null;
    return { ...series, first, last, change };
  }), [selectedSeries]);

  // Compare countries only at a year represented in every series that has observations.
  const matchedYear = useMemo(() => {
    const populated = selectedSeries.filter(series => series.points.length > 0);
    if (populated.length < 2) return null;
    const shared = populated.reduce<Set<number>>((years, series, index) => {
      const current = new Set(series.points.map(point => point.year));
      return index === 0 ? current : new Set([...years].filter(year => current.has(year)));
    }, new Set<number>());
    return shared.size ? Math.max(...shared) : null;
  }, [selectedSeries]);
  const matchedValues = useMemo(() => matchedYear === null ? [] : selectedSeries.flatMap(series => {
    const point = series.points.find(item => item.year === matchedYear);
    return point ? [{ iso3: series.iso3, name: series.name, value: point.value, quality: point.quality }] : [];
  }), [selectedSeries, matchedYear]);
  const matchedRange = useMemo(() => {
    if (matchedValues.length < 2) return null;
    const values = matchedValues.map(item => item.value);
    const min = Math.min(...values);
    const max = Math.max(...values);
    return { min, max, spread: min !== 0 ? ((max - min) / Math.abs(min)) * 100 : null };
  }, [matchedValues]);
  const latestYearGap = useMemo(() => {
    const latest = summaries.map(item => item.last?.year).filter((year): year is number => year !== undefined);
    return latest.length > 1 ? Math.max(...latest) - Math.min(...latest) : 0;
  }, [summaries]);

  // A transparent screening profile, not a claim that source methodologies are identical.
  const comparisonAudit = useMemo(() => {
    const covered = summaries.filter(item => item.points.length > 0).length;
    const qualities = [...new Set(matchedValues.map(item => item.quality).filter(Boolean))];
    const sharedYearCoverage = matchedValues.length;
    const issues: string[] = [];
    if (covered < isos.length) {
      issues.push(fa
        ? `${isos.length - covered} کشور در بازه انتخابی داده ندارند.`
        : `${isos.length - covered} selected countries have no observations in this window.`);
    }
    if (matchedYear === null || sharedYearCoverage < 2) {
      issues.push(fa
        ? "سال مشاهده مشترک برای دست‌کم دو کشور پیدا نشد."
        : "No shared observation year was found for at least two countries.");
    } else if (sharedYearCoverage < isos.length) {
      issues.push(fa
        ? "مقایسه سال مشترک فقط برای کشورهای دارای داده انجام می‌شود."
        : "The matched-year snapshot includes only countries with data for that year.");
    }
    if (latestYearGap > 0) {
      issues.push(fa
        ? `آخرین سال داده کشورها تا ${latestYearGap} سال اختلاف دارد.`
        : `Latest available years differ by up to ${latestYearGap} year(s).`);
    }
    if (qualities.length > 1) {
      issues.push(fa
        ? "برچسب کیفیت داده بین کشورها یکسان نیست."
        : "Data-quality labels differ across countries.");
    }
    if (ageGroup !== "ASR") {
      issues.push(fa
        ? "گروه انتخابی ASR نیست؛ تفاوت ساختار سنی جمعیت می‌تواند بر مقایسه اثر بگذارد."
        : "The selected stratum is not ASR; population age structures may affect comparisons.");
    }
    return {
      covered,
      qualities,
      sharedYearCoverage,
      issues,
      aligned: matchedYear !== null && sharedYearCoverage === isos.length && latestYearGap === 0 && qualities.length <= 1,
    };
  }, [summaries, matchedValues, matchedYear, isos.length, latestYearGap, ageGroup, fa]);

  const addCountry = (iso: string) => {
    if (!iso) return;
    setIsos(current => current.includes(iso) || current.length >= 8 ? current : [...current, iso]);
  };

  return (
    <div className="shell page">
      <p className="eyebrow">{fa ? "آزمایشگاه مقایسه داده‌های سلامت" : "HEALTH DATA COMPARISON LAB"}</p>
      <h1>{t("compare_title")}</h1>
      <p className="lead">{fa
        ? "روند چندکشوری شاخص‌ها را در یک بازه زمانی مشترک مقایسه کنید، پوشش داده را بسنجید و فایل CSV قابل تحلیل دریافت کنید."
        : "Compare indicator trends across countries over a shared time window, inspect data coverage and export analysis-ready CSV."}</p>

      <div className="controls">
        <label>
          <span>{t("pick_disease")}</span>
          <select value={slug} onChange={(e) => setSlug(e.target.value)}>
            {(diseases.data ?? []).map((d) => (<option key={d.slug} value={d.slug}>{d.name}</option>))}
          </select>
        </label>
        {detail.data && detail.data.indicators.length > 0 && (
          <label>
            <span>{t("indicator")}</span>
            <select value={indicator} onChange={(e) => { setIndicator(e.target.value); setAgeGroup("ALL"); }}>
              {detail.data.indicators.map((i) => (<option key={i.code} value={i.code}>{i.name}</option>))}
            </select>
          </label>
        )}
        <label>
          <span>{t("add_country")}</span>
          <select value="" disabled={isos.length >= 8}
            onChange={(e) => addCountry(e.target.value)}>
            <option value="">{fa ? "انتخاب کشور…" : "Select a country…"}</option>
            {(countries.data ?? []).filter(c => !isos.includes(c.iso3)).map(c => (
              <option key={c.iso3} value={c.iso3}>{c.name}</option>
            ))}
          </select>
        </label>
      </div>

      <div className="controls">
        <label>
          <span>{fa ? "از سال" : "From year"}</span>
          <select value={fromYear} onChange={e => setFromYear(e.target.value)}>
            <option value="">{fa ? "ابتدای داده‌ها" : "Earliest available"}</option>
            {years.map(y => <option key={y} value={y}>{y}</option>)}
          </select>
        </label>
        <label>
          <span>{fa ? "تا سال" : "To year"}</span>
          <select value={toYear} onChange={e => setToYear(e.target.value)}>
            <option value="">{fa ? "آخرین داده‌ها" : "Latest available"}</option>
            {years.map(y => <option key={y} value={y}>{y}</option>)}
          </select>
        </label>
        {trend.data && trend.data.age_groups.length > 1 && (
          <label>
            <span>{fa ? "گروه سنی" : "Age group"}</span>
            <select value={ageGroup} onChange={e => setAgeGroup(e.target.value)}>
              {trend.data.age_groups.map(group => <option key={group} value={group}>
                {group === "ASR" ? (fa ? "استانداردشده سنی (ASR)" : "Age-standardized (ASR)") : group === "ALL" ? (fa ? "همه سنین" : "All ages") : group}
              </option>)}
            </select>
          </label>
        )}
        <button type="button" style={{padding:"10px 14px",border:"1px solid var(--border, #cbd5e1)",borderRadius:10,background:"transparent",cursor:"pointer"}} onClick={() => { setFromYear(""); setToYear(""); setIsos(["IRN","DEU","IND"]); }}>
          {fa ? "بازنشانی مقایسه" : "Reset comparison"}
        </button>
      </div>

      <ul className="chips">
        {isos.map(iso => (
          <li key={iso}>{nameOf(iso)}
            <button type="button" onClick={() => setIsos(current => current.filter(x => x !== iso))}
              aria-label={`${t("remove")} ${nameOf(iso)}`}>×</button>
          </li>
        ))}
      </ul>

      {trend.loading && <p className="muted" role="status">{fa ? "در حال دریافت داده‌های مقایسه…" : "Loading comparison data…"}</p>}
      {trend.error && <p className="error" role="alert">{t("error")}: {trend.error}</p>}
      {trend.data && (
        <>
          <section className="grid-cards" aria-label={fa ? "خلاصه مقایسه" : "Comparison summary"}>
            <article className="card"><h3>{fa ? "کشورهای دارای داده" : "Countries with data"}</h3><strong>{num(summaries.filter(s => s.points.length).length,0)} / {num(isos.length,0)}</strong></article>
            <article className="card"><h3>{fa ? "کل نقاط داده" : "Data points"}</h3><strong>{num(summaries.reduce((n,s) => n+s.points.length,0),0)}</strong></article>
            <article className="card"><h3>{fa ? "بازه سالی" : "Year coverage"}</h3><strong>{years.length ? `${num(Math.min(...years),0)}–${num(Math.max(...years),0)}` : "—"}</strong></article>
            <article className="card"><h3>{fa ? "واحد شاخص" : "Indicator unit"}</h3><strong>{unitLabel || trend.data.indicator.unit}</strong></article>
          </section>

          <section className="card" style={{marginTop:20}}>
            <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",gap:12,flexWrap:"wrap"}}>
              <div>
                <h2>{fa ? "ارزیابی اولیه قابلیت مقایسه" : "Comparability screening"}</h2>
                <p className="muted small">{fa
                  ? "این بررسی برای هشدار درباره ناهم‌ترازی داده‌هاست و جایگزین بررسی روش‌شناسی منابع نیست."
                  : "A screening aid for data alignment; it does not replace source-methodology review."}</p>
              </div>
              <strong>{comparisonAudit.aligned
                ? (fa ? "هم‌ترازی بهتر" : "Better aligned")
                : (fa ? "نیازمند احتیاط" : "Use with caution")}</strong>
            </div>
            <div className="grid-cards">
              <article className="card"><h3>{fa ? "پوشش کشورها" : "Country coverage"}</h3><strong>{num(comparisonAudit.covered,0)} / {num(isos.length,0)}</strong></article>
              <article className="card"><h3>{fa ? "سال مشترک" : "Shared year"}</h3><strong>{matchedYear === null ? "—" : num(matchedYear,0)}</strong></article>
              <article className="card"><h3>{fa ? "گروه سنی" : "Age stratum"}</h3><strong>{ageGroup === "ASR" ? "ASR" : ageGroup}</strong></article>
              <article className="card"><h3>{fa ? "برچسب‌های کیفیت" : "Quality labels"}</h3><strong>{num(comparisonAudit.qualities.length,0)}</strong></article>
            </div>
            {comparisonAudit.issues.length > 0 ? (
              <ul className="muted small">{comparisonAudit.issues.map((issue,index) => <li key={index}>{issue}</li>)}</ul>
            ) : <p className="muted small">{fa
              ? "در این غربالگری، اختلاف آشکار در پوشش، سال و برچسب کیفیت مشاهده نشد؛ همسانی روش‌شناسی همچنان باید در منابع بررسی شود."
              : "No obvious mismatch in coverage, year or quality labels was detected by this screen; methodological equivalence still needs source-level review."}</p>}
          </section>

          <section className="card" style={{marginTop:20}}>
            <div className="row" style={{display:"flex",alignItems:"center",justifyContent:"space-between",gap:12,flexWrap:"wrap"}}>
              <div>
                <h2>{fa ? "مقایسه روند کشورها" : "Country trend comparison"}</h2>
                <p className="muted small">{trend.data.indicator.name} · {fa ? "منبع" : "Source"}: {trend.data.indicator.source.name}</p>
              </div>
              <button type="button" style={{padding:"10px 14px",border:"1px solid var(--border, #cbd5e1)",borderRadius:10,background:"var(--surface, #fff)",cursor:"pointer"}} disabled={!summaries.some(s => s.points.length)}
                onClick={() => downloadComparison(indicator, selectedSeries, trend.data!.indicator.name, ageGroup)}>
                {fa ? "دریافت CSV" : "Download CSV"}
              </button>
            </div>
            {selectedSeries.some(s => s.points.length) ? (
              <TrendChart series={selectedSeries.filter(s => s.points.length)} unitLabel={unitLabel}
                forecastLabel={t("forecast_label")} height={420}
                fontFamily="Vazirmatn Variable, system-ui, sans-serif" />
            ) : <p className="muted">{fa ? "در این بازه زمانی داده‌ای برای نمایش وجود ندارد." : "No observations are available in this time window."}</p>}
          </section>

          <section className="card" style={{marginTop:20}}>
            <h2>{fa ? "جدول مقایسه و تغییرات" : "Comparison and change summary"}</h2>
            <div className="table-wrap">
              <table>
                <thead><tr>
                  <th>{fa ? "کشور" : "Country"}</th>
                  <th className="num">{fa ? "آخرین سال" : "Latest year"}</th>
                  <th className="num">{fa ? "آخرین مقدار" : "Latest value"}</th>
                  <th className="num">{fa ? "اولین مقدار" : "First value"}</th>
                  <th className="num">{fa ? "تغییر نسبی" : "Relative change"}</th>
                  <th>{fa ? "کیفیت آخرین داده" : "Latest data quality"}</th>
                  <th className="num">{fa ? "بازه عدم‌قطعیت" : "Uncertainty interval"}</th>
                  <th className="num">{fa ? "تعداد مشاهدات" : "Observations"}</th>
                </tr></thead>
                <tbody>{summaries.map(s => <tr key={s.iso3}>
                  <td>{s.name}</td>
                  <td className="num">{s.last ? num(s.last.year,0) : "—"}</td>
                  <td className="num">{s.last ? num(s.last.value) : "—"}</td>
                  <td className="num">{s.first ? num(s.first.value) : "—"}</td>
                  <td className="num">{s.change === null ? "—" : `${s.change > 0 ? "+" : ""}${num(s.change,1)}%`}</td>
                  <td>{s.last ? (s.last.quality || (fa ? "ثبت نشده" : "Not reported")) : "—"}</td>
                  <td className="num">{s.last && (s.last.low != null || s.last.high != null) ? `${s.last.low != null ? num(s.last.low) : "—"} – ${s.last.high != null ? num(s.last.high) : "—"}` : "—"}</td>
                  <td className="num">{num(s.points.length,0)}</td>
                </tr>)}</tbody>
              </table>
            </div>
            <p className="muted small">{fa
              ? "تغییر نسبی صرفاً اختلاف اولین و آخرین مشاهده موجود در بازه انتخابی است؛ به‌معنای اثر علّی، روند آماری معنادار یا مقایسه هم‌زمان سالانه نیست."
              : "Relative change is the difference between the first and last available observations in the selected window. It is not a causal effect, a test of statistical significance or proof of like-for-like annual comparability."}</p>
          </section>

          <section className="card" style={{marginTop:20}}>
            <h2>{fa ? "مقایسه هم‌سال کشورها" : "Matched-year country comparison"}</h2>
            {matchedYear !== null && matchedValues.length >= 2 ? (
              <>
                <p className="muted small">{fa
                  ? `همه مقادیر زیر مربوط به سال مشترک ${num(matchedYear,0)} هستند؛ این مقایسه اختلاف سال گزارش‌دهی را برای این برش کاهش می‌دهد، اما تفاوت تعریف و پوشش شاخص را برطرف نمی‌کند.`
                  : `All values below refer to the shared year ${num(matchedYear,0)}. This removes reporting-year mismatch for this snapshot, but does not resolve differences in indicator definitions or coverage.`}</p>
                <div className="table-wrap">
                  <table>
                    <thead><tr>
                      <th>{fa ? "کشور" : "Country"}</th>
                      <th className="num">{fa ? "مقدار در سال مشترک" : "Value in matched year"}</th>
                      <th>{fa ? "کیفیت داده" : "Data quality"}</th>
                    </tr></thead>
                    <tbody>{matchedValues.map(item => <tr key={item.iso3}>
                      <td>{item.name}</td>
                      <td className="num">{num(item.value)}</td>
                      <td>{item.quality ? label("data_quality", item.quality) : (fa ? "ثبت نشده" : "Not reported")}</td>
                    </tr>)}</tbody>
                  </table>
                </div>
                {matchedRange && <p className="muted small">{fa
                  ? `دامنه مقادیر در سال مشترک: ${num(matchedRange.min)} تا ${num(matchedRange.max)} ${unitLabel}. ${matchedRange.spread === null ? "درصد اختلاف محاسبه نشد؛ مقدار مرجع صفر است." : `دامنه اختلاف نسبت به کمترین مقدار: ${num(matchedRange.spread,1)}٪.`}`
                  : `Range in the matched year: ${num(matchedRange.min)} to ${num(matchedRange.max)} ${unitLabel}. ${matchedRange.spread === null ? "Percentage spread is not calculated because the minimum is zero." : `Spread relative to the minimum: ${num(matchedRange.spread,1)}%.`}`}</p>}
              </>
            ) : <p className="muted small">{fa
              ? "برای شاخص و بازه انتخابی، حداقل دو کشور سال مشاهده مشترک ندارند؛ بنابراین مقایسه هم‌سال محاسبه نشد."
              : "At least two countries do not share an observation year for this indicator and selected window, so a matched-year comparison is unavailable."}</p>}
            {latestYearGap > 1 && <p className="error small" role="note">{fa
              ? `هشدار: آخرین سال داده کشورها تا ${num(latestYearGap,0)} سال با هم اختلاف دارد. مقادیر آخرین سال را مستقیماً کنار هم تفسیر نکنید.`
              : `Warning: countries' latest observations span ${num(latestYearGap,0)} years. Do not interpret latest values as a same-year comparison.`}</p>}
          </section>

          <section className="card" style={{marginTop:20}}>
            <h2>{fa ? "فراداده و محدودیت مقایسه" : "Metadata and comparability notes"}</h2>
            <dl className="definition-list">
              <dt>{fa ? "کد شاخص" : "Indicator code"}</dt><dd>{trend.data.indicator.code}</dd>
              <dt>{fa ? "واحد" : "Unit"}</dt><dd>{trend.data.indicator.unit}</dd>
              <dt>{fa ? "گروه سنی انتخاب‌شده" : "Selected age group"}</dt><dd>{ageGroup === "ASR" ? (fa ? "استانداردشده سنی (ASR)" : "Age-standardized (ASR)") : ageGroup === "ALL" ? (fa ? "همه سنین؛ استانداردسازی سنی تأیید نشده" : "All ages; age standardization not established") : ageGroup}</dd>
              <dt>{fa ? "استانداردسازی سنی" : "Age standardization"}</dt><dd>{ageGroup === "ASR" ? (fa ? "بله؛ برچسب ASR در داده" : "Yes; ASR stratum in data") : (fa ? "خیر؛ گروه سنی انتخاب‌شده ASR نیست" : "No; selected stratum is not ASR")}</dd>
              <dt>{fa ? "منبع" : "Source"}</dt><dd>{trend.data.indicator.source.name}</dd>
              <dt>{fa ? "مجوز منبع" : "Source licence"}</dt><dd>{trend.data.indicator.source.license || (fa ? "ثبت نشده" : "Not specified")}</dd>
              <dt>{fa ? "نوع داده منبع" : "Source data type"}</dt><dd>{trend.data.indicator.source.is_synthetic ? (fa ? "آزمایشی / مصنوعی" : "Synthetic / demo") : (fa ? "غیرآزمایشی طبق فراداده منبع" : "Non-synthetic per source metadata")}</dd>
            </dl>
            <p className="muted small">{fa
              ? "تعریف، پوشش جمعیتی، گروه سنی، استانداردسازی سنی، سال گزارش و کیفیت منبع ممکن است بین کشورها متفاوت باشد. فقط مقادیر دارای گروه سنی و تعریف قابل‌مقایسه را کنار هم تفسیر کنید."
              : "Definitions, population coverage, age strata, age standardization, reporting years and source quality may differ between countries. Compare only values with compatible age strata and definitions."}</p>
          </section>
        </>
      )}
    </div>
  );
}
