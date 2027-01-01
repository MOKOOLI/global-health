# Provider adapter contracts

The provider contract inventory is maintained in `backend/etl/contracts.py` and paired with `backend/etl/live_feeds.json`.

## Offline inspection

Run from `backend/`:

```bash
python -m etl.run validate-feeds
python -m etl.run provider-contracts
```

Both commands validate local repository configuration only. `provider-contracts` does not make HTTP requests, open a database connection, or write data. The operations API exposes the same static inventory at `GET /api/ops/provider-contracts`.

## Contract scope

The inventory records each adapter's payload family, intended data scope, parser checks and known limitations. It is a maintenance aid, not a live provider probe or a formal provider SLA.

- WHO GHO: indicator-name guard, country mapping and annual observation parsing.
- WHO Disease Outbreak News: JSON collection and notice metadata.
- CDC HAN: CDC-hosted notice index and HTML pages.
- OWID mpox and WHO COVID: CSV column and country/date parsing.
- Delphi FluView: successful API result and epidata parsing.
- CDC NNDSS: Socrata field checks; disabled until disease labels and geography values are verified.
- Generic CSV: configured date, value and country columns.

## Interpretation and safety

A parser contract passing does not establish provider uptime, data completeness, source licensing, epidemiological validity, clinical accuracy, or calibrated outbreak-detection performance. Provider revisions, reporting delays, national surveillance differences and missing observations still require domain review.

This inventory deliberately contains no provider URL, credential, database URL or user data. CI runs it offline against repository fixtures/configuration. Live refresh workflows remain separate and require their explicitly configured runtime credentials.