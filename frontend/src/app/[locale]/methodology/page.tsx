import type { Metadata } from "next";
const SITE="https://global-health-nu.vercel.app";
export async function generateMetadata({params}:{params:Promise<{locale:string}>}):Promise<Metadata>{
 const {locale}=await params; const fa=locale==="fa"; const title=fa?"روش‌شناسی، کیفیت و استناد | اطلس سلامت جهانی":"Methods, Data Quality & Citation | Global Health Atlas";
 const description=fa?"راهنمای تفسیر شاخص‌ها، پوشش کشورها، داده‌های گمشده، منشأ داده، مقایسه‌پذیری و استناد علمی.":"How to interpret indicators, country coverage, missingness, provenance, comparability and scientific citations.";
 const path="/methodology"; return {title,description,alternates:{canonical:`${SITE}/${locale}${path}`,languages:{fa:`${SITE}/fa${path}`,en:`${SITE}/en${path}`,"x-default":`${SITE}/en${path}`}},openGraph:{type:"article",siteName:"Global Health Atlas",title,description,url:`${SITE}/${locale}${path}`,locale:fa?"fa_IR":"en_US"},twitter:{card:"summary",title,description}};
}
export default async function MethodologyPage({params}:{params:Promise<{locale:string}>}){
 const {locale}=await params; const fa=locale==="fa";
 const sections=fa?[
 ["دامنه داده‌ها","اطلس داده‌ها و شاخص‌های ثبت‌شده را برای کاوش و مقایسه توصیفی نمایش می‌دهد. وجود شاخص به معنای پوشش کامل همه کشورها، سال‌ها یا جمعیت‌ها نیست."],
 ["پوشش و داده‌های گمشده","تعداد کشورها و مشاهدات، بازه زمانی و وضعیت کیفیت را بررسی کنید. نبود مشاهده صفر نیست و نباید با صفر جایگزین شود. خلاصه‌های منطقه‌ای فقط از مشاهدات موجود محاسبه می‌شوند."],
 ["مقایسه‌پذیری","تعریف شاخص، واحد، روش گردآوری، سال مرجع، جمعیت هدف و استانداردسازی سنی ممکن است متفاوت باشد؛ رتبه‌بندی بدون کنترل این تفاوت‌ها گمراه‌کننده است."],
 ["روندها و عدم‌قطعیت","تحلیل روند و ناهنجاری اکتشافی است. شیب خطی، R²، مقدار p تقریبی و تغییر سطح به‌تنهایی علیت یا شواهد قطعی ایجاد نمی‌کنند. خودهمبستگی و تغییر روش اندازه‌گیری بر نتایج اثر می‌گذارند."],
 ["منشأ و مجوز","منبع اصلی، مجوز، نسخه، تاریخ دسترسی و روش را در شناسنامه شاخص و فراداده خروجی بررسی کنید. اطلاعات ناموجود را نامشخص بدانید و حدس نزنید."],
 ["استناد و بازتولیدپذیری","نام و کد شاخص، محدوده جغرافیایی، سال‌ها، تاریخ دریافت، منبع اصلی، نسخه و روش محاسبه را ثبت و خروجی داده را همراه فراداده نگهداری کنید."],
 ["استفاده مسئولانه","اطلس ابزار پژوهشی و توصیفی است، نه ابزار تشخیص، پیش‌بینی بالینی فردی یا توصیه درمان. تصمیم‌های سلامت عمومی به بررسی متخصص و شواهد مستقل نیاز دارند."]
 ]:[
 ["Scope of data","The Atlas presents registered datasets and indicators for exploration and descriptive comparison. An indicator appearing in the Atlas does not imply complete coverage across countries, years or populations."],
 ["Coverage and missingness","Inspect available countries, observations, time span and quality flags. An absent observation is not zero. Regional summaries use available observations only."],
 ["Comparability","Indicator definitions, units, collection methods, reference years, populations and age standardisation may differ. Unadjusted league tables can be misleading."],
 ["Trends and uncertainty","Trend and anomaly diagnostics are exploratory. A linear slope, R-squared, approximate p-value or level shift alone does not establish causality or definitive evidence. Serial correlation and measurement changes may affect results."],
 ["Provenance and licensing","Inspect the original source, licence, version, access date and methods in the indicator provenance record and exported metadata. Treat missing source or licence details as unknown."],
 ["Citation and reproducibility","Record indicator name and code, geography, years, retrieval date, original source, data version and calculation method. Preserve exports with their metadata."],
 ["Responsible use","The Atlas is a research and descriptive tool, not an individual diagnostic, clinical prediction or treatment recommendation system. Public-health decisions require expert review and independent evidence."]
 ];
 const schema={"@context":"https://schema.org","@type":"TechArticle",headline:fa?"روش‌شناسی اطلس سلامت جهانی":"Global Health Atlas methodology",description:fa?"راهنمای تفسیر داده‌ها، کیفیت و استناد.":"Guidance for data interpretation, quality and citation.",inLanguage:locale,publisher:{"@type":"Organization",name:"Global Health Atlas"},mainEntityOfPage:`${SITE}/${locale}/methodology`};
 return <main className="shell page prose"><script type="application/ld+json" dangerouslySetInnerHTML={{__html:JSON.stringify(schema).replace(/</g,"\\u003c")}}/><p className="eyebrow">{fa?"شفافیت علمی · روش‌ها · بازتولیدپذیری":"SCIENTIFIC TRANSPARENCY · METHODS · REPRODUCIBILITY"}</p><h1>{fa?"روش‌شناسی و راهنمای استناد":"Methods, interpretation & citation"}</h1><p className="lead">{fa?"راهنمای استفاده دقیق، شفاف و مسئولانه از داده‌های اطلس در پژوهش و تحلیل سلامت عمومی.":"A framework for accurate, transparent and responsible use of Atlas data."}</p>{sections.map(([title,body],i)=><section key={title}><h2>{i+1}. {title}</h2><p>{body}</p></section>)}<h2>{fa?"منابع کاربردی":"Useful resources"}</h2><ul><li><a href={`/${locale}/coverage`}>{fa?"پوشش داده‌ها":"Data coverage"}</a></li><li><a href={`/${locale}/provenance`}>{fa?"منشأ داده":"Data provenance"}</a></li><li><a href={`/${locale}/data-quality`}>{fa?"کیفیت داده":"Data quality"}</a></li><li><a href={`/${locale}/research-report`}>{fa?"گزارش‌ساز پژوهشی":"Research report builder"}</a></li><li><a href={`/${locale}/api-guide`}>API guide</a></li></ul><p className="muted small">{fa?"محدودیت‌های اختصاصی هر شاخص در شناسنامه همان شاخص اولویت دارد.":"Indicator-specific provenance and limitations take precedence over this general guidance."}</p></main>;
}
