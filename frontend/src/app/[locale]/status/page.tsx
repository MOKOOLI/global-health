import type { Metadata } from "next";
import StatusDashboard from "@/components/StatusDashboard";

const SITE = "https://global-health-nu.vercel.app";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const fa = locale === "fa";
  const title = fa ? "وضعیت سرویس API | اطلس سلامت جهانی" : "API Service Status | Global Health Atlas";
  const description = fa
    ? "وضعیت عملیاتی API، اتصال پایگاه داده و نمای کلی داده‌های بارگذاری‌شده در اطلس سلامت جهانی."
    : "Operational status of the Global Health Atlas API, database connectivity and loaded data catalogue.";
  return {
    title, description,
    alternates: {
      canonical: `${SITE}/${locale}/status`,
      languages: { fa: `${SITE}/fa/status`, en: `${SITE}/en/status`, "x-default": `${SITE}/en/status` },
    },
    openGraph: { type: "website", siteName: "Global Health Atlas", title, description, url: `${SITE}/${locale}/status` },
  };
}

export default function StatusPage() {
  return <StatusDashboard />;
}
