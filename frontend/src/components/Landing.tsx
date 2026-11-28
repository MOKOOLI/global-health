"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import AskBox from "./AskBox";
import SignalStrip from "./SignalStrip";
import ReplayPlayer from "./ReplayPlayer";
import { useLocale } from "@/lib/i18n";

const C = {
  fa: {
    h1: "هر کشور، هر بیماری، در یک نگاه.",
    lead: "اطلس سلامت جهانی داده‌ی بروز، شیوع و مرگ‌ومیر را از منابع رسمی کنار هم می‌گذارد و هر هفته می‌گوید کجا چیزی غیرعادی است. برای پزشکان و دانشجویان، رایگان و دوزبانه.",
    a1: "کاوش در نقشه", a2: "درس بازپخش شیوع",
    replayTitle: "COVID-19، از ۲۰۲۰ تا ۲۰۲۳، هفته به هفته",
    replayNote: "هر هفته فقط با داده‌ی همان زمان محاسبه شده؛ همان کاری که امروز هم برای هشدار انجام می‌شود.",
    paths: [
      { href: "explore", t: "کاوش", d: "نقشه‌ی بروز، شیوع و مرگ‌ومیر برای بیماری‌های دارای داده (فهرست ۱۲۰+ بیماری در حال تکمیل است) و همه‌ی کشورها، با روند، پیش‌بینی و توضیح." },
      { href: "surveillance", t: "هشدار زودهنگام", d: "وضعیت هفتگی هر کشور: اندمیک، تحت نظر یا بالاتر از حد انتظار؛ الگوی چندکشوری و ماشین زمان." },
      { href: "viz", t: "نمودارهای زنده", d: "پایش تازگی داده (هفتگی، هشدار، سالانه)، حباب‌های متحرک، شبکه‌ی شباهت کشورها و روایت زوم‌پذیر، همه از داده‌ی بارگذاری‌شده." },
      { href: "learn", t: "آموزش", d: "واژه‌نامه، نحوه‌ی خواندن نمودار و بازپخش شیوع‌های واقعی برای کلاس و مطالعه." },
      { href: "compare", t: "مقایسه کشورها", d: "شاخص‌های سلامت کشورها را کنار هم ببینید؛ همراه با سال داده، واحد و محدودیت مقایسه." },
      { href: "tools", t: "ابزارهای پژوهشی", d: "محاسبات و ابزارهای کاربردی برای اپیدمیولوژی، تحلیل داده و پژوهش سلامت." },
      { href: "data", t: "داده و API", d: "منابع، مجوزها، پوشش داده و مسیر دسترسی به داده‌های بارگذاری‌شده." },
      { href: "about", t: "روش و منابع", d: "روش‌های محاسبه، فرض‌ها، اعتبارسنجی، محدودیت‌ها و منابع علمی." },
    ],
    trustTitle: "چرا می‌شود به آن اتکا کرد، و کجا نباید",
    trust: [
      ["هر عدد برچسب دارد", "گزارش‌شده، برآوردی یا مدل‌سازی‌شده؛ با منبع و مجوز."],
      ["هشدار، اعلام رسمی نیست", "اپیدمی و پاندمی را WHO و مراجع ملی اعلام می‌کنند. اینجا فقط سیگنال آماری است."],
      ["روش باز و محدودیت‌ها روشن", "همه‌ی فرمول‌ها و آزمون‌های گذشته‌نگر مستندند؛ پیش‌بینی‌ای که از روش ساده بهتر نیست، همین را می‌گوید."],
    ],
    notDiag: "این سایت ابزار تشخیص یا درمان نیست.",
    missionTitle: "دانش سلامت، بدون مرز و بدون paywall",
    missionLead: "این اطلس یک پروژه‌ی عام‌المنفعه است؛ هدف آن آسان‌تر کردن دسترسی دانشجویان، پژوهشگران، پزشکان و متخصصان نظام سلامت به داده، روش و ابزارهای علمی است—نه فروش خدمات.",
    missionItems: [
      ["دسترسی آزاد", "قابلیت‌ها و منابع عمومی برای یادگیری و پژوهش طراحی شده‌اند؛ بدون اینکه هدف، فروش یا تبلیغات تجاری باشد."],
      ["شفافیت و بازبینی", "منبع، سال، تعریف شاخص و محدودیت‌ها باید همراه داده دیده شوند. اگر خطایی دیدید، گزارش آن به بهتر شدن اطلس کمک می‌کند."],
      ["همکاری جهانی", "پیشنهاد اصلاح، ترجمه، مستندسازی و بازبینی علمی از دانشجویان و متخصصان سراسر جهان استقبال می‌شود."],
    ],
    missionCTA: "روش‌ها، منابع و شفافیت", missionGit: "مشاهده کد و مشارکت",
    faqTitle: "درباره اطلس سلامت جهانی",
    faq: [
      ["در اطلس سلامت جهانی چه چیزی می‌توان کاوش کرد؟", "داده‌های بیماری و روندهای اپیدمیولوژیک را بررسی کنید، سیگنال‌های پایش آماری را ببینید، کشورها را مقایسه کنید و از ابزارهای پژوهشی استفاده کنید."],
      ["آیا سیگنال‌های پایش، اعلام رسمی شیوع هستند؟", "خیر. این سیگنال‌ها شاخص‌های آماری برای بررسی بیشترند، نه اعلام رسمی، تشخیص یا پیش‌بینی. برای اطلاعیه‌های رسمی به مراجع سلامت مراجعه کنید."],
      ["داده‌ها از چه منابعی می‌آیند؟", "اطلس اطلاعات منابع، نوع داده، مجوزها و محدودیت‌های روش‌شناختی را در صفحات داده و روش‌ها مستند می‌کند."],
    ],
  },
  en: {
    h1: "Every country, every disease, at a glance.",
    lead: "Global Health Atlas puts incidence, prevalence and mortality from official sources side by side, and each week shows where something looks unusual. For clinicians and students; free and bilingual.",
    a1: "Explore the map", a2: "Replay an outbreak",
    replayTitle: "COVID-19, 2020 to 2023, week by week",
    replayNote: "Each week is computed using only the data known at that time, exactly as the live warning works today.",
    paths: [
      { href: "explore", t: "Explore", d: "Maps of incidence, prevalence and mortality for the diseases that have data loaded (a catalogue of 120+ is being filled in) and every country, with trends, forecasts and plain-language findings." },
      { href: "surveillance", t: "Early warning", d: "Weekly status for each country: endemic, watch or above expected; multi-country patterns and a time machine." },
      { href: "viz", t: "Live charts", d: "A pulse view that shows how fresh each number is (weekly, alerts, annual), animated bubbles, a country similarity network and a zoomable story, all built from the loaded data." },
      { href: "learn", t: "Learn", d: "Glossary, how to read a chart, and replays of real outbreaks for class and self-study." },
      { href: "compare", t: "Country comparison", d: "Compare health indicators across countries, with data years, units and limitations." },
      { href: "tools", t: "Research tools", d: "Practical tools for epidemiology, health data analysis and research." },
      { href: "data", t: "Data & API", d: "Sources, licences, data coverage and access to loaded datasets." },
      { href: "about", t: "Methods & sources", d: "Methods, assumptions, validation, limitations and scientific sources." },
    ],
    trustTitle: "Why you can rely on it, and where not to",
    trust: [
      ["Every number is labelled", "Reported, estimated or modelled, with its source and licence."],
      ["A signal is not a declaration", "Epidemics and pandemics are declared by WHO and national authorities. Here you only get a statistical signal."],
      ["Open method, stated limits", "Formulas and back-tests are documented; a forecast that does not beat a simple method says so."],
    ],
    notDiag: "This site is not a diagnostic or treatment tool.",
    missionTitle: "Health knowledge without borders or a paywall",
    missionLead: "This is a public-benefit project intended to make health data, methods and research tools easier to access for students, researchers, clinicians and health-system professionals—not to sell services.",
    missionItems: [
      ["Open access", "Public features and resources are built for learning and research, not commercial sales or advertising."],
      ["Transparency and review", "Sources, data years, indicator definitions and limitations should travel with the data. Reporting errors helps improve the Atlas."],
      ["Global collaboration", "We welcome suggestions, corrections, translation, documentation and scientific review from learners and professionals worldwide."],
    ],
    missionCTA: "Methods, sources & transparency", missionGit: "View code & contribute",
    faqTitle: "About Global Health Atlas",
    faq: [
      ["What can I explore in Global Health Atlas?", "Explore disease data and epidemiological trends, review statistical surveillance signals, compare countries and use research-oriented tools."],
      ["Are surveillance signals official outbreak declarations?", "No. Signals are statistical indicators for further review, not official declarations, diagnoses or predictions. Consult public-health authorities for official notices."],
      ["Where do the data come from?", "The Atlas documents source information, data types, licences and methodological limitations alongside its data and methods pages."],
    ],
  },
};

