"use client";

import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";

type SourceValue = {
  source_code: string;
  source_name: string;
  source_url: string | null;
  source_license: string | null;
  indicator_code: string;
  indicator_name: string;
  external_code: string | null;
  higher_is_worse: boolean | null;
  source_citation: string | null;
  value: number;
  low: number | null;
  high: number | null;
  data_quality: string | null;
};
type Candidate = {
  disease: { slug: string; name: string };
  measure: string;
  unit: string;
  age_standardized: boolean;
  stratum: { country_iso3: string; year: number; sex: string | null; age_group: string | null };
  sources: SourceValue[];
  source_count: number;
  alignment_basis: string[];
  requires_curator_confirmation: boolean;
};
type ConcordanceResponse = {
  checked_groups: number;
  candidate_groups: number;
  scanned_observations: number;
  scan_limit: number;
  truncated: boolean;
  candidates: Candidate[];
  interpretation: string;
  next_step: string;
};

function number(value: number | null | undefined, locale: string) {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat(locale === "fa" ? "fa-IR" : "en-US", { maximumFractionDigits: 3 }).format(value);
}

export default function ConcordancePage() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [countryInput, setCountryInput] = useState("");
  const country = countryInput.trim().toUpperCase();
  const validCountry = /^[A-Z]{3}$/.test(country);
  const result = useApi<ConcordanceResponse>("/concordance/candidates", validCountry ? { country } : {});
  const [query, setQuery] = useState("");
  const fmt = (n: number) => new Intl.NumberFormat(fa ? "fa-IR" : "en-US").format(n);
  const candidates = useMemo(() => (result.data?.candidates ?? []).filter((item) =>
    !query || [item.disease.name, item.disease.slug, item.measure, item.unit, item.stratum.country_iso3,
      ...item.sources.flatMap((source) => [source.source_name, source.indicator_name, source.indicator_code])]
      .join(" ").toLowerCase().includes(query.toLowerCase())
  ), [result.data, query]);

  return <main className="shell page">
    <p className="eyebrow">{fa ? "پژوهش · هم‌ترازی منابع · بازبینی انسانی" : "RESEARCH · SOURCE ALIGNMENT · HUMAN REVIEW"}</p>
    <h1>{fa ? "آزمایشگاه تطبیق بین‌منبعی" : "Cross-source concordance laboratory"}</h1>
    <p className="lead">{fa
      ? "این ابزار گروه‌هایی از مشاهدات را پیدا می‌کند که از نظر بیماری، سنجه، واحد و لایه جمعیت‌شناختی مشابه‌اند. این شباهت فقط یک سرنخ برای بررسی است و به معنای یکسان‌بودن تعریف شاخص‌ها یا قابلیت ادغام داده‌ها نیست."
      : "This tool identifies observation groups that share disease, measure, unit and demographic strata. Similarity is a review lead only; it does not establish identical indicator definitions or justify pooling."}</p>

    <section className="grid-cards">
      {[
        [fa ? "گروه‌های بررسی‌شده" : "Groups checked", result.data ? fmt(result.data.checked_groups) : "—"],
        [fa ? "نامزدهای تطبیق" : "Alignment candidates", result.data ? fmt(result.data.candidate_groups) : "—"],
        [fa ? "مشاهدات اسکن‌شده" : "Observations scanned", result.data ? fmt(result.data.scanned_observations) : "—"],
        [fa ? "گروه‌های نمایش‌داده‌شده" : "Candidates displayed", result.data ? fmt(result.data.candidates.length) : "—"]
      ].map(([label, value]) => <article className="card" key={label}><h3>{label}</h3><strong>{value}</strong></article>)}
    </section>

    <section className="card" style={{ marginTop: 24 }}>
      <h2>{fa ? "فیلتر و جست‌وجو" : "Filter & search"}</h2>
      <div className="controls">
        <label><span>{fa ? "کد کشور سه‌حرفی (ISO)" : "Three-letter country code (ISO)"}</span>
          <input value={countryInput} onChange={(event) => setCountryInput(event.target.value.toUpperCase().replace(/[^A-Z]/g, "").slice(0, 3))} placeholder="DEU" maxLength={3} />
        </label>
        <label><span>{fa ? "جست‌وجوی بیماری، منبع یا شاخص" : "Search disease, source or indicator"}</span>
          <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder={fa ? "مثلاً malaria یا WHO" : "e.g. malaria or WHO"} />
        </label>
      </div>
      {countryInput.length > 0 && !validCountry && <p className="muted small">{fa ? "برای فیلتر کشور، کد سه‌حرفی ISO را کامل وارد کنید." : "Enter a complete three-letter ISO country code to filter."}</p>}
      {result.loading && <p>{fa ? "در حال تحلیل گروه‌های داده…" : "Scanning observation groups…"}</p>}
      {result.error && <p className="error" role="alert">{fa ? "دریافت نامزدها ناموفق بود: " : "Could not load candidates: "}{result.error}</p>}
      {result.data?.truncated && <p className="q q-estimated">{fa
        ? `اسکن به سقف ${fmt(result.data.scan_limit)} مشاهده رسیده است؛ نتایج ممکن است کامل نباشند. برای بررسی دقیق‌تر، کشور را فیلتر کنید.`
        : `The scan reached its ${fmt(result.data.scan_limit)}-observation limit; results may be incomplete. Filter by country for a narrower review.`}</p>}
    </section>

    <section style={{ marginTop: 24 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 12, flexWrap: "wrap" }}>
        <h2>{fa ? "گروه‌های پیشنهادی برای بازبینی" : "Candidate groups for review"}</h2>
        <span className="muted small">{fmt(candidates.length)} {fa ? "گروه" : "groups"}</span>
      </div>
      {candidates.map((item, index) => <article className="card" key={`${item.disease.slug}-${item.stratum.country_iso3}-${item.stratum.year}-${item.measure}-${index}`} style={{ marginTop: 14 }}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
          <div><p className="eyebrow">{item.stratum.country_iso3} · {item.stratum.year}</p><h3>{item.disease.name}</h3></div>
          <span className="q q-estimated">{fa ? `${fmt(item.source_count)} منبع · نیازمند تأیید` : `${fmt(item.source_count)} sources · review required`}</span>
        </div>
        <p><strong>{fa ? "سنجه:" : "Measure:"}</strong> {item.measure || "—"} <span className="muted">·</span> <strong>{fa ? "واحد:" : "Unit:"}</strong> {item.unit || "—"}</p>
        <p className="muted small">{fa ? "لایه جمعیتی:" : "Stratum:"} {item.stratum.sex || (fa ? "همه جنسیت‌ها/نامشخص" : "All/unspecified")} · {item.stratum.age_group || (fa ? "همه سنین/نامشخص" : "All/unspecified")} · {item.age_standardized ? (fa ? "استانداردشده از نظر سن" : "Age-standardized") : (fa ? "غیراستانداردشده از نظر سن" : "Not age-standardized")}</p>
        <div className="table-scroll"><table className="data"><thead><tr>
          <th>{fa ? "منبع و شاخص" : "Source & indicator"}</th><th>{fa ? "مقدار" : "Value"}</th><th>{fa ? "بازه عدم‌قطعیت" : "Uncertainty interval"}</th><th>{fa ? "طبقه‌بندی کیفیت" : "Quality label"}</th>
        </tr></thead><tbody>{item.sources.map((source) => <tr key={source.source_code + source.indicator_code}>
          <td style={{ whiteSpace: "normal", minWidth: 220 }}><strong>{source.source_name}</strong><br />{source.indicator_name}<br /><span className="muted small">{source.indicator_code}{source.external_code ? ` · ${source.external_code}` : ""}</span>
            {source.source_url && <><br /><a href={source.source_url} target="_blank" rel="noreferrer">{fa ? "صفحه منبع" : "Source page"}</a></>}
            {source.source_citation && <p className="muted small">{source.source_citation}</p>}
          </td>
          <td>{number(source.value, locale)} <span className="muted small">{item.unit}</span></td>
          <td>{source.low === null && source.high === null ? "—" : `${number(source.low, locale)} – ${number(source.high, locale)}`}</td>
          <td>{source.data_quality || "—"}</td>
        </tr>)}</tbody></table></div>
        <p className="muted small">{fa ? "مجوز:" : "License:"} {item.sources.map((source) => source.source_license || (fa ? "ثبت‌نشده" : "Not recorded")).filter((value, i, all) => all.indexOf(value) === i).join(" · ")}</p>
      </article>)}
      {result.data && candidates.length === 0 && <p className="muted">{fa ? "با این فیلتر نامزدی پیدا نشد." : "No candidates match this filter."}</p>}
    </section>

    {result.data && <section className="card" style={{ marginTop: 24 }}>
      <h2>{fa ? "محدودیت تفسیر و گام بعدی" : "Interpretation limits & next step"}</h2>
      <p>{result.data.interpretation}</p>
      <p>{result.data.next_step}</p>
      <p className="muted small">{fa
        ? "تفاوت مقدارها به‌تنهایی نشانه خطای منبع یا اختلاف علمی نیست. پیش از هر مقایسه رسمی باید تعریف مورد، مخرج، جمعیت هدف، روش برآورد، پوشش و روش محاسبه عدم‌قطعیت بررسی و مستند شود."
        : "Differences in values alone do not indicate source error or scientific disagreement. Before formal comparison, review and document case definition, denominator, target population, estimation method, coverage and uncertainty method."}</p>
    </section>}
  </main>;
}
