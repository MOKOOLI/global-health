import type { MetadataRoute } from "next";

const BASE = "https://global-health-nu.vercel.app";
const routes = ["", "explore", "surveillance", "compare", "viz", "learn", "tools", "data", "about", "resources", "trust", "ask"] as const;

export default function sitemap(): MetadataRoute.Sitemap {
  const now = new Date();
  return routes.flatMap((route) => {
    const fa = `${BASE}/fa${route ? `/${route}` : ""}`;
    const en = `${BASE}/en${route ? `/${route}` : ""}`;
    const priority = route === "" ? 1 : ["explore", "surveillance", "compare", "tools", "data"].includes(route) ? 0.85 : 0.65;
    return [
      { url: fa, lastModified: now, changeFrequency: "weekly" as const, priority, alternates: { languages: { fa, en, "x-default": en } } },
      { url: en, lastModified: now, changeFrequency: "weekly" as const, priority, alternates: { languages: { fa, en, "x-default": en } } },
    ];
  });
}
