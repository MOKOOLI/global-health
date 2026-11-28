import "@fontsource-variable/vazirmatn";
import "../globals.css";
import type { Metadata } from "next";
import Chrome from "@/components/Chrome";
import { LocaleProvider } from "@/lib/i18n";
import type { Locale } from "@/lib/types";

const SITE_URL = "https://global-health-nu.vercel.app";
export const dynamicParams = false;

export function generateStaticParams() {
  return [{ locale: "fa" }, { locale: "en" }];
}

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const fa = locale !== "en";
  const title = fa ? "اطلس سلامت جهانی | داده‌های اپیدمیولوژی، پایش و مقایسه کشورها" : "Global Health Atlas | Epidemiological Data, Surveillance & Country Comparisons";
  const description = fa
    ? "کاوش داده‌های بیماری‌ها، روندهای اپیدمیولوژیک، سیگنال‌های پایش آماری، مقایسه کشورها و ابزارهای پژوهش سلامت با روش‌ها و منابع شفاف."
    : "Explore disease data, epidemiological trends, statistical surveillance signals, country comparisons and research tools with transparent methods and sources.";
  const url = `${SITE_URL}/${fa ? "fa" : "en"}`;
  return {
    metadataBase: new URL(SITE_URL),
    title: { absolute: title },
    description,
    applicationName: "Global Health Atlas",
    keywords: fa
      ? ["سلامت جهانی", "اپیدمیولوژی", "داده بیماری", "پایش بیماری", "مقایسه کشورها", "ابزار پژوهش سلامت"]
      : ["global health", "epidemiology data", "disease surveillance", "health indicators", "country comparison", "public health research tools"],
    alternates: { canonical: url, languages: { fa: `${SITE_URL}/fa`, en: `${SITE_URL}/en`, "x-default": `${SITE_URL}/en` } },
    openGraph: { type: "website", siteName: "Global Health Atlas", title, description, url, locale: fa ? "fa_IR" : "en_US", alternateLocale: fa ? ["en_US"] : ["fa_IR"] },
    twitter: { card: "summary", title, description },
    manifest: "/manifest.webmanifest",
    icons: { icon: "/icon.svg" },
  };
}

export default async function LocaleLayout({ children, params }: { children: React.ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const loc = (locale === "en" ? "en" : "fa") as Locale;
  return (
    <html lang={loc} dir={loc === "fa" ? "rtl" : "ltr"}>
      <body>
        <LocaleProvider locale={loc}>
          <Chrome>{children}</Chrome>
        </LocaleProvider>
      </body>
    </html>
  );
}
