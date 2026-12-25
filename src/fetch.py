"""Fetch the two public series this analysis needs, and cache them month by month.

Sources, both free and key-less:
- World Bank Global Economic Monitor, monthly official exchange rate for Egypt
  (indicator DPANUSLCU, source 15): EGP per USD, period average.
- UN Comtrade, Egyptian monthly imports, total value in USD.

Comtrade's public preview endpoint allows one period per request, so the months
are cached one file at a time under data/raw/ and the script skips what it has.

    python -m src.fetch fx
    python -m src.fetch trade 2022-01 2022-12
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
FX_URL = ("https://api.worldbank.org/v2/country/EGY/indicator/DPANUSLCU"
          "?format=json&source=15&per_page=400&date=2019M01:2026M12")
TRADE_URL = ("https://comtradeapi.un.org/public/v1/preview/C/M/HS"
             "?reporterCode=818&period={period}&cmdCode=TOTAL&flowCode=M&partnerCode=0")


def get(url: str, attempts: int = 3) -> bytes:
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.read()
        except Exception as error:  # noqa: BLE001 - the point is to retry anything
            if attempt == attempts - 1:
                raise
            print(f"  retry after {error}")
            time.sleep(2)
    return b""


def fetch_fx() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    payload = json.loads(get(FX_URL))
    rows = [(row["date"], row["value"]) for row in payload[1] if row["value"] is not None]
    (RAW / "fx_monthly.json").write_text(json.dumps(rows), encoding="utf-8")
    print(f"fx: {len(rows)} months, {rows[-1][0]} to {rows[0][0]}")


def fetch_trade(start: str, end: str) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    year, month = int(start[:4]), int(start[5:])
    end_year, end_month = int(end[:4]), int(end[5:])
    while (year, month) <= (end_year, end_month):
        period = f"{year}{month:02d}"
        path = RAW / f"comtrade_{period}.json"
        if path.exists():
            print(f"{period}: cached")
        else:
            body = get(TRADE_URL.format(period=period))
            path.write_bytes(body)
            try:
                payload = json.loads(body)
                rows = [r for r in (payload.get("data") or []) if r.get("partnerCode") == 0]
                value = rows[0]["primaryValue"] if rows else None
                print(f"{period}: {value}")
            except json.JSONDecodeError:
                print(f"{period}: bad payload")
        month += 1
        if month > 12:
            month, year = 1, year + 1


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "fx"
    if command == "fx":
        fetch_fx()
    else:
        fetch_trade(sys.argv[2], sys.argv[3])
