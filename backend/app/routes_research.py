from __future__ import annotations
import csv, io
from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import Response
from sqlalchemy import func, select, or_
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


@router.get('/data-quality')
def data_quality_report(lang: str = 'en', db: Session = Depends(get_db)):
    """Transparent, rule-based data quality diagnostics; not a scientific validation."""
    total_obs = db.scalar(select(func.count()).select_from(Observation)) or 0
    total_ind = db.scalar(select(func.count()).select_from(Indicator)) or 0
    total_sources = db.scalar(select(func.count()).select_from(Source)) or 0
    missing_bounds = db.scalar(select(func.count()).select_from(Observation).where(Observation.low.is_(None) | Observation.high.is_(None))) or 0
    negative_values = db.scalar(select(func.count()).select_from(Observation).where(Observation.value < 0)) or 0
    year_outliers = db.scalar(select(func.count()).select_from(Observation).where(or_(Observation.year < 1900, Observation.year > 2100))) or 0
    classes = db.execute(select(Observation.data_quality, func.count()).group_by(Observation.data_quality)).all()
    class_counts = {str(k or 'unspecified'): int(v) for k, v in classes}
    sources = db.scalars(select(Source)).all()
    missing_licenses = sum(1 for s in sources if not (s.license or '').strip())
    missing_urls = sum(1 for s in sources if not (s.url or '').strip())
    synthetic_sources = sum(1 for s in sources if s.is_synthetic)
    issues = [
        dict(code='missing_uncertainty_bounds', count=int(missing_bounds), severity='info', description='Observations with one or both uncertainty bounds missing; bounds may not be applicable to every measure.'),
        dict(code='negative_values', count=int(negative_values), severity='review', description='Negative values detected; these may be valid for some metrics but should be reviewed.'),
        dict(code='year_out_of_range', count=int(year_outliers), severity='review', description='Years outside the broad 1900–2100 screening window.'),
        dict(code='sources_missing_license', count=int(missing_licenses), severity='review', description='Sources without a license field recorded in the Atlas.'),
        dict(code='sources_missing_url', count=int(missing_urls), severity='review', description='Sources without a URL recorded in the Atlas.'),
        dict(code='synthetic_sources', count=int(synthetic_sources), severity='info', description='Synthetic sources are explicitly flagged and should not be treated as observed population data.'),
    ]
    return dict(observations=total_obs, indicators=total_ind, sources=total_sources, data_quality_counts=class_counts, issues=issues, disclaimer='Automated screening only. It does not establish accuracy, comparability, representativeness, causal validity or fitness for clinical use. Review source documentation and methods before analysis.')


