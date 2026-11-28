import type { MetadataRoute } from "next";
const BASE="https://global-health-nu.vercel.app";
const routes=["","explore","surveillance","compare","viz","learn","student-hub","tools","data","about","resources","trust","ask","contribute","api-guide","coverage","research-workspace","data-quality","research-studio","data-gap-observatory","research-export-builder","evidence-tracker","trend-explorer","academy","collaboration"] as const;
const diseaseSlugs=["tuberculosis","hiv-aids","malaria","cholera","covid-19","measles","dengue","mpox","influenza","diabetes","stroke","hypertension","breast-cancer","lung-cancer","copd","asthma","hepatitis-b","hepatitis-c","rabies","typhoid-fever"];
const countries=["USA","GBR","FRA","DEU","IRN","JPN","BRA","IND","CHN","CAN","AUS","TUR","PAK","KEN","NGA","ZAF","EGY","ITA","ESP","MEX","IDN","KOR","RUS","ARG","CHE","SWE","NOR","ETH","GHA","BGD"];
function paired(url:string,priority:number):MetadataRoute.Sitemap{return ["fa","en"].map(lang=>({url:`${BASE}/${lang}${url}`,priority,changeFrequency:"monthly" as const,alternates:{languages:{fa:`${BASE}/fa${url}`,en:`${BASE}/en${url}`,"x-default":`${BASE}/en${url}`}}})) as MetadataRoute.Sitemap;}
export default async function sitemap():Promise<MetadataRoute.Sitemap>{
 const base=process.env.API_URL||process.env.BACKEND_URL||"http://localhost:8000";
 let diseases=diseaseSlugs, countryCodes=countries;
 try {const [d,c]=await Promise.all([fetch(`${base}/api/diseases?only_with_data=true&lang=en`,{cache:"no-store"}),fetch(`${base}/api/countries?lang=en`,{cache:"no-store"})]);if(d.ok){const rows=await d.json();if(Array.isArray(rows)&&rows.length)diseases=rows.map((x:any)=>String(x.slug)).filter(Boolean);}if(c.ok){const rows=await c.json();if(Array.isArray(rows)&&rows.length)countryCodes=rows.map((x:any)=>String(x.iso3).toUpperCase()).filter(Boolean);}}catch{/* retain conservative curated fallback when backend is unavailable during build */}
 return [...routes.flatMap(r=>paired(r?`/${r}`:"",r===""?1:["explore","surveillance","compare","tools","data"].includes(r)?0.85:0.7)),...diseases.flatMap(s=>paired(`/disease/${s}`,0.65)),...countryCodes.flatMap(c=>paired(`/country/${c}`,0.6))];}
