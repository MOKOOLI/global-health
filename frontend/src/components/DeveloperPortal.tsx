"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import ResearchAccessForm from "@/components/ResearchAccessForm";

type DemoEndpoint = { id: string; path: string; labelEn: string; labelFa: string; descriptionEn: string; descriptionFa: string };

const endpoints: DemoEndpoint[] = [
  { id: "meta", path: "/meta", labelEn: "Platform metadata", labelFa: "فراداده سامانه", descriptionEn: "Basic API and platform metadata.", descriptionFa: "فراداده پایه API و سامانه." },
  { id: "countries", path: "/countries", labelEn: "Country catalogue", labelFa: "فهرست کشورها", descriptionEn: "Browse the country reference catalogue.", descriptionFa: "فهرست مرجع کشورها را دریافت کنید." },
  { id: "diseases", path: "/diseases", labelEn: "Disease catalogue", labelFa: "فهرست بیماری‌ها", descriptionEn: "Diseases with registered indicators.", descriptionFa: "بیماری‌های دارای شاخص ثبت‌شده." },
];

type UsageResp = {
  key: { prefix: string; tier: string; created_at: string | null; last_used_at: string | null };
  rate_limit: { requests_per_minute: number };
  period_days: number;
  totals: { requests: number; successful: number; errors: number };
  daily: Array<{ date: string; requests: number; successful: number; errors: number }>;
};

export default function DeveloperPortal() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [selected, setSelected] = useState("meta");
  const [result, setResult] = useState<unknown>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const [usage, setUsage] = useState<UsageResp | null>(null);
  const [usageError, setUsageError] = useState("");
  const [usageLoading, setUsageLoading] = useState(false);
  const [rateState, setRateState] = useState<{ limit: number; remaining: number } | null>(null);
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

  async function loadUsage() {
    if (!apiKey.trim()) return;
    setUsageLoading(true);
    setUsageError("");
    setUsage(null);
    try {
      const data = await api<UsageResp>("/developer/usage", undefined, { "X-API-Key": apiKey.trim() }, (limit, remaining) => setRateState({ limit, remaining }));
      setUsage(data);
    } catch (e) {
      setUsageError(e instanceof Error ? e.message : (fa ? "دریافت گزارش ناموفق بود." : "Could not load usage."));
    } finally {
      setUsageLoading(false);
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
          <a className="button button-secondary" href={`/${locale}/status`}>{fa ? "وضعیت زنده API" : "Live API status"} ↗</a>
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


      <section className="developer-card developer-usage">
        <span className="developer-kicker">04 / API ANALYTICS</span>
        <h2>{fa ? "داشبورد مصرف API" : "Your API usage dashboard"}</h2>
        <p>{fa ? "کلید API صادرشده را وارد کنید تا آمار همان کلید را ببینید. کلید فقط در حافظه همین صفحه می‌ماند و ذخیره نمی‌شود." : "Enter an issued API key to view usage for that key only. It stays in this page's memory and is never saved."}</p>
        <div className="developer-key-entry">
          <label htmlFor="developer-api-key">{fa ? "کلید API" : "API key"}</label>
          <input id="developer-api-key" type="password" autoComplete="off" spellCheck={false} value={apiKey} onChange={(event) => { setApiKey(event.target.value); setUsage(null); setUsageError(""); setRateState(null); }} placeholder="gha_••••••••" />
          <button className="button button-primary" type="button" onClick={loadUsage} disabled={usageLoading || !apiKey.trim()}>{usageLoading ? (fa ? "در حال دریافت…" : "Loading…") : (fa ? "مشاهده گزارش من" : "Load my usage")}</button>
          <button className="button button-secondary" type="button" onClick={() => { setApiKey(""); setUsage(null); setUsageError(""); setRateState(null); }}>{fa ? "پاک‌کردن کلید" : "Clear key"}</button>
        </div>
        {usageError && <div className="developer-error" role="alert">{usageError}</div>}
        {usage && <>
          <div className="developer-usage-meta"><span>{fa ? "کلید" : "Key"}: <code>{usage.key.prefix}••••</code></span><span>{fa ? "طرح" : "Tier"}: <b>{usage.key.tier}</b></span><span>{fa ? "دوره" : "Period"}: {usage.period_days} {fa ? "روز" : "days"}</span></div>
          <div className="developer-metric-grid">
            <div><small>{fa ? "درخواست‌های ثبت‌شده" : "Recorded requests"}</small><strong>{usage.totals.requests.toLocaleString()}</strong></div>
            <div><small>{fa ? "موفق" : "Successful"}</small><strong>{usage.totals.successful.toLocaleString()}</strong></div>
            <div><small>{fa ? "خطاهای HTTP" : "HTTP errors"}</small><strong>{usage.totals.errors.toLocaleString()}</strong></div>
            <div><small>{fa ? "سقف در دقیقه" : "Per-minute limit"}</small><strong>{usage.rate_limit.requests_per_minute.toLocaleString()}</strong></div>
            <div><small>{fa ? "باقی‌مانده در پاسخ اخیر" : "Remaining on latest response"}</small><strong>{rateState ? rateState.remaining.toLocaleString() : "—"}</strong></div>
          </div>
          <div className="developer-usage-table-wrap">
            <table className="developer-usage-table">
              <thead><tr><th>{fa ? "تاریخ" : "Date"}</th><th>{fa ? "کل درخواست" : "Requests"}</th><th>{fa ? "موفق" : "Success"}</th><th>{fa ? "خطا" : "Errors"}</th></tr></thead>
              <tbody>{usage.daily.slice().reverse().map((day) => <tr key={day.date}><td>{day.date}</td><td>{day.requests}</td><td>{day.successful}</td><td>{day.errors}</td></tr>)}</tbody>
            </table>
          </div>
          <p className="developer-endpoint-description">{fa ? "باقی‌مانده سهمیه از هدر پاسخ آخر خوانده می‌شود. آمار روزانه فقط درخواست‌های احراز هویت‌شده‌ای را می‌شمارد که از محدودکننده نرخ عبور کرده‌اند؛ درخواست داشبورد پس از ارسال پاسخ در آمار ثبت می‌شود." : "Remaining quota is read from the latest response header. Daily counts include authenticated requests admitted by the rate limiter; this dashboard request is recorded after its response."}</p>
        </>}
        <p className="developer-security-note">{fa ? "امنیت: کلید را روی دستگاه مشترک وارد نکنید. کلید خود را در اختیار هیچ‌کس نگذارید؛ برای لغو کلید با مدیر سامانه تماس بگیرید." : "Security: do not enter your key on shared devices or share it with anyone. Contact the platform operator to revoke a compromised key."}</p>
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

      <ResearchAccessForm />

      <section className="developer-note">
        <strong>{fa ? "محدودیت علمی و مجوزی" : "Scientific and licensing boundary"}</strong>
        <p>{fa ? "شاخص‌های عملیاتی منابع، کیفیت علمی یا صحت داده را تضمین نمی‌کنند. مجوز هر منبع را جداگانه بررسی کنید؛ داشتن API Key مجوز بازنشر یا استفاده تجاری ایجاد نمی‌کند. داده‌های مصنوعی برای تصمیم‌گیری واقعی مناسب نیستند." : "Operational source metrics do not certify scientific validity or data accuracy. Review each source licence independently; an API key does not grant redistribution or commercial rights. Synthetic data must not be used for real-world decisions."}</p>
      </section>
    </div>
  );
}
