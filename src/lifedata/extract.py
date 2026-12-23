"""Load the tidy figures table and write data/processed/life_long.csv.gz.

reference/figures.csv holds one row per figure the regulator printed:
  report        year of the report it was printed in          year       the year the figure describes
  quarter       4 for a full year, else the last quarter of a year-to-date figure
  segment       life | non_life | reinsurance | all            company_id  id from companies.csv, or _market
  printed_name  the insurer as printed                         product     the class as printed
  line          standard line (common.STANDARD_LINES)          measure     standard measure
  value         in full currency units, sign as an amount (deductions are positive)
  file, page, table   where to find it
It is rebuilt from the PDFs by tools/build_figures.py. Several printed classes can share one standard line
(term, endowment and whole life are all individual life): they are added up here.
"""
import os
import sys

import pandas as pd

from .common import PROCESSED, REF, VALIDATION, country, slug

FIELDS = ["country", "year", "quarter", "period_type", "source_kind", "source_file", "source_sha256_12", "where",
          "table_key", "table_kind", "table_title", "raw_name", "is_total", "label_raw", "line_std", "measure",
          "label_year", "comparative", "unit_multiplier", "value", "source_ref"]


def main():
    cfg = country()
    f = pd.read_csv(os.path.join(REF, "figures.csv"), keep_default_na=False, dtype={"page": str, "table": str, "printed_name": str, "product": str})
    f["value"] = f["value"].astype(float)
    f["quarter"] = f["quarter"].replace("", 4).astype(int)
    keys = ["report", "year", "quarter", "segment", "company_id", "line", "measure", "file", "page", "table"]
    g = f.groupby(keys, sort=False).agg(value=("value", "sum"), printed=("printed_name", "first"),
                                        product=("product", lambda s: " + ".join(dict.fromkeys(s)))).reset_index()
    d = pd.DataFrame({
        "country": cfg["iso3"], "year": g["report"].astype(int), "quarter": g["quarter"],
        "period_type": g["quarter"].map(lambda q: "annual" if q == 4 else "ytd"), "source_kind": "report",
        "source_file": g["file"], "source_sha256_12": "", "where": "p" + g["page"], "table_key": g["table"].map(lambda t: slug(t, 40)),
        "table_kind": "flow", "table_title": g["table"],
        "raw_name": g["company_id"].map(lambda c: "_MARKET" if c == "_market" else c.upper().replace("_", " ")),
        "is_total": (g["company_id"] == "_market").astype(int),
        "label_raw": g["segment"] + " | " + g["line"] + " | " + g["measure"] + " | " + g["year"].astype(str),
        "line_std": g["line"], "measure": g["measure"], "label_year": g["year"].astype(int),
        "comparative": (g["year"].astype(int) != g["report"].astype(int)).astype(int), "unit_multiplier": 1, "value": g["value"],
        "source_ref": g["printed"] + ": " + g["product"] + ", " + g["table"] + ", p" + g["page"]})
    d[FIELDS].to_csv(os.path.join(PROCESSED, "life_long.csv.gz"), index=False)
    inv = f.groupby(["file", "report", "quarter", "page", "table"]).size().rename("rows_read").reset_index()
    inv = inv.rename(columns={"file": "source_file", "report": "year", "page": "where", "table": "title"})
    inv["table_key"], inv["layout"] = inv["title"].map(lambda t: slug(t, 40)), "figures"
    inv.to_csv(os.path.join(VALIDATION, "table_inventory.csv"), index=False)
    print(f"{len(f)} printed figures, {len(inv)} tables, {len(d)} values on standard lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
