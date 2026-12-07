"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useLocale } from "@/lib/i18n";

type DemoEndpoint = { id: string; path: string; labelEn: string; labelFa: string; descriptionEn: string; descriptionFa: string };

const endpoints: DemoEndpoint[] = [
  { id: "meta", path: "/meta", labelEn: "Platform metadata", labelFa: "فراداده سامانه", descriptionEn: "Basic API and platform metadata.", descriptionFa: "فراداده پایه API و سامانه." },
  { id: "countries", path: "/countries", labelEn: "Country catalogue", labelFa: "فهرست کشورها", descriptionEn: "Browse the country reference catalogue.", descriptionFa: "فهرست مرجع کشورها را دریافت کنید." },
  { id: "diseases", path: "/diseases", labelEn: "Disease catalogue", labelFa: "فهرست بیماری‌ها", descriptionEn: "Diseases with registered indicators.", descriptionFa: "بیماری‌های دارای شاخص ثبت‌شده." },
];

export default function DeveloperPortal() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [selected, setSelected] = useState("meta");
  const [result, setResult] = useState<unknown>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const endpoint = endpoints.find((item) => item.id === selected) ?? endpoints[0];

  async function runRequest() {
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const data = await api<unknown>(endpoint.path, selected === "diseases" ? { only_with_data: true } : undefined);
      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : (fa ? "درخواست ناموفق بود." : "Request failed."));
    } finally {
      setLoading(false);
    }
  }

  const curl = `curl -sS 'https://YOUR_API_HOST/api${endpoint.path}${selected === "diseases" ? "?only_with_data=true" : ""}' \\\n  -H 'Accept: application/json'`;
  return (
    <div className="developer-portal">
      <section className="developer-hero">
        <div className="developer-eyebrow">GLOBAL HEALTH ATLAS · DEVELOPERS</div>
        <h1>{fa ? "داده‌های سلامت را به محصول بعدی‌تان متصل کنید" : "Build with global health data"}</h1>
        <p>{fa ? "API مستند، خروجی‌های قابل استناد و ابزارهای پژوهشی برای توسعه‌دهندگان، دانشگاه‌ها و تیم‌های داده." : "Documented endpoints, citable data exports and research tools for developers, universities and data teams."}</p>
        <div className="developer-hero-actions">
          <a className="button button-primary" href="https://global-health-api.onrender.com/docs" target="_blank" rel="noreferrer">{fa ? "بازکردن مستندات تعاملی" : "Open interactive docs"} ↗</a>
          <a className="button button-secondary" href="https://github.com/MOKOOLI/global-health/blob/feat/age-standardization-controls/docs/developer-api.md" target="_blank" rel="noreferrer">{fa ? "راهنمای کامل توسعه‌دهندگان" : "Developer handbook"} ↗</a>
        </div>
      </section>

      <section className="developer-grid">
        <article className="developer-card">
          <span className="developer-kicker">01 / EXPLORE</span>
          <h2>{fa ? "کاوش API زنده" : "Try the public API"}</h2>
          <p>{fa ? "یکی از مسیرهای عمومی را انتخاب کنید و پاسخ واقعی JSON را مشاهده کنید." : "Choose a public endpoint and inspect its live JSON response."}</p>
          <label htmlFor="developer-endpoint">{fa ? "مسیر API" : "API endpoint"}</label>
          <select id="developer-endpoint" value={selected} onChange={(event) => { setSelected(event.target.value); setResult(null); setError(""); }}>
            {endpoints.map((item) => <option key={item.id} value={item.id}>{fa ? item.labelFa : item.labelEn} — {item.path}</option>)}
          </select>
          <p className="developer-endpoint-description">{fa ? endpoint.descriptionFa : endpoint.descriptionEn}</p>
          <button className="button button-primary" type="button" onClick={runRequest} disabled={loading}>{loading ? (fa ? "در حال دریافت…" : "Requesting…") : (fa ? "اجرای درخواست" : "Run request")}</button>
          {error && <div className="developer-error" role="alert">{error}</div>}
          {result !== null && <pre className="developer-json"><code>{JSON.stringify(result, null, 2)}</code></pre>}
        </article>
        <article className="developer-card">
          <span className="developer-kicker">02 / INTEGRATE</span>
          <h2>{fa ? "شروع سریع با cURL" : "Quick start with cURL"}</h2>
          <p>{fa ? "برای آزمایش اولیه، مسیرهای عمومی بدون کلید نیز قابل فراخوانی هستند." : "Public read endpoints can be tested without a key."}</p>
          <pre className="developer-code"><code>{curl}</code></pre>
          <p>{fa ? "برای سهمیه‌های بالاتر، کلید صادرشده را در هدر X-API-Key قرار دهید. کلید فقط یک‌بار هنگام صدور نمایش داده می‌شود." : "For higher rate limits, pass an issued key in the X-API-Key header. The secret is shown only once when created."}</p>
          <pre className="developer-code"><code>{"-H 'X-API-Key: YOUR_KEY'"}</code></pre>
        </article>
      </section>

      <section className="developer-card developer-steps">
        <span className="developer-kicker">03 / SHIP RESPONSIBLY</span>
        <h2>{fa ? "از نمونه تا محصول" : "From first call to production"}</h2>
        <div className="developer-step-grid">
          <div><b>1</b><strong>{fa ? "بررسی منبع" : "Review provenance"}</strong><p>{fa ? "منبع، مجوز، تعریف شاخص و تاریخ به‌روزرسانی را بررسی کنید." : "Check source, licence, indicator definition and update date."}</p></div>
          <div><b>2</b><strong>{fa ? "مدیریت کلید" : "Protect credentials"}</strong><p>{fa ? "کلید را فقط سمت سرور نگه دارید؛ هرگز در مرورگر یا مخزن عمومی قرار ندهید." : "Keep keys server-side; never expose them in browser code or public repositories."}</p></div>
          <div><b>3</b><strong>{fa ? "رعایت محدودیت‌ها" : "Respect limits"}</strong><p>{fa ? "به هدرهای محدودیت نرخ و پاسخ ۴۲۹ توجه کنید." : "Handle rate-limit headers and HTTP 429 responses."}</p></div>
          <div><b>4</b><strong>{fa ? "استناد دقیق" : "Cite accurately"}</strong><p>{fa ? "فراداده و مجوز منبع اصلی را همراه داده بازنشرشده حفظ کنید." : "Preserve original-source attribution and licence metadata when redistributing."}</p></div>
        </div>
      </section>

      <section className="developer-note">
        <strong>{fa ? "محدودیت علمی و مجوزی" : "Scientific and licensing boundary"}</strong>
        <p>{fa ? "شاخص‌های عملیاتی منابع، کیفیت علمی یا صحت داده را تضمین نمی‌کنند. مجوز هر منبع را جداگانه بررسی کنید؛ داشتن API Key مجوز بازنشر یا استفاده تجاری ایجاد نمی‌کند. داده‌های مصنوعی برای تصمیم‌گیری واقعی مناسب نیستند." : "Operational source metrics do not certify scientific validity or data accuracy. Review each source licence independently; an API key does not grant redistribution or commercial rights. Synthetic data must not be used for real-world decisions."}</p>
      </section>
    </div>
  );
}
