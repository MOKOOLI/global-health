# Global Health Atlas next roadmap update

- Bilingual `/[locale]/api-guide` overview of public API catalogue/search, indicator CSV exports and datapackage metadata, limitations and responsible reuse.
- Added API guide to header navigation and sitemap.
- Sitemap fetches diseases with indicators and country catalogue from configured backend (`API_URL`/`BACKEND_URL`), while keeping curated fallback when backend is unreachable.
- Verification: ZIP integrity checked; TypeScript typecheck attempted but the local node_modules/type definitions are incomplete in this environment (missing React, Node, D3 and other type packages). Full build remains unverified.
