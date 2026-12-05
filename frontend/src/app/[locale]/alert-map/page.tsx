"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import WorldMap, { RAMP_BURDEN } from "@/components/WorldMap";
import type { MapRow } from "@/lib/types";

type AlertItem = {
  title: string;
  url: string;
  source: string;
  published_at: string | null;
  country_iso3: string | null;
  summary: string | null;
};
type CountryItem = { iso3: string; iso_numeric: string | null; name: string; region?: string | null };

export default function AlertMapPage() {
  const { locale, num } = useLocale();
  const fa = locale === "fa";
  const countries = useApi<CountryItem[]>("/countries", { lang: locale });
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [alertsLoading, setAlertsLoading] = useState(true);
  const [alertsError, setAlertsError] = useState<string | null>(null);
  const [checkedAt, setCheckedAt] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const response = await fetch("/api/alerts?limit=100", { cache: "no-store" });
        if (!response.ok) throw new Error(`Alert API returned ${response.status}`);
        const data = await response.json() as AlertItem[];
        if (!active) return;
        setAlerts(data);
        setAlertsError(null);
        setCheckedAt(new Date().toISOString());
      } catch (error) {
        if (active) setAlertsError(error instanceof Error ? error.message : "Alert feed unavailable");
      } finally {
        if (active) setAlertsLoading(false);
      }
    };
    void load();
    const timer = window.setInterval(() => void load(), 60_000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  const geo = useMemo(() => {
    const countryByCode = new Map((countries.data ?? []).map((c) => [c.iso3, c]));
    const counts = new Map<string, number>();
    for (const alert of alerts) {
      if (alert.country_iso3 && countryByCode.has(alert.country_iso3)) {
        counts.set(alert.country_iso3, (counts.get(alert.country_iso3) ?? 0) + 1);
      }
    }
    const rows: MapRow[] = [];
    for (const [iso3, count] of counts) {
      const country = countryByCode.get(iso3);
      if (!country?.iso_numeric) continue;
      rows.push({
        iso3,
        iso_numeric: country.iso_numeric,
        name: country.name,
        value: count,
        quality: "reported",
        region: country.region ?? null,
      });
    }
    return rows.sort((a, b) => b.value - a.value);
  }, [alerts.data, countries.data]);

  const locatedAlerts = useMemo(
    () => (alerts).filter((a) => !!a.country_iso3),
    [alerts.data],
  );
  const unlocatedAlerts = useMemo(
    () => (alerts).filter((a) => !a.country_iso3),
    [alerts.data],
  );
  const selectedCountry = countries.data?.find((c) => c.iso3 === selected);
  const selectedItems = useMemo(
    () => (alerts).filter((a) => a.country_iso3 === selected),
    [alerts.data, selected],
  );
  const max = Math.max(1, ...geo.map((r) => r.value));
  const breaks = [0, 1.5, 2.5, 3.5, 4.5, Math.max(5, max + 1)];
  const fmtDate = (value: string | null) => value
    ? new Intl.DateTimeFormat(fa ? "fa-IR" : "en-GB", { dateStyle: "medium", timeZone: "UTC" }).format(new Date(value))
    : (fa ? "تاریخ نامشخص" : "Date unavailable");
  const sourceLabel = (source: string) => source.toLowerCase().includes("cdc") ? "CDC HAN" : "WHO DON";

  return (
    <main className="shell page" style={{ maxWidth: 1240 }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 16, alignItems: "center", flexWrap: "wrap" }}>
        <div>
          <p className="eyebrow">GLOBAL HEALTH ATLAS · GEOSPATIAL ALERT INTELLIGENCE</p>
          <h1>{fa ? "نقشه جهانی هشدارهای سلامت" : "Global health alert map"}</h1>
          <p className="lead">{fa
            ? "پراکندگی جغرافیایی اطلاعیه‌های رسمی WHO و CDC بر اساس کشورهایی که در رکورد منبع کد جغرافیایی دارند."
            : "Geographic distribution of official WHO and CDC notices, mapped only where the source record includes a country code."}</p>
        </div>
        <Link href={`/${locale}/alerts`} className="button secondary">{fa ? "بازگشت به مرکز هشدارها" : "Back to alert center"} ↗</Link>
      </div>

      <section className="grid-cards" style={{ marginBlock: 20 }}>
        <article className="card"><p className="muted small">{fa ? "کل اطلاعیه‌ها" : "Total notices"}</p><strong style={{ fontSize: "2rem" }}>{num(alerts.data?.length ?? 0, 0)}</strong><span className="muted small">WHO DON · CDC HAN</span></article>
        <article className="card"><p className="muted small">{fa ? "دارای کد کشور" : "Country-linked notices"}</p><strong style={{ fontSize: "2rem" }}>{num(locatedAlerts.length, 0)}</strong><span className="muted small">{num(geo.length, 0)} {fa ? "کشور روی نقشه" : "countries on map"}</span></article>
        <article className="card"><p className="muted small">{fa ? "بدون مکان مشخص" : "No country assigned"}</p><strong style={{ fontSize: "2rem" }}>{num(unlocatedAlerts.length, 0)}</strong><span className="muted small">{fa ? "در فهرست جداگانه نگهداری می‌شوند" : "kept in a separate list"}</span></article>
      </section>

      {(alertsLoading || countries.loading) && <p className="muted" role="status">{fa ? "در حال دریافت هشدارها و کاتالوگ کشورها…" : "Loading alerts and country catalogue…"}</p>}
      {(alertsError || countries.error) && <p className="error" role="alert">{fa ? "دریافت داده نقشه ناموفق بود: " : "Could not load map data: "}{alertsError ?? countries.error}</p>}

      {!alertsLoading && !alertsError && countries.data && (
        <section className="card" style={{ padding: 16 }}>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "start" }}>
            <div>
              <h2 style={{ marginTop: 0 }}>{fa ? "نقشه پراکندگی اطلاعیه‌ها" : "Notice distribution"}</h2>
              <p className="muted small">{fa
                ? "رنگ تیره‌تر یعنی تعداد بیشتری اطلاعیه رسمی دارای کد کشور در داده فعلی؛ این نقشه شدت بیماری یا سطح خطر را نمایش نمی‌دهد."
                : "Darker shading means more official notices with a country code in the current feed; it does not represent disease incidence or risk level."}</p>
            </div>
            <span className="muted small">{fa ? "منابع: WHO DON و CDC HAN" : "Sources: WHO DON & CDC HAN"}{checkedAt ? ` · ${new Intl.DateTimeFormat(fa ? "fa-IR" : "en-GB", { hour: "2-digit", minute: "2-digit" }).format(new Date(checkedAt))}` : ""}</span>
          </div>
          {geo.length ? (
            <WorldMap
              rows={geo}
              breaks={breaks}
              ramp={RAMP_BURDEN}
              selected={selected}
              onSelect={setSelected}
              format={(v) => num(v, 0)}
              unitLabel={fa ? "اطلاعیه" : "notices"}
              noDataLabel={fa ? "بدون اطلاعیه مکان‌دار" : "No geolocated notice"}
              ariaLabel={fa ? "نقشه تعاملی اطلاعیه‌های رسمی بر اساس کشور" : "Interactive map of official notices by country"}
              loadingLabel={fa ? "در حال بارگذاری نقشه…" : "Loading map…"}
              unavailableLabel={fa ? "داده نقشه پایه در دسترس نیست." : "Base map data is unavailable."}
              retryLabel={fa ? "تلاش دوباره" : "Retry"}
            />
          ) : (
            <p className="muted">{fa ? "هنوز هیچ اطلاعیه‌ای با کد کشور قابل نمایش نیست." : "No country-linked notices are currently available to map."}</p>
          )}
          {selected && (
            <div style={{ borderTop: "1px solid var(--line)", paddingTop: 16, marginTop: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
                <div><p className="eyebrow">{fa ? "کشور انتخاب‌شده" : "SELECTED COUNTRY"}</p><h3 style={{ margin: 0 }}>{selectedCountry?.name ?? selected}</h3></div>
                <button type="button" className="ops-inline-button" onClick={() => setSelected(null)}>{fa ? "پاک کردن انتخاب" : "Clear selection"}</button>
              </div>
              <div className="alerts-list" style={{ marginTop: 12 }}>
                {selectedItems.map((a) => (
                  <article className="alerts-item" key={a.url}>
                    <div className="alerts-item-rail"><span className={sourceLabel(a.source).startsWith("CDC") ? "cdc" : "who"}>{sourceLabel(a.source).startsWith("CDC") ? "CDC" : "WHO"}</span></div>
                    <div className="alerts-item-body">
                      <div className="alerts-item-meta"><span>{sourceLabel(a.source)}</span><time>{fmtDate(a.published_at)}</time></div>
                      <h3>{a.title}</h3>
                      {a.summary && <p>{a.summary}</p>}
                      <a href={a.url} target="_blank" rel="noopener noreferrer">{fa ? "مشاهده منبع رسمی" : "Open official source"} ↗</a>
                    </div>
                  </article>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      <section className="card" style={{ marginTop: 18 }}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
          <div><h2 style={{ margin: 0 }}>{fa ? "اطلاعیه‌های بدون مکان مشخص" : "Notices without a country assignment"}</h2><p className="muted small">{fa
            ? "این اطلاعیه‌ها از نقشه حذف نشده‌اند؛ چون منبع اولیه کشور مشخصی را به رکورد نسبت نداده است."
            : "These notices are not discarded; the primary source record does not assign them to a single country."}</p></div>
          <span className="muted small">{num(unlocatedAlerts.length, 0)} {fa ? "اطلاعیه" : "notices"}</span>
        </div>
        <div className="alerts-list" style={{ marginTop: 10 }}>
          {unlocatedAlerts.map((a) => (
            <article className="alerts-item" key={a.url}>
              <div className="alerts-item-rail"><span className={sourceLabel(a.source).startsWith("CDC") ? "cdc" : "who"}>{sourceLabel(a.source).startsWith("CDC") ? "CDC" : "WHO"}</span></div>
              <div className="alerts-item-body">
                <div className="alerts-item-meta"><span>{sourceLabel(a.source)}</span><time>{fmtDate(a.published_at)}</time></div>
                <h3>{a.title}</h3>
                <a href={a.url} target="_blank" rel="noopener noreferrer">{fa ? "مشاهده منبع رسمی" : "Open official source"} ↗</a>
              </div>
            </article>
          ))}
        </div>
      </section>
      <p className="student-disclaimer">{fa
        ? "مکان فقط از کد کشور موجود در رکورد منبع استخراج می‌شود. برای اطلاعیه‌های چندکشوری یا جهانی، کشور یا مختصات به‌صورت حدسی ساخته نمی‌شود. تعداد اطلاعیه‌ها معیار بروز بیماری یا سطح خطر نیست."
        : "Location is derived only from the country code present in the source record. No country or coordinates are guessed for multi-country or global notices. Notice counts are not a measure of disease incidence or risk."}</p>
    </main>
  );
}
