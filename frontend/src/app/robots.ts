import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  return { rules: [{ userAgent: "*", allow: "/", disallow: ["/api/"] }], sitemap: "https://global-health-nu.vercel.app/sitemap.xml", host: "https://global-health-nu.vercel.app" };
}
