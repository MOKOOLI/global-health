# Source quality assessment / ارزیابی کیفیت منابع

## English

This module produces explainable **operational metadata dimensions** for a source:

- **Provenance completeness:** presence of provider identity, dataset version, methodology, retrieval timestamp, and terms URL.
- **Freshness:** age of the latest observation, using explicit 7/14/21/35-day bands.
- **Temporal coverage:** for surveillance sources only, observed weeks in the fixed trailing 26-week window. Eligibility requires at least 8 observed weeks and at least 70% coverage.
- **Continuity:** longest consecutive observation gap, reported separately from coverage.

Synthetic surveillance sources, non-26-week surveillance windows, insufficient observed coverage, and imputed surveillance weeks are excluded. Long gaps, incomplete provenance, and stale sources are review conditions. Non-surveillance evidence is not forced through surveillance thresholds.

**No composite score is calculated.** The dimensions must remain visible independently; do not collapse them into a scientific-validity or clinical-confidence number. These are operational metadata checks, not evidence that a source is unbiased, representative, epidemiologically valid, or clinically reliable.

Licensing is independent. A verified license does not improve operational scores, and good operational metadata does not grant reuse rights. Public release still requires a separate human-verified license decision for every source.

The module is pure Python: no API, database, storage, worker, Neon, or deployment integration.

## فارسی

این ماژول فقط ابعاد قابل‌توضیح **آمادگی عملیاتی و فراداده‌ای منبع** را ارزیابی می‌کند:

- **کامل‌بودن منشأ:** وجود هویت ارائه‌دهنده، نسخه داده، روش‌شناسی، زمان دریافت و نشانی شرایط استفاده.
- **تازگی:** فاصله آخرین مشاهده تا زمان ارزیابی، با بازه‌های صریح ۷، ۱۴، ۲۱ و ۳۵ روز.
- **پوشش زمانی:** فقط برای سری‌های پایش، تعداد هفته‌های مشاهده‌شده در پنجره ثابت ۲۶ هفته‌ای. شرط عبور حداقل ۸ هفته مشاهده واقعی و حداقل ۷۰٪ پوشش است.
- **پیوستگی:** طولانی‌ترین شکاف متوالی، جدا از میزان پوشش گزارش می‌شود.

منابع مصنوعی، پنجره غیر۲۶هفته‌ای پایش، پوشش ناکافی و هفته‌های برآوردشده/جایگزین‌شده برای احراز صلاحیت پایش، حذف می‌شوند. شکاف طولانی، منشأ ناقص و کهنگی منبع نیازمند بازبینی‌اند. شواهد غیرپایشی به‌اشتباه مشمول آستانه‌های پایش نمی‌شوند.

**هیچ امتیاز ترکیبی ساخته نمی‌شود.** ابعاد باید جداگانه نمایش داده شوند و نباید به عددی برای اعتبار علمی یا اطمینان بالینی تبدیل شوند. این بررسی فراداده‌ای، بی‌طرفی، نمایندگی جمعیت، اعتبار اپیدمیولوژیک یا قابلیت اتکای بالینی منبع را اثبات نمی‌کند.

مجوز استفاده مستقل است: مجوز تأییدشده امتیاز عملیاتی را بالا نمی‌برد و فراداده عملیاتی خوب نیز حق بازنشر ایجاد نمی‌کند. انتشار عمومی همچنان به تأیید انسانی مجوز تک‌تک منابع نیاز دارد.

این بخش صرفاً یک ماژول پایتون مستقل است و به API، پایگاه داده، ذخیره‌سازی، worker، Neon یا استقرار متصل نیست.
