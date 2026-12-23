"""Read NAICOM's statistical reports and bulletins into reference/figures.csv.  Run: python tools/build_figures.py

NAICOM publishes the market by class, never by insurer. Annual tables are read from the PDFs' text; the small bulletin
tables are typed in below as printed, and every row is checked against its printed total.
"""
import os
import re
import subprocess

import kitlib as K

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
B = K.Book()
SEG = lambda line: "non_life" if line.startswith("nl_") else "all" if line == "all_classes" else "life"


def add(rep, y, q, prod, line, m, v, f, page, table):
    if v is not None:
        B.add(rep, y, SEG(line), "_market", "", prod, line, m, v, f, page, table, q)


def text(f, page):
    return subprocess.run(["pdftotext", "-layout", "-f", str(page), "-l", str(page), os.path.join(ROOT, f), "-"], capture_output=True, text=True).stdout


def find(f, rx):
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", os.path.join(ROOT, f)], capture_output=True, text=True).stdout)[1])
    return next(p for p in range(1, n + 1) if re.search(rx, text(f, p)))


C10 = [("Fire", "nl_property"), ("General accident", "nl_accident"), ("Motor", "nl_motor"), ("Marine and aviation", "nl_marine_aviation"), ("Oil and gas", "nl_oil_gas"), ("Miscellaneous", "nl_other"), ("Life", "total")]
C13 = C10[:3] + [("Workmen's compensation", "nl_other")] + C10[3:]


def annual(f, rep, rx, cols, m, years, total):
    page = find(f, rx)
    t = re.search(rx + r"(.*)", text(f, page) + text(f, page + 1), re.S)[1]
    got = set()
    for l in t.split("\n"):
        g = re.match(r"\s*(20\d\d)\s+(.*)", l)
        if not g or int(g[1]) not in years or int(g[1]) in got:
            continue
        y, v = int(g[1]), [K.n(x) for x in g[2].split()]
        n = len(cols) + (1 if total else 0)
        if len(v) != n:
            print("  skipped", f, m, l.strip()[:120])
            continue
        got.add(y)
        nl = 0.0
        for (p, line), x in zip(cols, v):
            add(rep, y, 4, p, line, m, x * 1e6, f, page, rx.replace("\\", ""))
            nl += x if line != "total" else 0
        add(rep, y, 4, "Non-life (sum of classes)", "nl_total", m, nl * 1e6, f, page, rx.replace("\\", ""))
        if total:
            B.check(f"{f} {m} {y}", sum(v[:-1]), v[-1], 0.001)
            if any(c[1] == "total" for c in cols):
                add(rep, y, 4, "Industry", "all_classes", m, v[-1] * 1e6, f, page, rx.replace("\\", ""))
    assert got == set(years), (f, m, got)


A20, A13 = "data/raw/annual_2011_2020.pdf", "data/raw/annual_2013.pdf"
Y20 = range(2011, 2021)
annual(A20, 2020, r"Table 1: Gross Premium Income", C10, "gross_premium", Y20, True)
annual(A20, 2020, r"Table 2: Sequence of Net Premium", C10, "net_premium", Y20, True)
annual(A20, 2020, r"Table 5: Gross Claims Paid", C10, "gross_claims", Y20, True)
annual(A20, 2020, r"Table 6: Net Claims Paid", C10[:-1], "claims", Y20, True)
annual(A13, 2013, r"Table 1: GROSS PREMIUM INCOME: GENERAL", C13, "gross_premium", (2009, 2010), True)
annual(A13, 2013, r"Table 2: Retained Premiums of the", C13, "net_premium", (2009, 2010), True)


