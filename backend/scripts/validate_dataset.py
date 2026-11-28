#!/usr/bin/env python3
"""Basic dataset screening helper for CSV exports. Reports issues; does not alter files."""
import csv, sys
from collections import Counter
from pathlib import Path

REQUIRED = {"country_iso3", "indicator_code", "year", "value"}

def validate(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader=csv.DictReader(f); fields=set(reader.fieldnames or [])
        missing=sorted(REQUIRED-fields); rows=list(reader)
    issues=Counter(); dup=Counter(); seen=set()
    for n,row in enumerate(rows, start=2):
        try: year=int(row.get("year", ""))
        except ValueError: issues["invalid_year"]+=1; year=None
        if year is not None and not 1900<=year<=2100: issues["year_outside_1900_2100"]+=1
        try: val=float(row.get("value", ""))
        except (TypeError,ValueError): issues["non_numeric_value"]+=1; val=None
        if val is not None and val<0: issues["negative_value_review"]+=1
        key=(row.get("country_iso3"),row.get("indicator_code"),row.get("year"),row.get("sex"),row.get("age_group"))
        if key in seen: issues["duplicate_key"]+=1
        seen.add(key)
        if not (row.get("source") or row.get("source_name")): issues["source_missing"]+=1
    return {"rows":len(rows),"missing_required_columns":missing,"issues":dict(issues)}

if __name__ == "__main__":
    if len(sys.argv)!=2: print("Usage: python validate_dataset.py file.csv"); sys.exit(2)
    print(validate(sys.argv[1]))
