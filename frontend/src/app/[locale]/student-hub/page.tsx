import type { Metadata } from "next";
import Link from "next/link";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const fa = locale !== "en";
  const title = fa ? "مرکز یادگیری سلامت جهانی | اطلس سلامت جهانی" : "Global Health Student Hub | Global Health Atlas";
  const description = fa
    ? "مسیر یادگیری رایگان اپیدمیولوژی، سواد داده سلامت و تفسیر شواهد برای دانشجویان و پژوهشگران."
    : "A free learning pathway for epidemiology, health-data literacy and evidence interpretation.";
  return { title, description, alternates: { canonical: `https://global-health-nu.vercel.app/${fa ? "fa" : "en"}/student-hub` } };
}

const lessons = [
  { id: "incidence", icon: "01", en: "Incidence & prevalence", fa: "بروز و شیوع", enText: "Understand new cases, existing cases, population at risk and why these measures answer different questions.", faText: "موارد جدید، موارد موجود و جمعیت در معرض خطر را بشناسید و تفاوت کاربرد این دو شاخص را درک کنید." },
  { id: "rates", icon: "02", en: "Counts, rates & denominators", fa: "تعداد، نرخ و مخرج", enText: "Learn to read numerators, denominators, time windows and units before comparing populations.", faText: "پیش از مقایسه جمعیت‌ها، صورت، مخرج، بازه زمانی و واحد اندازه‌گیری را درست بخوانید." },
  { id: "age", icon: "03", en: "Age-standardization", fa: "استانداردسازی سنی", enText: "See how standard populations improve comparability—and why adjusted rates are not crude observations.", faText: "ببینید جمعیت استاندارد چگونه مقایسه را بهتر می‌کند و چرا نرخ تعدیل‌شده با نرخ خام یکسان نیست." },
  { id: "uncertainty", icon: "04", en: "Uncertainty & estimates", fa: "عدم‌قطعیت و برآوردها", enText: "Interpret uncertainty intervals, model assumptions, data completeness and the limits of estimates.", faText: "بازه عدم‌قطعیت، فرض‌های مدل، کامل بودن داده و محدودیت برآوردها را تفسیر کنید." },
  { id: "bias", icon: "05", en: "Bias & data gaps", fa: "سوگیری و شکاف داده", enText: "Recognize how surveillance, testing, access and reporting differences distort comparisons.", faText: "تشخیص دهید تفاوت در پایش، آزمایش، دسترسی و گزارش‌دهی چگونه مقایسه‌ها را منحرف می‌کند." },
  { id: "graphs", icon: "06", en: "Reading epidemiological charts", fa: "خواندن نمودارهای اپیدمیولوژیک", enText: "Check axes, scales, dates, sources and whether values are cumulative, smoothed or revised.", faText: "محورها، مقیاس، تاریخ، منبع و تجمعی، هموارشده یا بازنگری‌شده بودن مقادیر را بررسی کنید." },
];

const pathways = [
  { href: "learn", icon: "↗", en: "Interactive lessons", fa: "درس‌های تعاملی", enText: "Explore outbreak timelines, concepts and a searchable glossary.", faText: "خط زمانی همه‌گیری‌ها، مفاهیم و واژه‌نامه قابل جست‌وجو را کاوش کنید." },
  { href: "explore", icon: "⌖", en: "Explore health data", fa: "کاوش داده‌های سلامت", enText: "Move from a country or disease question to the underlying indicators.", faText: "از یک پرسش درباره کشور یا بیماری به شاخص‌های داده‌ای برسید." },
  { href: "compare", icon: "⇄", en: "Compare countries", fa: "مقایسه کشورها", enText: "Compare indicators carefully, with attention to definitions and coverage.", faText: "شاخص‌ها را با توجه به تعریف‌ها و پوشش داده با دقت مقایسه کنید." },
  { href: "tools", icon: "⚒", en: "Research toolkit", fa: "جعبه‌ابزار پژوهش", enText: "Find practical tools to support public-health research workflows.", faText: "ابزارهای کاربردی برای پشتیبانی از فرایند پژوهش سلامت عمومی پیدا کنید." },
];

