import type { Metadata } from "next";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const fa = locale === "fa";
  return {
    title: fa ? "راهنمای API و داده‌های باز | اطلس سلامت جهانی" : "Open Data API Guide | Global Health Atlas",
    description: fa
      ? "راهنمای دسترسی به API عمومی، خروجی CSV و فراداده شاخص‌ها در اطلس سلامت جهانی."
      : "A practical guide to the Global Health Atlas public API, CSV exports and indicator metadata.",
    alternates: {
      canonical: `https://global-health-nu.vercel.app/${locale}/api-guide`,
      languages: {
        fa: "https://global-health-nu.vercel.app/fa/api-guide",
        en: "https://global-health-nu.vercel.app/en/api-guide",
        "x-default": "https://global-health-nu.vercel.app/en/api-guide"
      }
    }
  };
}

export default async function ApiGuide({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const fa = locale === "fa";
  const links = fa
    ? { coverage: "/fa/coverage", trust: "/fa/trust", explore: "/fa/explore" }
    : { coverage: "/en/coverage", trust: "/en/trust", explore: "/en/explore" };

  return <main className="shell page prose">
    <h1>{fa ? "راهنمای API و داده‌های باز" : "Open data & API guide"}</h1>
    <p>{fa
      ? "اطلس سلامت جهانی برای بازاستفاده آموزشی و پژوهشی از داده‌ها، مسیرهای API و خروجی‌های CSV ارائه می‌کند. قبل از استفاده، منبع، مجوز، نسخه، تعریف شاخص و محدودیت‌ها را بررسی کنید."
      : "Global Health Atlas provides API endpoints and CSV exports for educational and research reuse. Check source, licence, data version, indicator definition and limitations before use."}</p>
    <h2>{fa ? "مستندات تعاملی API" : "Interactive API reference"}</h2>
    <p>{fa ? "قرارداد جاری API از مستندات زنده OpenAPI قابل دریافت است." : "The current API contract is available through the live OpenAPI reference."}</p>
    <p><a href="https://global-health-api.onrender.com/docs" target="_blank" rel="noreferrer">Swagger UI</a>{" · "}<a href="https://global-health-api.onrender.com/openapi.json" target="_blank" rel="noreferrer">OpenAPI JSON</a></p>
    <h2>{fa ? "فهرست و جست‌وجو" : "Catalogue and search"}</h2>
    <ul>
      <li><code>/api/countries</code> — {fa ? "فهرست کشورها" : "Country catalogue"}</li>
      <li><code>/api/diseases?only_with_data=true</code> — {fa ? "بیماری‌های دارای شاخص ثبت‌شده" : "Diseases with registered indicators"}</li>
      <li><code>/api/search?q=...</code> — {fa ? "جست‌وجوی اطلس" : "Atlas search"}</li>
      <li><code>/api/meta</code> — {fa ? "اطلاعات سامانه" : "Platform metadata"}</li>
    </ul>
    <h2>{fa ? "دریافت CSV" : "CSV download"}</h2>
    <p><code>/api/export/indicator/INDICATOR_CODE.csv</code></p>
    <p>{fa
      ? "کد شاخص را از صفحه کاوش یا پاسخ API پیدا کنید. فایل CSV همراه با ستون‌های منبع و نسخه/پرچم داده صادر می‌شود؛ جزئیات را در خروجی بررسی کنید."
      : "Find an indicator code in Explore or API responses. The CSV export includes source and version/flag fields; inspect the exported metadata."}</p>
    <h2>{fa ? "فراداده و استناد" : "Metadata and citation"}</h2>
    <p><code>/api/datapackage/INDICATOR_CODE.json</code></p>
    <p>{fa
      ? "این مسیر فراداده بسته داده و آدرس خروجی CSV را برمی‌گرداند. برای انتشار، روش، مجوز و منبع اصلی را نیز ذکر کنید."
      : "This endpoint returns dataset package metadata and a CSV resource path. Cite the original source, licence and methodology when publishing."}</p>
    <h2>{fa ? "کاتالوگ عمومی سطوح API" : "Public API access catalogue"}</h2>
    <p>{fa ? "برای مشاهده سقف واقعی هر سطح، روش صدور کلید و وضعیت پرداخت، مسیر زیر را بخوانید. این سطوح اشتراک پولی نیستند و فعلاً پرداخت یا ثبت‌نام خودکار فعال نیست." : "Inspect the actual request ceiling, key issuance method and billing status for each access profile below. These are not paid subscriptions; billing and self-service signup are currently disabled."}</p>
    <p><code>/api/plans</code></p>
    <h2>{fa ? "محدودیت نرخ درخواست و کلید API" : "Rate limits and API keys"}</h2>
    <p>{fa ? "سقف فعلی هر دقیقه: ناشناس ۱۲۰، رایگان ۲۴۰، دانشگاهی ۶۰۰ و حرفه‌ای ۲۴۰۰ درخواست. کلید صادرشده را در هدر X-API-Key ارسال کنید. ثبت‌نام عمومی خودکار برای دریافت کلید فعال نیست؛ کلیدها توسط مدیر سامانه صادر می‌شوند. پاسخ‌ها هدرهای X-RateLimit-Limit و X-RateLimit-Remaining دارند و درخواست محدودشده پاسخ ۴۲۹ و Retry-After دریافت می‌کند." : "Current per-minute tiers: anonymous 120, free 240, academic 600 and pro 2,400 requests. Send an issued key in the X-API-Key header. There is no public self-service key signup; operators issue keys. Responses include X-RateLimit-Limit and X-RateLimit-Remaining; throttled requests return HTTP 429 and Retry-After."}</p>
    <p><a href={fa ? "/fa/methodology" : "/en/methodology"}>{fa ? "روش‌شناسی و راهنمای استناد" : "Methods and citation guidance"}</a></p>
    <h2>{fa ? "محدودیت‌ها و استفاده مسئولانه" : "Limitations and responsible use"}</h2>
    <p>{fa
      ? "این داده‌ها ممکن است پوشش ناقص، تفاوت تعاریف، تأخیر، مدل‌سازی یا داده آزمایشی داشته باشند. از داده‌ها برای تصمیم‌گیری فردی بالینی استفاده نکنید و داده مفقود را صفر تلقی نکنید."
      : "Datasets may have incomplete coverage, differing definitions, reporting delays, modelled values or demo flags. Do not use for individual clinical decisions or treat missing data as zero."}</p>
    <p>
      <a href={links.coverage}>{fa ? "پوشش و کیفیت داده‌ها" : "Data coverage & quality"}</a>
      {" · "}
      <a href={links.trust}>{fa ? "اعتماد و محدودیت‌ها" : "Trust and limitations"}</a>
      {" · "}
      <a href={links.explore}>{fa ? "کاوش داده‌ها" : "Explore data"}</a>
      {" · "}
      <a href="https://github.com/MOKOOLI/global-health">GitHub repository</a>
    </p>
  </main>;
}
