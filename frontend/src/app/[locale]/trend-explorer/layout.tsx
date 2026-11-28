import type { Metadata } from "next";
const SITE = "https://global-health-nu.vercel.app";
export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const fa = locale === "fa";
  const title = fa ? "کاوشگر روندهای اپیدمیولوژیک | اطلس سلامت جهانی" : "Epidemiological Trend Explorer | Global Health Atlas";
  const description = fa ? "کاوش روندهای سالانه شاخص‌های سلامت با تحلیل‌های اکتشافی شفاف و توضیح محدودیت‌های عدم‌قطعیت و مقایسه‌پذیری." : "Explore observed annual health indicator trends with transparent exploratory diagnostics and explicit uncertainty and comparability caveats.";
  const url = `${SITE}/${locale}/trend-explorer`;
  return {
    title,
    description,
    keywords: ["epidemiological trends","health indicator trends","trend diagnostics","روندهای اپیدمیولوژیک","تحلیل روند سلامت"],
    alternates: { canonical: url, languages: { fa: `${SITE}/fa/trend-explorer`, en: `${SITE}/en/trend-explorer`, "x-default": `${SITE}/en/trend-explorer` } },
    openGraph: { type: "website", siteName: "Global Health Atlas", title, description, url, locale: fa ? "fa_IR" : "en_US", alternateLocale: fa ? ["en_US"] : ["fa_IR"] },
    twitter: { card: "summary", title, description }
  };
}
export default function PageLayout({ children }: { children: React.ReactNode }) {
  return children;
}
