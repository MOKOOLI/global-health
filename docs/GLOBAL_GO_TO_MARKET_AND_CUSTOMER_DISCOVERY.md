# Global Health Atlas — Go-to-Market, Customer Discovery & Commercial Readiness

**Status:** Execution playbook; hypotheses require validation  
**Depends on:** docs/GLOBAL_PRODUCT_AND_REVENUE_STRATEGY.md  
**Audience:** Product, research, partnerships and institutional sales  
**Scope:** Global market; English-first acquisition with full Persian support

---

## 1. Executive decision

Do not launch as a generic health-data dashboard. Position Global Health Atlas (GHA) around a sharper problem:

> A transparent, reproducible workspace for understanding global health signals, checking the quality and provenance of the underlying data, and producing decision-ready research and monitoring briefs.

The differentiator is not the existence of charts. It is the combination of:
1. Cross-country and time-series exploration.
2. Visible source lineage, data class, freshness, coverage and exclusions.
3. Reproducible exports and citations.
4. Explicit uncertainty and limitations.
5. A progression from public discovery to collaborative institutional workflows.

The initial commercial wedge should be research and monitoring workflows, not clinical decision support and not emergency outbreak alerting.

## 2. Priority segments — beachhead before breadth

Score each segment on urgency, ability to pay, access to buyer, data-license fit, implementation effort and repeat usage.

### Tier A — first validation targets

**A. University research groups and public-health departments**
- Buyer: principal investigator, lab/group lead, department chair, research office or library.
- Users: epidemiologists, postgraduate researchers, analysts and faculty.
- Pain hypothesis: assembling comparable data, documenting provenance, reproducing analyses and producing literature/policy briefs is fragmented and time-consuming.
- Candidate paid outcome: repeatable country/disease comparisons, versioned data snapshots, larger exports, citation-ready reports and shared workspaces.
- Risks: grant cycles, procurement delays, data reuse restrictions and strong preference for established sources.

**B. NGOs and humanitarian analysis teams**
- Buyer: monitoring/evaluation lead, health programme director, regional research lead or grants manager.
- Users: analysts, programme officers and country teams.
- Pain hypothesis: recurring regional briefs require combining fragmented sources while explaining data gaps to non-technical stakeholders.
- Candidate paid outcome: regional watchlists, scheduled briefs, source freshness monitoring, team annotations and auditable exports.
- Risks: grant-dependent budgets, low-connectivity settings and need for careful interpretation.

### Tier B — validate after first evidence

**C. Public-health agencies and observatories**
- Buyer: surveillance director, data/IT lead, procurement or programme owner.
- Value: auditability, source-health monitoring, institutional workspace, documented methods and contracted support.
- Risks: long procurement, security review, hosting requirements, legal review and high reliability expectations.

**D. Independent analysts, consultants and journalists**
- Buyer and user may be the same person.
- Value: faster research, traceable charts and citation-ready exports.
- Risks: lower willingness to pay; keep a strong free tier and test low-friction individual plans only after usage evidence.

### Tier C — do not prioritize yet

**E. Pharmaceutical, insurance and commercial health companies**
- Potential use: aggregate context and licensed indicators.
- Do not imply individual risk scoring, market access certainty, patient-level insight or clinical-grade predictions.
- Do not pursue until provider terms explicitly permit the intended commercial use and the product has clear legal boundaries.

## 3. Customer discovery protocol

### Sampling plan

Target 12–18 interviews before choosing paid feature priorities:
- 5–6 university/research participants.
- 4–5 NGO/humanitarian monitoring participants.
- 2–4 agency/observatory participants.
- 1–3 independent analysts or consultants.

Recruit across at least three regions and different income settings. Include users who have never heard of GHA to avoid testing only founder-friendly feedback.

### Interview rules

- Ask about the last real task, not abstract interest in the product.
- Ask what they did, which sources they used, how long it took and what failed.
- Ask who owns the budget and procurement.
- Do not pitch during the first half of the interview.
- Do not ask for personal health information or confidential institutional data.
- Obtain permission before recording; otherwise take anonymized notes.
- Separate user enthusiasm from buyer commitment.