export default async function StudentHub({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const fa = locale !== "en";
  const t = (en: string, faText: string) => fa ? faText : en;
  const steps = fa
    ? ["یک شاخص و تعریف دقیق آن را انتخاب کنید.", "منبع، سال، جمعیت هدف و مخرج را بررسی کنید.", "کیفیت، پوشش و محدودیت داده را بسنجید.", "فقط داده‌های واقعاً قابل‌مقایسه را کنار هم قرار دهید.", "عدم‌قطعیت را گزارش و نتیجه را با منبع اولیه بررسی کنید."]
    : ["Choose an indicator and read its exact definition.", "Check the source, year, target population and denominator.", "Assess data quality, coverage and limitations.", "Compare only observations that are meaningfully comparable.", "Report uncertainty and verify findings against primary sources."];

  return (
    <main className={`shell page student-hub student-hub-v2 ${fa ? "is-fa" : "is-en"}`}>
      <section className="student-hero">
        <div className="student-hero-copy">
          <p className="eyebrow">{t("OPEN LEARNING · FREE FOR EVERYONE", "یادگیری آزاد · رایگان برای همه")}</p>
          <h1>{t("Learn to read the world’s health data.", "داده‌های سلامت جهان را درست بخوانید.")}</h1>
          <p className="lead">{t("A practical starting point for students, clinicians and curious minds. Build epidemiology skills, question the numbers and turn health data into informed insight.", "نقطه شروعی کاربردی برای دانشجویان، درمانگران و علاقه‌مندان. مهارت اپیدمیولوژی را تقویت کنید، اعداد را به چالش بکشید و داده سلامت را به بینش آگاهانه تبدیل کنید.")}</p>
          <div className="student-hero-actions">
            <Link className="btn" href={`/${locale}/learn`}>{t("Start learning", "شروع یادگیری")} <span aria-hidden="true">↗</span></Link>
            <Link className="student-text-link" href={`/${locale}/explore`}>{t("Explore the atlas", "کاوش در اطلس")} →</Link>
          </div>
        </div>
        <div className="student-hero-art" aria-label={t("Learning pathway illustration", "نمای مسیر یادگیری")} role="img">
          <div className="student-orbit orbit-one" /><div className="student-orbit orbit-two" />
          <div className="student-core"><span>GHA</span><strong>{t("Evidence", "شواهد")}</strong></div>
          <span className="student-node node-a">01</span><span className="student-node node-b">02</span><span className="student-node node-c">03</span>
          <span className="student-art-caption">{t("Understand · Question · Interpret", "درک · پرسش · تفسیر")}</span>
        </div>
      </section>

      <section className="student-overview" aria-label={t("Learning overview", "نمای کلی یادگیری")}>
        <div><strong>06</strong><span>{t("Core topics", "موضوع پایه")}</span></div>
        <div><strong>04</strong><span>{t("Learning pathways", "مسیر یادگیری")}</span></div>
        <div><strong>02</strong><span>{t("Languages", "زبان")}</span></div>
        <div><strong>100%</strong><span>{t("Free access", "دسترسی رایگان")}</span></div>
      </section>

      <section className="student-section">
        <div className="student-section-heading"><div><p className="eyebrow">{t("BUILD YOUR FOUNDATION", "دانش پایه خود را بسازید")}</p><h2>{t("Health data literacy", "سواد داده سلامت")}</h2></div><p>{t("Six essential concepts to help you interpret indicators responsibly—not just read the numbers.", "شش مفهوم ضروری برای تفسیر مسئولانه شاخص‌ها؛ فراتر از صرفاً خواندن اعداد.")}</p></div>
        <div className="student-grid student-grid-v2">
          {lessons.map((item) => <article className="student-card student-topic" key={item.id}><span className="student-topic-number">{item.icon}</span><div><h3>{fa ? item.fa : item.en}</h3><p>{fa ? item.faText : item.enText}</p></div><span className="student-topic-arrow" aria-hidden="true">↗</span></article>)}
        </div>
      </section>

      <section className="student-section">
        <div className="student-section-heading"><div><p className="eyebrow">{t("GO FURTHER", "یک قدم فراتر")}</p><h2>{t("Choose your next step", "قدم بعدی خود را انتخاب کنید")}</h2></div><p>{t("Move from foundational concepts to practical exploration and research.", "از مفاهیم پایه به کاوش عملی و پژوهش برسید.")}</p></div>
        <div className="student-pathways">
          {pathways.map((item) => <Link className="student-pathway" href={`/${locale}/${item.href}`} key={item.href}><span className="student-pathway-icon">{item.icon}</span><span className="student-pathway-copy"><strong>{fa ? item.fa : item.en}</strong><small>{fa ? item.faText : item.enText}</small></span><span className="student-pathway-arrow" aria-hidden="true">↗</span></Link>)}
        </div>
      </section>

      <section className="student-practice">
        <div className="student-practice-copy"><p className="eyebrow">{t("A SIMPLE RESEARCH HABIT", "یک عادت ساده پژوهشی")}</p><h2>{t("Before you compare, check.", "پیش از مقایسه، بررسی کنید.")}</h2><p>{t("A quick five-step checklist for more responsible interpretation of global health indicators.", "یک چک‌لیست پنج‌مرحله‌ای برای تفسیر مسئولانه‌تر شاخص‌های سلامت جهانی.")}</p></div>
        <ol>{steps.map((step, i) => <li key={i}><span>{String(i + 1).padStart(2, "0")}</span>{step}</li>)}</ol>
      </section>

      <footer className="student-disclaimer">{t("Learning resource only. Content is educational and does not replace formal training, clinical guidance or professional advice. Always consult original data sources and methods.", "این بخش صرفاً آموزشی است و جایگزین آموزش رسمی، راهنمای بالینی یا مشاوره تخصصی نیست. همواره منابع داده و روش‌های اصلی را بررسی کنید.")}</footer>
    </main>
  );
}
