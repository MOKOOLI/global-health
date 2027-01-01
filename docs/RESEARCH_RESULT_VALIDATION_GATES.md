# Research result validation gates / دروازه‌های اعتبارسنجی خروجی پژوهش

## Purpose / هدف

This module validates the metadata contract for a completed research execution before a caller can consider an output for review or publication. It binds the result to the exact successful job, immutable job-spec digest, dataset snapshot, methodology, parameters and execution result digest.

این ماژول قرارداد فراداده‌ای خروجی یک اجرای موفق را پیش از ورود به بازبینی یا انتشار بررسی می‌کند و خروجی را به job، snapshot داده، روش‌شناسی، پارامترها و digest اجرای دقیق متصل نگه می‌دارد.

## Gates / کنترل‌ها

- **Execution binding:** organization, job ID, immutable job-spec digest, snapshot, methodology, parameters and result digest must exactly match the successful execution record.
- **Evidence integrity:** evidence IDs are unique; synthetic provenance is explicit and synthetic observations are blocked from being represented as observed surveillance.
- **Surveillance eligibility:** only records explicitly marked as surveillance series are tested against the trailing 26-week window; they require at least 8 observed weeks and 70% coverage. A different window is not silently accepted. Imputed weeks cannot contribute to eligibility.
- **Scientific disclosure:** summary, methodology, limitations and uncertainty disclosures are required. Estimated/modelled evidence remains explicitly typed. Clinical-decision claims are blocked; this workspace is not a patient-specific decision tool.
- **Output controls:** allowlisted formats, basename-only filenames, per-file and aggregate byte budgets, unique output IDs, SHA-256 file digests and a deterministic output-descriptor manifest digest.
- **Licensing:** public outputs are blocked unless every evidence source has a human-verified license status. Internal research may retain unverified/restricted statuses with explicit provenance.

- **اتصال به اجرا:** سازمان و تمام digestهای ورودی و خروجی باید دقیقاً با اجرای موفق یکسان باشند.
- **سلامت شواهد:** شواهد مصنوعی نباید به‌عنوان مشاهده واقعی معرفی شوند.
- **کیفیت پایش:** برای سری پایش، پنجره ۲۶ هفته‌ای، حداقل ۸ هفته مشاهده واقعی و پوشش حداقل ۷۰٪ لازم است؛ هفته‌های برآوردشده جایگزین مشاهده واقعی نمی‌شوند.
- **افشای علمی:** روش، محدودیت‌ها و عدم‌قطعیت باید شفاف باشند؛ ادعای تصمیم‌گیری بالینی یا فردمحور پذیرفته نیست.
- **خروجی:** قالب‌های مجاز، نام فایل امن، سقف حجم، digest و manifest قطعی کنترل می‌شوند.
- **مجوز:** انتشار عمومی تا تأیید انسانی مجوز تمام منابع مسدود است.

## Important boundary / مرز مهم

A successful gate means only that the supplied metadata satisfies these declared contracts. It does **not** inspect file bytes, reproduce the computation, establish causal inference, validate epidemiological assumptions, calibrate prediction quality, certify clinical accuracy, or grant legal redistribution rights. The caller must hash actual file bytes, validate formats and schemas, sandbox parsers, independently review science and licensing, and persist gate decisions atomically.

موفقیت این دروازه صرفاً انطباق فراداده با قراردادهای تعریف‌شده را نشان می‌دهد؛ نه صحت علمی، اپیدمیولوژیک یا بالینی را تأیید می‌کند و نه مجوز بازنشر قانونی ایجاد می‌کند. لایه یکپارچه‌سازی باید بایت واقعی فایل‌ها را hash کند، ساختار فایل را بررسی کند و بازبینی علمی و مجوز را جداگانه انجام دهد.

No queue, worker, storage, API, database migration, Neon access, production deployment, payment or billing integration is introduced.