### 30-minute interview script

**Opening (2 minutes)**
- We are studying how teams monitor and research public-health trends across countries.
- We are not selling or asking for confidential or patient-level data.
- May I take anonymized notes?

**Current workflow (8 minutes)**
1. Tell me about the most recent country/disease trend analysis you completed.
2. What question were you trying to answer and who needed the result?
3. Which sources and tools did you use?
4. How did you check definitions, freshness, coverage and comparability?
5. How long did collection, cleaning, analysis and reporting take?
6. What was the most frustrating or risky part?
7. How do you cite and reproduce the result six months later?

**Consequences (5 minutes)**
8. What happens when a source changes, disappears or revises historical values?
9. Have you had to explain missing data or conflicting estimates to a decision-maker?
10. What does this delay or uncertainty cost in staff time, funding, missed deadlines or decision quality?
11. How often does this workflow recur?

**Buying process (5 minutes)**
12. Who would approve a tool that improved this workflow?
13. Which budget would pay: research, programme, IT, library, grant or another?
14. What security, privacy, licensing or procurement checks are mandatory?
15. What is the normal purchase timeline and contract approval path?

**Concept test (7 minutes)**
Show a short product walkthrough only after the workflow discussion:
- public dashboard and source details;
- country comparison;
- source coverage/freshness/exclusion explanation;
- reproducible export and citation;
- a sample research or regional brief.

Ask:
16. Which part would you use in your next real task?
17. What is missing before you could rely on it?
18. What would make you reject it?
19. Would you test it with a real, non-sensitive workflow next month?
20. Who else should be involved in that evaluation?

**Close (3 minutes)**
- Ask for permission to send a short follow-up.
- Request an introduction to one colleague with a different role.
- Do not treat a positive comment as purchase intent.

## 4. Interview scorecard

Score each dimension 0–5 and capture direct evidence, not intuition.

| Dimension | 0 | 3 | 5 |
|---|---|---|---|
| Problem frequency | Rare | Monthly | Weekly/daily |
| Pain severity | Minor inconvenience | Rework/delay | Material deadline or decision impact |
| Current workaround | None needed | Several tools | Costly, fragile manual workflow |
| Evidence need | Casual browsing | Source links | Reproducibility/audit trail required |
| Buyer access | Unknown | Identified role | Named budget owner engaged |
| Budget clarity | None | Budget category known | Funded line / procurement route identified |
| Data fit | Terms unclear | Partial fit | Intended use and redistribution rights verified |
| Pilot readiness | No interest | Wants demo | Agrees to scoped pilot and success criteria |

**Interpretation**
- 28–40: high-priority discovery follow-up, not automatic sales qualification.
- 18–27: nurture and investigate missing evidence.
- 0–17: do not build bespoke features for this account yet.

A high score cannot override a licensing, privacy, security or scientific-integrity blocker.

## 5. Prototype test plan

Use a scripted, repeatable 20-minute test with a participant's own public research question.

Tasks:
1. Find a disease and country.
2. Identify whether a value is reported, estimated or modelled.
3. Find the source, reference period and last update.
4. Compare two countries using a rate rather than raw counts where appropriate.
5. Find the coverage and missing-data caveat.
6. Export the result and locate its citation/version.
7. Explain in their own words what the analysis does not prove.

Measure:
- task completion without help;
- time per task;
- wrong interpretations;
- points of confusion;
- trust calibration (does the user understand uncertainty?);
- intent to reuse on a real task.

Critical usability failure: a participant interprets a statistical signal as an official outbreak declaration, a modelled estimate as a direct count, missing data as zero/absence, or an indicative forecast as a guaranteed prediction. Fix comprehension before adding monetization.

## 6. Commercial offer experiments

Do not publish prices yet. Test buying behavior through concrete offers.

