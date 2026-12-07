export type Phase = "no_data" | "inactive" | "sporadic" | "endemic" | "watch" | "epidemic" | "declining";

export interface PhaseDef { en: string; fa: string; desc_en: string; desc_fa: string }
export interface SurvMeta {
  phases: Record<Phase, PhaseDef>;
  patterns: Record<string, { en: string; fa: string }>;
  pattern_note: { en: string; fa: string };
  pattern_rules: { en: string; fa: string };
}
export interface Pattern {
  level: string; label: { en: string; fa: string };
  n_epidemic: number; n_watch: number; n_regions: number; n_rising: number; n_reporting: number;
  n_intro: number; share_epidemic: number; regions: string[];
}
export interface SurvDisease {
  slug: string; name: string; n_countries: number; start: string | null; end: string;
  weeks_behind_today: number; sources: string[];
}
export interface BoardRow {
  slug: string; name: string; as_of: string; weeks_behind_today: number; pattern: Pattern;
  top: { iso3: string; name: string; phase: Phase; trend: string; ratio: number | null }[];
}
export interface ReportingQuality {
  window_weeks: number; observed_weeks: number; completeness: number | null;
  latest_consecutive_missing_weeks: number; band: "adequate" | "limited" | "batch_reported" | "insufficient_history"; note: string; note_fa: string;
}
export interface StatusRow {
  iso3: string; iso_numeric: string | null; name: string; who_region: string | null; phase: Phase;
  trend: "rising" | "falling" | "flat" | "unknown"; stale: boolean; last_week: string | null;
  last_value: number | null; expected: number | null; upper: number | null; ratio: number | null;
  score: number; intro: boolean; smoothed: boolean; source: string; source_is_synthetic: boolean; reporting_quality: ReportingQuality;
  r_estimate: { mean: number; low: number; high: number } | null;
}
export interface StatusResp {
  disease: string; as_of: string; dataset_start: string | null; dataset_end: string;
  weeks_behind_today: number; pattern: Pattern; rows: StatusRow[];
  generation_interval: { mean: number; sd: number } | null;
}
export interface SeriesPoint { week_start: string; value: number | null; expected: number | null; upper: number | null }
export interface Forecast {
  points: { week_start: string; value: number; low: number; high: number }[];
  reliable: boolean; model?: string;
  metrics: Record<string, unknown>;
}
export interface SeriesResp {
  iso3: string; name: string; metric: string; unit: string; as_of: string; note: string | null;
  source: { code: string; name: string; is_synthetic: boolean };
  assessment: { phase: Phase; trend: string; ratio: number | null; score: number;
    growth: { r_week: number; time_days: number | null; significant: boolean } | null;
    r_estimate: { mean: number; low: number; high: number } | null; reporting_quality: ReportingQuality };
  points: SeriesPoint[]; forecast: Forecast | null;
  findings: { key: string; severity: string; text_en: string; text_fa: string }[];
  smoothed?: boolean;
}

/** Phase colours: categorical, colour-blind-safe pairs; epidemic is the only saturated hue. */
export const PHASE_COLOR: Record<Phase, string> = {
  no_data: "#DCE1E5", inactive: "#EEF1F3", sporadic: "#BFD3E6", endemic: "#6E9BC4",
  watch: "#F0B550", epidemic: "#B3261E", declining: "#8E7CC3",
};
export const PHASE_ORDER: Phase[] = ["epidemic", "watch", "declining", "endemic", "sporadic", "inactive", "no_data"];

