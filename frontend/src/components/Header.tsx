"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import type { SearchResp } from "@/lib/types";
import ThemeToggle from "./ThemeToggle";

type NavItem = { href: string; label: string };
type NavGroup = { id: string; label: string; items: NavItem[] };

function SearchBox() {
  const { locale, t } = useLocale();
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const id = setTimeout(() => setDebounced(q.trim()), 220);
    return () => clearTimeout(id);
  }, [q]);

  const { data } = useApi<SearchResp>(debounced.length >= 2 ? "/search" : null, { q: debounced, lang: locale });
  const has = data && (data.diseases.length > 0 || data.countries.length > 0);

  return (
    <div className="search header-search" onBlur={() => setTimeout(() => setOpen(false), 150)}>
      <label className="sr-only" htmlFor="atlas-global-search">{t("search_placeholder")}</label>
      <span className="search-symbol" aria-hidden="true">⌕</span>
      <input
        id="atlas-global-search"
        type="search"
        value={q}
        onChange={(e) => { setQ(e.target.value); setOpen(true); }}
        onFocus={() => setOpen(true)}
        placeholder={t("search_placeholder")}
        autoComplete="off"
      />
      {open && debounced.length >= 2 && has && (
        <ul className="search-results">
          {data!.diseases.map((d) => (
            <li key={d.slug}>
              <Link href={`/${locale}/disease/${d.slug}`} onClick={() => { setQ(""); setOpen(false); }}>
                {d.name} <span className="muted small">{d.icd10}</span>
              </Link>
            </li>
          ))}
          {data!.countries.map((c) => (
            <li key={c.iso3}>
              <Link href={`/${locale}/country/${c.iso3}`} onClick={() => { setQ(""); setOpen(false); }}>
                {c.name} <span className="muted small">{c.iso3}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function Header() {
  const { locale, t } = useLocale();
  const [openGroup, setOpenGroup] = useState<string | null>(null);

  useEffect(() => {
    if (!openGroup) return;
    const closeOnOutsideClick = (event: MouseEvent) => {
      if (!(event.target instanceof Element) || !event.target.closest(".primary-nav")) {
        setOpenGroup(null);
      }
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpenGroup(null);
    };
    document.addEventListener("pointerdown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [openGroup]);
  const path = usePathname() ?? `/${locale}`;
  const other = locale === "fa" ? "en" : "fa";
  const switched = path.replace(/^\/(fa|en)/, `/${other}`);
  const groups: NavGroup[] = [
    { id: "explore", label: locale === "fa" ? "کاوش" : "Explore", items: [
      { href: "explore", label: locale === "fa" ? "نقشه و بیماری‌ها" : "Disease map" },
      { href: "ask", label: locale === "fa" ? "پرسش هوشمند" : "Ask a question" },
      { href: "surveillance", label: locale === "fa" ? "پایش و هشدار زودهنگام" : "Surveillance & early warning" },
      { href: "alerts", label: locale === "fa" ? "مرکز هشدارهای رسمی" : "Official alert center" },
      { href: "viz", label: locale === "fa" ? "نمودارهای تعاملی" : "Interactive charts" },
      { href: "compare", label: t("nav_compare") },
      { href: "regional-heatmap", label: locale === "fa" ? "نقشه حرارتی منطقه‌ای" : "Regional heatmap" },
      { href: "trend-explorer", label: locale === "fa" ? "کاوش روندها" : "Trend explorer" },
    ] },
    { id: "learn", label: locale === "fa" ? "یادگیری" : "Learn", items: [
      { href: "learn", label: locale === "fa" ? "درس‌ها و آموزش" : "Lessons & learning" },
      { href: "student-hub", label: locale === "fa" ? "مرکز یادگیری دانشجویان" : "Student hub" },
      { href: "academy", label: locale === "fa" ? "آکادمی" : "Academy" },
      { href: "concept-explorer", label: locale === "fa" ? "کاوش مفاهیم" : "Concept explorer" },
    ] },
    { id: "research", label: locale === "fa" ? "پژوهش" : "Research", items: [
      { href: "tools", label: locale === "fa" ? "ابزارهای پژوهشی" : "Research tools" },
      { href: "research-workspace", label: locale === "fa" ? "فضای پژوهش" : "Research workspace" },
      { href: "research-intelligence", label: locale === "fa" ? "آزمایشگاه هوشمندی پژوهش" : "Research intelligence lab" },
      { href: "research-studio", label: locale === "fa" ? "استودیوی پژوهش" : "Research studio" },
      { href: "research-export-builder", label: locale === "fa" ? "ساخت بسته پژوهشی" : "Research export builder" },
      { href: "research-report", label: locale === "fa" ? "گزارش‌ساز پژوهشی" : "Research report builder" },
      { href: "reproducibility", label: locale === "fa" ? "بازتولیدپذیری" : "Reproducibility" },
      { href: "review-workflow", label: locale === "fa" ? "بازبینی علمی" : "Scientific review" },
      { href: "collaboration", label: locale === "fa" ? "همکاری علمی" : "Collaboration" },
      { href: "evidence-tracker", label: locale === "fa" ? "ردیاب شواهد" : "Evidence tracker" },
    ] },
    { id: "data", label: locale === "fa" ? "داده و منابع" : "Data & sources", items: [
      { href: "data", label: locale === "fa" ? "داده و API" : "Data & API" },
      { href: "api-guide", label: locale === "fa" ? "راهنمای API" : "API guide" },
      { href: "methodology", label: locale === "fa" ? "روش‌شناسی و استناد" : "Methods & citation" },
      { href: "coverage", label: locale === "fa" ? "پوشش داده" : "Data coverage" },
      { href: "data-dictionary", label: locale === "fa" ? "فرهنگ شاخص‌ها" : "Data dictionary" },
      { href: "data-quality", label: locale === "fa" ? "کیفیت داده" : "Data quality" },
      { href: "provenance", label: locale === "fa" ? "شناسنامه و منشأ داده" : "Data provenance" },
      { href: "data-gap-observatory", label: locale === "fa" ? "رصد شکاف داده" : "Data gap observatory" },
    ] },
    { id: "resilience", label: locale === "fa" ? "تاب‌آوری" : "Resilience", items: [
      { href: "resilience", label: locale === "fa" ? "مرکز تاب‌آوری و پدافند غیرعامل" : "Resilience & passive defense center" },
      { href: "preparedness", label: locale === "fa" ? "چارچوب آمادگی سلامت" : "Preparedness capability framework" },
      { href: "ops", label: locale === "fa" ? "وضعیت و عملیات اطلس" : "Atlas operations" },
    ] },
    { id: "about", label: locale === "fa" ? "درباره اطلس" : "About", items: [
      { href: "about", label: t("nav_about") },
      { href: "contribute", label: locale === "fa" ? "مشارکت و گزارش خطا" : "Contribute & report" },
      { href: "trust", label: locale === "fa" ? "اعتماد و حریم خصوصی" : "Trust & privacy" },
      { href: "ops", label: locale === "fa" ? "وضعیت و عملیات اطلس" : "Atlas operations" },
    ] },
  ];

  const isActive = (href: string) => path.startsWith(`/${locale}/${href}`) ||
    (href === "explore" && (path.includes("/disease/") || path.includes("/country/")));
  const activeGroup = groups.find((g) => g.items.some((item) => isActive(item.href)));

  return (
    <header className="site-header">
      <div className="shell header-inner">
        <div className="header-top">
          <Link href={`/${locale}`} className="wordmark" aria-label={locale === "fa" ? "صفحه اصلی اطلس سلامت جهانی" : "Global Health Atlas home"}>
            <span className="wordmark-mark" aria-hidden="true">+</span>
            <span>{t("appName")}</span>
          </Link>
          <SearchBox />
          <div className="header-actions">
            <button type="button" className="kbd-btn" onClick={() => window.dispatchEvent(new Event("open-palette"))} aria-label={locale === "fa" ? "جستجوی سریع" : "Quick search"}>
              <span aria-hidden="true">⌘</span><span>K</span>
            </button>
            <ThemeToggle />
            <Link href={switched} className="lang" hrefLang={other} lang={other}>{t("switch_lang")}</Link>
          </div>
        </div>
        <nav
          className="primary-nav"
          aria-label={locale === "fa" ? "ناوبری اصلی" : "Primary navigation"}
          onPointerLeave={(event) => {
            if (event.pointerType === "mouse") setOpenGroup(null);
          }}
        >
          <div className="nav-triggers">
            {groups.map((group) => {
              const active = activeGroup?.id === group.id;
              const expanded = openGroup === group.id;
              return (
                <button
                  type="button"
                  className={active ? "nav-trigger is-active" : "nav-trigger"}
                  key={group.id}
                  aria-haspopup="true"
                  aria-expanded={expanded}
                  aria-controls="primary-nav-panel"
                  onPointerEnter={(event) => {
                    if (event.pointerType === "mouse") setOpenGroup(group.id);
                  }}
                  onClick={() => setOpenGroup((current) => current === group.id ? null : group.id)}
                >
                  {group.label}<span className="nav-chevron" aria-hidden="true">⌄</span>
                </button>
              );
            })}
          </div>
          {openGroup && (
            <div className="nav-panel nav-mega-panel" id="primary-nav-panel" role="menu" aria-label={groups.find((g) => g.id === openGroup)?.label}>
              {groups.find((g) => g.id === openGroup)?.items.map((item) => (
                <Link
                  key={item.href}
                  role="menuitem"
                  href={`/${locale}/${item.href}`}
                  onClick={() => setOpenGroup(null)}
                  aria-current={isActive(item.href) ? "page" : undefined}
                  className={isActive(item.href) ? "nav-link is-current" : "nav-link"}
                >
                  {item.label}
                </Link>
              ))}
            </div>
          )}
        </nav>
      </div>
    </header>
  );
}