### Offer A — Research workflow pilot
- Audience: university group / independent research lab.
- Scope: one agreed public-data research question, saved workflow, versioned export, citation manifest and short onboarding.
- Success: analyst can reproduce the result and produce a usable research figure/brief with less manual work.
- Commercial test: ask whether the group would pay from a named budget after the pilot; document objections.

### Offer B — Regional monitoring pilot
- Audience: NGO or public-health programme.
- Scope: a defined region, a small set of indicators, source-health review and a recurring briefing.
- Success: team understands what changed, what is missing and which sources need attention.
- Commercial test: identify programme owner, budget source, renewal criteria and reporting cadence.

### Offer C — API evaluation
- Audience: technical research or analytics team.
- Scope: sandbox key, published schema, transparent rate limits, sample client and synthetic test data.
- Success: integration completed without bespoke support; latency, errors and cost per request are measured.
- Commercial test: validate predictable quota tiers and buyer's willingness to pay for contracted capacity.

### Offer D — Institutional readiness assessment
- Audience: agency / university IT and procurement.
- Scope: security, data handling, access, continuity, licensing, methodology and deployment requirements.
- Success: written list of mandatory gaps and a named decision path.
- Commercial test: paid assessment only if the buyer confirms a budget and scope; do not imply compliance certifications that do not exist.

## 7. Product capability map — reuse before building

The current repository describes several capabilities that can support the first offer. Verify each against the current branch and running application before marketing it.

| Existing capability described in repository | Commercial value | Packaging hypothesis | Readiness caution |
|---|---|---|---|
| Country / disease exploration and comparisons | Fast initial research | Open | Confirm data completeness and labels |
| API with rate limits and API keys | Integration path | Research / Team / Enterprise | In-process limiter; shared store needed for multiple workers |
| CSV exports and citations | Reproducible work | Open basic / paid workflow scale | Provider redistribution terms must be verified |
| Data version hashes and snapshots | Reproducibility | Research / Team | Confirm snapshot provenance and retention |
| Surveillance board and replay | Historical signal exploration | Open / Team | Statistical signals are not official declarations |
| Source health and quality audit | Operational trust | Team / Institutional | Operational quality is not clinical validity |
| Country briefing | Decision-supporting research artifact | Open / Team | Avoid clinical recommendation claims |
| Smart search | Lower discovery friction | Open | Missing data must remain an explicit safe failure |
| Team workspaces / saved views | Collaboration | Planned paid capability | Not assumed to exist until implemented and tested |
| Scheduled reports | Recurring workflow | Team / Institutional | Needs reliable scheduler, opt-out and delivery controls |

Do not advertise planned capabilities as available. Every commercial feature needs a status: shipped, beta, planned or unavailable.

## 8. Minimum sellable product (MSP) — scope

The first sellable package should be narrow and deliverable without expensive infrastructure.

### Research MSP

Must-have:
- English-language product overview and clear onboarding.
- Stable public exploration and source/methodology pages.
- Citation-ready exports with data version and retrieval date.
- Transparent quality labels, missingness and provenance.
- A documented API contract and fair-use quota.
- A manual or semi-automated research brief workflow with human review.
- Support boundary and issue-reporting path.

Not required for first pilot:
- Automated recurring billing.
- SSO.
- Private customer data ingestion.
- Real-time guarantees.
- Custom mobile app.
- AI-generated epidemiological conclusions.
- Any feature that requires relaxing quality thresholds.

### Team MSP

Only after demand is proven:
- Authenticated organizations and role model.
- Shared saved views and watchlists.
- Audit trail for changes and exports.
- Scheduled report delivery with clear source timestamps.
- Usage metering and per-organization quotas.
- Admin controls, account recovery and deletion.
- Threat model, backup/restore evidence and incident procedure.

## 9. Global website and acquisition plan

### Website information architecture