export const S_TXT = {
  fa: {
    title: "هشدار زودهنگام شیوع", disease: "بیماری", asOf: "تا هفته‌ی", timeMachine: "ماشین زمان",
    timeNote: "فقط با داده‌هایی که تا آن هفته در دسترس بود محاسبه می‌شود.",
    stale: "آخرین داده‌ی این مجموعه {n} هفته قدیمی است؛ این صفحه وضعیت امروز را نشان نمی‌دهد.",
    rules: "قاعده‌ها", countries: "کشورها", phase: "وضعیت", trend: "روند", ratio: "نسبت به حد انتظار",
    last: "آخرین هفته", rising: "صعودی", falling: "نزولی", flat: "ثابت", unknown: "نامشخص",
    pick: "یک کشور را انتخاب کنید.", forecast: "پیش‌بینی ۴ هفته", observed: "مشاهده‌شده",
    expected: "مورد انتظار", upper: "حد بالا", unreliable: "این پیش‌بینی از ساده‌ترین مدل (تکرار آخرین مقدار) بهتر نبود؛ فقط راهنمای تقریبی است.",
    reliable: "پیش‌بینی در آزمون گذشته‌نگر از مدل ساده بهتر بود.", batch: "گزارش دسته‌ای: میانگین ۴ هفته استفاده شد.",
    intro: "نخستین مورد", r: "عدد بازتولید (تقریبی)", noSeries: "داده‌ای برای نمایش نیست.",
    empty: "هنوز داده‌ی هفتگی بارگذاری نشده. دستور etl.run surv را اجرا کنید.",
    legend: "راهنما", board: "نمای کلی بیماری‌ها", reporting: "کشور گزارش‌دهنده", epi: "کشور با سیگنال",
    syntheticSource: "داده‌ی آزمایشی/ساختگی — برای تصمیم واقعی استفاده نشود", sourceData: "منبع داده" ,
    regions: "منطقه‌ی WHO", source: "منبع", mapLabel: "نقشه‌ی وضعیت کشورها", loading: "در حال بارگذاری…",
    table: "جدول کشورها (بر اساس شدت سیگنال)", reportQuality: "کامل‌بودن گزارش‌دهی", missingWeeks: "هفته‌های بدون گزارش متوالی", adequate: "مناسب", limited: "محدود", batchReported: "گزارش دسته‌ای", insufficientHistory: "سابقه ناکافی",
  },
  en: {
    title: "Outbreak early warning", disease: "Disease", asOf: "As of week", timeMachine: "Time machine",
    timeNote: "Computed using only the data that was available up to that week.",
    stale: "The newest data in this set is {n} weeks old; this page does not show today's situation.",
    rules: "Rules", countries: "Countries", phase: "Status", trend: "Trend", ratio: "vs expected limit",
    last: "Latest week", rising: "Rising", falling: "Falling", flat: "Flat", unknown: "Unknown",
    pick: "Select a country.", forecast: "4-week forecast", observed: "Observed",
    expected: "Expected", upper: "Upper limit", unreliable: "This forecast did not beat the simplest model (repeat the last value); treat it as a rough guide only.",
    reliable: "In back-testing this forecast beat the simple model.", batch: "Batch reporting detected: a 4-week mean was used.",
    intro: "First case", r: "Reproduction number (indicative)", noSeries: "No data to show.",
    empty: "No weekly data loaded yet. Run etl.run surv.",
    legend: "Legend", board: "Disease overview", reporting: "reporting countries", epi: "countries with a signal",
    syntheticSource: "Synthetic test data — do not use for real-world decisions", sourceData: "Data source",
    regions: "WHO regions", source: "Source", mapLabel: "Country status map", loading: "Loading…",
    table: "Countries (by signal strength)", reportQuality: "Reporting completeness", missingWeeks: "Consecutive weeks without reports", adequate: "Adequate", limited: "Limited", batchReported: "Batch reported", insufficientHistory: "Insufficient history",
  },
};

export interface SourceProfile {
  code: string; name: string; is_synthetic: boolean; url: string | null;
  license: string | null; citation: string | null; countries: number;
  observed_points: number; expected_points: number; completeness: number | null;
  latest_observation: string | null; weeks_since_latest: number | null;
  freshness_band: "recent" | "delayed" | "stale" | "unknown";
  provenance_complete: boolean; profile_scope: "synthetic" | "observed";
}
export interface SourceProfilesResp {
  disease: string; as_of: string; note: string; sources: SourceProfile[];
}

export interface SourceMonitoringFlag { code: string; severity: "notice" | "warning"; message: string }
export interface SourceMonitoringRow {
  code: string; name: string; countries: number; freshness_band: string;
  completeness: number | null; flags: SourceMonitoringFlag[]; status: "ok" | "notice" | "warning";
}
export interface SourceMonitoringResp {
  disease: string; as_of: string; scope: "current_snapshot"; note: string;
  rules: { stale_after_weeks: number; delayed_after_weeks: number; minimum_completeness: number };
  excluded_synthetic_sources: number; sources: SourceMonitoringRow[];
}

export interface SourceHistorySnapshot {
  captured_at: string; countries: number; observed_points: number; expected_points: number;
  completeness: number | null; latest_observation: string | null;
}
export interface SourceHistoryChange { code: string; delta?: number; severity: "notice" | "warning" }
export interface SourceHistoryRow {
  code: string; name: string; snapshots: SourceHistorySnapshot[];
  changes: SourceHistoryChange[]; has_baseline: boolean;
}
export interface SourceHistoryResp {
  disease: string; scope: "persisted_snapshots"; note: string; sources: SourceHistoryRow[];
}

export interface SourceReadinessComponent {
  key: "freshness" | "completeness" | "provenance"; label: string;
  score: number | null; weight: number; basis: string;
}
export interface SourceReadinessRow {
  code: string; name: string; operational_readiness_index: number | null;
  band: "strong" | "moderate" | "limited" | "not_assessable";
  countries: number; latest_observation: string | null; completeness: number | null;
  freshness_band: string; provenance_complete: boolean; components: SourceReadinessComponent[];
}
export interface SourceReadinessResp {
  disease: string; as_of: string; scope: "observed_sources_only"; note: string;
  weights: { freshness: number; completeness: number; provenance: number };
  bands: { strong_min: number; moderate_min: number };
  excluded_synthetic_sources: number; sources: SourceReadinessRow[];
}

export interface SourceObservatoryPoint {
  date: string; sources_reporting: number; source_country_pairs: number;
  observed_points: number; expected_points: number;
  mean_completeness: number | null; point_completeness: number | null;
}
export interface SourceObservatoryResp {
  disease: string; scope: "persisted_real_source_snapshots"; note: string;
  snapshots: number; timeline: SourceObservatoryPoint[];
}

export interface SourceAlert {
  alert_id: string; source_code: string; source_name: string;
  code: string; severity: "notice" | "warning"; status: "active" | "acknowledged" | "resolved";
  last_action?: { action: string; actor: string; note: string | null; created_at: string } | null;
  history?: { action: string; actor: string; note: string | null; created_at: string }[];
  message: string; observed_at: string; evidence: Record<string, string | number | null>;
}
export interface SourceAlertsResp {
  disease: string; scope: "read_only_operational_alerts"; note: string;
  active_count: number; alerts: SourceAlert[];
}
