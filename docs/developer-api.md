# Developer API

Global Health Atlas exposes a JSON API for research, education and software integration.

- Interactive OpenAPI reference: `/docs`
- OpenAPI schema: `/openapi.json`
- Data-source and licence register: `/api/licenses`
- API keys are created by an operator; there is no public self-service key signup.

## Authentication

Send a key in the `X-API-Key` header:

```http
GET /api/surveillance/mpox/sources/observatory
X-API-Key: gha_your_key
```

Keys are shown once at creation and only their SHA-256 hashes are stored. Do not commit keys to source control, place them in browser JavaScript, or share them in public issue reports. Revoke a compromised key using its displayed prefix.

An operator creates a key from the backend environment:

```bash
cd backend
python -m etl.run apikey create --owner researcher@example.org --tier free
python -m etl.run apikey create --owner lab@example.org --tier academic
python -m etl.run apikey revoke --prefix gha_xxxx
```

The create command prints the secret once. Store it in a password manager or secret manager.

## Current request limits

| Tier | Requests per minute |
|---|---:|
| Anonymous | 120 |
| Free | 240 |
| Academic | 600 |
| Pro | 2,400 |

Successful responses include `X-RateLimit-Limit` and `X-RateLimit-Remaining`. A throttled request returns HTTP `429` and `Retry-After`. An invalid or revoked key returns HTTP `401`.

The default limiter is in-process and intended for a single API worker. Configure `REDIS_URL` for shared limiting across workers. The Redis limiter currently fails open during a Redis outage; operators should monitor that dependency.

## Examples

```bash
curl -sS 'https://YOUR_HOST/api/surveillance/mpox/sources/observatory' \
  -H 'X-API-Key: YOUR_KEY'
```

```python
from ghatlas import Atlas

atlas = Atlas("https://YOUR_HOST", api_key="YOUR_KEY")
status = atlas.json("/api/surveillance/mpox/status", lang="en")
observatory = atlas.source_observatory("mpox")
print(status["as_of"], observatory["snapshots"])
```

## Useful endpoints

| Endpoint | Purpose |
|---|---|
| `GET /api/surveillance/diseases` | Available disease datasets |
| `GET /api/surveillance/board` | Multi-disease overview |
| `GET /api/surveillance/{slug}/status` | Country-level status and data timestamp |
| `GET /api/surveillance/{slug}/sources` | Source metadata and provenance |
| `GET /api/surveillance/{slug}/sources/history` | Persisted source snapshots |
| `GET /api/surveillance/{slug}/sources/monitoring` | Current operational checks |
| `GET /api/surveillance/{slug}/sources/readiness` | Explainable operational readiness |
| `GET /api/surveillance/{slug}/sources/alerts` | Derived operational alerts |
| `GET /api/surveillance/{slug}/sources/observatory` | Historical source operations timeline |

## Data use and scientific interpretation

- Review `/api/licenses` and the provider's current terms before redistributing or using data commercially. The source register is a working register; entries marked unverified are not legal clearance.
- Preserve source attribution and data-quality labels when redistributing results.
- Operational source readiness and alerts describe freshness, completeness and provenance metadata. They are not scientific validity scores, diagnoses, or outbreak declarations.
- Synthetic test data must never be treated as real-world observations.
- API keys provide rate-limit tiers, not permission to bypass source licences or redistribute restricted data.

## Operational notes

- Public key self-registration and online billing are not implemented.
- Rate-limit counters are shared only when Redis is configured.
- The API is not a clinical decision-support device.
