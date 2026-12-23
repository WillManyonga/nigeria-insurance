"""Read wide statement tables from PDF pages by word position (pdfplumber).
Rows are words sharing a baseline; columns are clusters of the numbers' right edges (or centres)."""
import html
import re
import subprocess
NUM = re.compile(r"^\(?-?[\d,]*\.?\d+\)?-?%?$|^[-–—]+$")

def val(t):
    t = t.replace("–", "-").replace("—", "-").replace(",", "").strip()
    if set(t) <= {"-"}: return 0.0
    neg = t.startswith("(") or t.startswith("-") or t.endswith("-")
    t = t.strip("()-%")
    try: v = float(t)
    except ValueError: return None
    return -v if neg else v

def words(path, page):
    """Words with positions from `pdftotext -bbox` (steadier than character spacing for tiny print)."""
    t = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), path, "-"], capture_output=True, text=True).stdout
    return [dict(x0=float(a), top=float(b), x1=float(c), bottom=float(d), text=html.unescape(w)) for a, b, c, d, w in
            re.findall(r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">(.*?)</word>', t)]

def rows_of(ws, tol=2.5):
    ws = sorted(ws, key=lambda w: ((w["top"] + w["bottom"]) / 2, w["x0"]))
    out = []
    for w in ws:
        y = (w["top"] + w["bottom"]) / 2
        if out and abs(out[-1][0] - y) <= tol: out[-1][1].append(w)
        else: out.append([y, [w]])
    return [(y, sorted(r, key=lambda w: w["x0"])) for y, r in out]

def grid(ws, ncols, label_x=None, gap=None, anchor="x1", need=0.3):
    """-> (anchors, [(label, {col: value}, y)])"""
    rows = rows_of(ws)
    data = []
    for y, r in rows:
        k = next((i for i, w in enumerate(r) if NUM.match(w["text"]) and (label_x is None or w["x0"] >= label_x)), None)
        if k is None: continue
        nums = [w for w in r[k:] if NUM.match(w["text"])]
        if len(nums) < 2 or len(nums) < len(r[k:]) * .6: continue
        # detached minus: "-" directly left of a number much closer than a column
        data.append((y, " ".join(w["text"] for w in r[:k]), nums))
    pos = sorted(((w["x0"] + w["x1"]) / 2 if anchor == "c" else w[anchor]) for _, _, n in data for w in n if not set(w["text"]) <= set("-–—"))
    if not pos: return [], []
    best = None
    for g in ([gap] if gap else [2, 3, 4, 5, 6, 7, 8, 10, 12]):
        cl = [[pos[0]]]
        for p in pos[1:]:
            (cl[-1].append(p) if p - cl[-1][-1] <= g else cl.append([p]))
        cl = [c for c in cl if len(c) >= max(1, len(data) * need * .3)]
        if best is None or abs(len(cl) - ncols) < abs(len(best) - ncols): best = cl
    anc = [sorted(c)[len(c) // 2] for c in best]
    out = []
    for y, lab, nums in data:
        cells, neg, nil = {}, set(), set()
        for w in nums:
            p = (w["x0"] + w["x1"]) / 2 if anchor == "c" else w[anchor]
            if set(w["text"]) <= set("-–—"):  # belongs to the cell it stands in: (previous edge, this edge]
                k = next((j for j, a in enumerate(anc) if p <= a + 2.5), len(anc) - 1)
                (neg if k not in neg else nil).add(k)
                continue
            k = min(range(len(anc)), key=lambda j: abs(anc[j] - p))
            v = val(w["text"])
            if v is not None: cells.setdefault(k, v)
        for k in neg:  # a dash sharing a cell with a number is its minus sign; alone it means nil
            cells[k] = -abs(cells[k]) if k in cells else 0.0
        out.append((lab, cells, y))
    return anc, out


def join_split_rows(recs, tcol, tol=0.004, unit=1.0):
    """Some statements print the minus signs (and a few short values) on a line just above the numbers.
    Join a row with the one or two rows above it when the joined row adds up to its total and the row alone does not,
    or when the row above holds only signs."""
    def ok(c):
        t = c.get(tcol)
        return t is not None and abs(sum(v for k, v in c.items() if k != tcol) - t) <= max(3 * unit, tol * abs(t))
    def join(a, b):
        if any(a.get(k) and b.get(k) for k in a): return {}  # two full rows, not one split row
        out = {}
        for k in set(a) | set(b):
            x, y = a.get(k), b.get(k)
            out[k] = y if x is None else (-abs(y) if x == 0 and y else (x if y in (None, 0) or x else y))
        return out
    out = []
    for i, (lab, c, y) in enumerate(recs):
        best, name = c, lab
        signs_above = i and recs[i - 1][1] and not any(recs[i - 1][1].values()) and abs(y - recs[i - 1][2]) < 14
        if not ok(c) or signs_above:
            for back in (1, 2, 3):
                if i - back < 0 or abs(y - recs[i - back][2]) > 30: break
                j, nm = c, lab
                for q in range(i - 1, i - back - 1, -1):
                    j, nm = join(recs[q][1], j), (recs[q][0] + " " + nm).strip()
                if ok(j):
                    best, name = j, nm
                    break
        out.append((name, best, y))
    return out
