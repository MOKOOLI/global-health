import type { Metadata } from "next";
const SITE = "https://global-health-nu.vercel.app";
export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const fa = locale === "fa";
  const title = fa ? "سازنده خروجی داده‌های پژوهشی | اطلس سلامت جهانی" : "Research Data Export Builder | Global Health Atlas";
  const description = fa ? "دریافت مشاهدات منتخب اطلس سلامت جهانی در قالب CSV و Excel همراه با اطلاعات منبع، مجوز، کیفیت و نشان داده مصنوعی." : "Export selected Global Health Atlas observations as CSV and Excel workbooks with source, licence, quality and synthetic-data metadata.";
  const url = `${SITE}/${locale}/research-export-builder`;
  return {
    title,
    description,
    keywords: ["health data export","epidemiology CSV","research Excel export","خروجی داده سلامت","فایل اکسل پژوهشی"],
    alternates: { canonical: url, languages: { fa: `${SITE}/fa/research-export-builder`, en: `${SITE}/en/research-export-builder`, "x-default": `${SITE}/en/research-export-builder` } },
    openGraph: { type: "website", siteName: "Global Health Atlas", title, description, url, locale: fa ? "fa_IR" : "en_US", alternateLocale: fa ? ["en_US"] : ["fa_IR"] },
    twitter: { card: "summary", title, description }
  };
}
export default function PageLayout({ children }: { children: React.ReactNode }) {
  return children;
}
