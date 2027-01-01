# Evidence graph and conservative conflict discovery / گراف شواهد و کشف محتاطانه تعارض

## English

The typed graph connects claims, evidence, sources, datasets, methodologies and analysis results. Edges are validated against endpoint types and polarity. Derived-from edges must be acyclic. Graph snapshots have deterministic content digests independent of input ordering.

Conflict discovery is intentionally conservative. It returns a **review candidate**, not a contradiction verdict, only when non-synthetic evidence records declare opposing support/refutation polarity for the same normalized claim and exactly matching population, geography, period, outcome, measure and unit. It does not infer polarity from prose, pool effect sizes, assess bias, rank studies, or resolve disagreement. Missing context prevents a match rather than being guessed.

Synthetic evidence cannot be labelled as supporting or refuting real-world claims. Reported, estimated and modelled evidence remain explicitly distinct. Source licensing and source operational status are not converted into scientific quality.

## فارسی

گراف نوع‌دار، ادعاها، شواهد، منابع، مجموعه‌داده‌ها، روش‌شناسی‌ها و نتایج تحلیل را به یکدیگر متصل می‌کند. نوع دو سر هر رابطه و جهت شواهد اعتبارسنجی می‌شود و روابط «مشتق‌شده از» نباید چرخه داشته باشند. هش محتوای گراف با ترتیب ورودی مستقل و قطعی است.

کشف تعارض عمداً محافظه‌کارانه است. فقط زمانی یک **مورد نیازمند بازبینی** تولید می‌شود که شواهد غیرمصنوعی با جهت‌های مخالفِ حمایت/رد، درباره ادعای نرمال‌شده و با جمعیت، جغرافیا، دوره، پیامد، معیار و واحد کاملاً یکسان وجود داشته باشند. سامانه از متن آزاد جهت شواهد را حدس نمی‌زند، اندازه اثرها را تجمیع نمی‌کند، سوگیری را نمی‌سنجد، مطالعات را رتبه‌بندی نمی‌کند و اختلاف را حل نمی‌کند. نبود زمینه کافی به معنی عدم تطبیق است، نه مجوز حدس‌زدن.

شواهد مصنوعی نمی‌توانند به‌عنوان حمایت یا رد ادعاهای جهان واقعی برچسب بخورند. شواهد گزارش‌شده، برآوردی و مدل‌سازی‌شده جدا می‌مانند. وضعیت مجوز و آمادگی عملیاتی منبع نیز به شاخص کیفیت علمی تبدیل نمی‌شود.

## Operational boundary

This is a pure domain model, not a production knowledge graph. It has no database, API, graph database, embeddings, LLM inference, ingestion pipeline, or UI integration. Human review is required before scientific interpretation or publication.
