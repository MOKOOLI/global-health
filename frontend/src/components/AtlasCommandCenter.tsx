"use client";

import Link from "next/link";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import type { PulseResp } from "@/lib/pulse";

const REVIEW_LEVELS = new Set([
  "watch", "single_country", "regional_outbreak", "multi_region_outbreak",
  "novel_spread", "pandemic_pattern",
]);

export default function AtlasCommandCenter() {
  const { locale, num } = useLocale();
  const fa = locale === "fa";
  const { data, loading, error } = useApi<PulseResp>("/pulse", { lang: locale });

  const signals = (data?.weekly ?? []).filter((row) => REVIEW_LEVELS.has(row.pattern.level));
  const successfulFeeds = (data?.sources ?? []).filter((row) => row.last_status === "ok").length;
  const failedFeeds = (data?.sources ?? []).filter((row) => row.last_status === "failed").length;
  const date = data?.generated_at
    ? new Intl.DateTimeFormat(fa ? "fa-IR" : "en-GB", { dateStyle: "medium", timeStyle: "short" }).format(new Date(data.generated_at + "Z"))
    : null;

  const cards = [
    {
      href: `/${locale}/explore`,
      icon: "◉",
      eyebrow: fa ? "کاوش جغرافیایی" : "GEOSPATIAL EXPLORATION",
      title: fa ? "نقشه تعاملی بیماری‌ها" : "Interactive disease map",
      detail: fa ? "داده‌های موجود را بر اساس بیماری، سنجه و کشور روی نقشه بررسی کنید." : "Explore available disease observations by condition, measure and country.",
      action: fa ? "ورود به نقشه" : "Open map",
      metric: data ? num(data.n_countries, 0) : "—",
      metricLabel: fa ? "کشور در کاتالوگ" : "countries in catalogue",
      tone: "map",
    },
    {
      href: `/${locale}/surveillance`,
      icon: "⌁",
      eyebrow: fa ? "رادار پایش" : "SURVEILLANCE RADAR",
      title: fa ? "سیگنال‌های نیازمند بررسی" : "Signals for review",
      detail: fa ? "الگوهای هفتگی را همراه با تاریخ داده و زمینه گزارش‌دهی ببینید." : "Review weekly patterns with their data dates and reporting context.",
      action: fa ? "مشاهده رادار" : "Open radar",
      metric: data ? num(signals.length, 0) : "—",
      metricLabel: fa ? "سری دارای سیگنال" : "series with a signal",
      tone: "radar",
    },
    {
      href: `/${locale}/compare`,
      icon: "⇄",
      eyebrow: fa ? "هوشمندی کشورها" : "COUNTRY INTELLIGENCE",
      title: fa ? "پروفایل و مقایسه کشورها" : "Country profiles & comparison",
      detail: fa ? "شاخص‌ها را با سال، نوع داده و پوشش واقعی هر کشور مقایسه کنید." : "Compare indicators with each country's year, data type and actual coverage.",
      action: fa ? "مقایسه کشورها" : "Compare countries",
      metric: data ? num(data.burden.length, 0) : "—",
      metricLabel: fa ? "شاخص دارای داده" : "indicators with data",
      tone: "country",
    },
    {
      href: `/${locale}/research-intelligence`,
      icon: "✳",
      eyebrow: fa ? "هوش پژوهشی" : "RESEARCH INTELLIGENCE",
      title: fa ? "آزمایشگاه هوشمندی پژوهش" : "Research intelligence lab",
      detail: fa ? "از داده‌های مستند برای بررسی روندها و ساخت مسیر پژوهشی استفاده کنید." : "Use documented data to examine trends and shape a research workflow.",
      action: fa ? "ورود به آزمایشگاه" : "Open research lab",
      metric: data ? num(data.alerts.length, 0) : "—",
      metricLabel: fa ? "اطلاعیه بارگذاری‌شده" : "notices loaded",
      tone: "research",
    },
  ];

  return (
    <section className="shell atlas-command" aria-labelledby="atlas-command-title">
      <div className="atlas-command-head">
        <div>
          <p className="eyebrow">{fa ? "مرکز هوشمندی اطلس" : "ATLAS INTELLIGENCE CENTER"}</p>
          <h2 id="atlas-command-title">{fa ? "از نمای جهانی تا بررسی دقیق" : "From global overview to focused insight"}</h2>
          <p>{fa ? "چهار مسیر اصلی برای کاوش داده، پایش سیگنال‌ها، شناخت کشورها و پژوهش." : "Four connected pathways for data exploration, signal review, country context and research."}</p>
        </div>
        <Link className="atlas-command-status" href={`/${locale}/ops`}>
          <span className={error ? "atlas-status-dot is-error" : loading ? "atlas-status-dot is-loading" : "atlas-status-dot"} />
          <span>{error ? (fa ? "وضعیت داده در دسترس نیست" : "Data status unavailable") : loading ? (fa ? "در حال بررسی منابع…" : "Checking data feeds…") : (fa ? "مشاهده پایایی داده‌ها" : "View data reliability")}</span>
          <span aria-hidden="true">↗</span>
        </Link>
      </div>

      <div className="atlas-command-grid">
        {cards.map((card) => (
          <article className={`atlas-command-card tone-${card.tone}`} key={card.href}>
            <div className="atlas-command-card-top">
              <span className="atlas-command-icon" aria-hidden="true">{card.icon}</span>
              <span className="atlas-command-eyebrow">{card.eyebrow}</span>
            </div>
            <h3>{card.title}</h3>
            <p>{card.detail}</p>
            <div className="atlas-command-metric">
              <strong>{card.metric}</strong>
              <span>{card.metricLabel}</span>
            </div>
            <Link href={card.href}>{card.action}<span aria-hidden="true"> ↗</span></Link>
          </article>
        ))}
      </div>

      <div className="atlas-freshness" aria-live="polite">
        <div className="atlas-freshness-copy">
          <strong>{fa ? "شفافیت و تازگی داده" : "Data provenance & freshness"}</strong>
          <span>{date ? (fa ? `نمای داده در ${date} ساخته شده است.` : `View generated at ${date}.`) : (fa ? "زمان تولید پس از دریافت داده نمایش داده می‌شود." : "Generation time appears when data are available.")}</span>
        </div>
        <div className="atlas-feed-health">
          <span className="feed-ok">{num(successfulFeeds, 0)} {fa ? "منبع موفق" : "successful feeds"}</span>
          {failedFeeds > 0 && <span className="feed-failed">{num(failedFeeds, 0)} {fa ? "منبع ناموفق" : "failed feeds"}</span>}
          <span>{num(data?.sources.length ?? 0, 0)} {fa ? "فرایند منبع" : "source jobs"}</span>
        </div>
        <Link href={`/${locale}/ops`}>{fa ? "جزئیات منابع، تاریخچه و محدودیت‌ها" : "Sources, history & limitations"} ↗</Link>
      </div>
      <p className="atlas-command-disclaimer">
        {fa
          ? "سیگنال‌های پایش صرفاً برای بررسی بیشتر هستند و اعلام رسمی شیوع، تشخیص پزشکی یا پیش‌بینی قطعی محسوب نمی‌شوند. سن هر مجموعه‌داده باید جداگانه بررسی شود."
          : "Surveillance signals are prompts for further review, not official outbreak declarations, medical diagnoses or definitive predictions. Check the age of each dataset separately."}
      </p>
    </section>
  );
}
