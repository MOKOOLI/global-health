import type { Metadata } from "next";
import Link from "next/link";

const SITE_URL = "https://global-health-nu.vercel.app";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const fa = locale === "fa";
  const title = fa ? "داده‌ها و API | اطلس سلامت جهانی" : "Data & API | Global Health Atlas";
  const description = fa
    ? "درگاه داده اطلس سلامت جهانی: دسترسی API، پوشش کشورها، فرهنگ شاخص‌ها، کیفیت، منشأ و روش‌شناسی داده‌ها."
    : "The Global Health Atlas data gateway: API access, country coverage, indicator definitions, data quality, provenance and methods.";
  const url = `${SITE_URL}/${fa ? "fa" : "en"}/data`;
  return {
    title,
    description,
    alternates: {
      canonical: url,
      languages: { fa: `${SITE_URL}/fa/data`, en: `${SITE_URL}/en/data`, "x-default": `${SITE_URL}/en/data` },
    },
    openGraph: { type: "website", siteName: "Global Health Atlas", title, description, url },
  };
}

const cards = [
  { href: "api-guide", icon: "⌘", en: "API documentation", fa: "راهنمای API", enText: "Explore public endpoints, rate limits, SDKs and research access.", faText: "مسیرهای عمومی، محدودیت درخواست، SDKها و دسترسی پژوهشی را بررسی کنید." },
  { href: "coverage", icon: "▦", en: "Data coverage", fa: "پوشش داده", enText: "Review country, indicator and time coverage before comparing results.", faText: "پیش از مقایسه، پوشش کشورها، شاخص‌ها و سال‌ها را بررسی کنید." },
  { href: "data-dictionary", icon: "≡", en: "Indicator dictionary", fa: "فرهنگ شاخص‌ها", enText: "Understand indicator names, units, definitions and dimensions.", faText: "نام، واحد، تعریف و ابعاد هر شاخص را بشناسید." },
  { href: "data-quality", icon: "◇", en: "Data quality", fa: "کیفیت داده", enText: "Inspect non-destructive quality flags and their methodological limits.", faText: "پرچم‌های کنترل کیفیت و محدودیت‌های روش‌شناختی آن‌ها را ببینید." },
  { href: "provenance", icon: "◎", en: "Data provenance", fa: "منشأ داده", enText: "Trace source attribution, retrieval context and citation details.", faText: "منبع، زمینه دریافت و اطلاعات استناد را دنبال کنید." },
  { href: "data-gap-observatory", icon: "◌", en: "Data gap observatory", fa: "رصد شکاف داده", enText: "Find where country, indicator or time coverage is incomplete.", faText: "ناحیه‌های دارای پوشش ناقص کشور، شاخص یا زمان را شناسایی کنید." },
  { href: "methodology", icon: "∑", en: "Methods & citation", fa: "روش‌شناسی و استناد", enText: "Read definitions, analytical choices and responsible-use guidance.", faText: "تعریف‌ها، انتخاب‌های تحلیلی و راهنمای استفاده مسئولانه را بخوانید." },
  { href: "status", icon: "◉", en: "Service status", fa: "وضعیت سرویس", enText: "Check API, database and catalogue status separately from data freshness.", faText: "وضعیت API، پایگاه داده و کاتالوگ را جدا از تازگی داده بررسی کنید." },
];

export default async function DataHubPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const fa = locale === "fa";
  return (
    <main className="shell page prose" aria-labelledby="data-hub-title">
      <p className="eyebrow">GLOBAL HEALTH ATLAS · DATA GATEWAY</p>
      <h1 id="data-hub-title">{fa ? "داده‌ها، منابع و دسترسی برنامه‌نویسی" : "Data, sources & developer access"}</h1>
      <p className="lead">{fa
        ? "از دریافت داده تا تفسیر علمی، مسیرهای دسترسی، تعریف شاخص‌ها، کیفیت، منشأ و محدودیت‌ها را در یک نقطه پیدا کنید."
        : "From data access to scientific interpretation, find the API, indicator definitions, quality checks, provenance and limitations in one place."}</p>
      <div className="discovery-grid" aria-label={fa ? "درگاه‌های داده" : "Data resources"}>
        {cards.map((card) => (
          <Link className="discovery-card" href={`/${locale}/${card.href}`} key={card.href}>
            <span className="discovery-icon" aria-hidden="true">{card.icon}</span>
            <span className="discovery-card-copy">
              <strong>{fa ? card.fa : card.en}</strong>
              <span>{fa ? card.faText : card.enText}</span>
            </span>
            <span className="discovery-arrow" aria-hidden="true">↗</span>
          </Link>
        ))}
      </div>
      <section aria-labelledby="data-principles-title">
        <h2 id="data-principles-title">{fa ? "پیش از استفاده از داده‌ها" : "Before using the data"}</h2>
        <ul>
          <li>{fa ? "سال مشاهده را با تاریخ آخرین دریافت داده یکسان فرض نکنید." : "Do not confuse the observation year with the last retrieval date."}</li>
          <li>{fa ? "مقادیر گزارش‌شده، برآوردشده و مدل‌سازی‌شده را از هم تفکیک کنید." : "Distinguish reported, estimated and modelled values."}</li>
          <li>{fa ? "مجوز و شرایط استفاده را در منبع اصلی بررسی کنید؛ نمایش داده در اطلس به‌تنهایی مجوز بازنشر یا استفاده تجاری نیست." : "Check licence terms at the original source; display in the Atlas does not itself grant redistribution or commercial-use rights."}</li>
          <li>{fa ? "داده مفقود را صفر تلقی نکنید و نتایج را بدون زمینه روش‌شناختی مقایسه نکنید." : "Do not treat missing data as zero or compare results without methodological context."}</li>
        </ul>
      </section>
      <p>
        <Link href={`/${locale}/explore`}>{fa ? "رفتن به کاوش داده‌ها" : "Explore the data"}</Link>
        {" · "}
        <Link href={`/${locale}/trust`}>{fa ? "اعتماد و حریم خصوصی" : "Trust & privacy"}</Link>
        {" · "}
        <a href="https://github.com/MOKOOLI/global-health" target="_blank" rel="noopener noreferrer">GitHub</a>
      </p>
    </main>
  );
}
