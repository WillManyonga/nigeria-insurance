"""Helpers for tools/build_figures.py: turn printed tables into rows of reference/figures.csv."""
import csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wordgrid as wg
FIELDS = ["report", "year", "quarter", "segment", "company_id", "printed_name", "product", "line", "measure", "value", "file", "page", "table"]

def n(t):
    """Printed cell -> number (or None if blank/not printed)."""
    t = str(t).strip().replace(" ", "").replace("–", "-").replace("—", "-")
    if t in ("", "."): return None
    if set(t) <= {"-"}: return 0.0
    neg = t.startswith("(") or t.startswith("-") or t.endswith(")")
    t = t.strip("()-").replace(",", "")
    try: v = float(t)
    except ValueError: return None
    return -v if neg else v

class Book:
    def __init__(self): self.rows, self.log = [], []
    def add(self, report, year, seg, cid, printed, product, line, measure, value, file, page, table, quarter=4):
        if value is None: return
        self.rows.append(dict(report=report, year=year, quarter=quarter, segment=seg, company_id=cid, printed_name=printed, product=product,
                              line=line, measure=measure, value=round(value, 2), file=file, page=page, table=table))
    def check(self, what, got, printed, tol=0.005, unit=1):
        if printed is None: return
        ok = abs(got - printed) <= max(3 * unit, tol * abs(printed))
        self.log.append((what, got, printed, ok))
        if not ok: print(f"  CHECK {what}: sum {got:,.2f} printed {printed:,.2f}")
    def wide(self, text, cols, meta, ids, unit=1000.0, total="Total", tol=0.005):
        """text: one insurer per line, 'Name | v | v ...' in the order of cols = [(product, line, measure, year) or None].
        A row named Total is the printed market total: columns are checked against it. Columns whose line ends in
        total are checked against the sum of the class columns with the same measure and year."""
        seg = meta["segment"]; TL = {"life": "total", "non_life": "nl_total"}[seg]
        data = {}
        for l in text.strip().split("\n"):
            parts = [x.strip() for x in l.split("|")]
            vals = [n(x) for x in parts[1:]]
            assert len(vals) == len(cols), (meta["table"], parts[0], len(vals), len(cols))
            data[parts[0]] = vals
        for name, vals in data.items():
            cid = "_market" if name == total else ids(name, seg)
            assert cid, name
            for c, v in zip(cols, vals):
                if c is None or v is None: continue
                p, line, m, y = c
                self.add(meta["report"], y, seg, cid, "" if cid == "_market" else name, p, line, m, v * unit, meta["file"], meta["page"], meta["table"], meta.get("quarter", 4))
            for k, c in enumerate(cols):  # classes across against the row total
                if c and c[1] == TL and vals[k] is not None:
                    parts_ = [v for d, v in zip(cols, vals) if d and d[2:] == c[2:] and d[1] != TL and v is not None]
                    if len(parts_) > 1: self.check(f"{meta['table']} {meta['report']} {name} {c[2]} {c[3]} classes", sum(parts_), vals[k], tol)
        if total in data:
            for k, c in enumerate(cols):
                if c: self.check(f"{meta['table']} {meta['report']} {c[0]} {c[2]} {c[3]}", sum(v[k] or 0 for a, v in data.items() if a != total), data[total][k], tol)
    def market(self, items, meta, year, measure, unit, line_of, quarter=4):
        """items: {printed class: value}; the 'Total' row is checked."""
        seg = meta["segment"]; TL = {"life": "total", "non_life": "nl_total"}[seg]
        s = 0
        for p, v in items.items():
            v = n(v) if isinstance(v, str) else v
            if v is None: continue
            tot = p.lower() == "total"
            if tot: self.check(f"{meta['table']} {meta['report']} {year} {measure}", s, v)
            else: s += v
            self.add(meta["report"], year, seg, "_market", "", p, TL if tot else line_of(p), measure, v * unit, meta["file"], meta["page"], meta["table"], quarter)
    def statement(self, path, page, names, rows, meta, ids, unit, partial=False, **kw):
        kw_partial = partial
        """Insurers across, items down, read by word position. rows: [(regex, measure, sign)], first match per row.
        names: printed names left to right, 'Total' last if printed, None to skip a column."""
        seg = meta["segment"]; TL = {"life": "total", "non_life": "nl_total"}[seg]
        for need in (kw.pop("need", .3), .3, .2, .12, .45, .05):
            anc, recs = wg.grid(wg.words(path, page), len(names), need=need, **kw)
            if len(anc) == len(names): break
        if len(anc) != len(names): raise SystemExit(f"{path} p{page}: {len(anc)} columns, expected {len(names)}")
        if names[-1] == "Total" and not partial: recs = wg.join_split_rows(recs, len(names) - 1)
        T, out = len(names) - 1, {}
        def good(c):
            t = c.get(T)
            return t not in (None, 0) and abs(sum(v for k, v in c.items() if k != T) - t) <= max(3, 0.004 * abs(t))
        for rx, m, sign in rows:
            hit = [c for lab, c, _ in recs if (abs((c.get(T) or 0) - rx) < 0.02 if isinstance(rx, float) else re.search(rx, lab, re.I))]
            full = [c for c in hit if any(c.values())]
            pick = next((c for c in full if names[-1] == "Total" and good(c)), full[0] if full else None)
            if pick is None:
                print("  not found:", meta["table"], meta["report"], rx, m)
                continue
            key = (m, str(rx))
            out[key] = {names[k]: v * sign for k, v in pick.items() if names[k]}
        for (m, rx), c in out.items():
            if "Total" in c and not kw_partial: self.check(f"{meta['table']} {meta['report']} {m}", sum(v for k, v in c.items() if k != "Total"), c["Total"])
            for nm, v in c.items():
                self.add(meta["report"], meta["report"], seg, "_market" if nm == "Total" else ids(nm, seg) or sys.exit("no id " + nm), "" if nm == "Total" else nm,
                         m.replace("_", " "), TL, m, v * unit, meta["file"], meta["page"], meta["table"], meta.get("quarter", 4))
        return out
    def across(self, text, names, meta, ids, unit, tol=0.005):
        """Insurers across, one item per line: 'measure:printed label | v | v ...' (names in order, Total last)."""
        seg = meta["segment"]; TL = {"life": "total", "non_life": "nl_total"}[seg]
        for l in text.strip().split("\n"):
            head, *vals = [x.strip() for x in l.strip().strip("|").split("|")]
            m, _, lab = head.partition(":")
            vals = [n(v) for v in vals]
            assert len(vals) == len(names), (meta["table"], head, len(vals), len(names))
            if names[-1] == "Total": self.check(f"{meta['table']} {meta['report']} {m} {lab}", sum(v or 0 for v in vals[:-1]), vals[-1], tol)
            for nm, v in zip(names, vals):
                if nm is None or v is None: continue
                self.add(meta["report"], meta.get("year", meta["report"]), seg, "_market" if nm == "Total" else ids(nm, seg) or sys.exit("no id " + nm),
                         "" if nm == "Total" else nm, lab, TL, m, v * unit, meta["file"], meta["page"], meta["table"], meta.get("quarter", 4))
    def save(self, path):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, FIELDS); w.writeheader(); w.writerows(self.rows)
        print(f"{len(self.rows)} figures; {sum(x[3] for x in self.log)} of {len(self.log)} printed sums agree")
