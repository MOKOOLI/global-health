# Global Health Atlas JavaScript client

Dependency-free ES module using the standard Fetch API (Node.js 18+, modern browsers, or compatible runtimes).

```js
import { GlobalHealthAtlas, AtlasApiError } from "./ghatlas.mjs";

const atlas = new GlobalHealthAtlas({
  baseUrl: "https://YOUR_API_HOST",
  apiKey: process.env.GHA_API_KEY, // server-side only; never bundle secrets into browser code
});

try {
  const catalogue = await atlas.diseases({ only_with_data: true });
  const mpox = await atlas.surveillanceStatus("mpox", { lang: "en" });
  console.log(catalogue.length, mpox.as_of);
} catch (error) {
  if (error instanceof AtlasApiError && error.status === 429) {
    console.error("Rate limited. Retry after:", error.retryAfter);
  } else {
    throw error;
  }
}
```

Available helpers: `meta()`, `countries(query)`, `diseases(query)`, `ask(question, lang)`, `surveillanceStatus(slug, query)`, `dataFreshness()`, `dataQuality(query)`, `ageStandardise(payload)`, `developerUsage()`, `applyForResearchAccess(application)`, and `concordanceCandidates(query)`. 

The API key is optional for public read access and required for higher-tier access and the private usage endpoint. Keep keys on a trusted server. The research application helper submits a request only; it does not issue a key or guarantee approval.

The client does not retry automatically. Respect `Retry-After` on HTTP 429 and use exponential backoff for transient network/server failures. Check each source's licence and preserve provenance in derived products.

Quality screening example:

```js
const report = await atlas.dataQuality({ limit: 50000 });
console.log(report.summary.issues_by_type);
```

Quality flags are non-destructive review signals, not proof that a source observation is wrong. The endpoint excludes synthetic data and reports when its scan limit truncates coverage.


Candidate alignment discovery:

```js
const candidates = await atlas.concordanceCandidates({ country: "DEU", limit: 10000 });
console.log(candidates.candidate_groups, candidates.candidates);
```

These groups share disease, measure, unit and demographic strata across non-synthetic sources. They are not validated equivalents; review source definitions and methods before formal comparisons.