export default function Landing() {
  const { locale, meta, num } = useLocale();
  const L = locale === "fa" ? "fa" : "en";
  const t = C[L];
  const router = useRouter();
  const [q, setQ] = useState("");
  return (
    <>
      <section className="hero">
        <div className="shell hero-grid">
          <div className="hero-copy">
            <h1>{t.h1}</h1>
            <p className="lead">{t.lead}</p>
            <div className="hero-ask">
              <AskBox locale={L} value={q} onChange={setQ} compact
                onSubmit={(s) => router.push(`/${locale}/ask?q=${encodeURIComponent(s)}`)} />
            </div>
            <div className="hero-actions">
              <Link className="btn-solid" href={`/${locale}/explore`}>{t.a1}</Link>
              <Link className="btn-ghost" href={`/${locale}/learn`}>{t.a2}</Link>
            </div>
            {meta && (
              <p className="hero-stats">
                {num(meta.counts.countries, 0)} {L === "fa" ? "کشور" : "countries"} · {num(meta.counts.diseases_with_data ?? meta.counts.diseases, 0)} {L === "fa" ? "بیماری دارای داده" : "diseases with data"} · {num(meta.counts.observations, 0)} {L === "fa" ? "مشاهده" : "observations"}
              </p>
            )}
          </div>
          <div className="hero-player">
            <h2 className="hero-replay-title">{t.replayTitle}</h2>
            <ReplayPlayer slug="covid-19" locale={L} autoplay dark caption={t.replayTitle} />
            <p className="small hero-note">{t.replayNote}</p>
          </div>
        </div>
      </section>

      <SignalStrip />

      <section className="shell home-discovery" aria-label={L === "fa" ? "مسیرهای کاوش" : "Explore pathways"}>
        <div className="discovery-heading">
          <p className="eyebrow">{L === "fa" ? "کاوش اطلس" : "EXPLORE THE ATLAS"}</p>
          <h2>{L === "fa" ? "از داده تا بینش" : "From data to insight"}</h2>
          <p>{L === "fa" ? "به نقشه، پایش، مقایسه و ابزارهای پژوهشی دسترسی مستقیم داشته باشید." : "Go directly to maps, surveillance, country comparisons and research tools."}</p>
        </div>
        <div className="discovery-grid">
          {[
            { href: "explore", icon: "◎", title: L === "fa" ? "نقشه بیماری‌ها" : "Disease map", detail: L === "fa" ? "کاوش داده‌ها بر اساس بیماری، سنجه و کشور." : "Explore data by disease, measure and country." },
            { href: "surveillance", icon: "⌁", title: L === "fa" ? "پایش و هشدار" : "Surveillance", detail: L === "fa" ? "بررسی سیگنال‌های آماری و الگوهای هفتگی." : "Review statistical signals and weekly patterns." },
            { href: "compare", icon: "⇄", title: L === "fa" ? "مقایسه کشورها" : "Compare countries", detail: L === "fa" ? "شاخص‌های کشورها را با زمینه و محدودیت مقایسه کنید." : "Compare country indicators with context and caveats." },
            { href: "tools", icon: "⌘", title: L === "fa" ? "ابزارهای پژوهشی" : "Research tools", detail: L === "fa" ? "محاسبات و ابزارهای کاربردی برای پژوهش سلامت." : "Practical calculators and tools for health research." },
            { href: "viz", icon: "▥", title: L === "fa" ? "نمودار و تحلیل" : "Charts & analysis", detail: L === "fa" ? "روندها و نمایه‌های بصری داده‌های بارگذاری‌شده." : "Visual views of trends in loaded datasets." },
            { href: "data", icon: "⌗", title: L === "fa" ? "داده و منابع" : "Data & sources", detail: L === "fa" ? "منابع، مجوزها، پوشش و دسترسی داده." : "Sources, licences, coverage and data access." },
            { href: "student-hub", icon: "✦", title: L === "fa" ? "مرکز یادگیری" : "Student hub", detail: L === "fa" ? "سواد داده سلامت، اپیدمیولوژی و خواندن نمودار." : "Health-data literacy, epidemiology and chart reading." },
            { href: "contribute", icon: "↗", title: L === "fa" ? "مشارکت جهانی" : "Contribute", detail: L === "fa" ? "گزارش خطا، ترجمه و بازبینی علمی." : "Report issues, translate and review." },
            { href: "coverage", icon: "▤", title: L === "fa" ? "ماتریس پوشش" : "Coverage matrix", detail: L === "fa" ? "میزان پوشش کشورها، سال‌ها و ردیف‌های داده." : "Country, time and record coverage." },
            { href: "research-workspace", icon: "⌘", title: L === "fa" ? "فضای پژوهش" : "Research workspace", detail: L === "fa" ? "انتخاب شاخص و فیلتر و دریافت CSV پژوهشی." : "Filter indicators and download research CSV." },
            { href: "data-quality", icon: "✓", title: L === "fa" ? "بررسی کیفیت داده" : "Data quality", detail: L === "fa" ? "بررسی‌های خودکار و محدودیت‌های داده." : "Automated screening and data limitations." },
            { href: "reproducibility", icon: "↺", title: L === "fa" ? "بازتولید تحلیل" : "Reproducibility", detail: L === "fa" ? "ثبت تنظیمات و استناد پیشنهادی تحلیل." : "Capture analysis settings and a suggested citation." },
            { href: "review-workflow", icon: "⚑", title: L === "fa" ? "بازبینی علمی" : "Scientific review", detail: L === "fa" ? "مشارکت شفاف در بازبینی منابع و روش‌ها." : "Contribute to source and method review." },
            { href: "concept-explorer", icon: "◇", title: L === "fa" ? "کاوش مفهومی" : "Concept explorer", detail: L === "fa" ? "مسیرهای یادگیری میان داده، روش و منابع." : "Learning paths across data, methods and sources." },
          ].map((item) => (
            <Link href={`/${locale}/${item.href}`} className="discovery-card" key={item.href}>
              <span className="discovery-icon" aria-hidden="true">{item.icon}</span>
              <span className="discovery-card-copy"><strong>{item.title}</strong><span>{item.detail}</span></span>
              <span className="discovery-arrow" aria-hidden="true">↗</span>
            </Link>
          ))}
        </div>
      </section>

      <section className="shell paths" aria-label="sections">
        {t.paths.map((p) => (
          <Link key={p.href} href={`/${locale}/${p.href}`} className="path">
            <h2>{p.t}</h2>
            <p>{p.d}</p>
          </Link>
        ))}
      </section>

      <section className="shell mission" aria-labelledby="atlas-mission-heading">
        <div className="mission-copy">
          <p className="eyebrow">{L === "fa" ? "ماموریت عام‌المنفعه" : "PUBLIC-BENEFIT MISSION"}</p>
          <h2 id="atlas-mission-heading">{t.missionTitle}</h2>
          <p>{t.missionLead}</p>
        </div>
        <div className="mission-grid">
          {t.missionItems.map(([heading, body]) => <article key={heading}><h3>{heading}</h3><p>{body}</p></article>)}
        </div>
        <div className="mission-actions">
          <Link className="btn-ghost" href={`/${locale}/about`}>{t.missionCTA}</Link>
          <a className="btn-ghost" href="https://github.com/MOKOOLI/global-health" target="_blank" rel="noopener noreferrer">{t.missionGit}</a>
        </div>
      </section>

      <section className="shell prose" aria-labelledby="atlas-faq-heading">
        <h2 id="atlas-faq-heading">{t.faqTitle}</h2>
        {t.faq.map(([question, answer]) => (
          <article key={question}>
            <h3>{question}</h3>
            <p>{answer}</p>
          </article>
        ))}
      </section>

      <section className="shell trust">
        <h2>{t.trustTitle}</h2>
        <div className="trust-grid">
          {t.trust.map(([h, d]) => (<div key={h}><h3>{h}</h3><p>{d}</p></div>))}
        </div>
        <p className="muted small">{t.notDiag}</p>
      </section>
    </>
  );
}