@router.get('/indicators/{code}/provenance')
def indicator_provenance(code: str, lang: str = 'en', db: Session = Depends(get_db)):
    """Per-indicator provenance, coverage and content fingerprint; no inferred source validation."""
    from .dataset import indicator_version

    ind = db.scalar(
        select(Indicator).options(joinedload(Indicator.source), joinedload(Indicator.disease))
        .where(Indicator.code == code)
    )
    if ind is None:
        from fastapi import HTTPException
        raise HTTPException(404, 'Unknown indicator')

    src = ind.source
    total_countries = db.scalar(select(func.count()).select_from(Country)) or 0
    overall = db.execute(
        select(
            func.count(Observation.id),
            func.count(func.distinct(Observation.country_iso3)),
            func.min(Observation.year),
            func.max(Observation.year),
            func.max(Observation.retrieved_at),
        ).where(Observation.indicator_id == ind.id)
    ).one()
    n_obs, n_countries, year_min, year_max, last_retrieved = overall

    country_rows = db.execute(
        select(
            Country.iso3, Country.name_en, Country.name_fa,
            func.count(Observation.id), func.min(Observation.year), func.max(Observation.year),
            func.max(Observation.retrieved_at),
        )
        .join(Observation, Observation.country_iso3 == Country.iso3)
        .where(Observation.indicator_id == ind.id)
        .group_by(Country.iso3, Country.name_en, Country.name_fa)
        .order_by(Country.name_en)
    ).all()

    countries = []
    for iso3, name_en, name_fa, count, y_min, y_max, retrieved in country_rows:
        qrows = db.execute(
            select(Observation.data_quality, func.count())
            .where(Observation.indicator_id == ind.id, Observation.country_iso3 == iso3)
            .group_by(Observation.data_quality)
        ).all()
        countries.append(dict(
            iso3=iso3,
            name=(name_fa or name_en) if lang == 'fa' else name_en,
            observations=int(count),
            year_min=y_min,
            year_max=y_max,
            last_retrieved_at=retrieved.isoformat() + 'Z' if retrieved else None,
            quality_counts={str(k or 'unspecified'): int(v) for k, v in qrows},
        ))

    quality_rows = db.execute(
        select(Observation.data_quality, func.count())
        .where(Observation.indicator_id == ind.id)
        .group_by(Observation.data_quality)
    ).all()
    sex_groups = sorted(set(db.scalars(
        select(Observation.sex).where(Observation.indicator_id == ind.id).distinct()
    )))
    age_groups = sorted(set(db.scalars(
        select(Observation.age_group).where(Observation.indicator_id == ind.id).distinct()
    )))

    return dict(
        indicator=dict(
            code=ind.code,
            name=(ind.name_fa or ind.name_en) if lang == 'fa' else ind.name_en,
            measure=ind.measure,
            unit=ind.unit,
            external_code=ind.external_code,
            external_name=ind.external_name,
            age_standardized=bool(ind.age_standardized),
            higher_is_worse=bool(ind.higher_is_worse),
            disease=(ind.disease.name_fa or ind.disease.name_en) if lang == 'fa' and ind.disease else (ind.disease.name_en if ind.disease else None),
        ),
        source=dict(
            code=src.code,
            name=src.name,
            url=src.url,
            citation=src.citation,
            license=src.license,
            is_synthetic=bool(src.is_synthetic),
            license_recorded=bool((src.license or '').strip()),
            url_recorded=bool((src.url or '').strip()),
            citation_recorded=bool((src.citation or '').strip()),
        ),
        dataset=dict(
            observations=int(n_obs or 0),
            countries_with_data=int(n_countries or 0),
            countries_in_catalogue=int(total_countries),
            country_coverage_pct=round(100 * n_countries / total_countries, 1) if total_countries else 0,
            year_min=year_min,
            year_max=year_max,
            last_retrieved_at=last_retrieved.isoformat() + 'Z' if last_retrieved else None,
            content_fingerprint=indicator_version(db, ind),
            fingerprint_method='SHA-256 prefix (12 hex characters) over ordered observation keys and values; excludes source metadata and retrieval timestamps.',
            quality_counts={str(k or 'unspecified'): int(v) for k, v in quality_rows},
            sex_groups=sex_groups,
            age_groups=age_groups,
        ),
        country_coverage=countries,
        limitations=[
            'A content fingerprint identifies the current loaded observation content; it is not a historical archive or a signed provenance certificate.',
            'Retrieved timestamps record ingestion metadata and do not independently verify when the original provider published the data.',
            'Country coverage is relative to the countries registered in this Atlas, not the source provider universe.',
            'Source metadata are transcribed registry fields; missing metadata are unknown, not proof that a source has no licence or citation.',
            'Automated metadata checks do not establish scientific validity, representativeness, comparability or fitness for clinical use.',
        ],
    )


