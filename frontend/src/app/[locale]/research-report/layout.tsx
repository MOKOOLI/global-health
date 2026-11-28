import type { Metadata } from "next";
const SITE = "https://global-health-nu.vercel.app";
export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const fa = locale === "fa";
  const title = fa ? "گزارش‌ساز پژوهشی و استناد علمی | اطلس سلامت جهانی" : "Research Report Builder & Citations | Global Health Atlas";
  const description = fa ? "تهیه گزارش توصیفی از داده‌های سلامت همراه با روند شاخص‌ها، منشأ منابع، فراداده استناد و خروجی PDF آماده چاپ." : "Create descriptive health data reports with indicator trends, source attribution, citation metadata and print-ready PDF output.";
  const url = `${SITE}/${locale}/research-report`;
  return {
    title,
    description,
    keywords: ["health research report","epidemiology report","research citations","گزارش پژوهشی سلامت","استناد علمی"],
    alternates: { canonical: url, languages: { fa: `${SITE}/fa/research-report`, en: `${SITE}/en/research-report`, "x-default": `${SITE}/en/research-report` } },
    openGraph: { type: "website", siteName: "Global Health Atlas", title, description, url, locale: fa ? "fa_IR" : "en_US", alternateLocale: fa ? ["en_US"] : ["fa_IR"] },
    twitter: { card: "summary", title, description }
  };
}
export default function PageLayout({ children }: { children: React.ReactNode }) {
  return children;
}
