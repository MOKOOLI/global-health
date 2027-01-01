# Source audit trail and assessment comparison / زنجیره ممیزی منابع

## English

This package adds framework-independent audit primitives for a single source:

- Append-only event construction with SHA-256 hash links.
- Strictly increasing timezone-aware timestamps, unique event IDs, one source per chain, approved reason codes, and verified chain-head calculation.
- Privacy-minimized actor references; raw emails, names, access tokens, URLs, and free-form personal data are not accepted as actor identifiers.
- Immutable before/after assessment comparison that reports field-level changes for operational status, provenance, freshness, coverage, continuity, licensing and reason codes.
- Explicit significance labels keep surveillance, metadata, publication-gate and integrity changes separate.

The chain detects accidental or unauthorized edits when the trusted chain head is retained independently. It is **not tamper-proof** if an attacker can rewrite the entire chain and replace its head. Production use requires authenticated actor resolution, append-only durable storage, access controls, external anchoring of chain heads, retention policy and independent review.

This layer does not make decisions itself, infer reasons from raw data, or prove source truthfulness. It does not connect to the API, database, storage, email, workers, Neon or deployment.

## فارسی

این بسته ابزارهای مستقل از چارچوب اجرایی برای ممیزی یک منبع فراهم می‌کند:

- افزودن رویدادهای فقط‌الحاقی با پیوندهای هش SHA-256.
- زمان‌های دارای منطقه زمانی و کاملاً صعودی، شناسه یکتای رویداد، محدودیت هر زنجیره به یک منبع، کدهای دلیل مجاز و محاسبه سرزنجیره قابل‌اعتبارسنجی.
- ارجاع حداقلی و غیرشخصی به ثبت‌کننده؛ ایمیل، نام، توکن دسترسی، URL یا داده شخصی آزاد به‌عنوان شناسه ثبت‌کننده پذیرفته نمی‌شود.
- مقایسه تغییرناپذیر دو ارزیابی و گزارش تغییرات فیلدبه‌فیلد در وضعیت عملیاتی، منشأ، تازگی، پوشش، پیوستگی، مجوز و کدهای دلیل.
- برچسب اهمیت، تغییرات پایش، فراداده، مجوز انتشار و یکپارچگی را از یکدیگر جدا نگه می‌دارد.

این زنجیره در صورتی دستکاری را آشکار می‌کند که سرزنجیره معتبر در محل مستقلی نگهداری شود. اگر مهاجم بتواند کل زنجیره و سرزنجیره را بازنویسی کند، **ضددستکاری مطلق نیست**. استفاده عملیاتی نیازمند احراز هویت ثبت‌کننده، ذخیره‌سازی پایدار فقط‌الحاقی، کنترل دسترسی، ثبت مستقل سرزنجیره‌ها، سیاست نگهداری و بازبینی جداگانه است.

این لایه به‌تنهایی تصمیم نمی‌گیرد، از داده خام دلیل استخراج نمی‌کند و صحت منبع را اثبات نمی‌کند. هیچ اتصالی به API، پایگاه داده، ذخیره‌سازی، ایمیل، worker، Neon یا استقرار ندارد.
