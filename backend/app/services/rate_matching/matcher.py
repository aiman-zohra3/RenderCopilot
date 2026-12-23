"""Suggest a rate for each BOQ row from your own rate list (rates.csv).

load_rates(path)       -> list of {description, unit, rate}
match_rows(rows, rates) -> copies of the rows with four extra fields:
    rate            the suggested rate, only when we are confident, else None
    rate_suggestion the best guess when we are less sure, else None
    rate_match      the rates.csv description it was matched to
    rate_confidence "high", "check" or "none"

Rules (kept simple on purpose, so you can see why a row got its rate):
  high   description similarity >= 88 and the unit agrees  -> rate is filled in
  check  similarity >= 70 (unit agrees or is unknown)      -> shown as a suggestion, rate left blank
  none   anything else                                      -> blank
Lump sums, dayworks and percentage rows are never matched: they have no quantity x rate.

rates.csv needs a description column and a rate column. A unit column is used if there is one.
Heading names are matched loosely (description / item / work, rate / price / unit rate / cost).
"""
import csv
import re

from rapidfuzz import fuzz

HIGH, CHECK = 88, 70
DESC_NAMES = ("description", "item", "work", "activity", "name")
RATE_NAMES = ("rate", "unit rate", "price", "cost", "unit price")
UNIT_NAMES = ("unit", "units", "uom")


def norm_unit(text):
    text = (text or "").lower().replace(".", "").replace(" ", "")
    return {"no": "nr", "number": "nr", "each": "nr", "m²": "m2", "sqm": "m2", "m³": "m3", "cum": "m3", "linm": "m", "lm": "m", "no": "nr"}.get(text, text)


def norm_text(text):
    return re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower()).strip()


def _pick(headers, names):
    lowered = {h.strip().lower(): h for h in headers}
    for n in names:
        if n in lowered:
            return lowered[n]
    return None


def load_rates(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return []  # an empty file just means "no rates yet"
        d, r, u = (_pick(reader.fieldnames or [], names) for names in (DESC_NAMES, RATE_NAMES, UNIT_NAMES))
        if not (d and r):
            raise ValueError(f"rates file needs a description column and a rate column; found {reader.fieldnames}")
        rates = []
        for row in reader:
            try:
                rate = float(str(row[r]).replace(",", "").replace("£", "").strip())
            except ValueError:
                continue
            rates.append({"description": (row[d] or "").strip(), "unit": (row[u] or "").strip() if u else "", "rate": rate})
    return rates


def match_rows(rows, rates):
    prepared = [(norm_text(x["description"]), norm_unit(x["unit"]), x) for x in rates]
    out = []
    for row in rows:
        new = dict(row, rate=None, rate_suggestion=None, rate_match="", rate_confidence="none")
        out.append(new)
        if row["item_type"] != "measured" or row["quantity"] is None:
            continue
        text, unit = norm_text(row["description"]), norm_unit(row["unit"])
        best, best_score = None, 0
        for rtext, runit, entry in prepared:
            if runit and unit and runit != unit:
                continue  # a rate per m2 is never right for a quantity in m
            score = fuzz.token_set_ratio(text, rtext)
            if score > best_score:
                best, best_score = entry, score
        if best is None:
            continue
        new["rate_match"] = best["description"]
        if best_score >= HIGH and (norm_unit(best["unit"]) == unit):
            new["rate"], new["rate_confidence"] = best["rate"], "high"
        elif best_score >= CHECK:
            new["rate_suggestion"], new["rate_confidence"] = best["rate"], "check"
        else:
            new["rate_match"] = ""
    return out