def typed(rep, f, page, table, m, cols, rows, unit=1e6, q=4):
    for l in rows.strip().split("\n"):
        y, *v = [x.strip() for x in l.split("|")]
        v = [K.n(x) for x in v]
        assert len(v) == len(cols), l
        d = dict(zip([c[1] + "|" + c[0] for c in cols], v))
        for (p, line), x in zip(cols, v):
            add(rep, int(y), q, p, line, m, None if x is None else x * unit, f, page, table)
        nl = sum(x for (p, line), x in zip(cols, v) if line.startswith("nl_") and line != "nl_total")
        if nl and not any(c[1] == "nl_total" for c in cols):
            add(rep, int(y), q, "Non-life (sum of classes)", "nl_total", m, nl * unit, f, page, table)
        lf = [x for (p, line), x in zip(cols, v) if line in ("individual_life", "group_life", "annuities")]
        if lf:
            add(rep, int(y), q, "Life (sum of classes)", "total", m, sum(lf) * unit, f, page, table)
        allc = [x for (p, line), x in zip(cols, v) if line == "all_classes"]
        if allc:
            B.check(f"{f} {table} {m} {y}Q{q}", sum(x for (p, line), x in zip(cols, v) if line != "all_classes" and x is not None), allc[0], 0.004, 0.05)


P13 = find(A13, "GROSS CLAIMS/GROSS PREMIUM INCOME")
typed(2013, A13, P13, "Gross claims by class (table 5)", "gross_claims", C13 + [("Industry", "all_classes")], """
2009 | 15124.74 | 6567.45 | 13040.29 | 337.39 | 4556.60 | 7372.95 | 2499.51 | 12470.22 | 61969.15
2010 | 7794.06 | 6444.45 | 13219.03 | 281.03 | 2965.17 | 3713.64 | 3172.18 | 16225.79 | 53815.35""")
typed(2013, A13, P13, "Net claims by class (table 6)", "claims", C13, """
2009 | 6696.89 | 4945.07 | 10777.66 | 262.99 | 3951.33 | 8161.73 | 1976.68 | 11029.26
2010 | 4176.38 | 4841.85 | 11889.22 | 864.81 | 2217.64 | -872.75 | 1847.69 | 14758.13""")
P7, P10 = find(A20, "Table 7: +Net Claims"), find(A20, r"Table 10: Total Assets in Millions of Naira 2011")
for y, v in zip(Y20, (19416.2, 21457.9, 26281.9, 26278.5, 43011.6, 54628.4, 68261.7, 117322.1, 88594.8, 116943.2)):
    add(2020, y, 4, "Life", "total", "claims", v * 1e6, A20, P7, "Table 7 net claims, life")
for y, a, b, t in zip(Y20, (407432.2, 497799.4, 526277.8, 700298.5, 647504.1, 702969.3, 709357.5, 730360.2, 691641.5, 850940.7),
                      (213662.9, 212827.8, 267601.9, 127231.6, 269748.0, 313906.6, 419116.3, 599585.9, 833461.0, 1201282.3),
                      (621095.1, 710627.2, 793879.7, 827530.1, 917252.1, 1016875.9, 1128473.9, 1329946.0, 1525102.4, 2052223.0)):
    B.check(f"assets {y}", a + b, t, 0.001)
    add(2020, y, 4, "Non-life", "nl_total", "total_assets", a * 1e6, A20, P10, "Table 10 total assets")
    add(2020, y, 4, "Life", "total", "total_assets", b * 1e6, A20, P10, "Table 10 total assets")

# quarterly bulletins (year to date), N billion
M, F_, G, MA, O, X = ("Motor", "nl_motor"), ("Fire", "nl_property"), ("General accident", "nl_accident"), ("Marine and aviation", "nl_marine_aviation"), ("Oil and gas", "nl_oil_gas"), ("Miscellaneous", "nl_other")
IL, GL, AN, LF, ALL, AV, MR = ("Individual life", "individual_life"), ("Group life", "group_life"), ("Annuity", "annuities"), ("Life", "total"), ("Market", "all_classes"), ("Aviation", "nl_marine_aviation"), ("Marine", "nl_marine_aviation")
OLD, MID, NEW = [M, F_, G, MA, O, X, LF, ALL], [M, F_, G, MA, O, X, IL, GL, AN, ALL], [M, F_, G, MR, AV, O, X, LF, ALL]
bul = lambda y, q: f"data/raw/bulletin_{y}_Q{q}.pdf"
PG = {}