- Home: one-sentence promise, public value, live-data age, clear call to action.
- Explore: country, disease and indicator discovery.
- Surveillance: explain signals and limitations before showing alerts.
- Data & Methods: sources, definitions, licences, data quality and update cadence.
- Research: reproducibility, exports, citations and example workflows.
- Institutions: NGO, university and agency use cases with pilot request.
- API: documentation, examples, limits and status.
- Trust: privacy, security contact, accessibility, governance and corrections.
- Pricing: only after validated packaging; until then say "Pilot / contact" without fake prices.

### Acquisition channels — low-cost first

1. Academic communities, epidemiology and global-health research groups.
2. University libraries, research offices and digital-health centres.
3. NGO monitoring/evaluation and humanitarian data communities.
4. Open-source contributors and public-data communities.
5. Methodology articles and reproducible example notebooks.
6. Webinars demonstrating how to inspect data quality and reproduce a result.
7. Partnerships with public-health educators and research networks.

Avoid bulk unsolicited email, purchased contact lists, exaggerated outbreak claims and paid ads before conversion economics are known.

### Content strategy

Publish genuinely useful, citable material:
- How to compare country rates responsibly.
- Reported vs estimated vs modelled data.
- Why missing surveillance data do not mean zero cases.
- How revisions and source gaps change historical interpretation.
- Reproducible country/disease briefs with source manifests.
- Transparent retrospective case studies with limitations.

Every page must show reference period, source, retrieval/update date and material limitations. Avoid thin SEO pages generated only to capture disease/country keywords.

## 10. Sales funnel and definitions

| Stage | Entry condition | Exit evidence |
|---|---|---|
| Visitor | Public page visit | Engages with a useful workflow |
| Qualified user | Identified role and recurring task | Completes a relevant task |
| Discovery | Interview completed | Pain, workaround and buyer path documented |
| Design partner | Agrees to scoped evaluation | Named owner, timeline and success criteria |
| Pilot | Scope and terms agreed | Pilot completed and evaluated |
| Qualified opportunity | Buyer, need, budget path and timing known | Formal proposal requested |
| Contract | Written agreement approved | Payment and service obligations confirmed |
| Renewal | Active use and review date | Renewal decision recorded |

Do not count newsletter signups, compliments, demo attendance or GitHub stars as revenue pipeline.

## 11. Unit economics and cost controls

For each paid feature, calculate:

**Contribution margin = revenue − payment fees − variable infrastructure − data licensing − direct support and delivery costs.**

Track separately:
- cost per active organization;
- database reads/writes and connection pressure;
- storage and backup growth;
- API compute and egress;
- scheduled job runtime;
- support hours per account;
- data-provider fees and legal review;
- payment/tax/refund costs.

Cost-control rules:
- Start with manual, human-reviewed reports where they validate demand more cheaply than automation.
- Cache public reads and serve versioned snapshots where safe.
- Set quotas before announcing API plans.
- Do not promise unlimited exports or API usage.
- Test load with synthetic fixtures and disposable infrastructure.
- Do not use production Neon for load testing, CI, restore drills or routine experiments.
- No paid infrastructure upgrade without measured evidence and explicit approval.

## 12. Licensing gate before any commercial launch

The repository currently describes the source licence register as unverified. This is a hard blocker for any paid feature that depends on data reuse.

For every provider and dataset, record:
- exact source and dataset identifier;
- canonical terms URL and date reviewed;
- attribution wording;
- commercial-use permission;
- redistribution and derivative-work permission;
- API and caching restrictions;
- geographic or user restrictions;
- whether derived indicators may be sold or bundled;
- evidence of written permission where required;
- reviewer and next review date.

Status values:
- unknown — no review;
- review-required — terms found, interpretation pending;
- approved-noncommercial — non-commercial only;
- approved-commercial — documented commercial permission for the specific use;
- restricted — use not permitted for the intended purpose.

A source marked unknown or non-commercial must not silently feed a paid commercial dataset or API. Obtain qualified legal review for ambiguous terms. Do not infer commercial permission from public accessibility.

## 13. Trust and institutional procurement checklist

