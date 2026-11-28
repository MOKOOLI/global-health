import type { Metadata } from "next";
const SITE = "https://global-health-nu.vercel.app";
export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const fa = locale === "fa";
  const title = fa ? "نقشه حرارتی سلامت جهانی و منطقه‌ای | اطلس سلامت جهانی" : "Global & Regional Health Heatmap | Global Health Atlas";
  const description = fa ? "مقایسه مقادیر ثبت‌شده شاخص‌های سلامت در مناطق جغرافیایی همراه با پوشش کشورها، انتخاب سال، نشانگر منبع و دریافت داده‌های کشورها." : "Compare observed health indicator values across geographic regions with country coverage, year selection, source flags and downloadable country-level data.";
  const url = `${SITE}/${locale}/regional-heatmap`;
  return {
    title,
    description,
    keywords: ["regional health data","global health heatmap","country coverage","health indicator comparison","نقشه حرارتی سلامت","پوشش داده کشورها"],
    alternates: { canonical: url, languages: { fa: `${SITE}/fa/regional-heatmap`, en: `${SITE}/en/regional-heatmap`, "x-default": `${SITE}/en/regional-heatmap` } },
    openGraph: { type: "website", siteName: "Global Health Atlas", title, description, url, locale: fa ? "fa_IR" : "en_US", alternateLocale: fa ? ["en_US"] : ["fa_IR"] },
    twitter: { card: "summary", title, description }
  };
}
export default function PageLayout({ children }: { children: React.ReactNode }) {
  return children;
}
