#!/usr/bin/env python3
"""fetch_public.py: pull every input of the package straight from its publisher, into data/ (or the folder given).

The main run (run_all.py) never calls this and never touches the network; it reads the frozen files in data/.
Run this only to rebuild data/ from scratch or to see how the results move with newer data:

    python refresh/fetch_public.py data_refreshed      # then: PART5_DATA=data_refreshed python run_all.py

Standard library, plus openpyxl for the Census workbook. Sources:
  BEA      NIPA flat files (all series), quarterly and annual    https://apps.bea.gov/national/Release/TXT/NipaDataQ.txt
                                                                  https://apps.bea.gov/national/Release/TXT/NipaDataA.txt
  Census   C30 private construction spending, SA, monthly         https://www.census.gov/construction/c30/xlsx/privsatime.xlsx
  FRED     copies of BLS, Census, FHFA, Treasury and Federal Reserve series (the FRED API; needs a free key in
           the environment variable FRED_API_KEY, https://fred.stlouisfed.org/docs/api/api_key.html)
  Econvitals  the Interest Rate Decomposer's U.S. data (public JSON)  https://econvitals.org/tools/interest-rate-decomposer/data/us.json
"""
import csv, io, json, os, re, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "econvitals-replication (research; python urllib)"}
BEA_Q = ["A191RC", "B935RC", "C275RC", "C314RC", "LA001282", "A011RC"]
BEA_A = ["A191RC", "B850RC", "B852RC", "LA001105", "LA001106", "LA001145", "LA001146"]
FRED = {  # name: (FRED id, start)
    "PAYEMS": ("PAYEMS", "1959-01-01"),                 # BLS CES, total nonfarm, thousands, SA
    "CES5051700001": ("CES5051700001", "1990-01-01"),   # telecommunications
    "CES3133400001": ("CES3133400001", "1990-01-01"),   # computer and electronic products manufacturing
    "CES6054150001": ("CES6054150001", "1990-01-01"),   # computer systems design and related services
    "CES5051800001": ("CES5051800001", "1990-01-01"),   # computing infrastructure, data processing, web hosting
    "CES5051900001": ("CES5051900001", "1990-01-01"),   # web search portals and other information services
    "CES2023700001": ("CES2023700001", "1990-01-01"),   # heavy and civil engineering construction
    "CES2023610001": ("CES2023610001", "1990-01-01"),   # residential building
    "CES2023800101": ("CES2023800101", "2001-01-01"),   # residential specialty trade contractors
    "CES2023620001": ("CES2023620001", "1990-01-01"),   # nonresidential building
    "CES2023800201": ("CES2023800201", "2001-01-01"),   # nonresidential specialty trade contractors
    "CES3133500001": ("CES3133500001", "1990-01-01"),   # electrical equipment, appliances and components
    "HOUST": ("HOUST", "1959-01-01"),                   # Census housing starts, thousands, SAAR
    "POPTHM": ("POPTHM", "1959-01-01"),                 # BEA/Census population, thousands
    "HPIPONM226S": ("HPIPONM226S", "1991-01-01"),       # FHFA purchase-only house price index, SA
    "CPIAUCSL": ("CPIAUCSL", "1990-01-01"),             # BLS CPI-U, SA
    "PPIDCS": ("PPIDCS", "2018-01-01"),                 # BLS PPI, final demand construction (WPSFD43)
    "FYGFGDQ188S": ("FYGFGDQ188S", "2015-01-01"),       # Treasury/OMB, debt held by the public, percent of GDP
    "DFEDTAR": ("DFEDTAR", "2000-01-01"),               # Federal Reserve, fed funds target (to 2008-12-15)
    "DFEDTARU": ("DFEDTARU", "2008-12-16"),             # Federal Reserve, target range upper bound
    "DFEDTARL": ("DFEDTARL", "2008-12-16"),             # Federal Reserve, target range lower bound
    "RTWEXBGS": ("RTWEXBGS", "2006-01-01"),             # Federal Reserve real broad dollar index
}


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(10 * (i + 1))


def bea(out):
    for freq, codes, name in (("Q", BEA_Q, "bea_nipa_q.csv"), ("A", BEA_A, "bea_nipa_a.csv")):
        txt = get(f"https://apps.bea.gov/national/Release/TXT/NipaData{freq}.txt").decode("utf-8-sig")
        rows = {}
        for rec in csv.reader(io.StringIO(txt)):
            if len(rec) == 3 and rec[0] in codes:
                rows.setdefault(rec[1], {})[rec[0]] = rec[2].replace(",", "")
        with open(out / name, "w", newline="") as f:
            w = csv.writer(f); w.writerow(["period"] + codes)
            for p in sorted(rows):
                w.writerow([p] + [rows[p].get(c, "") for c in codes])
        print(name, len(rows), "periods")


def c30(out):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(get("https://www.census.gov/construction/c30/xlsx/privsatime.xlsx")),
                                read_only=True, data_only=True)
    rows = list(wb.active.iter_rows(values_only=True))
    h = next(i for i, r in enumerate(rows) if str(r[0]).strip() == "Date")
    names = [re.sub(r"\s+", " ", str(v).replace("_x000D_", " ")).strip() for v in rows[h]]
    names = [re.sub(r"(\D)\d$", r"\1", n) for n in names]
    body = [r for r in rows[h + 1:] if re.match(r"^[A-Z][a-z]{2}-\d{2}[pr]?$", str(r[0]))]
    months = []
    for r in body:
        mon, yy = str(r[0]).rstrip("pr").split("-")
        y = 2000 + int(yy) if int(yy) < 70 else 1900 + int(yy)
        m = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].index(mon) + 1
        months.append((f"{y:04d}-{m:02d}-01", r))
    months.sort()
    with open(out / "census_c30_private_sa_m.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["month"] + names[1:])
        for d, r in months:
            w.writerow([d] + ["" if v is None or str(v).strip() in ("", "(NA)", "(S)", "(X)") else v for v in r[1:len(names)]])
    print("census_c30_private_sa_m.csv", len(months), "months")


def fred(out):
    key = os.environ.get("FRED_API_KEY")
    if not key:
        raise RuntimeError("no FRED_API_KEY in the environment")
    with open(out / "fred_series.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["series", "fred_id", "date", "value"])
        for name, (fid, start) in FRED.items():
            url = (f"https://api.stlouisfed.org/fred/series/observations?series_id={fid}&api_key={key}"
                   f"&file_type=json&observation_start={start}")
            n = 0
            for o in json.loads(get(url))["observations"]:
                if o["value"] not in ("", "."):
                    w.writerow([name, fid, o["date"], o["value"]]); n += 1
            print("fred", name, n); time.sleep(0.5)


def decomposer(out):
    d = json.loads(get("https://econvitals.org/tools/interest-rate-decomposer/data/us.json"))
    with open(out / "econvitals_decomposer_us10y.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "yield", "expected_path", "term_premium"])
        for i, dt in enumerate(d["dates"]):
            if dt >= "2019-01-01":
                y, p, t = d["yield"]["10y"][i], d["path"]["10y"][i], d["premium"]["10y"][i]
                if None not in (y, p, t):
                    w.writerow([dt, y, p, t])
    print("econvitals_decomposer_us10y.csv written")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data_refreshed"
    out.mkdir(exist_ok=True)
    for fn in (bea, fred, c30, decomposer):
        try:
            fn(out)
        except Exception as ex:
            print(f"{fn.__name__}: FAILED ({ex!r})")