Before an institutional pilot, prepare accurate answers for:
- What data are collected from users?
- Is patient-level or identifiable health data accepted? Default answer: no.
- Where is data hosted and what subprocessors are involved?
- How are credentials stored and revoked?
- What are backup, recovery and deletion procedures?
- How are incidents reported?
- What is the service's availability history? Do not promise an SLA without evidence.
- Which accessibility checks have been completed?
- Which source licences permit the intended use?
- How are methodology changes and corrections documented?
- What does the product explicitly not do?

Do not claim SOC 2, ISO 27001, HIPAA, GDPR certification or compliance unless independently established and legally reviewed. Explain actual controls and scope instead.

## 14. 12-week execution cadence

### Weeks 1–2: readiness
- Reconcile strategy with actual shipped features.
- Create a product capability status register.
- Draft global home, research and institutional page copy.
- Prepare interview notes template and participant consent wording.
- Identify 30 potential interview organizations by role and public contact route; do not scrape personal data.

### Weeks 3–4: discovery
- Complete first 6–8 interviews.
- Run 3–5 usability tests on public workflows.
- Identify the top recurring job and buyer.
- Record licensing blockers for sources used in that workflow.
- Decide whether to continue, narrow or change the beachhead.

### Weeks 5–6: prototype
- Prototype the single highest-value research workflow.
- Test citation, provenance, missingness and export comprehension.
- Measure task completion and support effort.
- Conduct follow-up buyer interviews with the prototype.

### Weeks 7–8: design partners
- Recruit 2–3 design partners.
- Agree written scope, timeline, success criteria and data boundaries.
- Run pilots using public data only.
- Capture baseline and post-pilot time/quality measures.

### Weeks 9–10: commercial test
- Present a paid offer only where buyer, need and budget route are known.
- Test annual vs project-based procurement preference.
- Measure direct delivery and support cost.
- Document legal, security and procurement objections.

### Weeks 11–12: decision
- Review segment-level evidence.
- Calculate preliminary contribution margin.
- Choose one initial paid package or explicitly decide not to monetize yet.
- Publish only claims supported by actual product and operational evidence.
- Set the next 90-day plan.

## 15. Go / no-go gates

A paid pilot may proceed only when all are true:
- A real buyer and recurring problem are documented.
- The pilot has written scope, success criteria and named owner.
- All underlying data uses have passed the required licence review.
- No patient-level or unnecessary personal data are collected.
- Security, support and data-retention boundaries are documented.
- Delivery cost and infrastructure impact are understood.
- The user has separately approved any payment activation or paid service.

A public launch of paid API or subscriptions additionally requires:
- tested authentication and organization isolation;
- reliable quota enforcement across all deployed workers;
- usage metering and abuse controls;
- transparent billing, cancellation, refund and tax process;
- operational monitoring and incident response;
- tested backup and recovery;
- legal review of terms, privacy and data licences.

If a gate fails, keep the capability in internal prototype or free public-interest mode.

## 16. Decision log template

For every product/commercial decision, record:
- Date and owner.
- Segment and user problem.
- Evidence (interviews, task tests, usage, buyer confirmation).
- Alternatives considered.
- Data licence and privacy implications.
- Infrastructure and support cost.
- Decision: proceed / test / defer / reject.
- Success metric and review date.

## 17. Immediate next actions

1. Confirm the current feature inventory against the live application and code.
2. Build a source-by-source commercial-use licence matrix.
3. Produce a concise English institutional one-pager and Persian counterpart.
4. Recruit the first six research/NGO interview participants.
5. Run the first usability study on country comparison, data provenance and citation export.
6. Choose one research workflow for a manual design-partner pilot.
7. Do not build payment, subscriptions or billing until the pilot demonstrates repeatable willingness to pay.

---

**North-star principle:** GHA should earn revenue because it saves expert time and makes evidence easier to inspect and reproduce — never because it obscures uncertainty, restricts essential public-health context or exaggerates what the data can prove.