def pg(y, q, table):
    """Page of a bulletin's table (after the contents page)."""
    if (y, q, table) not in PG:
        PG[y, q, table] = next((p for p in range(3, 12) if re.search(rf"^ *Table {table}:", text(bul(y, q), p), re.M)), "")
    return PG[y, q, table]


T1, T3 = "Table 1 gross and net premium written", "Table 3 gross and net claims"
typed(2021, bul(2021, 4), pg(2021, 4, 1), T1, "gross_premium", OLD, "2021 | 54.2 | 67.6 | 39.3 | 45.0 | 106.8 | 42.3 | 261.4 | 616.6", 1e9)
typed(2022, bul(2022, 4), pg(2022, 4, 1), T1, "gross_premium", OLD, "2022 | 62.2 | 93.6 | 46.1 | 51.0 | 125.7 | 39.7 | 309.9 | 726.2", 1e9)
typed(2023, bul(2023, 4), pg(2023, 4, 1), T1, "gross_premium", MID, "2023 | 114.9 | 148.0 | 59.0 | 69.1 | 167.8 | 56.3 | 161.2 | 108.8 | 118.1 | 1003.2", 1e9)
typed(2023, bul(2023, 4), pg(2023, 4, 1), T1, "net_premium", MID, "2023 | 100.4 | 75.4 | 38.9 | 33.5 | 54.6 | 26.2 | 151.2 | 82.0 | 107.2 | 669.4", 1e9)
typed(2023, bul(2023, 4), pg(2023, 4, 3), T3, "gross_claims", MID, "2023 | 32.1 | 61.5 | 22.3 | 16.9 | 157.1 | 22.4 | 89.3 | 49.4 | 85.5 | 536.5", 1e9)
typed(2023, bul(2023, 4), pg(2023, 4, 3), T3, "claims", MID, "2023 | 31.0 | 41.3 | 17.0 | 12.0 | 54.6 | 14.1 | 84.3 | 44.6 | 84.2 | 382.9", 1e9)
typed(2024, bul(2024, 4), pg(2024, 4, 1), T1, "gross_premium", MID, "2024 | 160.4 | 238.7 | 95.7 | 136.3 | 375.0 | 87.0 | 149.9 | 170.5 | 149.5 | 1562.9", 1e9)
typed(2024, bul(2024, 4), pg(2024, 4, 1), T1, "net_premium", MID, "2024 | 127.4 | 154.7 | 84.6 | 76.2 | 166.8 | 45.1 | 124.4 | 120.5 | 75.6 | 975.1", 1e9)
typed(2024, bul(2024, 2), pg(2024, 2, 1), T1, "gross_premium", MID, "2024 | 86.9 | 98.2 | 49.5 | 70.6 | 220.3 | 36.6 | 86.6 | 89.8 | 74.6 | 813.1", 1e9, 2)
typed(2024, bul(2024, 2), pg(2024, 2, 1), T1, "net_premium", MID, "2024 | 61.1 | 50.7 | 26.0 | 27.5 | 70.0 | 11.8 | 85.1 | 61.3 | 74.2 | 467.7", 1e9, 2)
# from 2025 the "Net Premium" row no longer matches the printed retention ratios; it is the base of the loss ratio, so it is stored as net earned premium
typed(2025, bul(2025, 2), pg(2025, 2, 1), T1, "gross_premium", NEW, "2025 | 129.3 | 154.4 | 72.5 | 72.1 | 60.3 | 254.7 | 72.9 | 397.5 | 1213.7", 1e9, 2)
typed(2025, bul(2025, 2), pg(2025, 2, 1), T1, "net_earned_premium", NEW, "2025 | 96.3 | 91.4 | 39.3 | 45.1 | 9.6 | 86.2 | 40.9 | 189.8 | 598.6", 1e9, 2)
typed(2025, bul(2025, 2), pg(2025, 2, 3), T3, "gross_claims", NEW, "2025 | 20.3 | 26.9 | 14.8 | 96.8 | 8.9 | 59.9 | 69.4 | 123.2 | 420.2", 1e9, 2)
typed(2025, bul(2025, 2), pg(2025, 2, 3), T3, "claims", NEW, "2025 | 19.9 | 19.5 | 14.7 | 67.5 | 9.4 | 49.6 | 67.5 | 108.4 | 356.5", 1e9, 2)
typed(2025, bul(2025, 4), pg(2025, 4, 1), T1, "gross_premium", NEW, "2025 | 252.8 | 321.1 | 149.6 | 137.2 | 49.8 | 476.6 | 187.3 | 727.4 | 2301.8", 1e9)
typed(2025, bul(2025, 4), pg(2025, 4, 1), T1, "net_earned_premium", NEW, "2025 | 211.5 | 189.3 | 85.5 | 59.2 | 14.1 | 182.5 | 83.7 | 386.7 | 1212.5", 1e9)
typed(2026, bul(2026, 2), pg(2026, 2, 1), T1, "gross_premium", NEW, "2026 | 162.4 | 170.5 | 73.5 | 76.2 | 61.5 | 235.2 | 71.1 | 434.8 | 1285.2", 1e9, 2)
typed(2026, bul(2026, 2), pg(2026, 2, 1), T1, "net_earned_premium", NEW, "2026 | 109.6 | 81.7 | 24.3 | 43.1 | 12.2 | 55.1 | 42.4 | 255.8 | 624.2", 1e9, 2)
typed(2026, bul(2026, 2), pg(2026, 2, 3), T3, "gross_claims", NEW, "2026 | 42.5 | 81.7 | 38.5 | 36.5 | 8.0 | 31.0 | 27.4 | 103.6 | 369.2", 1e9, 2)
typed(2026, bul(2026, 2), pg(2026, 2, 3), T3, "claims", NEW, "2026 | 32.9 | 54.3 | 28.3 | 30.6 | 7.0 | 14.8 | 13.4 | 97.8 | 279.1", 1e9, 2)  # the page prints 181.3 under life: that is the non-life sum; life is 279.1 - 181.3

