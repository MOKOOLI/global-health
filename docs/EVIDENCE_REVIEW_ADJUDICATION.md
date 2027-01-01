# Independent evidence review and adjudication / بازبینی مستقل و داوری شواهد

## English

This module provides a version-bound human review protocol for a conflict candidate:

1. Two distinct reviewers submit independent dispositions bound to the exact evidence-graph digest and candidate digest.
2. Matching dispositions yield process consensus; different dispositions remain explicitly disputed.
3. A third, independent chair may issue a process disposition after disagreement, bound to the exact digest of the two prior reviews.
4. Every review is timestamped, uses controlled rationale codes and privacy-minimized reviewer references.

Dispositions describe how a review team classifies the evidence set (mixed, not comparable, insufficient, data-quality concern, etc.). They are **not findings of scientific truth**. A chair cannot change the underlying graph or erase the independent reviews.

The caller must authenticate reviewer identity and role, enforce authorization and persist submissions atomically. This pure module does not verify institutional credentials, provide secure storage, send invitations or expose an API.

## فارسی

این ماژول پروتکل بازبینی انسانی و نسخه‌محور برای یک مورد تعارض شواهد فراهم می‌کند:

۱. دو بازبین مستقل، تصمیم خود را به هش دقیق گراف شواهد و هش مورد تعارض متصل می‌کنند.
۲. تصمیم یکسان به توافق در فرایند بازبینی منجر می‌شود؛ تصمیم‌های متفاوت صریحاً در وضعیت اختلاف باقی می‌مانند.
۳. پس از اختلاف، داور سوم و مستقل می‌تواند تصمیم فرایندی صادر کند؛ این تصمیم به هش دقیق دو بازبینی قبلی متصل است.
۴. همه بازبینی‌ها زمان‌دارند، از کدهای دلیل کنترل‌شده استفاده می‌کنند و شناسه بازبین در آن‌ها حداقل و غیرشخصی است.

تصمیم‌ها فقط طبقه‌بندی تیم بازبینی از مجموعه شواهد را توصیف می‌کنند (شواهد مختلط، غیرقابل‌مقایسه، ناکافی، دارای نگرانی کیفیت و مانند آن). این تصمیم‌ها **حکم حقیقت علمی نیستند**. داور نمی‌تواند گراف اصلی را تغییر دهد یا بازبینی‌های مستقل را حذف کند.

فراخواننده ماژول باید هویت و نقش بازبین را احراز کند، مجوزها را اعمال کند و ثبت‌ها را به‌شکل اتمیک ذخیره کند. این ماژول مستقل، اعتبار سازمانی را تأیید نمی‌کند، ذخیره‌سازی امن فراهم نمی‌کند، دعوت‌نامه نمی‌فرستد و API ندارد.
