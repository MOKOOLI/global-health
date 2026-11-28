import type { Metadata } from "next";
import CountryClient from "@/components/CountryClient";

const SITE = "https://global-health-nu.vercel.app";
const names: Record<string, { en: string; fa: string }> = {
  USA:{en:"United States",fa:"ایالات متحده"},GBR:{en:"United Kingdom",fa:"بریتانیا"},FRA:{en:"France",fa:"فرانسه"},DEU:{en:"Germany",fa:"آلمان"},IRN:{en:"Iran",fa:"ایران"},JPN:{en:"Japan",fa:"ژاپن"},BRA:{en:"Brazil",fa:"برزیل"},IND:{en:"India",fa:"هند"},CHN:{en:"China",fa:"چین"},CAN:{en:"Canada",fa:"کانادا"},AUS:{en:"Australia",fa:"استرالیا"},TUR:{en:"Türkiye",fa:"ترکیه"},PAK:{en:"Pakistan",fa:"پاکستان"},KEN:{en:"Kenya",fa:"کنیا"},NGA:{en:"Nigeria",fa:"نیجریه"},ZAF:{en:"South Africa",fa:"آفریقای جنوبی"},EGY:{en:"Egypt",fa:"مصر"},ITA:{en:"Italy",fa:"ایتالیا"},ESP:{en:"Spain",fa:"اسپانیا"},MEX:{en:"Mexico",fa:"مکزیک"},IDN:{en:"Indonesia",fa:"اندونزی"},KOR:{en:"South Korea",fa:"کره جنوبی"},RUS:{en:"Russia",fa:"روسیه"},ARG:{en:"Argentina",fa:"آرژانتین"},CHE:{en:"Switzerland",fa:"سوئیس"},SWE:{en:"Sweden",fa:"سوئد"},NOR:{en:"Norway",fa:"نروژ"},ETH:{en:"Ethiopia",fa:"اتیوپی"},GHA:{en:"Ghana",fa:"غنا"},BGD:{en:"Bangladesh",fa:"بنگلادش"}
};

export async function generateMetadata({ params }: { params: Promise<{ locale: string; iso3: string }> }): Promise<Metadata> {
  const { locale, iso3 } = await params;
  const code = iso3.toUpperCase();
  const country = names[code];
  const fa = locale === "fa";
  const label = country ? (fa ? country.fa : country.en) : code;
  const path = `/country/${code}`;
  const title = fa ? `پروفایل سلامت ${label} | اطلس سلامت جهانی` : `${label} Health Profile | Global Health Atlas`;
  const description = fa
    ? `شاخص‌های سلامت، داده‌های بیماری و روندهای اپیدمیولوژیک ${label} را همراه با منابع، سال داده و محدودیت‌های مقایسه بررسی کنید.`
    : `Explore health indicators, disease observations and epidemiological trends for ${label}, with source attribution, data years and comparability limitations.`;
  const url = `${SITE}/${locale}${path}`;
  return {
    title, description,
    keywords: fa
      ? [`سلامت ${label}`, `آمار سلامت ${label}`, "شاخص‌های سلامت", "اپیدمیولوژی", "داده‌های سلامت جهانی"]
      : [`${label} health data`, `${label} health indicators`, "epidemiology", "global health data", "public health statistics"],
    alternates: { canonical: url, languages: { fa: `${SITE}/fa${path}`, en: `${SITE}/en${path}`, "x-default": `${SITE}/en${path}` } },
    openGraph: { type: "article", siteName: "Global Health Atlas", title, description, url, locale: fa ? "fa_IR" : "en_US", alternateLocale: fa ? ["en_US"] : ["fa_IR"] },
    twitter: { card: "summary", title, description }
  };
}

export default async function CountryPage({ params }: { params: Promise<{ locale: string; iso3: string }> }) {
  const { locale, iso3 } = await params;
  const fa = locale !== "en";
  const code = iso3.toUpperCase();
  const country = names[code];
  const label = country ? (fa ? country.fa : country.en) : code;
  const url = `${SITE}/${locale}/country/${code}`;
  const schema = {
    "@context": "https://schema.org",
    "@type": "WebPage",
    name: fa ? `پروفایل سلامت ${label}` : `${label} health profile`,
    description: fa ? `شاخص‌های سلامت و داده‌های اپیدمیولوژیک ${label}.` : `Health indicators and epidemiological data for ${label}.`,
    url,
    inLanguage: fa ? "fa" : "en",
    about: { "@type": "Country", name: label, identifier: code },
    isPartOf: { "@type": "WebSite", name: "Global Health Atlas", url: SITE }
  };

  return <>
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(schema).replace(/</g, "\\u003c") }} />
    <section className="shell page prose">
      <h1>{fa ? `پروفایل سلامت ${label}` : `${label} health profile`}</h1>
      <p>{fa ? `در این صفحه، شاخص‌های سلامت و داده‌های اپیدمیولوژیک ${label} از داده‌های بارگذاری‌شده در اطلس نمایش داده می‌شوند. سال، تعریف شاخص، نوع داده و محدودیت مقایسه را در خروجی‌ها و بخش روش‌ها بررسی کنید.` : `This profile presents health indicators and epidemiological data for ${label} from datasets loaded in the Atlas. Review data years, indicator definitions, data types and comparability limitations alongside the results.`}</p>
      <p>{fa ? "پروفایل، بسته به پوشش منابع، ممکن است کامل نباشد. نبود داده به معنای صفر بودن شاخص نیست." : "Coverage varies by source and indicator. Missing data should not be interpreted as a value of zero."}</p>
    </section>
    <CountryClient />
  </>;
}
