"""Read FEC bulk files straight from the downloaded zip (or the plain CSV)."""
import csv
import io
import pathlib
import zipfile

from sources import FEC_FILES


def lines(paths, key, encoding="latin-1"):
    """Yield the lines of a pipe-delimited FEC bulk file."""
    _name, member = FEC_FILES[key]
    with zipfile.ZipFile(paths[key]) as zf:
        with zf.open(member) as raw:
            yield from io.TextIOWrapper(raw, encoding=encoding)


POSTGENERAL = pathlib.Path(__file__).resolve().parent / "static" / "fec_postgeneral_coord.csv"
PAS2_COLS = 21  # CMTE_ID ... SUB_ID


def pas2_lines(paths, log=None):
    """pas226 lines, then the post-general coordinated spending read from the raw filings
    (static/fec_postgeneral_coord.csv, see postgeneral_coord.py) for each committee whose bulk 24C lines
    still end before that report's coverage start. Once the FEC adds the report, the bulk file wins."""
    last = {}  # committee -> latest 24C date in the bulk file, as YYYYMMDD
    for line in lines(paths, "pas226"):
        f = line.split("|", 15)
        if len(f) > 14 and f[5] == "24C" and len(f[13]) == 8:
            d = f[13][4:] + f[13][:4]
            if d > last.get(f[0], ""):
                last[f[0]] = d
        yield line
    if not POSTGENERAL.exists():
        return
    used = {}
    with open(POSTGENERAL, encoding="utf8") as fh:
        for r in csv.DictReader(fh):
            if last.get(r["CMTE_ID"], "") >= r["COVERAGE_START"]:
                continue  # the bulk file already has this report
            f = [""] * PAS2_COLS
            f[0], f[5], f[13], f[14], f[16], f[18] = (r["CMTE_ID"], r["TRANSACTION_TP"], r["TRANSACTION_DT"],
                                                      r["TRANSACTION_AMT"], r["CAND_ID"], r["FILE_NUM"])
            f[2], f[7] = "30G", r["PAYEE"]
            used[r["CMTE_ID"]] = used.get(r["CMTE_ID"], 0) + float(r["TRANSACTION_AMT"] or 0)
            yield "|".join(f) + "\n"
    if log is not None:
        for c, a in used.items():
            log(f"pas226: added ${a:,.0f} of post-general coordinated spending for {c} from its raw filing")


def ie_rows(paths, encoding, errors="strict"):
    """Rows of independent_expenditure_2026.csv as dicts."""
    with open(paths["ie26"], encoding=encoding, errors=errors) as fh:
        yield from csv.DictReader(fh)
