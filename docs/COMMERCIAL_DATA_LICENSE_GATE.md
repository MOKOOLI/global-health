# Commercial data-use gate

**Status: safeguard implemented; no source currently cleared for commercial use.**

This register is an engineering control, not legal advice or a legal determination. A public URL,
a permissive-looking licence label, or a source's `commercial: "yes"` classification is not enough
to authorize inclusion in a paid feature, API, report, export, cache, or redistribution workflow.

## Fail-closed eligibility rule

A source is marked `commercial_eligible: true` only when every condition is satisfied:

1. `verified` is exactly `true`, meaning a human reviewed the provider's current applicable terms.
2. `commercial` is exactly `"yes"`; `"check"` and `"no_without_permission"` always block.
3. `terms_url` is an HTTPS URL to the terms actually reviewed.
4. `reviewed_at` is a valid ISO date (`YYYY-MM-DD`).
5. `reviewer` is a non-empty human-review identifier.

Missing, malformed, or ambiguous evidence blocks commercial eligibility. The API exposes
`commercial_eligible` and stable `commercial_blockers` fields to make the current status explicit.
The gate does not itself grant permission and does not replace source-by-source legal review.

## Required source-by-source review record

Before changing a source to eligible, record and verify:

- Exact dataset, endpoint, version, and upstream provider (including intermediaries).
- Current terms URL, licence/version, effective date, and the date reviewed.
- Whether commercial use, modification, derived works, redistribution, API access, caching,
  and inclusion in paid reports are each permitted.
- Attribution wording, notices, share-alike obligations, and any restrictions on logos or endorsement.
- Whether underlying or third-party datasets carry separate terms.
- Written permission or counsel review where the terms are unclear or non-commercial.
- Reviewer identity and a durable evidence reference that can be audited later.

Do not infer that an upstream licence automatically covers a downstream aggregator, API wrapper,
or third-party data feed. For WHO, IHME, CDC/Delphi and WHO Disease Outbreak News, resolve the
specific terms and any intermediary restrictions before paid use. For OWID, check the exact
dataset and underlying-source licences independently.

## Operational policy

- Keep current public/open access behavior separate from paid-feature eligibility.
- Do not silently remove attribution or imply provider endorsement.
- Paid features must filter or reject blocked sources before data is packaged, exported, cached
  for a commercial customer, or returned through a paid API.
- Re-run the eligibility check at the point of use; do not rely only on a UI badge or cached decision.
- Changes to legal evidence require human review and normal code review.
- This PR does not activate billing, paid tiers, payment processing, commercial data delivery,
  or change any provider's review status.

## Current result

All entries in the current register remain unverified. Consequently, every source is blocked by
the commercial-use gate, including entries whose preliminary classification says `commercial: "yes"`.
