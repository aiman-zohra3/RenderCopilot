"""Score the extractor against your hand-typed expected rows.

Run from the backend folder:
    python ..\\evals\\score.py              every tender that has a PDF and a CSV
    python ..\\evals\\score.py tachbrook    just one

A tender is looked up as:
    sample-data/tenders/<name>.pdf
    sample-data/expected-rows/<name>.csv
"""
import csv
import sys
from pathlib import Path

from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.services.extraction.extract import extract_rows  # noqa: E402

REQUIRED = {"ref", "description", "quantity", "unit"}


def norm_unit(text):
    return " ".join(text.lower().replace(".", "").split())


def num(value):
    value = (value or "").strip().replace(",", "")
    try:
        return float(value)
    except ValueError:
        return None


def same_number(expected, found):
    found = None if found is None else float(found)
    return expected == found


def load_expected(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in reader]
    if not rows or not REQUIRED <= rows[0].keys():
        return None
    return rows


def pair_up(expected, found):
    """Match each expected row to a found row: by (page, ref) first, then by description."""
    pairs, used = {}, set()
    by_ref = {}
    for i, f in enumerate(found):
        if f["ref"]:
            by_ref.setdefault((str(f["page"]), f["ref"]), i)  # refs can restart on every page
    for n, e in enumerate(expected):
        i = by_ref.get((e.get("page", str(found[0]["page"]) if found else ""), e["ref"])) if e["ref"] else None
        if i is not None and i not in used:
            pairs[n] = i
            used.add(i)
    for n, e in enumerate(expected):
        if n in pairs:
            continue
        best, best_score = None, 80
        for i, f in enumerate(found):
            if i in used:
                continue
            score = fuzz.token_set_ratio(e["description"], f["description"])
            if score >= best_score:
                best, best_score = i, score
        if best is not None:
            pairs[n] = best
            used.add(best)
    return pairs, used


def score_one(name):
    pdf = ROOT / "sample-data" / "tenders" / f"{name}.pdf"
    csv_path = ROOT / "sample-data" / "expected-rows" / f"{name}.csv"
    expected = load_expected(csv_path)
    print(f"\n=== {name} ===")
    if expected is None:
        print("  skipped: this CSV is not a priced-rows file")
        return None
    if not pdf.exists():
        print(f"  skipped: PDF not found at {pdf}")
        return None

    found = extract_rows(pdf)
    pairs, used = pair_up(expected, found)
    n = len(expected)
    counts = dict(found_row=0, quantity=0, unit=0, item_type=0, category=0, page=0, full=0)
    problems = []

    for k, e in enumerate(expected):
        label = e["ref"] or e["description"][:40]
        if k not in pairs:
            problems.append(f"  {label}: NOT FOUND")
            continue
        f = found[pairs[k]]
        counts["found_row"] += 1
        q_ok = same_number(num(e["quantity"]), f["quantity"])
        u_ok = norm_unit(e["unit"]) == norm_unit(f["unit"])
        t_ok = e.get("item_type", f["item_type"]) == f["item_type"]
        c_ok = fuzz.partial_ratio(e.get("category", "").lower(), f["category"].lower()) >= 85 if "category" in e else True
        p_ok = e.get("page", str(f["page"])) == str(f["page"])
        for key, ok in (("quantity", q_ok), ("unit", u_ok), ("item_type", t_ok), ("category", c_ok), ("page", p_ok)):
            counts[key] += ok
        counts["full"] += q_ok and u_ok
        if not q_ok:
            problems.append(f"  {label}: quantity expected {e['quantity'] or 'blank'}, got {f['quantity']}")
        if not u_ok:
            problems.append(f"  {label}: unit expected '{e['unit']}', got '{f['unit']}'")
        if not t_ok:
            problems.append(f"  {label}: item_type expected {e['item_type']}, got {f['item_type']}")
        if not c_ok:
            problems.append(f"  {label}: category expected '{e['category']}', got '{f['category']}'")
        if not p_ok:
            problems.append(f"  {label}: page expected {e['page']}, got {f['page']}")

    extra = [f for i, f in enumerate(found) if i not in used]
    print(f"  expected {n} rows, extractor found {len(found)}")
    print(f"  categories seen: {sorted({f['category'] for f in found})}")
    for label, key in (("rows found", "found_row"), ("quantity right", "quantity"), ("unit right", "unit"),
                       ("item type right", "item_type"), ("category right", "category"), ("page right", "page")):
        print(f"  {label:<16}{counts[key]}/{n}")
    print(f"  extra rows      {len(extra)}")
    pct = 100 * counts["full"] / n
    print(f"  FULLY CORRECT   {counts['full']}/{n} ({pct:.0f}%)   <- row found, quantity and unit right")
    for p in problems:
        print(p)
    for f in extra:
        print(f"  EXTRA: {f['ref'] or '-'} {f['description'][:50]}")
    return counts["full"], n


def main():
    names = sys.argv[1:] or sorted(p.stem for p in (ROOT / "sample-data" / "expected-rows").glob("*.csv"))
    totals = [r for r in (score_one(name) for name in names) if r]
    if len(totals) > 1:
        done, total = map(sum, zip(*totals))
        print(f"\nALL TENDERS: {done}/{total} rows fully correct ({100 * done / total:.0f}%)")


if __name__ == "__main__":
    main()