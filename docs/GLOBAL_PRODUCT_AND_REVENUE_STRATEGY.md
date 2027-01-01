# Global Health Atlas — Global Product & Sustainable Revenue Strategy

**Status:** Proposed product strategy (not a pricing commitment)  
**Audience:** Global public-health professionals, researchers, institutions and responsible commercial partners  
**Product principle:** Public value first; paid value through workflow, depth, reliability and institutional service.

## 1. Product positioning

Global Health Atlas (GHA) is a global health intelligence and surveillance workspace. It combines transparent public-source data, provenance, data-quality signals, historical context and explainable analysis so users can understand what is known, what is uncertain and where reporting gaps remain.

GHA is **not** a clinical decision-support system, a diagnostic product, a substitute for official public-health guidance, or a guarantee that reported data represent true incidence.

### Core promise

- Discover public-health signals across countries and time.
- Inspect source provenance, freshness, coverage and exclusions.
- Compare trends without hiding missingness or uncertainty.
- Reuse transparent datasets and reproducible exports.
- Move from public exploration to institutional workflows without changing the evidence standard.

## 2. Global audiences and jobs-to-be-done

| Segment | Primary job | Valuable capabilities | Likely buying motion |
|---|---|---|---|
| Public and journalists | Understand a signal and cite its origin | Public dashboards, plain-language methodology, shareable charts | Free / sponsored access |
| Students and independent researchers | Explore and reproduce analyses | Saved views, CSV exports, citations, notebooks and methods | Free / academic |
| Universities and research groups | Collaborate and produce repeatable research | Team workspaces, versioned snapshots, bulk exports, project reports | Department / annual |
| NGOs and humanitarian teams | Monitor regions and brief decision-makers | Regional watchlists, scheduled briefs, source-quality alerts | Grant-funded / annual |
| Public-health agencies | Review surveillance signals and data gaps | Auditable reports, role-based access, private workspaces, service commitments | Institutional procurement |
| Responsible industry users | Understand aggregate market and epidemiological context | Licensed aggregate indicators, API access, custom analysis | Contract / enterprise |

No segment should receive a misleadingly stronger evidence claim than another. Paid access must not change the underlying data-quality thresholds or suppress material uncertainty.

## 3. Product packaging hypothesis

Pricing is deliberately **not fixed** until user interviews, cost measurement, legal review and willingness-to-pay tests are completed.

### Open — free, public-interest foundation
- Public dashboards and country/disease exploration.
- Source citations, methodology, coverage and freshness labels.
- Basic charts and limited, fair-use exports.
- Public data snapshots and transparent limitations.
- No account required for core public browsing where technically practical.

### Research — individual or small research group
- Saved analyses and reusable workspaces.
- Larger export allowances and reproducible report generation.
- Citation-ready source manifests and versioned snapshots.
- Advanced filters and comparison workflows.
- Academic discounts or sponsored seats may be tested.

### Team — NGOs, labs and university departments
- Shared workspaces, watchlists and scheduled reports.
- Team permissions and audit history.
- Higher API/export allowances with transparent rate limits.
- Collaborative annotations and reusable briefing templates.

### Enterprise / Institutional — agencies and larger organizations
- Contracted API capacity and service-level objectives.
- Private or organization-scoped workspaces.
- SSO / advanced access controls when justified.
- Custom data integrations only after licensing and source validation.
- Procurement-ready security, privacy, methodology and continuity documentation.
- Optional onboarding, training and support.

### Services — optional, clearly separated
- Custom public-data analysis and research briefs.
- Training for epidemiology/data teams.
- Integration and implementation support.
- Sponsored research or grant-funded public-interest work.

Services must be scoped and priced separately from software access so recurring product revenue can be measured independently.

## 4. Revenue model and sequencing

1. **Earn trust:** ship a genuinely useful free public product with clear source attribution and uncertainty.
2. **Validate demand:** interview researchers, NGOs, universities and agencies; test prototype workflows before building billing.
3. **Pilot paid workflows:** begin with research exports, scheduled briefs and small team workspaces.
4. **Institutional contracts:** offer API capacity, collaboration, auditability and support once reliability and security evidence exist.
5. **Expand carefully:** add custom integrations and enterprise features only when a real buyer funds the ongoing maintenance burden.

Potential revenue streams:
- Individual / academic subscriptions.
- Team and institutional annual licenses.
- Metered API plans with predictable quotas.
- Custom analysis, training and integration services.
- Grants, sponsorships and public-interest partnerships.

Do not depend on advertising, sale of personal data, or opaque data brokerage as the core business model.

## 5. Pricing research — hypotheses, not published prices

Test value metrics rather than choosing arbitrary prices:
- Active seats for collaboration.
- Number of saved workspaces or scheduled briefs.
- API requests / data volume with clear caps.
- Export volume and compute-intensive report generation.
- Support tier and contracted service objectives.

Run structured interviews and small landing-page experiments. Record segment, problem severity, current workaround, budget owner, procurement cycle, must-have security requirements and willingness to pay. Avoid collecting sensitive personal or health information during discovery.

