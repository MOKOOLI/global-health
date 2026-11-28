import type { MetadataRoute } from "next";
const BASE="https://global-health-nu.vercel.app";
const routes=["","explore","surveillance","compare","viz","learn","student-hub","tools","data","about","resources","trust","ask","contribute"] as const;
const diseaseSlugs=["tuberculosis","hiv-aids","malaria","cholera","covid-19","measles","dengue","mpox","influenza","diabetes","stroke","hypertension","breast-cancer","lung-cancer","copd","asthma","hepatitis-b","hepatitis-c","rabies","typhoid-fever"];
const countries=["USA","GBR","FRA","DEU","IRN","JPN","BRA","IND","CHN","CAN","AUS","TUR","PAK","KEN","NGA","ZAF","EGY","ITA","ESP","MEX","IDN","KOR","RUS","ARG","CHE","SWE","NOR","ETH","GHA","BGD"];
function paired(url:string,priority:number):MetadataRoute.Sitemap{return ["fa","en"].map(lang=>({url:`${BASE}/${lang}${url}`,priority,changeFrequency:"monthly" as const,alternates:{languages:{fa:`${BASE}/fa${url}`,en:`${BASE}/en${url}`,"x-default":`${BASE}/en${url}`}}})) as MetadataRoute.Sitemap;}
export default function sitemap():MetadataRoute.Sitemap{return [...routes.flatMap(r=>paired(r?`/${r}`:"",r===""?1:["explore","surveillance","compare","tools","data"].includes(r)?0.85:0.7)),...diseaseSlugs.flatMap(s=>paired(`/disease/${s}`,0.65)),...countries.flatMap(c=>paired(`/country/${c}`,0.6))];}
