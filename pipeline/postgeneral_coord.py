"""Party coordinated spending from the post-general reports, read from the raw electronic filings.

The FEC's bulk file pas226 takes weeks to add a new report. The four national party committees filed their
post-general reports (Oct 15 to Nov 23, 2026) on December 3, and their Schedule F lines list each coordinated
expenditure by candidate. This script downloads those filings and writes them, in pas226's column order, to
static/fec_postgeneral_coord.csv. fec.pas2_lines() adds the rows after the bulk file, but only for a committee
whose bulk 24C lines still end before the report's coverage start, so nothing is counted twice once the FEC
catches up.

Run by hand when a committee files or amends one of these reports:  python pipeline/postgeneral_coord.py
"""
import csv
import pathlib
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "static" / "fec_postgeneral_coord.csv"
SENATE = HERE.parent / "public" / "data" / "senate_money_2026.csv"

# committee id -> (name, FEC filing id of its latest post-general report, coverage start)
FILINGS = {
    "C00000935": ("DCCC", "2058432", "20261015"),
    "C00042366": ("DSCC", "2057577", "20261015"),
    "C00075820": ("NRCC", "2058177", "20261015"),
    "C00027466": ("NRSC", "2057124", "20261015"),
}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
COLS = ["CMTE_ID", "TRANSACTION_TP", "TRANSACTION_DT", "TRANSACTION_AMT", "CAND_ID", "CAND_NAME", "OFFICE", "STATE",
        "DISTRICT", "FILE_NUM", "COVERAGE_START", "PAYEE", "PURPOSE"]


def senate_ids():
    """State -> (Democratic, Republican) Senate candidate ids, for Schedule F lines filed without one."""
    out = {}
    with open(SENATE, encoding="utf8") as fh:
        for r in csv.DictReader(fh):
            if "Senate" in r["office"]:
                out[r["st"]] = (r["dem_cand_id"], r["rep_cand_id"])
    return out


def main():
    ids = senate_ids()
    rows = []
    for cmte, (name, fid, start) in FILINGS.items():
        req = urllib.request.Request(f"https://docquery.fec.gov/dcdev/posted/{fid}.fec", headers={"User-Agent": UA})
        text = urllib.request.urlopen(req, timeout=120).read().decode("latin-1")
        n = total = 0
        for line in text.split("\n"):  # not splitlines(): it also splits on the \x1c field separator
            f = line.rstrip("\r").split("\x1c")
            if not f[0].startswith("SF") or len(f) < 42:
                continue
            if len(f) > 42 and f[42] == "X":  # memo entries explain a payment already itemized
                continue
            cand, office, st = f[33], f[39], f[40]
            if not cand and office == "S" and st in ids:
                cand = ids[st][0 if name.startswith("D") else 1]
            d = f[27]  # YYYYMMDD -> MMDDYYYY, as in pas226
            rows.append({"CMTE_ID": cmte, "TRANSACTION_TP": "24C", "TRANSACTION_DT": d[4:] + d[:4],
                         "TRANSACTION_AMT": f[28], "CAND_ID": cand, "CAND_NAME": f"{f[34].strip()}, {f[35].strip()}",
                         "OFFICE": office, "STATE": st, "DISTRICT": f[41], "FILE_NUM": fid, "COVERAGE_START": start,
                         "PAYEE": f[16].strip(), "PURPOSE": f[30].strip()})
            n += 1
            total += float(f[28] or 0)
        print(f"{name} filing {fid}: {n} lines, ${total:,.2f}")
    with open(OUT, "w", encoding="utf8", newline="") as fh:
        w = csv.DictWriter(fh, COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {OUT.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