Any price must account for payment processing, taxes, support, infrastructure, data licensing and regional purchasing power. Offer transparent annual and monthly options only after unit economics are understood. Do not promise a global price until payment availability and tax treatment are verified by market.

## 6. Global distribution and accessibility

- English is the initial international product language; preserve Persian as a complete supported language, not a fallback translation.
- Design all new interface strings, emails, reports, docs and error states for localization.
- Use UTC internally for event timestamps and display local time explicitly where relevant.
- Use ISO country codes and stable, documented disease / indicator identifiers.
- Support mobile-responsive layouts, keyboard navigation, readable contrast and accessible chart alternatives.
- Publish methodology, source registry, release notes and limitations in public documentation.
- Build SEO around useful public country, disease, indicator and methodology pages; avoid thin programmatic pages.
- Create a public demo using clearly labelled synthetic fixtures where live data are not appropriate.

## 7. Trust, licensing, privacy and responsible use

- Respect each provider's terms, attribution requirements, redistribution limits and rate limits.
- Track a source-level license/terms review status; do not label a source "open" without evidence.
- Prefer aggregate public data. Do not sell, expose or infer individual-level health data.
- Minimize account data; define retention, deletion and access controls before collecting user data.
- Keep security, privacy and compliance claims evidence-based and jurisdiction-specific.
- Preserve source provenance, transformation history, versioned snapshots and export manifests.
- Show missingness, coverage, freshness, synthetic-data flags and exclusions wherever they affect interpretation.
- Never market an operational data-quality score as clinical validation, outbreak confirmation or calibrated predictive accuracy.
- Avoid medical advice and automated public alerts that could be mistaken for official instructions.

## 8. Cost-aware technical architecture

The product must grow without requiring premature infrastructure upgrades.

- Keep public browsing and static documentation cacheable.
- Prefer precomputed, versioned public snapshots for high-traffic read paths.
- Separate public read workloads from ingestion and administrative operations.
- Add API quotas, request budgets, caching and abuse protection before offering paid API tiers.
- Use local fixtures, SQLite and disposable CI services for tests; do not use production Neon for routine tests.
- Track database connection count, query volume, storage, egress and cache hit rate before increasing workload.
- Establish budget alerts and a hard review gate before any paid upgrade or material infrastructure expansion.
- Do not introduce paid vendors or external services without explicit project approval.

A paid tier is viable only if its incremental support and infrastructure cost is lower than its contribution margin. Free-tier limits must be monitored and communicated honestly; never promise unlimited service.

## 9. Metrics that matter

### Public value
- Weekly active public users by geography (privacy-preserving aggregate).
- Country / disease coverage explored.
- Public report and dataset reuse.
- Citation and institutional references where observable.

### Product adoption
- Activation: first saved view, export or shared report.
- Repeat use by segment.
- Workspace collaboration and report completion.
- Conversion from qualified institutional trial to paid contract.

### Revenue health
- Monthly recurring revenue and annual recurring revenue.
- Paid conversion by segment and cohort.
- Gross margin after infrastructure, support and data costs.
- Renewal, churn, expansion and sales-cycle duration.
- Revenue concentration and grant / sponsorship share.

### Trust and reliability
- Source freshness and coverage.
- Feed contract failures and time to recovery.
- Provenance completeness and reproducibility.
- API availability, latency and error rate.
- User-reported corrections and resolution time.

Do not optimize growth metrics at the expense of data quality, privacy or public-interest access.

## 10. 90-day execution roadmap

### Days 0–30: foundation and discovery
- Publish product positioning, audience pages and transparent methodology.
- Inventory provider terms, attribution and redistribution constraints.
- Instrument privacy-preserving product events only after consent and retention review.
- Interview at least 5–8 representatives across research, NGO and institutional segments.
- Create a public demo and a short institutional one-pager.
- Measure current hosting, database and CI costs before adding workload.

### Days 31–60: pilot workflows
- Build saved views and reproducible report exports.
- Add scheduled briefing prototype with clear source timestamps and limitations.
- Add team workspace permissions only after threat-model and privacy review.
- Recruit 2–3 design partners; no production health-data uploads.
- Test willingness to pay with concrete workflow prototypes, not hypothetical feature lists.

### Days 61–90: validate commercial fit
- Run a limited paid pilot only after terms, billing, support and refund process are reviewed.
- Validate API quota and cost model with synthetic load tests.
- Publish service scope, support boundaries and data-source policy.
- Review conversion, usage, gross margin and trust metrics.
- Decide whether to expand, revise or stop each paid feature based on evidence.

## 11. Explicit non-goals and approval gates

This strategy does not authorize:
- Merging existing draft pull requests.
- Production deployment or database migration.
- Connecting new paid vendors or upgrading Neon / Vercel plans.
- Activating payments, subscriptions or paid API access.
- Collecting personal health data.
- Changing secrets, billing settings or production infrastructure.

Each requires a separate technical, legal, cost and user-approval review.

## 12. Decision record

The working strategic direction is **freemium public-interest infrastructure with research, team, API and institutional revenue layers**, complemented by optional services and grants. This remains a hypothesis until validated with actual target users and measured unit economics.
