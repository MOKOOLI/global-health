# Global Health Atlas – comprehensive public-benefit update

## Added
- Student Hub / data literacy page in Persian and English (definitions and interpretation guidance).
- Contribution page: data/site issue reports, indicator proposals, accessibility/translation and scientific review links via GitHub Issues.
- Server-side metadata wrappers for disease and country profile routes (client rendering remains for existing data/API UI).
- Sitemap expanded with hub, contribution, curated disease routes and curated country profile routes.
- Header navigation and homepage pathways for Student Hub and Contribute.
- CSS for new learning and contribution cards.

## Safety and integrity
- No fabricated disease data or country data generated.
- Contribution forms are not represented as backend submissions; links open GitHub Issues.
- Disease/country SEO pages retain the current data-driven frontend. Metadata is descriptive only; dynamic data is still loaded from the existing API.
- Sitemap lists curated routes; review/expand country and disease slugs as coverage becomes verified.

## Validate before deploy
- Run `npm install` then `npm run typecheck` and `npm run build` in frontend.
- Review URLs in sitemap and ensure each listed route resolves.
- Confirm GitHub issue template URL; if no issue template exists, generic Issues link is used.
