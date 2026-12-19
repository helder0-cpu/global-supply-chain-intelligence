#!/usr/bin/env python3
"""Collect real World Bank data and build the project dataset.

Uses only the Python standard library (urllib/json/csv), so it runs
with no `pip install`:

    python3 src/collect.py            # uses cache when available
    python3 src/collect.py --refresh  # forces new API requests

Data source: World Bank API v2 (https://api.worldbank.org/v2), no key
required. For each indicator we request the most recent year first
and, per country, take the most recent value inside a recent
window (requiring at least 8 of the 10 sample countries overall).
The year of every cell is recorded in the output, because annual
indicators and the Logistics Performance Index are not published
on the same schedule and countries report at different speeds.

Note on the request shape: we use the API's official CSV download
(`downloadformat=csv`, one zip per indicator with every country and
year) and filter locally. The JSON endpoints frequently returned
HTTP 502/timeouts during development; the CSV download was far more
reliable, and one request per indicator also means the "most recent
year with enough coverage" rule is applied to the full history.
Parsed results are cached in data/raw_cache.json so re-runs work
offline and partial progress is never lost when the API is flaky.
"""

import csv
import io
import json
import zipfile
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from resilience_index import compute_index  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CACHE_FILE = DATA_DIR / "raw_cache.json"
API = "https://api.worldbank.org/v2"

COUNTRIES = {
    "BRA": "Brazil",
    "USA": "United States",
    "CHN": "China",
    "DEU": "Germany",
    "MEX": "Mexico",
    "IND": "India",
    "VNM": "Vietnam",
    "CHL": "Chile",
    "ARG": "Argentina",
    "ZAF": "South Africa",
}

# code -> (label, unit, candidate years newest-first, in_index)
INDICATORS = {
    "LP.LPI.OVRL.XQ": (
        "Logistics performance index: Overall (1=low to 5=high)",
        "score 1-5",
        [2025, 2024, 2023, 2022, 2018, 2016],
        True,
    ),
    "NE.TRD.GNFS.ZS": ("Trade (% of GDP)", "% of GDP", [2025, 2024, 2023], True),
    "TX.VAL.TECH.MF.ZS": (
        "High-technology exports (% of manufactured exports)",
        "% of manufactured exports",
        [2025, 2024, 2023],
        True,
    ),
    "NV.IND.MANF.ZS": (
        "Manufacturing, value added (% of GDP)",
        "% of GDP",
        [2025, 2024, 2023],
        True,
    ),
    "IT.NET.USER.ZS": (
        "Individuals using the Internet (% of population)",
        "% of population",
        [2025, 2024, 2023],
        True,
    ),
    "NE.EXP.GNFS.ZS": (
        "Exports of goods and services (% of GDP)",
        "% of GDP",
        [2025, 2024, 2023],
        False,
    ),
    "NE.IMP.GNFS.ZS": (
        "Imports of goods and services (% of GDP)",
        "% of GDP",
        [2025, 2024, 2023],
        False,
    ),
    "NY.GDP.MKTP.CD": ("GDP (current US$)", "US$", [2025, 2024, 2023], False),
}

MIN_COVERAGE = 8  # of the 10 sample countries


def parse_world_bank_payload(payload, countries=COUNTRIES):
    """Extract {iso3: value} for the sample countries from a JSON payload.

    Kept for completeness/testing; the collector itself uses the CSV
    download below. Missing values stay missing (never invented).
    """
    if not payload or len(payload) < 2 or not payload[1]:
        return {}
    values = {}
    for row in payload[1]:
        code = row.get("countryiso3code")
        if code in countries and row.get("value") is not None:
            values[code] = float(row["value"])
    return values


def parse_indicator_csv(text, countries=COUNTRIES):
    """Parse a World Bank wide-format indicator CSV.

    Returns {year: {iso3: value}} for the sample countries. The file
    starts with a few metadata lines before the "Country Name" header.
    """
    lines = text.splitlines()
    header_at = next(
        i for i, line in enumerate(lines) if line.startswith('"Country Name"')
        or line.startswith("Country Name")
    )
    reader = csv.DictReader(lines[header_at:])
    by_year = {}
    for row in reader:
        code = row.get("Country Code")
        if code not in countries:
            continue
        for column, value in row.items():
            if column and column.isdigit() and value not in (None, ""):
                by_year.setdefault(int(column), {})[code] = float(value)
    return by_year