# worked out from printed percentages (marked "derived"): life classes from their shares, net premium from retention ratios
DT = "derived: printed premium x printed "
for y, q, life, sh in ((2021, 4, 261.4, (46.9, 26.9, 26.2)), (2022, 4, 309.9, (38.6, 34.5, 26.9)), (2025, 4, 727.4, (36.2, 19.5, 44.3)), (2025, 2, 397.5, (28.7, 29.5, 41.8)), (2026, 2, 434.8, (43.4, 27.5, 29.1))):
    B.check(f"life shares {y}Q{q}", sum(sh), 100, 0.002, 0.05)
    for (p, line), s in zip((IL, GL, AN), sh):
        add(y, y, q, p + " (from share)", line, "gross_premium", life * s / 100 * 1e9, bul(y, q), 5, DT + "share of life premium")
RET = {(2021, 4): ((54.2, 67.6, 39.3, 45.0, 106.8, 42.3, 261.4), (94.6, 52.5, 63.4, 63.3, 35.5, 53.4, 92.1)), (2022, 4): ((62.2, 93.6, 46.1, 51.0, 125.7, 39.7, 309.9), (94.0, 52.3, 66.4, 55.7, 35.0, 51.8, 93.3))}
for (y, q), (g, r) in RET.items():
    nl = 0
    for (p, line), a, b in zip(OLD, g, r):
        add(y, y, q, p, line, "net_premium", a * b / 100 * 1e9, bul(y, q), pg(y, q, 2), DT + "retention ratio (table 2)")
        nl += a * b / 100 if line != "total" else 0
    add(y, y, q, "Non-life", "nl_total", "net_premium", nl * 1e9, bul(y, q), pg(y, q, 2), DT + "retention ratio (table 2)")
    add(y, y, q, "Market", "all_classes", "net_premium", (nl + g[-1] * r[-1] / 100) * 1e9, bul(y, q), pg(y, q, 2), DT + "retention ratio (table 2)")
