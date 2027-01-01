# Global Health Atlas — Research/Data Intelligence Update

- Added `/api/coverage`: indicator-level country coverage, year span, observation totals, data-class counts and descriptive coverage index. The score is explicitly not a scientific quality score.
- Added `/fa/coverage` and `/en/coverage` pages.
- Added `/api/research/export.csv` for filtered CSV export by indicator codes, optional ISO3 list, year bounds, sex and age group. CSV includes source and licence metadata and synthetic flags.
- Added bilingual research workspace `/fa/research-workspace` and `/en/research-workspace`.
- Navigation and sitemap include both new pages.
- Existing dataset/source methodology, export and citation mechanisms remain in place; this patch does not claim source validation or build success.


## Signal Intelligence — provenance and coverage gates

- Weekly surveillance rows now expose a transparent signal-quality assessment: source synthetic status, observed weeks, trailing-window coverage, eligibility, and a reason code.
- Synthetic/demo sources remain visible for testing and exploration but are excluded from cross-country signal aggregation and the urgent-country shortlist.
- Real feeds require at least 8 observed weeks and 70% coverage in the available trailing 26-week window before contributing to global patterns.
- Missing weeks are not imputed. Quality eligibility is separate from epidemiological phase, freshness, and official outbreak declarations.
- This is a screening gate, not a probability that an outbreak is real; human and source-level verification remain required.