def fetch_indicator_history(code, retries=12, timeout=15):
    """Download one indicator (all countries/years) as CSV via the API."""
    url = f"{API}/en/indicator/{code}?downloadformat=csv"
    last_error = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "global-supply-chain-intelligence/0.1"}
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                archive = zipfile.ZipFile(io.BytesIO(response.read()))
            name = next(
                n for n in archive.namelist()
                if n.startswith("API_") and n.endswith(".csv")
            )
            return parse_indicator_csv(
                archive.read(name).decode("utf-8-sig")
            )
        except Exception as error:  # API is intermittently 502/timeout
            last_error = error
            print(f"  retry {attempt + 1}/{retries} {code}: {error}")
            time.sleep(min(2 * (attempt + 1), 8))
    raise RuntimeError(f"World Bank API failed for {code}: {last_error}")


def collect(refresh=False):
    DATA_DIR.mkdir(exist_ok=True)
    cache = {}
    if CACHE_FILE.exists() and not refresh:
        cache = json.loads(CACHE_FILE.read_text(encoding="utf-8"))

    indicators = {}
    records = {code: {} for code in COUNTRIES}
    for code, (label, unit, years, in_index) in INDICATORS.items():
        if code in cache and not refresh:
            history = {int(y): v for y, v in cache[code].items()}
        else:
            print(f"Fetching {code} (CSV download) ...")
            history = fetch_indicator_history(code)
            cache[code] = {str(y): v for y, v in history.items()}
            CACHE_FILE.write_text(json.dumps(cache, indent=1), encoding="utf-8")
        # Most recent value per country inside the candidate window.
        # Annual indicators are not reported by every country in the
        # same year (e.g. the USA had no 2025 trade/manufacturing
        # value yet), so each cell keeps its own year, recorded in
        # the output instead of pretending everything is one vintage.
        values, years_used = {}, {}
        for country in COUNTRIES:
            for year in years:
                if country in history.get(year, {}):
                    values[country] = history[year][country]
                    years_used[country] = year
                    break
        print(f"  {code}: {len(values)}/10 countries, "
              f"years {sorted(set(years_used.values()))}")
        if len(values) < MIN_COVERAGE:
            raise RuntimeError(
                f"Coverage below {MIN_COVERAGE}/10 for {code}: {len(values)}"
            )
        unique_years = sorted(set(years_used.values()))
        year_label = (str(unique_years[0]) if len(unique_years) == 1
                      else f"{unique_years[0]}-{unique_years[-1]}")
        indicators[code] = {
            "label": label,
            "unit": unit,
            "year_label": year_label,
            "years": years_used,
            "in_index": in_index,
            "values": values,
            "missing": sorted(set(COUNTRIES) - set(values)),
        }
        for country in COUNTRIES:
            records[country][code] = values.get(country)

    ranking = compute_index(records)
    for row in ranking:
        row["name"] = COUNTRIES[row["country"]]

    dataset = {
        "generated_on": date.today().isoformat(),
        "source": "World Bank API v2 (api.worldbank.org), World Development Indicators",
        "countries": COUNTRIES,
        "indicators": indicators,
        "ranking": ranking,
    }
    (DATA_DIR / "dataset.json").write_text(
        json.dumps(dataset, indent=1), encoding="utf-8"
    )
    # Embedded copy so index.html works from file:// with no server.
    (ROOT / "assets" / "data.js").write_text(
        "window.SUPPLY_CHAIN_DATA = "
        + json.dumps(dataset)
        + ";\n",
        encoding="utf-8",
    )
    with open(DATA_DIR / "indicators.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["country_code", "country", "indicator_code", "indicator", "year", "value"]
        )
        for code, info in indicators.items():
            for country, value in sorted(info["values"].items()):
                writer.writerow(
                    [country, COUNTRIES[country], code, info["label"],
                     info["years"][country], value]
                )
    with open(DATA_DIR / "ranking.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["rank", "country_code", "country", "score", "coverage",
             "logistics", "trade_openness", "high_tech_exports",
             "manufacturing", "internet_users"]
        )
        for row in ranking:
            c = row["components"]
            writer.writerow(
                [row["rank"], row["country"], row["name"], row["score"],
                 row["coverage"], c["logistics"], c["trade_openness"],
                 c["high_tech_exports"], c["manufacturing"], c["internet_users"]]
            )
    return dataset


if __name__ == "__main__":
    result = collect(refresh="--refresh" in sys.argv)
    print("\nRanking (Supply Chain Resilience Index):")
    for row in result["ranking"]:
        print(f"  {row['rank']:>2}. {row['name']:<15} {row['score']}")
    print("\nWrote data/dataset.json, data/indicators.csv, "
          "data/ranking.csv and assets/data.js")
