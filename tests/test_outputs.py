"""The committed outputs must hold together: names mapped, printed totals met, a few figures typed in from the reports."""
import csv
import json
import os

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..")
P = lambda *a: os.path.join(ROOT, *a)  # noqa: E731
CFG = json.load(open(P("config", "country.json"), encoding="utf-8"))
SPOT = list(csv.DictReader(open(P("tests", "spot_figures.csv"), encoding="utf-8")))


def test_every_name_is_mapped():
    assert open(P("validation", "unmapped_names.csv")).read().count("\n") <= 1


def test_checks_fail_only_where_the_regulator_disagrees_with_itself():
    c = pd.read_csv(P("validation", "checks.csv"))
    bad = {f"{r.check}: {r.item}" + (f" {r.where}" if r.check != "totals" else "") for r in c[c.ok == 0].itertuples()}
    assert bad <= set(CFG.get("known_exceptions", [])), bad - set(CFG.get("known_exceptions", []))


def test_spot_figures():
    s = pd.read_csv(P("data", "processed", "life_standard.csv.gz"), keep_default_na=False)
    for r in SPOT:
        v = s[(s.company_id == r["company_id"]) & (s.year == int(r["year"])) & (s.line == r["line"]) & (s.measure == r["measure"]) &
              (s.quarter == int(r.get("quarter") or 4))].value_local.astype(float)
        assert len(v) == 1 and abs(v.iloc[0] - float(r["value"])) <= 0.005 * abs(float(r["value"])), (r, list(v))


def test_no_duplicate_values():
    s = pd.read_csv(P("data", "processed", "life_standard.csv.gz"), keep_default_na=False)
    assert not s.duplicated(["company_id", "period_type", "year", "quarter", "line", "measure"]).any()


def test_explorer_matches_the_standard_table():
    d = json.load(open(P("site", "data", "explorer.json"), encoding="utf-8"))
    assert d["country"] == CFG["name"] and len(d["rows"]) > 50
    s = pd.read_csv(P("data", "processed", "life_standard.csv.gz"), keep_default_na=False)
    years = {str(y) for y in s[s.period_type == "annual"].year}
    assert years <= set(d["periods"])
