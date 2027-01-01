# Research execution control plane / کنترل اجرای پژوهش

## Purpose / هدف

This module defines framework-independent contracts for submitting and governing reproducible research jobs. It binds each request to one organization, artifact version, content-addressed dataset snapshot, methodology digest, code revision, parameter digest and explicit resource budget.

این ماژول قراردادهای مستقل از چارچوب نرم‌افزاری را برای ثبت و کنترل اجرای پژوهش تعریف می‌کند. هر درخواست به سازمان، نسخه اثر پژوهشی، snapshot داده، روش‌شناسی، نسخه کد، پارامترها و سقف منابع مشخص متصل است.

## Lifecycle / چرخه وضعیت

`queued → claimed → running → succeeded | failed`

Retryable failures may enter `retry_wait` and become claimable after bounded exponential backoff. Cancellation is immediate for queued work; active work enters `cancel_requested` and must acknowledge cancellation under its current lease. Terminal jobs cannot be restarted.

خطاهای موقت می‌توانند با تأخیر نمایی محدود به `retry_wait` بروند. لغو کار صف‌شده فوری است؛ لغو کار فعال نیازمند تأیید worker دارای lease معتبر است. کار نهایی‌شده دوباره اجرا نمی‌شود.

## Safety invariants / تضمین‌های ایمنی

- Immutable job specifications are content-addressed; changing artifact, snapshot, methodology, code, parameters or limits changes the digest.
- Idempotency is scoped by `(organization_id, idempotency_key)`; reusing a key with a different specification is rejected.
- Worker leases expire. Every claim advances a fencing token; stale workers cannot start, heartbeat, complete or acknowledge cancellation after takeover.
- Attempts are bounded (1–8); retry classes are explicit and backoff is capped.
- Resource usage contains only bounded operational counters and tenant/job/worker references; it excludes query text, research payloads, patient data, email addresses and raw inputs.
- Resource counters are validated against the job's declared budget.

- مشخصات job تغییرناپذیر و دارای digest است.
- کلید idempotency در محدوده سازمان معنا دارد و استفاده مجدد با payload متفاوت رد می‌شود.
- lease دارای زمان انقضا و fencing token افزایشی است؛ worker قدیمی پس از takeover حق ثبت نتیجه ندارد.
- تعداد تلاش‌ها و backoff محدود است.
- ثبت مصرف منابع فاقد داده پژوهش، داده بیمار، متن پرس‌وجو و اطلاعات تماس است.

## Integration contract / قرارداد یکپارچه‌سازی

The caller must:
1. Authenticate the principal and authorize the organization, artifact and requested operation.
2. Persist job creation and idempotency index atomically.
3. Claim jobs with a transactional compare-and-swap or equivalent lock.
4. Persist every state transition atomically and enforce fencing tokens at the write boundary.
5. Keep worker credentials scoped, isolate execution environments, enforce OS/container resource limits and validate output before publication.
6. Store logs separately with redaction and retention controls; do not put secrets or research payloads in this domain record.

لایه یکپارچه‌سازی باید احراز هویت و مجوزها، ذخیره اتمیک، claim تراکنشی، کنترل fencing در مرز نوشتن، sandbox واقعی، محدودیت منابع سیستم‌عامل و اعتبارسنجی خروجی را پیاده‌سازی کند.

## Current scope and limitations / محدوده فعلی

This is a **pure domain foundation only**. It does not create a queue, execute code, start workers, persist state, authenticate users, enforce API routes, isolate tenants in a database, send notifications, or meter billable usage. In-memory callers must not treat these functions as a distributed lock or durable scheduler. A database-backed implementation requires a separately reviewed design and migration plan.

این قابلیت هنوز صف واقعی، worker، اجرای کد، persistence، احراز هویت، API، جداسازی دیتابیسی tenant یا صورتحساب ایجاد نمی‌کند. این توابع جایگزین قفل توزیع‌شده یا scheduler پایدار نیستند.

No Neon access, production database operation, paid service, deployment, billing or payment integration is part of this change. Source licensing and scientific validity gates remain independent and mandatory.
