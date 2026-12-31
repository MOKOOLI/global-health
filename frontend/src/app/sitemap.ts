import type { MetadataRoute } from "next";

const BASE = "https://global-health-nu.vercel.app";
const routes = [
  "", "explore", "surveillance", "alerts", "compare", "regional-heatmap", "viz", "learn", "student-hub",
  "tools", "about", "resources", "trust", "ask", "contribute", "api-guide", "methodology",
  "coverage", "data-dictionary", "provenance", "research-report", "research-workspace", "data-quality", "research-studio",
  "data-gap-observatory", "research-export-builder", "evidence-tracker", "research-intelligence",
  "trend-explorer", "academy", "collaboration", "reproducibility",
  "review-workflow", "concept-explorer", "preparedness"
] as const;

const diseaseFallback = [
  "tuberculosis", "hiv-aids", "malaria", "cholera", "covid-19", "measles",
  "dengue", "mpox", "influenza", "diabetes", "stroke", "hypertension",
  "breast-cancer", "lung-cancer", "copd", "asthma", "hepatitis-b",
  "hepatitis-c", "rabies", "typhoid-fever"
];
const countryFallback = [
  "USA", "GBR", "FRA", "DEU", "IRN", "JPN", "BRA", "IND", "CHN", "CAN",
  "AUS", "TUR", "PAK", "KEN", "NGA", "ZAF", "EGY", "ITA", "ESP", "MEX",
  "IDN", "KOR", "RUS", "ARG", "CHE", "SWE", "NOR", "ETH", "GHA", "BGD"
];

function localized(path: string, priority: number): MetadataRoute.Sitemap {
  return (["fa", "en"] as const).map((lang) => ({
    url: `${BASE}/${lang}${path}`,
    priority,
    changeFrequency: "monthly" as const,
    alternates: {
      languages: {
        fa: `${BASE}/fa${path}`,
        en: `${BASE}/en${path}`,
        "x-default": `${BASE}/en${path}`
      }
    }
  }));
}

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const apiBase = process.env.API_URL || process.env.BACKEND_URL || "https://global-health-api.onrender.com";
  let diseases = diseaseFallback;
  let countries = countryFallback;

  try {
    const [diseaseResponse, countryResponse] = await Promise.all([
      fetch(`${apiBase}/api/diseases?only_with_data=true&lang=en`, { next: { revalidate: 21600 }, signal: AbortSignal.timeout(7000) }),
      fetch(`${apiBase}/api/countries?lang=en`, { next: { revalidate: 21600 }, signal: AbortSignal.timeout(7000) })
    ]);

    if (diseaseResponse.ok) {
      const rows: unknown = await diseaseResponse.json();
      if (Array.isArray(rows)) {
        const slugs = rows.map((row: any) => String(row?.slug || "")).filter((slug: string) => /^[a-z0-9-]+$/.test(slug));
        if (slugs.length) diseases = [...new Set(slugs)];
      }
    }
    if (countryResponse.ok) {
      const rows: unknown = await countryResponse.json();
      if (Array.isArray(rows)) {
        const codes = rows.map((row: any) => String(row?.iso3 || "").toUpperCase()).filter((code: string) => /^[A-Z]{3}$/.test(code));
        if (codes.length) countries = [...new Set(codes)];
      }
    }
  } catch {
    // Keep the curated, conservative fallback when the API is temporarily unavailable.
  }

  const staticPages = routes.flatMap((route) =>
    localized(route ? `/${route}` : "", route === "" ? 1 : ["explore", "surveillance", "alerts", "compare", "tools", "coverage"].includes(route) ? 0.85 : 0.7)
  );
  const diseasePages = diseases.flatMap((slug) => localized(`/disease/${slug}`, 0.65));
  const countryPages = countries.flatMap((code) => localized(`/country/${code}`, 0.6));
  return [...staticPages, ...diseasePages, ...countryPages];
}
