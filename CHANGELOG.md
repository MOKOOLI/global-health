# Changelog

## Unreleased
- Operations: provider-level surveillance source health endpoint and bilingual dashboard table for provenance, freshness, 26-week coverage, eligible/ineligible series, country/disease scope and consecutive gaps; documented as a quality screen, not epidemiological validation (`docs/SURVEILLANCE_SOURCE_HEALTH.md`).
- Surveillance quality audit: causal historical comparison of raw versus quality-gated global patterns, exclusion-reason totals, and country-week eligibility; coverage is measured from raw source observations before smoothing. The audit is explicitly a sensitivity analysis, not a false-positive or clinical-accuracy estimate. See `docs/SIGNAL_QUALITY_AUDIT.md` and `/api/surveillance/{slug}/quality-backtest`.
- Pulse tab (`/{locale}/viz`, default): weekly surveillance cards, latest WHO alerts, and a burden table with the latest year of every indicator (filter by text, group, measure, age; per-country view with rank among countries; CSV export; optional 5-minute auto-refresh). Every number carries a freshness class suited to its clock (weekly 14/45 days, alerts 7/30 days, annual 2/4 years); annual estimates are never labelled live. API: `/api/pulse`, `/api/pulse/country/{iso3}`.
- Live charts (`/{locale}/viz`): animated Gapminder-style bubbles (any two indicators, year playback, pinned trails), country similarity network (percentile-rank distance, k-nearest links, label-propagation groups; explicitly not transmission), and a zoomable story generated from the loaded data. API: `/api/viz/options`, `/api/viz/bubbles`, `/api/viz/similarity`.
- Frontend: automatic retry on 502/503/504 and network errors, plus a "server is waking up" notice (free Render/Neon hosts sleep when idle).
- WHO 2000 standard population weights verified against the published table (total 100.035, normalised); "from memory" warnings removed.
- Home page shows diseases that actually have data and the number of observations; empty disease pages link to diseases with data.
- Country clinical briefing (printable), command palette, dark mode, home signal strip, official-guidance links.
- Map disclaimer under every map; ranking caveat; reviewer self-assessment (docs/REVIEW_FOR_HEALTH_AUTHORITIES.md).
- Age-standardised rate calculator, dataset versioning/datapackage/snapshot, Atom/JSON signal feeds, annual CSV loader, Redis rate limiting, PWA/lite mode/print styles, trust pages.
- ETL: observations inserted in 500-row chunks, committed per chunk; Postgres TCP keepalives (fixes "server closed the connection" on remote DBs).
- ETL: WHO loader downloads first, then writes with automatic reconnect-and-retry if the database dropped the connection.
- WHO: +11 verified indicators (diabetes 18+, hypertension, suicide, maternal and neonatal mortality, road deaths, breast/colorectal/liver/oesophageal cancer death rates, polio); DTP3 code fixed (WHS4_100); units per 100,000 / 1,000 live births.
- Performance: question parsing 217 ms → 2.5 ms; cached early-warning board.
- 126 diseases in the catalogue.
- Coverage line (countries and share of world population) and SVG map export with embedded caption.
- Hepatitis B/C prevalence dropped: WHO publishes only regional (not country) estimates for them.

## SEO and discoverability pass (2026-11-28)
- Localized metadata for Persian and English pages, with descriptive titles, descriptions, keyword hints, canonical URLs and language alternates.
- Open Graph and Twitter summary metadata.
- Added sitemap.xml and robots.txt route generators; API routes are disallowed from crawling.
- Added a visible localized FAQ section to the homepage to answer core product and data-source questions in page content.
- No data pipeline, surveillance algorithm, thresholds or source datasets were modified.
\n\n## Public-benefit expansion\n- Student hub/data literacy, contribution pathways, SEO metadata for disease and country profiles, curated sitemap entries, navigation and homepage access links.\n
## Next roadmap update — Open API guide and catalogue-driven sitemap
- Added bilingual API guide with public catalogue/search endpoints, CSV export, datapackage metadata and responsible-use guidance.
- Added API guide to navigation and sitemap.
- Sitemap now attempts to expand disease pages from the backend disease catalogue filtered to entries with indicators, and countries from backend catalogue; it falls back to conservative curated lists if unavailable during build.

## Research and data transparency layer
- Added data coverage endpoint and bilingual coverage matrix page with a clearly labelled descriptive index.
- Added filtered research workspace exports for selected indicators, countries, years, sex and age group.
- Research CSVs include source, licence, data-class and uncertainty fields where present.


## Data-quality screening and transparency layer
- Added `/api/data-quality` automated screening summary endpoint.
- Added bilingual-facing data quality report page (`/[locale]/data-quality`).
- Added CSV screening utility `backend/scripts/validate_dataset.py` for duplicate keys, missing source fields, numeric values and broad year checks.
- Screening is explicitly not a scientific validation or clinical-use certification.


## Next Atlas Suite (2026-11-28)
- Added bilingual Research Studio, Gap Observatory, export builder, evidence catalogue tracker, trend table explorer, Academy mini-lesson, and collaboration route.
- Navigation and sitemap expanded.
- Features use existing API data; trend display is descriptive and not outbreak detection.

## Public Benefit Integrity Layer (2026-11-28)
- Added analysis configuration/citation sharing (no claims of result persistence or complete reproducibility).
- Added contribution/review workflow routed through GitHub, with privacy warning and no patient data.
- Added conceptual navigation explorer, explicitly not a causal/knowledge inference graph.
- Updated homepage pathways, navigation and sitemap.
