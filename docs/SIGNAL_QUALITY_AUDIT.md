# Historical signal-quality audit

## Purpose

The quality audit compares the surveillance pattern that would have been produced from all available country series with the pattern produced after applying the source-quality gate. It is a **sensitivity analysis**, not a clinical validation study and not a count of false-positive alerts.

## Endpoint

`GET /api/surveillance/{slug}/quality-backtest?step=8`

The endpoint returns:
- Overall country-week coverage and eligibility counts.
- Exclusion totals by reason: synthetic source, fewer than 8 observed weeks, or coverage below 70%.
- Counts of epidemic/watch signals excluded by the quality gate.
- Weekly raw-versus-gated global pattern labels, sampled at the requested step.
- The number of weeks in which applying the gate changes the global pattern.

The response is cached against the surveillance data signature and sampling step. The default sampling step is 4 weeks; the API clamps the requested step to 1–52 weeks.

## Quality policy

- Synthetic/demo sources are never eligible.
- At least 8 finite weekly observations are required.
- At least 70% of the available trailing window (up to 26 weeks) must be observed.
- Missing values are not imputed.
- Coverage is measured from original source observations, not the smoothed analysis series. This matters for batch-reporting feeds where smoothing can intentionally introduce leading missing values.
- Historical assessments are causal: a week is evaluated using only source observations available through that week.

## Interpreting the report

A changed pattern means the quality gate changed the aggregate statistical classification for that week. It does **not** mean an alert was false or that a disease event did not occur. Independent, adjudicated outbreak labels and consistent testing/reporting metadata are needed to estimate sensitivity, specificity, precision, false-positive rate, or calibration.

The audit must not be described as proof of clinical accuracy, outbreak prediction performance, or WHO confirmation. Global Health Atlas reports statistical patterns in reported surveillance data; official declarations remain with WHO and national public-health authorities.
