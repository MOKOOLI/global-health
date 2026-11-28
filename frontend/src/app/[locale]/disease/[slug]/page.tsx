import type { Metadata } from "next";
import DiseaseClient from "@/components/DiseaseClient";

const SITE = "https://global-health-nu.vercel.app";
const catalogue: Record<string, { en: string; fa: string; icd: string }> = {
  tuberculosis:{en:"Tuberculosis",fa:"سل",icd:"A15–A19"},"hiv-aids":{en:"HIV/AIDS",fa:"HIV و ایدز",icd:"B20–B24"},malaria:{en:"Malaria",fa:"مالاریا",icd:"B50–B54"},cholera:{en:"Cholera",fa:"وبا",icd:"A00"},"covid-19":{en:"COVID-19",fa:"COVID-19",icd:"U07.1"},measles:{en:"Measles",fa:"سرخک",icd:"B05"},dengue:{en:"Dengue",fa:"تب دنگی",icd:"A90–A91"},mpox:{en:"Mpox",fa:"ام‌پاکس",icd:"B04"},influenza:{en:"Influenza",fa:"آنفلوانزا",icd:"J09–J11"},diabetes:{en:"Diabetes mellitus",fa:"دیابت",icd:"E10–E14"},stroke:{en:"Stroke",fa:"سکته مغزی",icd:"I60–I69"},hypertension:{en:"Hypertension",fa:"فشارخون",icd:"I10–I15"},malignancy:{en:"Cancer",fa:"سرطان",icd:"—"},"breast-cancer":{en:"Breast cancer",fa:"سرطان پستان",icd:"C50"},"lung-cancer":{en:"Lung cancer",fa:"سرطان ریه",icd:"C33–C34"},copd:{en:"COPD",fa:"بیماری انسدادی مزمن ریه",icd:"J40–J44"},asthma:{en:"Asthma",fa:"آسم",icd:"J45–J46"},"hepatitis-b":{en:"Hepatitis B",fa:"هپاتیت B",icd:"B16"},"hepatitis-c":{en:"Hepatitis C",fa:"هپاتیت C",icd:"B17.1/B18.2"},rabies:{en:"Rabies",fa:"هاری",icd:"A82"},"typhoid-fever":{en:"Typhoid fever",fa:"حصبه",icd:"A01"}
};

export async function generateMetadata({ params }: { params: Promise<{ locale: string; slug: string }> }): Promise<Metadata> {
  const { locale, slug } = await params;
  const item = catalogue[slug];
  const fa = locale === "fa";
  const name = item ? (fa ? item.fa : item.en) : slug.replace(/-/g, " ");
  const path = `/disease/${slug}`;
  const title = fa ? `${name} | داده‌های اپیدمیولوژیک | اطلس سلامت جهانی` : `${name} Epidemiological Data | Global Health Atlas`;
  const description = fa
    ? `داده‌های اپیدمیولوژیک ${name}، شاخص‌ها، روندها و مقایسه کشورها همراه با اطلاعات منبع و محدودیت‌های داده.`
    : `Explore ${name} epidemiological observations, indicators and country comparisons with source attribution and data limitations.`;
  const url = `${SITE}/${locale}${path}`;
  return {
    title, description,
    keywords: fa ? [`داده ${name}`, `آمار ${name}`, "اپیدمیولوژی", "پایش بیماری", "سلامت جهانی"] : [`${name} data`, `${name} epidemiology`, `${name} surveillance`, "global health", "disease indicators"],
    alternates: { canonical: url, languages: { fa: `${SITE}/fa${path}`, en: `${SITE}/en${path}`, "x-default": `${SITE}/en${path}` } },
    openGraph: { type: "article", siteName: "Global Health Atlas", title, description, url, locale: fa ? "fa_IR" : "en_US", alternateLocale: fa ? ["en_US"] : ["fa_IR"] },
    twitter: { card: "summary", title, description }
  };
}

export default async function DiseasePage({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale, slug } = await params;
  const fa = locale !== "en";
  const item = catalogue[slug];
  const name = item ? (fa ? item.fa : item.en) : slug.replace(/-/g, " ");
  const url = `${SITE}/${locale}/disease/${slug}`;
  const schema = {
    "@context": "https://schema.org",
    "@type": "WebPage",
    name: fa ? `داده‌های اپیدمیولوژیک ${name}` : `${name} epidemiological profile`,
    description: fa ? `داده‌های اپیدمیولوژیک بارگذاری‌شده درباره ${name}.` : `Loaded epidemiological data and indicators for ${name}.`,
    url,
    inLanguage: fa ? "fa" : "en",
    about: { "@type": "Thing", name, ...(item?.icd && item.icd !== "—" ? { identifier: item.icd } : {}) },
    isPartOf: { "@type": "WebSite", name: "Global Health Atlas", url: SITE }
  };

  return <>
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(schema).replace(/</g, "\\u003c") }} />
    <section className="shell page prose">
      <h1>{fa ? `داده‌های اپیدمیولوژیک ${name}` : `${name} epidemiological profile`}</h1>
      <p>{fa ? `این صفحه داده‌های اپیدمیولوژیک بارگذاری‌شده درباره ${name} را برای کاوش و بررسی روندها ارائه می‌کند. تعریف سنجه، سال، منبع و نوع داده را در خروجی‌ها بررسی کنید.` : `Explore loaded epidemiological data and trends for ${name}. Check measure definitions, data years, source attribution and data types in the results.`}</p>
      <p>{fa ? "پوشش داده‌ها ممکن است ناقص یا متفاوت میان کشورها باشد؛ داده مفقود به معنای صفر نیست و این صفحه جایگزین راهنمای بالینی نیست." : "Coverage may be incomplete or differ between countries. Missing data are not zero, and this page is not clinical guidance."}</p>
    </section>
    <DiseaseClient />
  </>;
}
