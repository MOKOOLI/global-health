"use client";

import { useMemo, useState } from "react";
import { useLocale } from "@/lib/i18n";

type Status = "not_assessed" | "documented" | "tested" | "reviewed";
type Capability = { id: string; group: "foundation" | "technical"; en: string; fa: string; detailEn: string; detailFa: string; evidenceEn: string; evidenceFa: string };

const capabilities: Capability[] = [
  { id: "legal", group: "foundation", en: "Legal authority & governance", fa: "اختیارات قانونی و حکمرانی", detailEn: "Clear mandates, accountability, coordination authority and legal instruments for preparedness and response.", detailFa: "ماموریت روشن، پاسخ‌گویی، اختیار هماهنگی و اسناد قانونی برای آمادگی و پاسخ.", evidenceEn: "Current mandates, legislation, delegated authorities and governance review records.", evidenceFa: "اسناد ماموریت، قوانین، اختیارات تفویض‌شده و سوابق بازبینی حکمرانی." },
  { id: "evidence", group: "foundation", en: "Evidence generation & policy use", fa: "تولید شواهد و استفاده در سیاست‌گذاری", detailEn: "Routine use of timely evidence, risk assessments and transparent analysis in decisions.", detailFa: "استفاده منظم از شواهد به‌موقع، ارزیابی ریسک و تحلیل شفاف در تصمیم‌ها.", evidenceEn: "Decision logs, analytical products, data-quality reviews and policy evaluation reports.", evidenceFa: "ثبت تصمیم‌ها، محصولات تحلیلی، بازبینی کیفیت داده و گزارش ارزیابی سیاست." },
  { id: "financing", group: "foundation", en: "Secure & flexible financing", fa: "تأمین مالی پایدار و انعطاف‌پذیر", detailEn: "Predictable financing and mechanisms to mobilize resources during emergencies.", detailFa: "تأمین مالی قابل پیش‌بینی و سازوکار بسیج منابع هنگام شرایط اضطراری.", evidenceEn: "Approved budget lines, contingency funds, procurement rules and expenditure reviews.", evidenceFa: "ردیف‌های بودجه مصوب، ذخایر احتیاطی، قواعد تدارکات و بازبینی هزینه‌ها." },
  { id: "coordination", group: "technical", en: "Coordination & emergency management", fa: "هماهنگی و مدیریت شرایط اضطراری", detailEn: "Defined command, coordination, escalation and information-sharing arrangements across levels.", detailFa: "سازوکار مشخص فرماندهی، هماهنگی، ارجاع و تبادل اطلاعات در سطوح مختلف.", evidenceEn: "Activation protocols, responsibility matrices, situation reports and exercise after-action reviews.", evidenceFa: "پروتکل فعال‌سازی، ماتریس مسئولیت، گزارش وضعیت و بازبینی پس از تمرین." },
  { id: "workforce", group: "technical", en: "Workforce development", fa: "توسعه و آمادگی نیروی انسانی", detailEn: "A trained, supported workforce with surge arrangements and clear role definitions.", detailFa: "نیروی انسانی آموزش‌دیده و پشتیبانی‌شده با برنامه افزایش ظرفیت و نقش‌های روشن.", evidenceEn: "Competency frameworks, training records, rosters and workforce surge plans.", evidenceFa: "چارچوب شایستگی، سوابق آموزش، فهرست نیروها و برنامه افزایش ظرفیت." },
  { id: "surveillance", group: "technical", en: "Surveillance & public-health intelligence", fa: "پایش و هوشمندی سلامت عمومی", detailEn: "Connected surveillance, signal verification, risk assessment and timely dissemination.", detailFa: "پایش به‌هم‌پیوسته، راستی‌آزمایی سیگنال، ارزیابی ریسک و انتشار به‌موقع.", evidenceEn: "Indicator definitions, reporting completeness, verification workflows and alert audit trails.", evidenceFa: "تعریف شاخص، کامل‌بودن گزارش‌دهی، گردش‌کار راستی‌آزمایی و ردپای ممیزی هشدار." },
  { id: "laboratory", group: "technical", en: "Laboratory & diagnostic systems", fa: "آزمایشگاه و نظام‌های تشخیصی", detailEn: "Accessible, quality-assured diagnostics, referral pathways and laboratory networks.", detailFa: "خدمات تشخیصی در دسترس و تضمین‌شده از نظر کیفیت، مسیر ارجاع و شبکه آزمایشگاهی.", evidenceEn: "Quality-assurance results, referral protocols, turnaround-time monitoring and capacity plans.", evidenceFa: "نتایج تضمین کیفیت، پروتکل ارجاع، پایش زمان پاسخ و برنامه ظرفیت." },
  { id: "riskcomms", group: "technical", en: "Risk communication & community engagement", fa: "ارتباطات ریسک و مشارکت جامعه", detailEn: "Trusted, accessible communication and two-way engagement with affected communities.", detailFa: "ارتباطات قابل اعتماد و دسترس‌پذیر و تعامل دوسویه با جوامع تحت تأثیر.", evidenceEn: "Communication plans, accessible materials, feedback channels and community listening reports.", evidenceFa: "برنامه ارتباطی، محتوای دسترس‌پذیر، کانال بازخورد و گزارش شنیدن صدای جامعه." },
  { id: "measures", group: "technical", en: "Public-health & social measures", fa: "اقدامات سلامت عمومی و اجتماعی", detailEn: "Proportionate, evidence-informed measures with monitoring of benefits and unintended effects.", detailFa: "اقدامات متناسب و مبتنی بر شواهد با پایش منافع و پیامدهای ناخواسته.", evidenceEn: "Decision criteria, legal safeguards, impact monitoring and periodic review records.", evidenceFa: "معیار تصمیم، تضمین‌های قانونی، پایش اثر و سوابق بازبینی دوره‌ای." },
  { id: "clinical", group: "technical", en: "Clinical care guidance", fa: "راهنمای مراقبت بالینی", detailEn: "Current clinical guidance, referral pathways and continuity of essential health services.", detailFa: "راهنمای بالینی به‌روز، مسیرهای ارجاع و تداوم خدمات ضروری سلامت.", evidenceEn: "Approved clinical protocols, service-continuity plans, referral metrics and training records.", evidenceFa: "پروتکل بالینی مصوب، برنامه تداوم خدمت، شاخص ارجاع و سوابق آموزش." },
  { id: "countermeasures", group: "technical", en: "Countermeasure research & deployment", fa: "پژوهش و به‌کارگیری مداخلات و اقلام مقابله‌ای", detailEn: "Research, access, allocation and deployment pathways for relevant medical countermeasures.", detailFa: "مسیرهای پژوهش، دسترسی، تخصیص و به‌کارگیری مداخلات و اقلام پزشکی مقابله‌ای.", evidenceEn: "Product and supply plans, allocation principles, regulatory pathways and deployment exercises.", evidenceFa: "برنامه محصول و تأمین، اصول تخصیص، مسیرهای مقرراتی و تمرین به‌کارگیری." },
  { id: "continuity", group: "technical", en: "Essential-service continuity", fa: "تداوم خدمات ضروری", detailEn: "Ability to sustain critical health services while adapting to disruption and recovering safely.", detailFa: "توان حفظ خدمات حیاتی سلامت، سازگاری با اختلال و بازیابی ایمن.", evidenceEn: "Business-continuity plans, dependency maps, backup arrangements and measured recovery exercises.", evidenceFa: "برنامه تداوم کسب‌وکار، نقشه وابستگی، ترتیبات پشتیبان و تمرین بازیابی اندازه‌گیری‌شده." },
];