@router.get('/research/export.xlsx')
def research_export_xlsx(indicators: str = Query(...), countries: str = '', year_from: int|None=None,
                         year_to: int|None=None, sex: str='ALL', age: str='ALL',
                         db: Session=Depends(get_db)):
    """Create an Excel workbook with observed rows, source metadata and export notes."""
    from datetime import datetime, timezone
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    codes=[x.strip() for x in indicators.split(',') if x.strip()][:100]
    isos=[x.strip().upper() for x in countries.split(',') if x.strip()][:250]
    stmt=select(Observation,Country,Indicator,Source).join(Country,Observation.country_iso3==Country.iso3).join(Indicator,Observation.indicator_id==Indicator.id).join(Source,Indicator.source_id==Source.id).where(Indicator.code.in_(codes),Observation.sex==sex,Observation.age_group==age)
    if isos: stmt=stmt.where(Observation.country_iso3.in_(isos))
    if year_from is not None: stmt=stmt.where(Observation.year>=year_from)
    if year_to is not None: stmt=stmt.where(Observation.year<=year_to)
    rows=db.execute(stmt.order_by(Indicator.code,Country.name_en,Observation.year)).all()

    wb=Workbook()
    ws=wb.active; ws.title="Observations"
    headers=["country_iso3","country_name","indicator_code","indicator","disease","unit","year","sex","age_group","value","low","high","data_quality","source","source_license","synthetic_flag"]
    ws.append(headers)
    for o,c,i,src in rows:
        ws.append([c.iso3,c.name_en,i.code,i.name_en,i.disease.name_en if i.disease else "",i.unit or "",o.year,o.sex,o.age_group,o.value,o.low,o.high,o.data_quality,src.name,src.license or "", "synthetic-demo-data" if src.is_synthetic else ""])
    ws.freeze_panes="A2"; ws.auto_filter.ref=ws.dimensions
    for cell in ws[1]:
        cell.font=Font(bold=True,color="FFFFFF")
        cell.fill=PatternFill("solid",fgColor="173B57")
    for col in ws.columns:
        width=min(max(max(len(str(cell.value or "")) for cell in col)+2,12),36)
        ws.column_dimensions[get_column_letter(col[0].column)].width=width

    meta=wb.create_sheet("Export notes")
    notes=[
        ["Field","Value"],
        ["Generated (UTC)",datetime.now(timezone.utc).isoformat()],
        ["Indicator codes",", ".join(codes)],
        ["Country ISO3 filter",", ".join(isos) if isos else "All countries with observations"],
        ["Year range",f"{year_from or 'all'}–{year_to or 'all'}"],
        ["Sex",sex],["Age group",age],["Rows exported",len(rows)],
        ["Interpretation","Export contains observations currently loaded in Global Health Atlas; it is not a complete copy of source-provider data."],
        ["Missing values","An absent row or blank field is not zero."],
        ["Synthetic data","Rows with synthetic-demo-data flag must not be interpreted as observed population data."],
        ["Comparability","Review indicator definitions, units, years, source methods, age standardisation and uncertainty before comparison."],
        ["Clinical use","Not for individual diagnosis, treatment decisions or clinical prediction."]
    ]
    for row in notes: meta.append(row)
    meta.freeze_panes="A2"
    for cell in meta[1]:
        cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="173B57")
    meta.column_dimensions["A"].width=28; meta.column_dimensions["B"].width=110
    for row in meta.iter_rows(min_row=2):
        meta.row_dimensions[row[0].row].height=30
        row[1].alignment=__import__("openpyxl").styles.Alignment(wrap_text=True,vertical="top")

    sources=wb.create_sheet("Sources")
    sources.append(["indicator_code","indicator","source","source_license","source_url","synthetic"])
    seen=set()
    for o,c,i,src in rows:
        if i.code in seen: continue
        seen.add(i.code)
        sources.append([i.code,i.name_en,src.name,src.license or "",src.url or "",bool(src.is_synthetic)])
    sources.freeze_panes="A2"; sources.auto_filter.ref=sources.dimensions
    for cell in sources[1]:
        cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="173B57")
    for col in sources.columns:
        width=min(max(max(len(str(cell.value or "")) for cell in col)+2,12),50)
        sources.column_dimensions[get_column_letter(col[0].column)].width=width

    output=io.BytesIO(); wb.save(output)
    filename="global-health-research-export.xlsx"
    return Response(output.getvalue(),media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition":f'attachment; filename="{filename}"'})


@router.get('/research/export.pdf')
def research_export_pdf(indicators: str = Query(...), countries: str = '', year_from: int|None=None,
                        year_to: int|None=None, sex: str='ALL', age: str='ALL',
                        db: Session=Depends(get_db)):
    """Create a print-ready PDF report from observed rows; rejects oversized exports."""
    from datetime import datetime, timezone
    from html import escape
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    codes=[x.strip() for x in indicators.split(',') if x.strip()][:100]
    isos=[x.strip().upper() for x in countries.split(',') if x.strip()][:250]
    stmt=select(Observation,Country,Indicator,Source).join(Country,Observation.country_iso3==Country.iso3).join(Indicator,Observation.indicator_id==Indicator.id).join(Source,Indicator.source_id==Source.id).where(Indicator.code.in_(codes),Observation.sex==sex,Observation.age_group==age)
    if isos: stmt=stmt.where(Observation.country_iso3.in_(isos))
    if year_from is not None: stmt=stmt.where(Observation.year>=year_from)
    if year_to is not None: stmt=stmt.where(Observation.year<=year_to)
    rows=db.execute(stmt.order_by(Indicator.code,Country.name_en,Observation.year).limit(5001)).all()
    if len(rows)>5000:
        raise HTTPException(413, "PDF export is limited to 5,000 observations; narrow the country or year filters.")

    buffer=io.BytesIO()
    doc=SimpleDocTemplate(buffer,pagesize=landscape(A4),rightMargin=12*mm,leftMargin=12*mm,topMargin=14*mm,bottomMargin=14*mm,title="Global Health Atlas Research Report",author="Global Health Atlas")
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="AtlasSmall",parent=styles["BodyText"],fontSize=7,leading=9,alignment=TA_LEFT))
    styles.add(ParagraphStyle(name="AtlasNote",parent=styles["BodyText"],fontSize=8,leading=11,textColor=colors.HexColor("#425466")))
    story=[Paragraph("Global Health Atlas — Research Data Export",styles["Title"]),Spacer(1,4*mm)]
    generated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    details=[
      ["Generated",generated],["Indicator codes",", ".join(codes)],["Country filter",", ".join(isos) if isos else "All available countries"],
      ["Year range",f"{year_from or 'all'}–{year_to or 'all'}"],["Sex / age",f"{sex} / {age}"],["Observations",str(len(rows))]
    ]
    details_table=Table(details,colWidths=[35*mm,220*mm])
    details_table.setStyle(TableStyle([("BACKGROUND",(0,0),(0,-1),colors.HexColor("#EAF0F5")),("FONTNAME",(0,0),(-1,-1),"Helvetica"),("FONTSIZE",(0,0),(-1,-1),8),("GRID",(0,0),(-1,-1),.3,colors.HexColor("#CFD8E3")),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5),("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4)]))
    story.extend([details_table,Spacer(1,5*mm),Paragraph("Observed country-level records",styles["Heading2"])])
    headers=["ISO3","Country","Indicator","Year","Sex","Age","Value","Low","High","Quality","Source","Synthetic"]
    data=[[Paragraph(f"<b>{h}</b>",styles["AtlasSmall"]) for h in headers]]
    for o,c,i,src in rows:
        vals=[c.iso3,c.name_en,i.code,str(o.year),o.sex,o.age_group,str(o.value),"" if o.low is None else str(o.low),"" if o.high is None else str(o.high),o.data_quality or "",src.name,"YES" if src.is_synthetic else ""]
        data.append([Paragraph(escape(str(v))[:180],styles["AtlasSmall"]) for v in vals])
    widths=[13*mm,29*mm,34*mm,12*mm,12*mm,14*mm,17*mm,15*mm,15*mm,22*mm,35*mm,15*mm]
    table=Table(data,colWidths=widths,repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#173B57")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.25,colors.HexColor("#CFD8E3")),("VALIGN",(0,0),(-1,-1),"TOP"),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F4F7FA")]),("LEFTPADDING",(0,0),(-1,-1),3),("RIGHTPADDING",(0,0),(-1,-1),3),("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3)]))
    story.extend([table,Spacer(1,5*mm),Paragraph("Interpretation and limitations",styles["Heading2"]),Paragraph("This report contains observations currently loaded in Global Health Atlas, not a complete copy of source-provider data. Missing observations are not zero. Review indicator definitions, units, source methods, reference years, age standardisation, uncertainty and licensing before comparison or publication. Rows marked YES in Synthetic must not be interpreted as observed population data. This export is not for individual diagnosis, treatment decisions or clinical prediction.",styles["AtlasNote"])])
    def footer(canvas,doc):
        canvas.saveState(); canvas.setFont("Helvetica",7); canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(12*mm,7*mm,"Global Health Atlas · Descriptive research export")
        canvas.drawRightString(landscape(A4)[0]-12*mm,7*mm,f"Page {doc.page}")
        canvas.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return Response(buffer.getvalue(),media_type="application/pdf",
                    headers={"Content-Disposition":'attachment; filename="global-health-research-report.pdf"'})
