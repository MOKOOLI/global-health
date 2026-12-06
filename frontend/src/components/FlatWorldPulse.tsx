"use client";

import { useEffect, useState } from "react";
import { geoNaturalEarth1, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import { useLocale } from "@/lib/i18n";

const WIDTH = 960;
const HEIGHT = 500;
const COLORS = ["#123f50", "#176a70", "#269b91", "#72c9b0", "#b5e8c9"];

type CountryShape = { id: string; name: string; path: string };

export default function FlatWorldPulse() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [countries, setCountries] = useState<CountryShape[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    fetch("/countries-110m.json")
      .then((response) => {
        if (!response.ok) throw new Error("Map data unavailable");
        return response.json();
      })
      .then((topology) => {
        const collection = feature(topology, topology.objects.countries) as unknown as {
          features: { id?: string | number; properties?: { name?: string } }[];
        };
        const projection = geoNaturalEarth1().fitSize([WIDTH, HEIGHT], { type: "Sphere" });
        const path = geoPath(projection);
        const shapes = collection.features
          .filter((item) => String(item.id) !== "010")
          .map((item, index) => ({
            id: String(item.id ?? index),
            name: item.properties?.name ?? "Country",
            path: path(item as never) ?? "",
          }))
          .filter((item) => item.path.length > 0);
        if (active) setCountries(shapes);
      })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, []);

  return (
    <div className="flat-world-pulse" role="img" aria-label={fa ? "نقشه تخت جهان با تغییر تدریجی رنگ کشورها" : "Flat world map with gently cycling country colours"}>
      <div className="flat-world-topline">
        <span className="flat-world-live"><i />{fa ? "نمای جهانی" : "GLOBAL VIEW"}</span>
        <span>{fa ? "نقشه تعاملی اطلس" : "ATLAS MAP"}</span>
      </div>
      {failed ? (
        <div className="flat-world-fallback">{fa ? "بارگذاری نقشه ممکن نشد" : "World map could not be loaded"}</div>
      ) : countries.length === 0 ? (
        <div className="flat-world-fallback">{fa ? "در حال بارگذاری نقشه…" : "Loading world map…"}</div>
      ) : (
        <svg className="flat-world-svg" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} aria-hidden="true">
          <defs>
            <radialGradient id="world-map-glow">
              <stop offset="0%" stopColor="#2aa99c" stopOpacity=".18" />
              <stop offset="100%" stopColor="#2aa99c" stopOpacity="0" />
            </radialGradient>
          </defs>
          <ellipse cx="480" cy="250" rx="455" ry="220" fill="url(#world-map-glow)" />
          {countries.map((country, index) => (
            <path
              key={country.id}
              d={country.path}
              className="flat-world-country"
              style={{
                "--country-delay": `${-((index * 0.071) % 10)}s`,
                "--country-tone": COLORS[index % COLORS.length],
              } as React.CSSProperties}
            >
              <title>{country.name}</title>
            </path>
          ))}
        </svg>
      )}
      <div className="flat-world-caption">
        <span>{fa ? "نمایش بصری پویا" : "DYNAMIC VISUAL"}</span>
        <span>{fa ? "رنگ‌ها تزئینی‌اند؛ شاخص شیوع یا خطر نیستند" : "Colours are illustrative, not incidence or risk data"}</span>
      </div>
    </div>
  );
}