const statusLabels = {
  en: { not_assessed: "Not assessed", documented: "Documented", tested: "Tested in exercise", reviewed: "Evidence independently reviewed" },
  fa: { not_assessed: "ارزیابی‌نشده", documented: "مستند شده", tested: "در تمرین آزموده شده", reviewed: "شواهد مستقلاً بازبینی شده" },
};

const eoc = [
  ["governance", "Legal authority & strategic governance", "اختیارات قانونی و حکمرانی راهبردی"],
  ["plans", "Policies, plans & procedures", "سیاست‌ها، برنامه‌ها و رویه‌ها"],
  ["information", "Information systems & data standards", "سامانه‌های اطلاعاتی و استانداردهای داده"],
  ["infrastructure", "Infrastructure, technology & support services", "زیرساخت، فناوری و خدمات پشتیبانی"],
  ["people", "Human resources, surge capacity, training & exercises", "منابع انسانی، افزایش ظرفیت، آموزش و تمرین"],
];

export default function PreparednessPage() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [statuses, setStatuses] = useState<Record<string, Status>>({});
  const [filter, setFilter] = useState<"all" | "foundation" | "technical">("all");
  const [showEvidence, setShowEvidence] = useState<string | null>(null);
  const t = (en: string, f: string) => fa ? f : en;
  const reviewedCount = capabilities.filter(c => statuses[c.id] === "reviewed").length;
  const testedCount = capabilities.filter(c => statuses[c.id] === "tested").length;
  const documentedCount = capabilities.filter(c => statuses[c.id] === "documented").length;
  const visible = useMemo(() => capabilities.filter(c => filter === "all" || c.group === filter), [filter]);

  function exportAssessment() {
    const rows = [["capability_id", "capability", "status", "evidence_prompt"]];
    capabilities.forEach(c => rows.push([c.id, fa ? c.fa : c.en, statuses[c.id] || "not_assessed", fa ? c.evidenceFa : c.evidenceEn]));
    const csv = "\uFEFF" + rows.map(row => row.map(v => '"' + String(v).replaceAll('"', '""') + '"').join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a"); a.href = url; a.download = "global-health-atlas-preparedness-self-review.csv"; a.click(); URL.revokeObjectURL(url);
  }

  return (
    <main className="shell page prep-page" dir={fa ? "rtl" : "ltr"}>
      <section className="prep-hero">
        <div>
          <p className="eyebrow">GLOBAL HEALTH ATLAS · PREPAREDNESS FRAMEWORK</p>
          <h1>{t("Health emergency preparedness capability atlas", "اطلس قابلیت‌های آمادگی و پاسخ به شرایط اضطراری سلامت")}</h1>
          <p className="lead">{t("A structured, evidence-led self-review workspace for public-health agencies, health systems, researchers and resilience professionals.", "فضایی ساختاریافته و مبتنی بر شواهد برای خودارزیابی نهادهای سلامت عمومی، نظام‌های سلامت، پژوهشگران و متخصصان تاب‌آوری.")}</p>
          <div className="prep-tags"><span>12 {t("capability domains", "حوزه قابلیت")}</span><span>WHO 2026 framework</span><span>{t("Bilingual · Evidence-led", "دوزبانه · مبتنی بر شواهد")}</span></div>
        </div>
        <div className="prep-hero-stat"><strong>12</strong><span>{t("capability domains", "حوزه قابلیت")}</span><small>{t("3 foundational · 9 technical", "۳ زیربنایی · ۹ فنی")}</small></div>
      </section>

      <section className="prep-notice">
        <strong>{t("Important scope note", "نکته مهم درباره دامنه استفاده")}</strong>
        <p>{t("This is an independent planning and self-review aid informed by public WHO guidance. It is not a WHO/CDC product, official assessment, certification, national readiness score or substitute for a formal evaluation. Select a status only when your organization has evidence; the Atlas does not verify claims.", "این ابزار مستقل برنامه‌ریزی و خودبازبینی با الهام از راهنمای عمومی WHO است؛ محصول WHO یا CDC، ارزیابی رسمی، گواهی، امتیاز آمادگی ملی یا جایگزین ارزیابی رسمی نیست. وضعیت را فقط در صورت وجود شواهد انتخاب کنید؛ اطلس ادعاها را راستی‌آزمایی نمی‌کند.")}</p>
      </section>

      <section className="prep-summary" aria-label={t("Self-review summary", "خلاصه خودبازبینی")}>
        <article><span>{t("Documented", "مستند شده")}</span><strong>{documentedCount}</strong><small>/ 12</small></article>
        <article><span>{t("Tested", "آزموده شده")}</span><strong>{testedCount}</strong><small>/ 12</small></article>
        <article><span>{t("Evidence reviewed", "شواهد بازبینی‌شده")}</span><strong>{reviewedCount}</strong><small>/ 12</small></article>
        <button className="btn" type="button" onClick={exportAssessment}>{t("Export self-review CSV", "خروجی CSV خودبازبینی")}</button>
      </section>

      <section className="prep-section">
        <div className="prep-heading"><div><p className="eyebrow">01 / CAPABILITY MAP</p><h2>{t("National public-health agency capabilities", "قابلیت‌های نهاد ملی سلامت عمومی")}</h2><p>{t("Use the evidence prompts to guide an internal review. Status selections remain in this browser session and are not sent to the Atlas.", "از راهنمای شواهد برای بازبینی داخلی استفاده کنید. انتخاب وضعیت فقط در همین نشست مرورگر باقی می‌ماند و به اطلس ارسال نمی‌شود.")}</p></div>
          <div className="prep-filter" role="group" aria-label={t("Filter capability domains", "فیلتر حوزه‌های قابلیت")}>
            <button type="button" className={filter === "all" ? "is-active" : ""} onClick={() => setFilter("all")}>{t("All 12", "هر ۱۲ مورد")}</button>
            <button type="button" className={filter === "foundation" ? "is-active" : ""} onClick={() => setFilter("foundation")}>{t("Foundational", "زیربنایی")}</button>
            <button type="button" className={filter === "technical" ? "is-active" : ""} onClick={() => setFilter("technical")}>{t("Technical", "فنی")}</button>
          </div>
        </div>
        <div className="prep-grid">
          {visible.map((c, i) => (
            <article className="prep-card" key={c.id}>
              <div className="prep-card-top"><span className="prep-number">{String(capabilities.indexOf(c) + 1).padStart(2, "0")}</span><span className={"prep-group " + c.group}>{c.group === "foundation" ? t("FOUNDATIONAL", "زیربنایی") : t("TECHNICAL", "فنی")}</span></div>
              <h3>{fa ? c.fa : c.en}</h3>
              <p>{fa ? c.detailFa : c.detailEn}</p>
              <button type="button" className="prep-evidence-toggle" onClick={() => setShowEvidence(showEvidence === c.id ? null : c.id)} aria-expanded={showEvidence === c.id}>{t("Evidence to look for", "شواهد موردنیاز")} <span>{showEvidence === c.id ? "−" : "+"}</span></button>
              {showEvidence === c.id && <p className="prep-evidence">{fa ? c.evidenceFa : c.evidenceEn}</p>}
              <label className="prep-status"><span>{t("Self-review status", "وضعیت خودبازبینی")}</span><select value={statuses[c.id] || "not_assessed"} onChange={e => setStatuses(old => ({ ...old, [c.id]: e.target.value as Status }))}>{(Object.keys(statusLabels.en) as Status[]).map(s => <option key={s} value={s}>{fa ? statusLabels.fa[s] : statusLabels.en[s]}</option>)}</select></label>
            </article>
          ))}
        </div>
      </section>

      <section className="prep-section prep-eoc">
        <div className="prep-heading"><div><p className="eyebrow">02 / EMERGENCY OPERATIONS</p><h2>{t("Emergency operations centre: five foundations", "مرکز عملیات اضطراری: پنج مؤلفه زیربنایی")}</h2><p>{t("A complementary WHO framework for establishing and sustaining public-health emergency operations centres.", "چارچوب مکمل WHO برای ایجاد و پایداری مراکز عملیات اضطراری سلامت عمومی.")}</p></div></div>
        <div className="prep-eoc-grid">{eoc.map((item, i) => <article key={item[0]}><span>0{i + 1}</span><strong>{fa ? item[2] : item[1]}</strong></article>)}</div>
      </section>

      <section className="prep-sources">
        <div><p className="eyebrow">03 / PRIMARY REFERENCES</p><h2>{t("Frameworks behind this capability map", "چارچوب‌های مرجع این نقشه قابلیت")}</h2><p>{t("Use the original publications for formal planning, interpretation and institutional adaptation.", "برای برنامه‌ریزی رسمی، تفسیر و تطبیق نهادی به انتشارات اصلی مراجعه کنید.")}</p></div>
        <a href="https://www.who.int/publications/i/item/B09726" target="_blank" rel="noopener noreferrer"><strong>{t("WHO · Framework for health emergency preparedness and response capabilities for national public health agencies", "WHO · چارچوب قابلیت‌های آمادگی و پاسخ اضطراری نهادهای ملی سلامت عمومی")}</strong><span>23 March 2026 ↗</span></a>
        <a href="https://www.who.int/publications/b/84435" target="_blank" rel="noopener noreferrer"><strong>{t("WHO · Framework for a public health emergency operations centre, second edition", "WHO · چارچوب مرکز عملیات اضطراری سلامت عمومی، ویرایش دوم")}</strong><span>2026 ↗</span></a>
        <a href="https://www.who.int/publications/i/item/9789240113893" target="_blank" rel="noopener noreferrer"><strong>{t("WHO · National health emergency alert and response framework", "WHO · چارچوب هشدار و پاسخ ملی شرایط اضطراری سلامت")}</strong><span>23 October 2025 ↗</span></a>
      </section>
      <p className="prep-footer-note">{t("Do not enter facility names, security-sensitive details, personal information or confidential infrastructure vulnerabilities. This page is a local planning aid; no assessment data is transmitted or stored by the Atlas.", "نام مراکز، جزئیات حساس امنیتی، اطلاعات شخصی یا آسیب‌پذیری‌های محرمانه زیرساخت را وارد نکنید. این صفحه ابزار برنامه‌ریزی محلی است؛ داده خودارزیابی به اطلس ارسال یا ذخیره نمی‌شود.")}</p>

      <style jsx>{`
        .prep-page{max-width:1180px}.prep-hero{display:grid;grid-template-columns:minmax(0,1fr) 220px;gap:28px;align-items:center;padding:34px;border:1px solid var(--border);border-radius:24px;background:linear-gradient(125deg,rgba(18,90,104,.14),rgba(22,44,66,.05));margin:24px 0}.prep-hero h1{font-size:clamp(2rem,4vw,3.2rem);line-height:1.2;max-width:850px;margin:10px 0}.prep-hero .lead{max-width:760px}.prep-tags{display:flex;flex-wrap:wrap;gap:8px;margin-top:22px}.prep-tags span,.prep-group{font-size:.72rem;letter-spacing:.04em;border:1px solid var(--border);border-radius:999px;padding:6px 10px;color:var(--muted)}.prep-hero-stat{border:1px solid var(--border);border-radius:20px;padding:22px;text-align:center;background:var(--surface)}.prep-hero-stat strong{display:block;font-size:4rem;line-height:1;color:var(--accent)}.prep-hero-stat span,.prep-hero-stat small{display:block;margin-top:8px;color:var(--muted)}.prep-notice{border-inline-start:4px solid var(--accent);padding:16px 20px;background:var(--surface);border-radius:12px;margin:18px 0}.prep-notice p{margin:8px 0 0;color:var(--muted);line-height:1.8}.prep-summary{display:flex;gap:12px;align-items:stretch;flex-wrap:wrap;margin:20px 0}.prep-summary article{flex:1;min-width:145px;border:1px solid var(--border);border-radius:15px;padding:14px;background:var(--surface)}.prep-summary article span,.prep-summary article small{color:var(--muted);font-size:.82rem}.prep-summary article strong{font-size:1.7rem;margin-inline-end:5px}.prep-summary>.btn{align-self:stretch}.prep-section{margin:42px 0}.prep-heading{display:flex;align-items:end;justify-content:space-between;gap:18px;flex-wrap:wrap;margin-bottom:18px}.prep-heading h2,.prep-sources h2{margin:6px 0;font-size:1.6rem}.prep-heading p:not(.eyebrow),.prep-sources p{color:var(--muted);max-width:760px}.prep-filter{display:flex;gap:6px;flex-wrap:wrap}.prep-filter button{border:1px solid var(--border);background:var(--surface);border-radius:999px;padding:8px 13px;color:var(--text);cursor:pointer}.prep-filter button.is-active{background:var(--accent);color:white;border-color:var(--accent)}.prep-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}.prep-card{border:1px solid var(--border);border-radius:17px;padding:18px;background:var(--surface);min-width:0}.prep-card-top{display:flex;justify-content:space-between;align-items:center;gap:8px}.prep-number{font-variant-numeric:tabular-nums;color:var(--accent);font-weight:800;font-size:1.15rem}.prep-group.foundation{border-color:rgba(22,160,150,.35)}.prep-card h3{font-size:1.08rem;line-height:1.45;margin:16px 0 8px}.prep-card>p{font-size:.9rem;line-height:1.7;color:var(--muted);min-height:84px}.prep-evidence-toggle{width:100%;display:flex;justify-content:space-between;border:0;border-top:1px solid var(--border);padding:12px 0;background:none;color:var(--accent);font-weight:650;cursor:pointer}.prep-evidence-toggle span{font-size:1.2rem}.prep-card .prep-evidence{min-height:0;padding:10px;border-radius:10px;background:var(--background);font-size:.84rem}.prep-status{display:grid;gap:6px;margin-top:8px}.prep-status span{font-size:.78rem;color:var(--muted)}.prep-status select{width:100%;min-width:0;border:1px solid var(--border);border-radius:10px;padding:10px;background:var(--background);color:var(--text)}.prep-eoc{padding:26px;border:1px solid var(--border);border-radius:20px;background:var(--surface)}.prep-eoc-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-top:20px}.prep-eoc-grid article{padding:14px;border:1px solid var(--border);border-radius:12px;display:grid;gap:12px}.prep-eoc-grid span{color:var(--accent);font-weight:800}.prep-eoc-grid strong{font-size:.9rem;line-height:1.5}.prep-sources{display:grid;gap:12px;margin:42px 0}.prep-sources>a{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:16px 18px;border:1px solid var(--border);border-radius:13px;color:var(--text);text-decoration:none;background:var(--surface)}.prep-sources>a:hover{border-color:var(--accent)}.prep-sources>a strong{font-size:.92rem}.prep-sources>a span{white-space:nowrap;color:var(--accent);font-size:.8rem}.prep-footer-note{font-size:.82rem;line-height:1.8;color:var(--muted);border-top:1px solid var(--border);padding-top:18px;margin:34px 0}.eyebrow{font-size:.72rem;letter-spacing:.14em;color:var(--accent);font-weight:750}@media(max-width:900px){.prep-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.prep-eoc-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}@media(max-width:620px){.prep-hero{grid-template-columns:1fr;padding:22px}.prep-hero-stat{display:flex;align-items:center;justify-content:center;gap:12px}.prep-hero-stat strong{font-size:2.6rem}.prep-hero-stat span,.prep-hero-stat small{margin:0}.prep-grid{grid-template-columns:1fr}.prep-eoc-grid{grid-template-columns:1fr 1fr}.prep-summary>.btn{width:100%}.prep-sources>a{align-items:flex-start;flex-direction:column}.prep-card>p{min-height:0}}
      `}</style>
    </main>
  );
}