for y, q, r in ((2025, 4, ((252.8, 94.4), (321.1, 63.9), (149.6, 72.7), (137.2, 46.9), (49.8, 30.1), (476.6, 43.2), (187.3, 62.0), (727.4, 94.1))),):
    nl = 0
    for (p, line), (a, b) in zip(NEW, r):
        add(y, y, q, p, line, "net_premium", a * b / 100 * 1e9, bul(y, q), pg(y, q, 2), DT + "retention ratio (table 2)")
        nl += a * b / 100 if line != "total" else 0
    add(y, y, q, "Non-life", "nl_total", "net_premium", nl * 1e9, bul(y, q), pg(y, q, 2), DT + "retention ratio (table 2)")
    B.check("non-life net premium 2025 from class ratios against 60.3% overall", nl, 1574.4 * .603, 0.01)
# claims by segment = printed net loss ratio x net premium; gross = net / printed settlement ratio. Checked against the printed market totals.
for y, q, nl, lf, net, gross in ((2021, 4, (41.7, 201.0, 46.9), (62.3, 240.7, 94.6), 233.6, 336.8), (2022, 4, (48.1, 230.1, 63.7), (46.5, 289.1, 94.6), 244.3, 318.2), (2024, 4, (68.8, 654.8, 78.1), (57.7, 320.5, 84.0), 622.0, 779.5),
                                 (2025, 4, (49.3, 825.8, 75.5), (31.4, 386.7, 65.5), 528.3, 724.7), (2024, 2, (57.2, 247.1, 83.0), (53.6, 220.6, None), 259.4, 297.9)):
    n, l = nl[0] * nl[1] / 100, lf[0] * lf[1] / 100
    B.check(f"net claims {y}Q{q} from loss ratios", n + l, net, 0.025)
    T = "derived: printed net loss ratio x net premium"
    add(y, y, q, "Non-life", "nl_total", "claims", n * 1e9, bul(y, q), pg(y, q, 4), T)
    add(y, y, q, "Life", "total", "claims", l * 1e9, bul(y, q), pg(y, q, 4), T)
    add(y, y, q, "Market", "all_classes", "claims", net * 1e9, bul(y, q), pg(y, q, 3), "net claims in the text")
    add(y, y, q, "Market", "all_classes", "gross_claims", gross * 1e9, bul(y, q), pg(y, q, 3), "gross claims in the text")
    if lf[2]:
        B.check(f"gross claims {y}Q{q} from settlement ratios", n / nl[2] * 100 + l / lf[2] * 100, gross, 0.025)
        add(y, y, q, "Non-life", "nl_total", "gross_claims", n / nl[2] * 1e11, bul(y, q), pg(y, q, 4), T + " / settlement ratio")
        add(y, y, q, "Life", "total", "gross_claims", l / lf[2] * 1e11, bul(y, q), pg(y, q, 4), T + " / settlement ratio")
for y, q, a, b, t in ((2021, 4, 1142.1, 1088.0, 2230.1), (2022, 4, 1122.1, 1206.6, 2328.8), (2023, 4, 1668.9, 1004.2, 2673.1), (2024, 4, 2324.3, 1533.3, 3857.6), (2025, 4, 2602.4, 2189.2, 4791.6), (2024, 2, 2292.4, 1395.5, 3687.9), (2025, 2, 2486.0, 1911.2, 4397.2), (2026, 2, 3246.2, 2276.2, 5522.4)):
    B.check(f"assets {y}Q{q}", a + b, t, 0.001, 0.05)
    add(y, y, q, "Non-life", "nl_total", "total_assets", a * 1e9, bul(y, q), pg(y, q, 5), "Table 5 total assets")
    add(y, y, q, "Life", "total", "total_assets", b * 1e9, bul(y, q), pg(y, q, 5), "Table 5 total assets")
B.save(os.path.join(ROOT, "reference", "figures.csv"))
