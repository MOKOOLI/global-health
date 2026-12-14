"use client";

import { useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { useApi } from "@/lib/api";
import { useLocale } from "@/lib/i18n";
import { PHASE_COLOR, PHASE_ORDER, S_TXT, type BoardRow, type SeriesResp, type StatusResp, type SurvDisease, type SurvMeta, type SourceProfilesResp, type SourceMonitoringResp, type SourceHistoryResp, type SourceReadinessResp, type SourceAlertsResp, type SourceObservatoryResp } from "@/lib/surv";
import CiteDownload from "./CiteDownload";
import PhaseMap from "./PhaseMap";

const SurvChart = dynamic(() => import("./SurvChart"), { ssr: false, loading: () => <div style={{ height: 300 }} /> });

export default function Surveillance() {
  const { locale, num } = useLocale();
  const T = S_TXT[locale === "fa" ? "fa" : "en"];
  const L = locale === "fa" ? "fa" : "en";
  const meta = useApi<SurvMeta>("/surveillance/meta");
  const diseases = useApi<SurvDisease[]>("/surveillance/diseases", { lang: locale });
  const board = useApi<BoardRow[]>("/surveillance/board", { lang: locale });
  const [slug, setSlug] = useState<string | null>(null);
  const [week, setWeek] = useState<number | null>(null); // offset from newest, in weeks (<=0)
  const [iso, setIso] = useState<string | null>(null);
  const sourceProfiles = useApi<SourceProfilesResp>(slug ? `/surveillance/${slug}/sources` : null);
  const sourceMonitoring = useApi<SourceMonitoringResp>(slug ? `/surveillance/${slug}/monitoring` : null);
  const sourceHistory = useApi<SourceHistoryResp>(slug ? `/surveillance/${slug}/sources/history` : null);
  const sourceReadiness = useApi<SourceReadinessResp>(slug ? `/surveillance/${slug}/sources/readiness` : null);
  const sourceAlerts = useApi<SourceAlertsResp>(slug ? `/surveillance/${slug}/sources/alerts` : null);
  const sourceObservatory = useApi<SourceObservatoryResp>(slug ? `/surveillance/${slug}/sources/observatory` : null);

  useEffect(() => {
    if (slug || !diseases.data?.length) return;
    const want = new URLSearchParams(window.location.search).get("d");   // deep link from the home page strip
    setSlug(diseases.data.find((d) => d.slug === want)?.slug ?? diseases.data[0].slug);
  }, [diseases.data, slug]);
  const cur = diseases.data?.find((d) => d.slug === slug);
  const totalWeeks = useMemo(() => {
    if (!cur?.start) return 0;
    return Math.round((+new Date(cur.end) - +new Date(cur.start)) / (7 * 864e5));
  }, [cur]);
  const asOf = useMemo(() => {
    if (!cur || week === null || week === 0) return undefined;
    return new Date(+new Date(cur.end) + week * 7 * 864e5).toISOString().slice(0, 10);
  }, [cur, week]);

  const status = useApi<StatusResp>(slug ? `/surveillance/${slug}/status` : null, { as_of: asOf, lang: locale });
  const series = useApi<SeriesResp>(slug && iso ? `/surveillance/${slug}/series/${iso}` : null, { as_of: asOf, lang: locale });
  useEffect(() => { setIso(null); setWeek(null); }, [slug]);

  const st = status.data;
  const fmtN = (v: number | null | undefined) => (v == null ? "–" : num(v, v < 10 ? 1 : 0));
  const phaseName = (p: keyof SurvMeta["phases"]) => meta.data?.phases[p]?.[L] ?? p;
  const trendName = (t: string) => (T as Record<string, string>)[t] ?? t;
  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    st?.rows.forEach((r) => { const k = r.stale ? "no_data" : r.phase; c[k] = (c[k] ?? 0) + 1; });
    return c;
  }, [st]);

  if (diseases.loading && !diseases.data) return <div className="shell page">{T.loading}</div>;
  if (!diseases.data?.length) return <div className="shell page"><h1>{T.title}</h1><p className="muted">{T.empty}</p></div>;

  const pat = st?.pattern;
  const behind = st?.weeks_behind_today ?? 0;
  return (
    <div className="shell page surv">
      <h1>{T.title}</h1>
      {meta.data && <p className="muted small">{meta.data.pattern_note[L]}</p>}

      <section aria-label={T.board} className="board">
        {board.data?.map((b) => (
          <button key={b.slug} className={`board-card${b.slug === slug ? " active" : ""}`} onClick={() => setSlug(b.slug)}>
            <strong>{b.name}</strong>
            <span className={`lvl lvl-${b.pattern.level}`}>{b.pattern.label[L]}</span>
            <span className="small muted">{b.top.slice(0, 3).map((t) => t.name).join("، ")}</span>
          </button>
        ))}
      </section>

      <div className="controls">
        <label>{T.disease}
          <select value={slug ?? ""} onChange={(e) => setSlug(e.target.value)}>
            {diseases.data.map((d) => <option key={d.slug} value={d.slug}>{d.name}</option>)}
          </select>
        </label>
        <label className="year">{T.timeMachine}: <b>{st?.as_of}</b>
          <input type="range" min={-Math.max(totalWeeks - 8, 0)} max={0} value={week ?? 0}
            onChange={(e) => setWeek(Number(e.target.value))} aria-label={T.timeMachine} />
          <span className="small muted">{T.timeNote}</span>
        </label>
      </div>

      {behind > 3 && !asOf && <p className="warn-box">{T.stale.replace("{n}", num(behind, 0))}</p>}

      {sourceProfiles.data?.sources?.length ? (
        <section className="source-profiles" aria-labelledby="source-profiles-title">
          <h2 id="source-profiles-title">{L === "fa" ? "نمایه کیفیت عملیاتی منابع" : "Source data profile"}</h2>
          <p className="small muted">
            {L === "fa"
              ? "این شاخص‌ها فقط تازگی، پوشش مشاهده‌شده، پیوستگی سری زمانی و کامل‌بودن اطلاعات منبع را توصیف می‌کنند؛ امتیاز اعتبار علمی نیستند."
              : "These indicators describe freshness, observed country coverage, time-series completeness and provenance metadata; they are not a scientific validity score."}
          </p>
          <div className="source-profile-grid">
            {sourceProfiles.data.sources.map((source) => (
              <article className="source-profile" key={source.code}>
                <div className="source-profile-head">
                  <strong>{source.name}</strong>
                  <span className={source.is_synthetic ? "source-tag synthetic" : "source-tag"}>
                    {source.is_synthetic ? (L === "fa" ? "آزمایشی" : "Synthetic") : (L === "fa" ? "مشاهده‌ای" : "Observed")}
                  </span>
                </div>
                <dl>
                  <div><dt>{L === "fa" ? "کشورها" : "Countries"}</dt><dd>{num(source.countries, 0)}</dd></div>
                  <div><dt>{L === "fa" ? "تکمیل ۲۶ هفته اخیر" : "26-week completeness"}</dt><dd>{source.completeness == null ? "–" : `${num(source.completeness * 100, 0)}%`}</dd></div>
                  <div><dt>{L === "fa" ? "آخرین مشاهده" : "Latest observation"}</dt><dd>{source.latest_observation ?? "–"}</dd></div>
                  <div><dt>{L === "fa" ? "تازگی" : "Freshness"}</dt><dd>{L === "fa"
                    ? ({ recent: "تازه", delayed: "با تأخیر", stale: "قدیمی", unknown: "نامشخص" } as Record<string, string>)[source.freshness_band]
                    : source.freshness_band}</dd></div>
                  <div><dt>{L === "fa" ? "استناد و مجوز" : "Citation & licence"}</dt><dd>{source.provenance_complete ? (L === "fa" ? "کامل" : "Complete") : (L === "fa" ? "ناقص" : "Incomplete")}</dd></div>
                </dl>
                {source.url && <a href={source.url} target="_blank" rel="noreferrer">{L === "fa" ? "صفحه منبع" : "Source page"}</a>}
                {source.license && <p className="small muted">{L === "fa" ? "مجوز" : "Licence"}: {source.license}</p>}
                {source.citation && <p className="small muted">{source.citation}</p>}
              </article>
            ))}
          </div>
        </section>
      ) : null}

      {sourceMonitoring.data && (
        <section className="source-monitoring" aria-labelledby="source-monitoring-title">
          <div className="source-monitoring-head">
            <h2 id="source-monitoring-title">{L === "fa" ? "پایش عملیاتی منابع" : "Source monitoring"}</h2>
            <span className="small muted">{L === "fa" ? "نمای فعلی" : "Current snapshot"} · {sourceMonitoring.data.as_of}</span>
          </div>
          <p className="small muted">
            {L === "fa"
              ? "این موارد فقط وضعیت عملیاتی منبع را بررسی می‌کنند، نه اعتبار علمی یا هشدار شیوع. برای تشخیص افت پوشش یا تغییر فراداده به تاریخچه‌ی ثبت‌شده نیاز است."
              : sourceMonitoring.data.note}
          </p>
          <div className="source-monitoring-list">
            {sourceMonitoring.data.sources.map((source) => (
              <article className="source-monitoring-row" key={source.code}>
                <strong>{source.name}</strong>
                <span className={`monitor-state state-${source.status}`}>
                  {source.status === "warning" ? (L === "fa" ? "نیازمند بررسی" : "Review")
                    : source.status === "notice" ? (L === "fa" ? "اطلاع" : "Notice")
                    : (L === "fa" ? "عادی" : "OK")}
                </span>
                <span className="small muted">{source.flags.length
                  ? source.flags.map((flag) => L === "fa"
                    ? ({ stale_source: "داده قدیمی", delayed_source: "تأخیر در داده", low_completeness: "کامل‌بودن پایین", incomplete_provenance: "فراداده ناقص" } as Record<string, string>)[flag.code] ?? flag.code
                    : flag.message).join(" · ")
                  : (L === "fa" ? "موردی شناسایی نشد" : "No operational issues detected")}</span>
              </article>
            ))}
          </div>
          <p className="small muted">
            {L === "fa" ? "منابع آزمایشی کنار گذاشته‌شده: " : "Synthetic sources excluded: "}
            {num(sourceMonitoring.data.excluded_synthetic_sources, 0)}
          </p>
        </section>
      )}




      {sourceAlerts.data && (
        <section className="source-alerts" aria-labelledby="source-alerts-title">
          <div className="source-monitoring-head">
            <h2 id="source-alerts-title">{L === "fa" ? "هشدارهای هوشمند منابع" : "Source intelligence alerts"}</h2>
            <span className={sourceAlerts.data.active_count ? "alert-count has-alerts" : "alert-count"}>
              {num(sourceAlerts.data.active_count, 0)} {L === "fa" ? "هشدار باز" : "open"}
            </span>
          </div>
          <p className="small muted">{L === "fa"
            ? "هشدارها از وضعیت فعلی و مقایسه ثبت‌های ETL ساخته می‌شوند؛ این‌ها هشدار شیوع یا اثبات خرابی منبع نیستند."
            : sourceAlerts.data.note}</p>
          {sourceAlerts.data.alerts.length ? (
            <div className="source-alert-list">
              {sourceAlerts.data.alerts.map((alert) => (
                <article className={`source-alert alert-${alert.severity}`} key={alert.alert_id}>
                  <div className="source-profile-head"><strong>{alert.source_name}</strong>
                    <span className={`monitor-state state-${alert.status === "resolved" ? "ok" : alert.severity}`}>{L === "fa" ? ({ active: "باز", acknowledged: "تأییدشده", resolved: "بسته‌شده" } as Record<string, string>)[alert.status] : alert.status}</span></div>
                  <strong className="small">{L === "fa"
                    ? ({ stale_source: "منبع قدیمی", delayed_source: "تأخیر در داده", low_completeness: "کامل‌بودن پایین", incomplete_provenance: "مستندات ناقص", country_coverage_change: "افت پوشش کشورها", completeness_change: "افت کامل‌بودن داده", source_metadata_changed: "تغییر فراداده منبع" } as Record<string, string>)[alert.code] ?? alert.code
                    : alert.code.replaceAll("_", " ")}</strong>
                  <p className="small">{L === "fa"
                    ? ({ stale_source: "آخرین مشاهده بیش از ۱۲ هفته قدمت دارد.", delayed_source: "آخرین مشاهده بین ۵ تا ۱۲ هفته قدمت دارد.", low_completeness: "کمتر از ۸۰٪ نقاط هفتگی مورد انتظار مشاهده شده‌اند.", incomplete_provenance: "URL، مجوز یا استناد منبع ناقص است.", country_coverage_change: "پوشش کشورها نسبت به ثبت موفق قبلی کاهش یافته است.", completeness_change: "کامل‌بودن داده نسبت به ثبت موفق قبلی کاهش یافته است.", source_metadata_changed: "فراداده منبع نسبت به ثبت قبلی تغییر کرده است." } as Record<string, string>)[alert.code] ?? alert.message
                    : alert.message}</p>
                  <span className="small muted">{L === "fa" ? "زمان مشاهده: " : "Observed: "}{new Date(alert.observed_at).toLocaleString(L === "fa" ? "fa-IR" : "en-GB")}</span>
                  {alert.last_action && <span className="small muted">
                    {L === "fa" ? "آخرین اقدام: " : "Last action: "}{alert.last_action.action} · {alert.last_action.actor}
                    {alert.last_action.note ? ` — ${alert.last_action.note}` : ""}
                  </span>}
                  <code className="alert-id">{alert.alert_id}</code>
                </article>
              ))}
            </div>
          ) : <p className="small muted">{L === "fa" ? "در حال حاضر هشدار عملیاتی فعالی ثبت نشده است." : "No active operational alerts."}</p>}
        </section>
      )}

      {sourceObservatory.data && (
        <section className="source-observatory" aria-labelledby="source-observatory-title">
          <div className="source-monitoring-head">
            <h2 id="source-observatory-title">{L === "fa" ? "رصدخانه روند منابع" : "Source operations observatory"}</h2>
            <span className="small muted">{num(sourceObservatory.data.snapshots, 0)} {L === "fa" ? "نوبت ثبت" : "capture dates"}</span>
          </div>
          <p className="small muted">{L === "fa"
            ? "روندها فقط از ثبت‌های موفق ETL برای منابع واقعی ساخته شده‌اند. پوشش به‌صورت زوج منبع-کشور است و کشور یکتا را نشان نمی‌دهد."
            : sourceObservatory.data.note}</p>
          {sourceObservatory.data.timeline.length ? (
            <div className="observatory-timeline">
              {sourceObservatory.data.timeline.slice(-12).map((point) => (
                <article className="observatory-point" key={point.date}>
                  <div className="source-profile-head">
                    <strong>{point.date}</strong>
                    <span className="small muted">{num(point.sources_reporting, 0)} {L === "fa" ? "منبع" : "sources"}</span>
                  </div>
                  <div className="observatory-metrics">
                    <span>{L === "fa" ? "زوج منبع-کشور" : "Source-country pairs"}: <b>{num(point.source_country_pairs, 0)}</b></span>
                    <span>{L === "fa" ? "کامل‌بودن میانگین" : "Mean completeness"}: <b>{point.mean_completeness == null ? "–" : `${num(point.mean_completeness * 100, 1)}%`}</b></span>
                  </div>
                  <div className="readiness-track" role="img" aria-label={L === "fa" ? "کامل‌بودن میانگین" : "Mean completeness"}>
                    <span style={{ width: `${Math.max(0, Math.min(100, (point.mean_completeness ?? 0) * 100))}%` }} />
                  </div>
                  <span className="small muted">{L === "fa" ? "نقاط مشاهده‌شده / مورد انتظار: " : "Observed / expected points: "}{num(point.observed_points, 0)} / {num(point.expected_points, 0)}</span>
                </article>
              ))}
            </div>
          ) : <p className="small muted">{L === "fa" ? "برای ساخت روند، حداقل یک ثبت موفق ETL لازم است." : "A successful ETL snapshot is required to build the trend."}</p>}
        </section>
      )}

      {sourceReadiness.data && (
        <section className="source-readiness" aria-labelledby="source-readiness-title">
          <div className="source-monitoring-head">
            <h2 id="source-readiness-title">{L === "fa" ? "هوشمندی آمادگی عملیاتی منابع" : "Source operational readiness"}</h2>
            <span className="small muted">{L === "fa" ? "فقط منابع مشاهده‌ای" : "Observed sources only"}</span>
          </div>
          <p className="small muted">{L === "fa"
            ? "این شاخص یک ارزیابی عملیاتی توضیح‌پذیر است، نه اعتبار علمی یا دقت منبع. تعداد کشورها جداگانه نمایش داده می‌شود و در امتیاز دخالت ندارد."
            : sourceReadiness.data.note}</p>
          <div className="source-readiness-grid">
            {sourceReadiness.data.sources.map((source) => (
              <article className="source-readiness-card" key={source.code}>
                <div className="source-profile-head">
                  <strong>{source.name}</strong>
                  <span className={`readiness-band band-${source.band}`}>
                    {source.operational_readiness_index == null ? "–" : `${num(source.operational_readiness_index, 0)}/100`}
                  </span>
                </div>
                <div className="readiness-track" role="img" aria-label={L === "fa" ? "شاخص آمادگی عملیاتی" : "Operational readiness index"}>
                  <span style={{ width: `${source.operational_readiness_index ?? 0}%` }} />
                </div>
                <div className="small muted">
                  {L === "fa" ? "پوشش کشورها: " : "Country coverage: "}{num(source.countries, 0)}
                  {" · "}{L === "fa" ? "آخرین مشاهده: " : "Latest observation: "}{source.latest_observation ?? "–"}
                </div>
                <div className="readiness-components">
                  {source.components.map((part) => (
                    <div key={part.key}>
                      <span>{L === "fa"
                        ? ({ freshness: "تازگی", completeness: "کامل‌بودن", provenance: "مستندات" } as Record<string, string>)[part.key]
                        : part.label}</span>
                      <strong>{part.score == null ? "–" : `${num(part.score, 0)}%`}</strong>
                    </div>
                  ))}
                </div>
                <span className="small muted">{L === "fa"
                  ? ({ strong: "وضعیت عملیاتی مطلوب", moderate: "نیازمند پایش", limited: "نیازمند بررسی", not_assessable: "اطلاعات ناکافی" } as Record<string, string>)[source.band]
                  : ({ strong: "Strong operational readiness", moderate: "Monitor", limited: "Review needed", not_assessable: "Insufficient information" } as Record<string, string>)[source.band]}</span>
              </article>
            ))}
          </div>
          <p className="small muted">{L === "fa" ? "منابع آزمایشی حذف‌شده: " : "Synthetic sources excluded: "}
            {num(sourceReadiness.data.excluded_synthetic_sources, 0)}</p>
        </section>
      )}

      {sourceHistory.data && (
        <section className="source-history" aria-labelledby="source-history-title">
          <div className="source-monitoring-head">
            <h2 id="source-history-title">{L === "fa" ? "تاریخچه تغییرات منابع" : "Source change history"}</h2>
            <span className="small muted">{L === "fa" ? "بر پایه ثبت‌های ETL" : "Based on ETL snapshots"}</span>
          </div>
          <p className="small muted">{L === "fa"
            ? "مقایسه دو ثبت موفق اخیر برای هر منبع؛ افت پوشش یا تغییر فراداده به‌عنوان سیگنال عملیاتی نمایش داده می‌شود، نه قضاوت علمی."
            : sourceHistory.data.note}</p>
          {sourceHistory.data.sources.length ? (
            <div className="source-history-list">
              {sourceHistory.data.sources.map((source) => (
                <article className="source-history-row" key={source.code}>
                  <strong>{source.name}</strong>
                  <span className="small muted">{source.has_baseline
                    ? (L === "fa" ? `${source.snapshots.length} ثبت تاریخی` : `${source.snapshots.length} snapshots`)
                    : (L === "fa" ? "در انتظار ثبت بعدی برای مقایسه" : "Waiting for next snapshot to compare")}</span>
                  <div className="source-history-metrics">
                    {source.snapshots.slice(0, 2).map((snapshot) => (
                      <span key={snapshot.captured_at}>
                        {new Date(snapshot.captured_at).toLocaleString(L === "fa" ? "fa-IR" : "en-GB")} ·
                        {L === "fa" ? " کشور: " : " countries: "}{num(snapshot.countries, 0)} ·
                        {L === "fa" ? " تکمیل: " : " completeness: "}
                        {snapshot.completeness == null ? "–" : `${num(snapshot.completeness * 100, 0)}%`}
                      </span>
                    ))}
                  </div>
                  {source.changes.length ? source.changes.map((change) => (
                    <span className={`monitor-state state-${change.severity}`} key={change.code}>
                      {L === "fa"
                        ? ({ country_coverage_change: `تغییر پوشش کشورها: ${change.delta ?? 0}`, completeness_change: `تغییر کامل‌بودن: ${num((change.delta ?? 0) * 100, 1)} واحد درصد`, source_metadata_changed: "فراداده منبع تغییر کرده است" } as Record<string, string>)[change.code] ?? change.code
                        : ({ country_coverage_change: `Country coverage change: ${change.delta ?? 0}`, completeness_change: `Completeness change: ${num((change.delta ?? 0) * 100, 1)} percentage points`, source_metadata_changed: "Source metadata changed" } as Record<string, string>)[change.code] ?? change.code}
                    </span>
                  )) : <span className="small muted">{L === "fa" ? "تغییر معناداری بین دو ثبت اخیر دیده نشد." : "No material change detected between the two latest snapshots."}</span>}
                </article>
              ))}
            </div>
          ) : <p className="small muted">{L === "fa" ? "هنوز ثبت تاریخی برای منابع واقعی موجود نیست؛ پس از اجرای ETL ثبت می‌شود." : "No real-source snapshots yet. A snapshot is recorded after the next ETL load."}</p>}
        </section>
      )}

      {pat && (
        <section className={`pattern lvl-${pat.level}`} aria-live="polite">
          <h2>{pat.label[L]}</h2>
          <p className="small">
            {num(pat.n_epidemic, 0)} {T.epi} · {num(pat.n_regions, 0)} {T.regions} · {num(pat.n_reporting, 0)} {T.reporting}
          </p>
          <details><summary>{T.rules}</summary><p className="small">{meta.data?.pattern_rules[L]}</p></details>
        </section>
      )}

      <div className="surv-grid">
        <div>
          {st && <PhaseMap rows={st.rows} selected={iso} onSelect={setIso} ariaLabel={T.mapLabel}
            phaseLabel={(r) => `${r.stale ? phaseName("no_data") : phaseName(r.phase)} · ${trendName(r.trend)}`} />}
          <ul className="legend">
            {PHASE_ORDER.map((p) => counts[p] ? (
              <li key={p} title={meta.data?.phases[p]?.[locale === "fa" ? "desc_fa" : "desc_en"]}>
                <i style={{ background: PHASE_COLOR[p] }} /><span>{phaseName(p)} ({num(counts[p], 0)})</span>
              </li>) : null)}
          </ul>
        </div>

        <div className="surv-detail">
          {!iso && <p className="muted">{T.pick}</p>}
          {iso && series.data && (
            <>
              <h3>{series.data.name} <span className="muted small">{series.data.source.name}</span></h3>
              {series.data.source.is_synthetic ? (
                <p className="warn-box small" role="note">{T.syntheticSource}</p>
              ) : (
                <p className="muted small">{T.sourceData}: {series.data.source.code}</p>
              )}
              <p><b>{phaseName(series.data.assessment.phase)}</b> · {trendName(series.data.assessment.trend)}</p>
              <div className="source-profile" role="note" style={{ margin: "12px 0" }}>
                <strong>{T.reportQuality}</strong>
                <span className="small muted">
                  {series.data.assessment.reporting_quality.band === "adequate" ? T.adequate
                    : series.data.assessment.reporting_quality.band === "limited" ? T.limited
                    : series.data.assessment.reporting_quality.band === "batch_reported" ? T.batchReported
                    : T.insufficientHistory}
                  {" · "}{num(series.data.assessment.reporting_quality.observed_weeks, 0)}/{num(series.data.assessment.reporting_quality.window_weeks, 0)} {L === "fa" ? "هفته مشاهده‌شده" : "weeks observed"}
                  {series.data.assessment.reporting_quality.completeness == null ? "" : ` · ${num(series.data.assessment.reporting_quality.completeness * 100, 0)}%`}
                  {series.data.assessment.reporting_quality.latest_consecutive_missing_weeks > 0
                    ? ` · ${T.missingWeeks}: ${num(series.data.assessment.reporting_quality.latest_consecutive_missing_weeks, 0)}`
                    : ""}
                </span>
                <span className="small muted">{L === "fa" ? series.data.assessment.reporting_quality.note_fa : series.data.assessment.reporting_quality.note}</span>
              </div>
              <SurvChart points={series.data.points} upto={series.data.as_of} forecast={series.data.forecast}
                labels={{ observed: T.observed, expected: T.expected, upper: T.upper, forecast: T.forecast }} />
              {series.data.forecast && (
                <p className={`small ${series.data.forecast.reliable ? "muted" : "warn-text"}`}>
                  {series.data.forecast.reliable ? T.reliable : T.unreliable}
                </p>
              )}
              {series.data.smoothed && <p className="small muted">{T.batch}</p>}
              <CiteDownload csvPath={`/export/surveillance/${slug}/${iso}.csv`} kind="surveillance" keyId={slug ?? ""} locale={L} />
              <ul className="findings">
                {series.data.findings.map((f, i) => <li key={i} className={`sev-${f.severity}`}>{L === "fa" ? f.text_fa : f.text_en}</li>)}
              </ul>
            </>
          )}
          {iso && series.loading && !series.data && <p className="muted">{T.loading}</p>}
          {iso && series.error && <p className="error">{series.error}</p>}
        </div>
      </div>

      {st && (
        <>
          <h2>{T.table}</h2>
          <div className="table-scroll">
            <table className="data">
              <thead><tr><th>{T.countries}</th><th>{T.phase}</th><th>{T.trend}</th><th>{T.ratio}</th><th>{T.reportQuality}</th><th>{T.last}</th></tr></thead>
              <tbody>
                {st.rows.filter((r) => r.phase !== "no_data" || r.intro).slice(0, 60).map((r) => (
                  <tr key={r.iso3} onClick={() => setIso(r.iso3)} className={r.iso3 === iso ? "sel" : ""}>
                    <td><button className="linklike" onClick={() => setIso(r.iso3)}>{r.name}</button>{r.intro ? ` · ${T.intro}` : ""}</td>
                    <td><i className="dot" style={{ background: PHASE_COLOR[r.stale ? "no_data" : r.phase] }} />{r.stale ? phaseName("no_data") : phaseName(r.phase)}</td>
                    <td>{trendName(r.trend)}</td>
                    <td>{r.ratio == null ? "–" : `${fmtN(r.ratio)}×`}</td>
                    <td><span className="small">{r.reporting_quality.band === "adequate" ? T.adequate : r.reporting_quality.band === "limited" ? T.limited : r.reporting_quality.band === "batch_reported" ? T.batchReported : T.insufficientHistory}</span><br/><span className="small muted">{r.reporting_quality.completeness == null ? "–" : `${num(r.reporting_quality.completeness * 100, 0)}%`}</span>{r.reporting_quality.latest_consecutive_missing_weeks > 0 && <><br/><span className="small muted">{T.missingWeeks}: {num(r.reporting_quality.latest_consecutive_missing_weeks, 0)}</span></>}</td><td>{r.last_week}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
