"use client";

import { useMemo, useState } from "react";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";

type Item = {
  code: string;
  name: string;
  disease: string | null;
  countries: number;
  country_total: number;
  country_coverage_pct: number;
  year_min: number | null;
  year_max: number | null;
  distinct_years: number;
  observations: number;
  quality_counts: Record<string, number>;
  source: string;
  source_license: string | null;
  synthetic: boolean;
  coverage_score: number;
  score_note: string;
};
type Resp = {
  items: Item[];
  countries_total: number;
  indicator_count: number;
  note: string;
};
type Filter = "all" | "non_synthetic" | "synthetic" | "license_missing";
type Sort = "coverage" | "observations" | "name";

export default function CoveragePage() {
  const { locale, num } = useLocale();
  const fa = locale === "fa";
  const { data, error, loading } = useApi<Resp>("/coverage", { lang: locale });
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [sort, setSort] = useState<Sort>("coverage");

  const items = useMemo(() => {
    const normalized = query.trim().toLocaleLowerCase();
    return [...(data?.items ?? [])]
      .filter((item) => {
        const matchesQuery = !normalized || [
          item.name, item.code, item.disease ?? "", item.source,
        ].some((value) => value.toLocaleLowerCase().includes(normalized));
        const matchesFilter =
          filter === "all" ||
          (filter === "synthetic" && item.synthetic) ||
          (filter === "non_synthetic" && !item.synthetic) ||
          (filter === "license_missing" && !item.source_license);
        return matchesQuery && matchesFilter;
      })
      .sort((a, b) => {
        if (sort === "name") return a.name.localeCompare(b.name, locale);
        if (sort === "observations") return b.observations - a.observations;
        return b.coverage_score - a.coverage_score;
      });
  }, [data, filter, locale, query, sort]);

  const syntheticCount = data?.items.filter((item) => item.synthetic).length ?? 0;
  const missingLicenseCount = data?.items.filter((item) => !item.source_license).length ?? 0;

  const label = (en: string, faText: string) => (fa ? faText : en);
  const cardStyle = {
    border: "1px solid var(--border, #d7dee5)",
    borderRadius: 14,
    padding: "14px 16px",
    minWidth: 0,
  } as const;

  return (
    <main className="shell page">
      <h1>{label("Data coverage explorer", "کاوشگر پوشش داده")}</h1>
      <p>
        {label(
          "Explore the indicators currently loaded in the Atlas. Coverage describes catalogue completeness within this application; it is not a measure of source completeness, evidence certainty, or clinical validity.",
          "شاخص‌های بارگذاری‌شده در اطلس را بررسی کنید. پوشش، کامل‌بودن کاتالوگ در همین سامانه را توصیف می‌کند؛ نه کامل‌بودن منابع اصلی، قطعیت شواهد یا اعتبار بالینی را.",
        )}
      </p>

      {loading && <p>{label("Loading coverage catalogue…", "در حال بارگذاری کاتالوگ پوشش…")}</p>}
      {error && <p className="error" role="alert">{error}</p>}

      {data && (
        <>
          <section aria-label={label("Coverage summary", "خلاصه پوشش")} style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 12, margin: "20px 0" }}>
            <div style={cardStyle}>
              <small className="muted">{label("Indicators in catalogue", "شاخص‌های کاتالوگ")}</small>
              <div style={{ fontSize: 26, fontWeight: 700 }}>{num(data.indicator_count, 0)}</div>
            </div>
            <div style={cardStyle}>
              <small className="muted">{label("Countries represented", "کشورهای دارای داده")}</small>
              <div style={{ fontSize: 26, fontWeight: 700 }}>{num(data.countries_total, 0)}</div>
            </div>
            <div style={cardStyle}>
              <small className="muted">{label("Synthetic indicators", "شاخص‌های ساختگی")}</small>
              <div style={{ fontSize: 26, fontWeight: 700 }}>{num(syntheticCount, 0)}</div>
            </div>
            <div style={cardStyle}>
              <small className="muted">{label("License not recorded", "مجوز ثبت‌نشده")}</small>
              <div style={{ fontSize: 26, fontWeight: 700 }}>{num(missingLicenseCount, 0)}</div>
            </div>
          </section>

          <section className="student-card" aria-label={label("Find and filter indicators", "جست‌وجو و فیلتر شاخص‌ها")} style={{ margin: "18px 0" }}>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 12 }}>
              <label>
                {label("Search name, code, disease or source", "جست‌وجوی نام، کد، بیماری یا منبع")}
                <input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder={label("e.g. incidence, WHO, J10", "مثلاً بروز، WHO، J10")}
                  style={{ display: "block", width: "100%", marginTop: 6 }}
                />
              </label>
              <label>
                {label("Catalogue filter", "فیلتر کاتالوگ")}
                <select value={filter} onChange={(event) => setFilter(event.target.value as Filter)} style={{ display: "block", width: "100%", marginTop: 6 }}>
                  <option value="all">{label("All entries", "همه موارد")}</option>
                  <option value="non_synthetic">{label("Non-synthetic entries", "موارد غیرساختگی")}</option>
                  <option value="synthetic">{label("Synthetic entries", "موارد ساختگی")}</option>
                  <option value="license_missing">{label("License not recorded", "مجوز ثبت نشده")}</option>
                </select>
              </label>
              <label>
                {label("Sort by", "مرتب‌سازی بر اساس")}
                <select value={sort} onChange={(event) => setSort(event.target.value as Sort)} style={{ display: "block", width: "100%", marginTop: 6 }}>
                  <option value="coverage">{label("Coverage index (high to low)", "شاخص پوشش (نزولی)")}</option>
                  <option value="observations">{label("Observation rows (high to low)", "تعداد ردیف‌ها (نزولی)")}</option>
                  <option value="name">{label("Indicator name (A–Z)", "نام شاخص (الف تا ی)")}</option>
                </select>
              </label>
            </div>
            <p className="muted small" aria-live="polite" style={{ marginBottom: 0 }}>
              {label("Showing", "نمایش")} {num(items.length, 0)} {label("of", "از")} {num(data.items.length, 0)} {label("indicators", "شاخص")}
            </p>
          </section>

          <div className="table-scroll">
            <table className="data">
              <thead>
                <tr>
                  <th>{label("Indicator", "شاخص")}</th>
                  <th>{label("Disease", "بیماری")}</th>
                  <th>{label("Country coverage", "پوشش کشورها")}</th>
                  <th>{label("Year range", "بازه سال")}</th>
                  <th>{label("Rows", "ردیف‌ها")}</th>
                  <th>{label("Data classes", "طبقات داده")}</th>
                  <th>{label("Source & license", "منبع و مجوز")}</th>
                  <th>{label("Coverage index", "شاخص پوشش")}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.code}>
                    <td>
                      <strong>{item.name}</strong>
                      <small className="muted" style={{ display: "block" }}>{item.code}</small>
                    </td>
                    <td>{item.disease || "—"}</td>
                    <td>{num(item.countries, 0)}/{num(item.country_total, 0)} ({num(item.country_coverage_pct, 0)}%)</td>
                    <td>{item.year_min ?? "—"}–{item.year_max ?? "—"} · {num(item.distinct_years, 0)} {label("years", "سال")}</td>
                    <td>{num(item.observations, 0)}</td>
                    <td>
                      {Object.entries(item.quality_counts).map(([kind, count]) => (
                        <span key={kind} style={{ display: "block" }}>{kind}: {num(count, 0)}</span>
                      ))}
                      {item.synthetic && <span className="warn-box">{label("Synthetic test data", "داده ساختگی آزمایشی")}</span>}
                    </td>
                    <td>
                      {item.source || "—"}
                      <small className="muted" style={{ display: "block" }}>
                        {item.source_license || label("License not recorded", "مجوز ثبت نشده")}
                      </small>
                    </td>
                    <td>
                      <strong>{num(item.coverage_score, 0)}/100</strong>
                      <div role="img" aria-label={label(`Descriptive coverage index ${item.coverage_score} out of 100`, `شاخص توصیفی پوشش ${item.coverage_score} از ۱۰۰`)} style={{ height: 6, background: "var(--border, #d7dee5)", borderRadius: 99, marginTop: 6, overflow: "hidden" }}>
                        <div style={{ width: `${Math.max(0, Math.min(100, item.coverage_score))}%`, height: "100%", background: "var(--accent, #168c86)" }} />
                      </div>
                      {item.score_note && <small className="muted" style={{ display: "block", marginTop: 4 }}>{item.score_note}</small>}
                    </td>
                  </tr>
                ))}
                {items.length === 0 && (
                  <tr><td colSpan={8}>{label("No indicators match these filters.", "شاخصی با این فیلترها پیدا نشد.")}</td></tr>
                )}
              </tbody>
            </table>
          </div>

          <aside className="student-card" style={{ marginTop: 18 }}>
            <h2>{label("How to interpret this page", "راهنمای تفسیر این صفحه")}</h2>
            <ul>
              <li>{label("A missing row means no matching record was found in the current Atlas catalogue; it does not mean the disease, exposure, or effect is absent.", "نبود ردیف یعنی در کاتالوگ فعلی اطلس رکورد منطبق پیدا نشده است؛ نه اینکه بیماری، مواجهه یا اثر وجود ندارد.")}</li>
              <li>{label("A coverage index is descriptive and must not be read as a scientific quality score or evidence grade.", "شاخص پوشش توصیفی است و نباید به‌عنوان امتیاز کیفیت علمی یا درجه شواهد تفسیر شود.")}</li>
              <li>{label("A missing license field is a review flag. Public availability does not establish permission for commercial reuse.", "ثبت‌نشدن مجوز، نیازمند بازبینی است. دسترسی عمومی به‌تنهایی مجوز استفاده تجاری ایجاد نمی‌کند.")}</li>
              <li>{label("Synthetic test data are kept separate from real-world evidence and must never support health conclusions.", "داده ساختگی آزمایشی از شواهد دنیای واقعی جداست و هرگز نباید مبنای نتیجه‌گیری سلامت قرار گیرد.")}</li>
            </ul>
            <p className="muted small">{data.note}</p>
          </aside>
        </>
      )}
    </main>
  );
}
