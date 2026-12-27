"""Rates and pricing. A missing rate stays missing: it is reported, never guessed or counted as zero."""
import csv
import datetime as dt
import json
import os
from pathlib import Path

from .catalogue import GROUPS, ITEMS, group_of

PACKS = Path(__file__).parent / "countries"
FIELDS = ["code", "description_en", "description_ar", "unit", "low", "high", "kind", "source", "checked"]
STALE_DAYS = 180


def countries():
    return {p.stem: json.loads(p.read_text("utf-8")) for p in sorted(PACKS.glob("*.json"))}


def get_country(key):
    packs = countries()
    k = key.strip()
    for code, p in packs.items():
        if k.lower() in (code.lower(), p["name_en"].lower(), p["name_ar"].lower()):
            return p
    raise ValueError(f"Country '{key}' has no pack. Available: " + ", ".join(f"{c} ({p['name_en']})" for c, p in packs.items()))


def load_rates(country, csv_path=None):
    rates = {r["code"]: r | {"kind": country["rate_kind"], "origin": "public benchmark"} for r in country["rates"]}
    csv_path = csv_path or os.environ.get("VILLA_MCP_RATES")
    if not csv_path:
        return rates
    path = Path(csv_path).expanduser()
    if not path.is_file():
        raise ValueError(f"Rates file not found: {path}")
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if not {"code", "low"} <= set(reader.fieldnames or []):
            raise ValueError("Rates CSV needs at least 'code' and 'low'. Create one with villa_export_rates_template.")
        for n, row in enumerate(reader, 2):
            if not (row.get("low") or "").strip():
                continue
            code = row["code"].strip()
            if code not in ITEMS:
                raise ValueError(f"Rates CSV line {n}: unknown code '{code}'. See villa_list_items.")
            try:
                low = float(row["low"]); high = float(row.get("high") or low)
            except ValueError:
                raise ValueError(f"Rates CSV line {n}: low/high must be numbers") from None
            if not 0 < low <= high < 1e12:
                raise ValueError(f"Rates CSV line {n}: need 0 < low <= high")
            kind = (row.get("kind") or "sell").strip().lower()
            if kind not in ("sell", "cost"):
                raise ValueError(f"Rates CSV line {n}: kind must be 'sell' or 'cost'")
            rates[code] = dict(code=code, low=low, high=high, kind=kind, origin="private file",
                               source=row.get("source") or "private file", checked=row.get("checked") or "", scope="")
    return rates


def _choose_basis(name, want, items, rates):
    kinds = {k: [i for i in items if group_of(i["code"]) == (name, k)] for k in ("elemental", "detailed")}
    e, d = kinds["elemental"], kinds["detailed"]
    if not e or not d:
        have = "elemental" if e else "detailed"
        if want != "auto" and (e or d) and want != have:
            raise ValueError(f"This BOQ has no {want} {name} items; use '{have}' or 'auto'")
        return have
    if want != "auto":
        return want
    if all(i["code"] in rates for i in d):
        return "detailed"
    return "elemental" if all(i["code"] in rates for i in e) else "detailed"


def price(items, country, rates, basis=None, markup_pct=0.0, today=None):
    """items: [{code, qty}]. basis: {group: auto|elemental|detailed}. markup_pct applies only to rates of kind 'cost'."""
    for i in items:
        if i["code"] not in ITEMS:
            raise ValueError(f"Unknown item code '{i['code']}'. See villa_list_items.")
    basis = {g: _choose_basis(g, (basis or {}).get(g, "auto"), items, rates) for g in GROUPS}
    vat = country["vat_pct"] / 100
    today = today or dt.date.today()
    lines, unpriced, notes = [], [], []
    low = high = 0.0
    for i in items:
        code, qty = i["code"], float(i["qty"])
        sec, en, ar, unit = ITEMS[code]
        line = dict(code=code, section=sec, description_en=en, description_ar=ar, unit=unit, qty=round(qty, 2),
                    note=i.get("note", ""), status="priced", rate_low=None, rate_high=None, amount_low=None, amount_high=None, source="", checked="", origin="")
        group, kind = group_of(code)
        if group and basis[group] != kind:
            line["status"] = "included elsewhere"
        elif code not in rates:
            line["status"] = "UNPRICED"
            unpriced.append(code)
        else:
            r = rates[code]
            m = 1 + markup_pct / 100 if r["kind"] == "cost" else 1
            if r.get("vat_included"):
                m /= 1 + vat
            a, b = round(r["low"] * m, 3), round(r["high"] * m, 3)
            line |= dict(rate_low=a, rate_high=b, amount_low=round(a * line["qty"], 2), amount_high=round(b * line["qty"], 2),
                         source=r["source"], checked=r["checked"], origin=r["origin"])
            low += line["amount_low"]; high += line["amount_high"]
            try:
                if (today - dt.date.fromisoformat(r["checked"])).days > STALE_DAYS:
                    notes.append(f"{code}: rate checked {r['checked']}, older than {STALE_DAYS} days")
            except ValueError:
                notes.append(f"{code}: rate has no valid check date")
            if r["kind"] == "cost" and markup_pct == 0:
                notes.append(f"{code}: cost rate used with 0% markup")
        lines.append(line)
    if any(l["origin"] == "public benchmark" for l in lines):
        notes.append(country["rate_note"])
    if basis["irrigation"] == "elemental" and any(i["code"] == "IRR_BUBBLER" for i in items):
        notes.append("Tree bubblers and their pipework are not covered by the per-m2 irrigation rates; add them or use detailed rates.")
    if basis["building"] == "elemental" and any(group_of(l["code"]) == ("building", "detailed") for l in lines):
        notes.append("The building is priced per built-up m2, which covers structure, finishes and MEP. Material choices change the quantities "
                     "but not this price until the detailed items have rates.")
    billable = [l for l in lines if l["status"] != "included elsewhere"]
    return dict(country=country["code"], currency=country["currency"], basis=basis, complete=not unpriced,
                items_priced=f"{len(billable) - len(unpriced)}/{len(billable)}", unpriced=unpriced,
                subtotal_low=round(low, 2), subtotal_high=round(high, 2), vat_pct=country["vat_pct"],
                total_low=round(low * (1 + vat), 2), total_high=round(high * (1 + vat), 2), notes=list(dict.fromkeys(notes)), lines=lines)


def write_template(country, path):
    known = {r["code"]: r for r in country["rates"]}
    with Path(path).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        for code, (_, en, ar, unit) in ITEMS.items():
            r = known.get(code, {})
            w.writerow(dict(code=code, description_en=en, description_ar=ar, unit=unit, low=r.get("low", ""), high=r.get("high", ""),
                            kind="sell", source=r.get("source", ""), checked=r.get("checked", "")))
