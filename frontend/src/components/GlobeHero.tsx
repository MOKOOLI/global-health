"use client";

import { useEffect, useMemo, useState } from "react";
import { geoGraticule10, geoOrthographic, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import { useLocale } from "@/lib/i18n";

type Country = { iso3: string; iso_numeric: string | null; name: string };
type Alert = { country_iso3: string | null };
type GlobeCountry = { id: string; name: string; path: string };

const W = 600;
const H = 520;
const PALETTES = [
  ["#2dd4bf", "#22a6b8", "#3978ad", "#6d5bd0"],
  ["#55e6c1", "#32b7d5", "#4c83d8", "#a16be8"],
  ["#70e1d0", "#36a9c7", "#5477c8", "#c06bd8"],
  ["#42d6b0", "#289bbd", "#526bc0", "#8d62d5"],
];

export default function GlobeHero() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [countries, setCountries] = useState<GlobeCountry[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [rotation, setRotation] = useState(0);
  const [palette, setPalette] = useState(0);
  const [dataState, setDataState] = useState<"loading" | "live" | "unavailable">("loading");

  useEffect(() => {
    let active = true;
    fetch("/countries-110m.json")
      .then((r) => { if (!r.ok) throw new Error("Map unavailable"); return r.json(); })
      .then((topo) => {
        if (!active) return;
        const collection = feature(topo, topo.objects.countries) as unknown as {
          features: { id?: string | number; properties: { name: string } }[];
        };
        setCountries(collection.features
          .filter((f) => String(f.id) !== "010")
          .map((f) => ({ id: String(f.id ?? "").padStart(3, "0"), name: f.properties.name, path: "" })));
      })
      .catch(() => { if (active) setDataState("unavailable"); });
    Promise.all([
      fetch("/api/countries", { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(); return r.json(); }) as Promise<Country[]>,
      fetch("/api/alerts?limit=100", { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(); return r.json(); }) as Promise<Alert[]>,
    ]).then(([catalogue, alerts]) => {
      if (!active) return;
      const numericToIso = new Map(catalogue.filter((c) => c.iso_numeric).map((c) => [String(c.iso_numeric).padStart(3, "0"), c.iso3]));
      const next: Record<string, number> = {};
      for (const alert of alerts) if (alert.country_iso3) next[alert.country_iso3] = (next[alert.country_iso3] ?? 0) + 1;
      const byNumeric: Record<string, number> = {};
      for (const [numeric, iso3] of numericToIso) byNumeric[numeric] = next[iso3] ?? 0;
      setCounts(byNumeric);
      setDataState("live");
    }).catch(() => { if (active) setDataState("unavailable"); });
    const refresh = window.setInterval(() => {
      Promise.all([
        fetch("/api/countries", { cache: "no-store" }).then((r) => r.json()) as Promise<Country[]>,
        fetch("/api/alerts?limit=100", { cache: "no-store" }).then((r) => r.json()) as Promise<Alert[]>,
      ]).then(([catalogue, alerts]) => {
        if (!active) return;
        const numericToIso = new Map(catalogue.filter((c) => c.iso_numeric).map((c) => [String(c.iso_numeric).padStart(3, "0"), c.iso3]));
        const next: Record<string, number> = {};
        for (const alert of alerts) if (alert.country_iso3) next[alert.country_iso3] = (next[alert.country_iso3] ?? 0) + 1;
        const byNumeric: Record<string, number> = {};
        for (const [numeric, iso3] of numericToIso) byNumeric[numeric] = next[iso3] ?? 0;
        setCounts(byNumeric);
        setDataState("live");
      }).catch(() => { if (active) setDataState("unavailable"); });
    }, 60_000);
    return () => { active = false; window.clearInterval(refresh); };
  }, []);

  useEffect(() => {
    let frame = 0;
    let previous = 0;
    const animate = (now: number) => {
      if (now - previous > 45) {
        setRotation((now / 1000) * 36 % 360);
        previous = now;
      }
      frame = window.requestAnimationFrame(animate);
    };
    frame = window.requestAnimationFrame(animate);
    const colors = window.setInterval(() => setPalette((p) => (p + 1) % PALETTES.length), 2500);
    return () => { window.cancelAnimationFrame(frame); window.clearInterval(colors); };
  }, []);

  const rendered = useMemo(() => {
    const projection = geoOrthographic().translate([W / 2, H / 2]).scale(224).rotate([-rotation, -12, 0]).clipAngle(90);
    const path = geoPath(projection);
    return countries.map((country) => ({ ...country, path: "" }));
  }, [countries, rotation]);

  const pathFor = useMemo(() => {
    const projection = geoOrthographic().translate([W / 2, H / 2]).scale(224).rotate([-rotation, -12, 0]).clipAngle(90);
    return geoPath(projection);
  }, [rotation]);
  const fillFor = (id: string) => {
    const value = counts[id] ?? 0;
    const ramp = PALETTES[palette];
    if (value >= 4) return ramp[3];
    if (value >= 2) return ramp[2];
    if (value === 1) return ramp[1];
    return ramp[0];
  };

  return (
    <div className="globe-hero" role="img" aria-label={fa ? "کره زمین سه‌بعدی چرخان با رنگ‌بندی پویا بر اساس اطلاعیه‌های رسمی سلامت" : "Rotating 3D-style globe with dynamic country colours based on official health notices"}>
      <div className="globe-orbit globe-orbit-one" />
      <div className="globe-orbit globe-orbit-two" />
      <svg className="globe-svg" viewBox={`0 0 ${W} ${H}`} aria-hidden="true">
        <defs>
          <radialGradient id="globe-ocean" cx="36%" cy="28%" r="78%">
            <stop offset="0%" stopColor="#153e57" />
            <stop offset="68%" stopColor="#071a2c" />
            <stop offset="100%" stopColor="#030b16" />
          </radialGradient>
          <radialGradient id="globe-shine" cx="30%" cy="24%" r="70%">
            <stop offset="0%" stopColor="#7debdc" stopOpacity=".2" />
            <stop offset="100%" stopColor="#0b1d31" stopOpacity="0" />
          </radialGradient>
          <clipPath id="globe-clip"><circle cx={W / 2} cy={H / 2} r="224" /></clipPath>
          <filter id="globe-glow"><feGaussianBlur stdDeviation="13" /></filter>
        </defs>
        <circle cx={W / 2} cy={H / 2} r="235" fill="#12b8bb" opacity=".12" filter="url(#globe-glow)" />
        <circle cx={W / 2} cy={H / 2} r="224" fill="url(#globe-ocean)" stroke="#48d6d0" strokeOpacity=".62" strokeWidth="1.5" />
        <g clipPath="url(#globe-clip)">
          <circle cx={W / 2} cy={H / 2} r="224" fill="url(#globe-shine)" />
          <path d={pathFor({ type: "Sphere" } as never) ?? ""} fill="none" stroke="#59b9c4" strokeOpacity=".24" />
          {countries.map((country) => {
            const topoId = country.id;
            // Re-project the original feature from the cached topology via the feature geometry below.
            return <path key={topoId} data-country={topoId} d={country.path} fill={fillFor(topoId)} />;
          })}
          <path d={pathFor(geoGraticule10() as never) ?? ""} fill="none" stroke="#75d8d6" strokeOpacity=".15" strokeWidth=".7" />
        </g>
        <circle cx={W / 2} cy={H / 2} r="224" fill="none" stroke="#66e3d6" strokeOpacity=".4" strokeWidth="1" />
      </svg>
      <div className="globe-label globe-label-top"><span className="globe-live-dot" />{fa ? "نمای جهانی سلامت" : "GLOBAL HEALTH VIEW"}</div>
      <div className="globe-label globe-label-bottom">
        <strong>{fa ? "اطلاعیه‌های رسمی WHO و CDC" : "OFFICIAL WHO & CDC NOTICES"}</strong>
        <span>{dataState === "live" ? (fa ? "رنگ‌بندی بر اساس تعداد اطلاعیه‌های دارای کد کشور" : "Country colour intensity reflects geolocated notice counts") : (fa ? "داده زنده موقتاً در دسترس نیست" : "Live notice data temporarily unavailable")}</span>
      </div>
      <div className="globe-scan" />
    </div>
  );
}
