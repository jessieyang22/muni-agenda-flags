"""Fiscal ratios per issuer from the Census Annual Survey of State and Local Government Finances.

Source: 2022 Individual Unit File (latest public-use vintage at run time). Amounts are in $ thousands.
"""
import io, zipfile, pathlib
import pandas as pd
import requests

RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"
ZIP_URL = "https://www2.census.gov/programs-surveys/gov-finances/tables/2022/2022_Individual_Unit_File.zip"
PAGE_URL = "https://www.census.gov/data/datasets/2022/econ/local/public-use-datasets.html"
DOC = "2022 S&L Public Use Files Technical Documentation.pdf (inside the zip)"

# Legistar client -> Census 12-character unit ID (found by name in Fin_PID_2022.txt)
UNIT_IDS = {
    "seattle": "532033184255", "oakland": "062001123093", "sanjose": "062085100745",
    "denver": "082031194647", "boston": "252025128108", "kingcounty": "531033209716",
    "alameda": "062001161122", "phoenix": "042013207536", "milwaukee": "552079136562",
    "pittsburgh": "422003133470", "columbus": "392049209050",
}


def _zip():
    RAW.mkdir(parents=True, exist_ok=True)
    p = RAW / "2022_Individual_Unit_File.zip"
    if not p.exists():
        p.write_bytes(requests.get(ZIP_URL, timeout=300).content)
    return zipfile.ZipFile(p)


def build():
    z = _zip()
    inv = {v: k for k, v in UNIT_IDS.items()}
    amt = {k: {} for k in UNIT_IDS}
    meta = {}
    with z.open("2022_Individual_Unit_files/2022FinEstDAT_07152026modp.txt") as f:
        for raw in io.TextIOWrapper(f, encoding="latin1"):
            k = inv.get(raw[:12])
            if k:
                amt[k][raw[12:15]] = int(raw[15:27])
    with z.open("2022_Individual_Unit_files/Fin_PID_2022.txt") as f:
        for raw in io.TextIOWrapper(f, encoding="latin1"):
            k = inv.get(raw[:12])
            if k:
                meta[k] = dict(census_name=raw[12:76].strip(), pop=int(raw[116:125]), fye=raw[140:144])
    rows = []
    for k in UNIT_IDS:
        a, m = amt[k], meta[k]
        tax = sum(v for c, v in a.items() if c[0] == "T")
        interest = sum(v for c, v in a.items() if c[0] == "I")
        debt = a["49U"]
        src = f"{ZIP_URL} (unit {UNIT_IDS[k]}, {m['census_name']})"
        rows.append(dict(
            client=k, census_name=m["census_name"], population=m["pop"], fiscal_year_end_mmdd=m["fye"],
            fiscal_year=2022,
            lt_debt_outstanding_usd_m=round(debt / 1e3, 1),
            debt_per_capita_usd=round(debt * 1e3 / m["pop"]),
            debt_to_own_taxes_x=round(debt / tax, 2),
            interest_on_debt_pct_of_taxes=round(100 * interest / tax, 1),
            property_tax_pct_of_taxes=round(100 * a.get("T01", 0) / tax, 1),
            debt_change_pct=round(100 * (debt / a["19U"] - 1), 1),
            debt_issued_usd_m=round(a["29U"] / 1e3, 1),
            source_url=src,
            source_items="debt=49U (LT debt outstanding), begin=19U, issued=29U; taxes=sum of T-codes; interest=sum of I-codes; prop tax=T01; population=Fin_PID_2022.txt",
            source_page=PAGE_URL,
        ))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    print(build().drop(columns=["source_url", "source_items", "source_page"]).to_string())
