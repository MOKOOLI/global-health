"use client";

import { useState } from "react";
import { useLocale } from "@/lib/i18n";

export default function ResearchAccessForm() {
  const { locale } = useLocale();
  const fa = locale === "fa";
  const [values, setValues] = useState({ name: "", email: "", institution: "", research_area: "", purpose: "", expected_volume: "unknown", website: "" });
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  function change(field: keyof typeof values, value: string) { setValues((old) => ({ ...old, [field]: value })); }
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError(""); setMessage("");
    try {
      const response = await fetch("/api/developer/access-requests", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(values),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Request could not be submitted.");
      setMessage(fa ? "درخواست شما ثبت شد و برای بررسی دستی ارسال شد." : "Your application has been received for manual review.");
      setValues({ name: "", email: "", institution: "", research_area: "", purpose: "", expected_volume: "unknown", website: "" });
    } catch (e) {
      setError(e instanceof Error ? e.message : (fa ? "ارسال درخواست ناموفق بود." : "Submission failed."));
    } finally { setBusy(false); }
  }
  return <section className="developer-card developer-access">
    <span className="developer-kicker">05 / RESEARCH ACCESS</span>
    <h2>{fa ? "درخواست دسترسی پژوهشی" : "Apply for research API access"}</h2>
    <p>{fa ? "پژوهشگران، دانشگاه‌ها و گروه‌های علمی می‌توانند برای سهمیه دانشگاهی درخواست دهند. همه درخواست‌ها دستی بررسی می‌شوند؛ ثبت درخواست به‌معنای تأیید یا صدور کلید نیست." : "Researchers, universities and scientific teams can request an academic API tier. Every application is reviewed manually; submission does not guarantee approval or issue a key."}</p>
    <form className="developer-access-form" onSubmit={submit}>
      <label>{fa ? "نام و نام خانوادگی" : "Full name"}<input required minLength={2} maxLength={120} value={values.name} onChange={(e) => change("name", e.target.value)} /></label>
      <label>{fa ? "ایمیل سازمانی یا پژوهشی" : "Research or institutional email"}<input required type="email" maxLength={254} value={values.email} onChange={(e) => change("email", e.target.value)} /></label>
      <label>{fa ? "دانشگاه / مؤسسه" : "University / institution"}<input required minLength={2} maxLength={180} value={values.institution} onChange={(e) => change("institution", e.target.value)} /></label>
      <label>{fa ? "حوزه پژوهش" : "Research area"}<input required minLength={2} maxLength={120} value={values.research_area} onChange={(e) => change("research_area", e.target.value)} placeholder={fa ? "مثلاً سلامت جهانی، سلامت دیجیتال، مدل‌سازی" : "e.g. global health, digital health, modelling"} /></label>
      <label>{fa ? "حجم تقریبی درخواست‌ها" : "Expected API volume"}<select value={values.expected_volume} onChange={(e) => change("expected_volume", e.target.value)}><option value="unknown">{fa ? "هنوز مشخص نیست" : "Not sure yet"}</option><option value="low">{fa ? "کم" : "Low"}</option><option value="moderate">{fa ? "متوسط" : "Moderate"}</option><option value="high">{fa ? "زیاد" : "High"}</option></select></label>
      <label className="developer-access-purpose">{fa ? "هدف و روش استفاده (حداقل ۳۰ نویسه)" : "Research purpose and intended use (at least 30 characters)"}<textarea required minLength={30} maxLength={3000} rows={5} value={values.purpose} onChange={(e) => change("purpose", e.target.value)} /></label>
      <div className="developer-access-trap" aria-hidden="true"><label>Website<input tabIndex={-1} autoComplete="off" value={values.website} onChange={(e) => change("website", e.target.value)} /></label></div>
      <button className="button button-primary" type="submit" disabled={busy}>{busy ? (fa ? "در حال ارسال…" : "Submitting…") : (fa ? "ثبت درخواست پژوهشی" : "Submit research application")}</button>
    </form>
    {error && <p className="developer-error" role="alert">{error}</p>}
    {message && <p className="developer-access-success" role="status">{message}</p>}
    <p className="developer-security-note">{fa ? "فقط اطلاعات لازم برای بررسی درخواست دریافت می‌شود. از ارسال اطلاعات محرمانه یا داده‌های بیماران خودداری کنید. کلید API از طریق این فرم صادر نمی‌شود." : "Only information needed to review the application is collected. Do not submit confidential material or patient data. This form never issues API keys."}</p>
  </section>;
}
