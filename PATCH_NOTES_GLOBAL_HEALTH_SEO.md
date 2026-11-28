# Global Health Atlas — SEO & discoverability patch

## Changes
- Localized page metadata (FA/EN): title, description, canonical, language alternates, keywords, Open Graph and Twitter card metadata.
- Added `src/app/sitemap.ts` to publish the static locale/page sitemap with language alternates.
- Added `src/app/robots.ts`, allowing public pages and disallowing `/api/` crawling.
- Added localized, visible homepage FAQ content for search visitors and product clarity.
- Preserved the previous homepage discovery cards and site functionality.

## Important
- The site base URL is currently set to `https://global-health-nu.vercel.app` in metadata, sitemap and robots. If you use a custom domain, replace this value in all three files before deployment.
- This sitemap includes the fixed public routes only. Dynamic country/disease pages are not added because the current project snapshot does not expose a dependable list of valid slugs for sitemap generation.
- Search engines may not display FAQ rich results; the visible FAQ is mainly for user clarity and semantic content.
- SEO changes do not guarantee ranking or indexing.
- No backend, datasets, surveillance calculations, thresholds or alerts were changed.

## Validation
- Typecheck was attempted but blocked by incomplete/missing TypeScript type definitions in the extracted `node_modules` environment (including React, Node and D3 types). The code was not certified by a successful build in this environment.
