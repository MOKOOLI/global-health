# Evidence coverage and research-gap assessment / پوشش شواهد و ارزیابی شکاف پژوهش

## English

This module measures evidence coverage against an explicit, caller-declared scope manifest. A scope cell is an exact combination of claim, population, geography, period, outcome, measure and unit.

### What it reports
- Covered and uncovered declared scope cells.
- Evidence IDs and distinct source IDs per cell.
- Separate counts for reported, estimated and modelled evidence.
- Separate polarity counts: supports, refutes and neutral.
- Synthetic evidence IDs, kept separate and excluded from observed coverage.
- Deterministic graph, scope and report digests.

### Interpretation safeguards
- A gap means **no non-synthetic evidence was identified in the supplied graph for that declared cell**. It does not mean the disease, exposure, association or effect is absent.
- The denominator is only the scope supplied by the caller. It is not a claim that all relevant geographies, populations or periods have been enumerated.
- Polarity is declared metadata. It is not inferred from abstracts or full text and is not a scientific verdict.
- Mixed polarity is a flag for further appraisal, not an automatic contradiction or meta-analysis.
- Coverage is not source quality, representativeness, certainty, clinical validity or license clearance.
- No missing data is imputed. No external source is queried.

This is a pure domain foundation. Persistence, authenticated scope ownership, source ingestion, reviewer workflow and public UI integration are not implemented here.

## فارسی

این ماژول پوشش شواهد را در برابر یک دامنه صریح و اعلام‌شده توسط فراخواننده اندازه‌گیری می‌کند. هر خانه دامنه ترکیبی دقیق از ادعا، جمعیت، جغرافیا، دوره، پیامد، معیار و واحد است.

### خروجی‌ها
- تعداد خانه‌های دارای شواهد و فاقد شواهد در دامنه اعلام‌شده.
- شناسه شواهد و منابع مستقل برای هر خانه.
- شمارش جداگانه شواهد گزارش‌شده، برآوردشده و مدل‌سازی‌شده.
- شمارش جداگانه جهت اعلام‌شده شواهد: حمایت، رد و خنثی.
- شناسه شواهد مصنوعی که جدا نگه داشته می‌شوند و در پوشش مشاهده‌شده محاسبه نمی‌شوند.
- هش قطعی گراف، دامنه و گزارش.

### محدودیت‌های تفسیر
- شکاف یعنی **در گراف ارائه‌شده برای آن خانه از دامنه اعلام‌شده، شاهد غیرمصنوعی شناسایی نشده است**. این موضوع به معنای نبود بیماری، مواجهه، ارتباط یا اثر نیست.
- مخرج محاسبه فقط دامنه‌ای است که فراخواننده ارائه کرده؛ این محاسبه ادعا نمی‌کند همه جغرافیاها، جمعیت‌ها یا دوره‌های مرتبط فهرست شده‌اند.
- جهت شواهد، فراداده‌ای است که انسان یا منبع اعلام کرده؛ از چکیده یا متن کامل به‌صورت خودکار استنباط نمی‌شود و حکم علمی نیست.
- جهت‌های مختلط فقط علامتی برای ارزیابی بیشترند، نه تناقض قطعی یا فراتحلیل خودکار.
- پوشش با کیفیت منبع، نمایندگی، قطعیت، اعتبار بالینی یا مجوز بازنشر یکسان نیست.
- داده مفقود جای‌گذاری نمی‌شود و هیچ منبع خارجی فراخوانی نمی‌شود.

این ماژول یک زیربنای مستقل دامنه است. ذخیره‌سازی، احراز مالکیت دامنه، ورود منابع، گردش کار بازبین و اتصال به رابط عمومی در این مرحله پیاده‌سازی نشده‌اند.


An empty scope cell is not a zero-valued observation. Do not plot or export it as zero; preserve it as an explicit coverage gap unless a separately sourced observation exists.

خانه خالی در دامنه، مشاهده با مقدار صفر نیست. آن را به‌صورت صفر در نمودار یا خروجی نمایش ندهید؛ تا زمانی که مشاهده‌ای مستقل و مستند وجود ندارد، باید به‌عنوان شکاف پوشش باقی بماند.
