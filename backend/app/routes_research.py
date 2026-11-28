from __future__ import annotations
import csv, io
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload
from .db import get_db
from .models import Country, Disease, Indicator, Observation, Source

router = APIRouter(prefix="/api")

@router.get('/coverage')
def coverage(lang: str = 'en', db: Session = Depends(get_db)):
    total_countries = db.scalar(select(func.count()).select_from(Country)) or 0
    items=[]
    stmt=select(Indicator).options(joinedload(Indicator.source),joinedload(Indicator.disease)).order_by(Indicator.name_en)
    for ind in db.scalars(stmt):
        agg=db.execute(select(func.count(Observation.id),func.count(func.distinct(Observation.country_iso3)),func.min(Observation.year),func.max(Observation.year),func.count(func.distinct(Observation.year))) .where(Observation.indicator_id==ind.id)).one()
        nobs,ncountries,ymin,ymax,nyears=agg
        if not nobs: continue
        quality=db.execute(select(Observation.data_quality,func.count()).where(Observation.indicator_id==ind.id).group_by(Observation.data_quality)).all()
        quality_map={str(q):int(n) for q,n in quality}
        # transparent completeness score, not a scientific quality judgement
        country_pct=round(100*ncountries/total_countries,1) if total_countries else 0
        temporal_pct=round(100*min(nyears,10)/10,1)
        score=round(0.7*country_pct+0.3*temporal_pct)
        items.append(dict(code=ind.code,name=ind.name_fa if lang=='fa' and ind.name_fa else ind.name_en,disease=(ind.disease.name_fa if lang=='fa' and ind.disease and ind.disease.name_fa else ind.disease.name_en if ind.disease else None),countries=ncountries,country_total=total_countries,country_coverage_pct=country_pct,year_min=ymin,year_max=ymax,distinct_years=nyears,observations=nobs,quality_counts=quality_map,source=ind.source.name,source_license=ind.source.license,synthetic=bool(ind.source.is_synthetic),coverage_score=score,score_note='Descriptive index: 70% country coverage + 30% capped distinct-year coverage (10 years). Not a validity rating.' ))
    return dict(items=items,countries_total=total_countries,indicator_count=len(items),note='Coverage reflects rows currently loaded into the Atlas, not global availability at source. The score is descriptive and is not a scientific quality rating.')

@router.get('/research/export.csv')
def research_export(indicators: str = Query(...), countries: str = '', year_from: int|None=None, year_to: int|None=None, sex: str='ALL', age: str='ALL', db: Session=Depends(get_db)):
    codes=[x.strip() for x in indicators.split(',') if x.strip()][:100]
    isos=[x.strip().upper() for x in countries.split(',') if x.strip()][:250]
    stmt=select(Observation,Country,Indicator,Source).join(Country,Observation.country_iso3==Country.iso3).join(Indicator,Observation.indicator_id==Indicator.id).join(Source,Indicator.source_id==Source.id).where(Indicator.code.in_(codes),Observation.sex==sex,Observation.age_group==age)
    if isos: stmt=stmt.where(Observation.country_iso3.in_(isos))
    if year_from is not None: stmt=stmt.where(Observation.year>=year_from)
    if year_to is not None: stmt=stmt.where(Observation.year<=year_to)
    rows=db.execute(stmt.order_by(Indicator.code,Country.name_en,Observation.year)).all()
    buf=io.StringIO(); w=csv.writer(buf); w.writerow(['country_iso3','country_name','indicator_code','indicator','disease','year','sex','age_group','value','low','high','data_quality','source','source_license','synthetic_flag'])
    for o,c,i,s in rows: w.writerow([c.iso3,c.name_en,i.code,i.name_en,i.disease.name_en if i.disease else '',o.year,o.sex,o.age_group,o.value,o.low,o.high,o.data_quality,s.name,s.license or '', 'synthetic-demo-data' if s.is_synthetic else ''])
    return Response('\ufeff'+buf.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="global-health-research-export.csv"'})
