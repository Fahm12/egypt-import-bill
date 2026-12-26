"""What a devaluation does to an import bill, measured on Egypt's own numbers.

The question an importer asks is not "what is the exchange rate" but "what will
next year's purchases cost me in pounds". Those are different numbers, because
the dollar bill does not stay put when the pound falls: volumes fall, orders are
deferred, and the mix shifts. This measures the gap between the two.

Data, both free and key-less:
- EGP per USD, monthly period average, World Bank Global Economic Monitor
  (indicator DPANUSLCU, source 15).
- Egypt's monthly imports of goods, USD, UN Comtrade (reporter 818, HS, total).

    python -m src.build
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DATA = ROOT / "data"
REPORTS = ROOT / "reports"


def fx_series() -> pd.DataFrame:
    rows = json.loads((RAW / "fx_monthly.json").read_text(encoding="utf-8"))
    frame = pd.DataFrame(rows, columns=["label", "fx"])
    frame["month"] = frame["label"].str.replace("M", "-", regex=False)
    return frame[["month", "fx"]].sort_values("month").reset_index(drop=True)


def trade_series() -> pd.DataFrame:
    records = []
    for path in sorted(RAW.glob("comtrade_*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = [row for row in (payload.get("data") or []) if row.get("partnerCode") == 0]
        if not rows:
            continue
        period = rows[0]["period"]
        records.append({"month": f"{period[:4]}-{period[4:]}", "imports_usd": rows[0]["primaryValue"]})
    return pd.DataFrame(records).sort_values("month").reset_index(drop=True)


def build() -> pd.DataFrame:
    frame = fx_series().merge(trade_series(), on="month", how="inner").sort_values("month")
    frame["imports_egp"] = frame["imports_usd"] * frame["fx"]
    frame["ln_usd"] = np.log(frame["imports_usd"])
    frame["ln_egp"] = np.log(frame["imports_egp"])
    frame["ln_fx"] = np.log(frame["fx"])
    frame["d_ln_fx"] = frame["ln_fx"].diff()
    frame["d_ln_usd"] = frame["ln_usd"].diff()
    frame["d_ln_egp"] = frame["ln_egp"].diff()
    frame["fx_3m"] = frame["fx"] / frame["fx"].shift(3) - 1
    return frame.reset_index(drop=True)


def ols(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Coefficients, standard errors and R² for y = a + Xb, plain least squares."""
    x = np.atleast_2d(x)
    if x.shape[0] != len(y):
        x = x.T
    design = np.column_stack([np.ones(len(y)), x])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    residual = y - design @ beta
    dof = max(1, len(y) - design.shape[1])
    sigma2 = float(residual @ residual) / dof
    covariance = sigma2 * np.linalg.inv(design.T @ design)
    standard_errors = np.sqrt(np.diag(covariance))
    r_squared = 1 - float(residual @ residual) / float(((y - y.mean()) ** 2).sum())
    return beta, standard_errors, r_squared


def pass_through(frame: pd.DataFrame) -> dict:
    """What a 1% fall in the pound does to the dollar bill, and so to the pound bill.

    The pound bill is the dollar bill times the rate, by definition, so regressing
    both would just reproduce that identity. The only question with content is
    whether the dollar bill falls when the pound does: if it does not, the pound
    bill rises almost one for one.

    One lag, not a long distributed lag: 48 monthly points and a slow series would
    fit noise, and a fitted lag structure is not worth the false precision.
    """
    data = frame.copy()
    data["d_ln_fx_lag1"] = frame["d_ln_fx"].shift(1)
    data = data.dropna(subset=["d_ln_usd", "d_ln_fx", "d_ln_fx_lag1"])
    y = data["d_ln_usd"].to_numpy()
    x = data[["d_ln_fx", "d_ln_fx_lag1"]].to_numpy()
    beta, errors, r2 = ols(y, x)
    same, lag = float(beta[1]), float(beta[2])
    return {
        "usd_bill_same_month": round(same, 3),
        "usd_bill_same_month_se": round(float(errors[1]), 3),
        "usd_bill_next_month": round(lag, 3),
        "usd_bill_next_month_se": round(float(errors[2]), 3),
        "implied_egp_bill_same_month": round(1 + same, 3),
        "implied_egp_bill_next_month": round(lag, 3),
        "r_squared": round(r2, 3),
        "months": int(len(y)),
        "note": "the pound bill is the dollar bill times the rate, so its response is "
                "this one plus one on the same month and the same on the lag",
    }


def episodes(frame: pd.DataFrame, threshold: float = 0.08) -> pd.DataFrame:
    """Months where the pound fell more than `threshold` against the dollar."""
    frame = frame.copy()
    frame["fx_1m"] = frame["fx"] / frame["fx"].shift(1) - 1
    hits = frame[frame["fx_1m"] > threshold]
    return hits[["month", "fx", "fx_1m"]].assign(fx_1m=lambda d: (d.fx_1m * 100).round(1))


def episode_paths(frame: pd.DataFrame, events: list[str], horizon: int = 12) -> pd.DataFrame:
    """Average path of the dollar bill and the pound bill after a devaluation month."""
    index = {month: i for i, month in enumerate(frame["month"])}
    rows = []
    for event in events:
        start = index.get(event)
        if start is None or start < 1:
            continue
        base_usd, base_egp = frame["ln_usd"][start - 1], frame["ln_egp"][start - 1]
        for step in range(0, horizon + 1):
            position = start + step
            if position >= len(frame):
                break
            rows.append({
                "event": event, "step": step,
                "usd": float(frame["ln_usd"][position] - base_usd),
                "egp": float(frame["ln_egp"][position] - base_egp),
            })
    if not rows:
        return pd.DataFrame()
    paths = pd.DataFrame(rows)
    return paths.groupby("step")[["usd", "egp"]].mean().round(4)


def main() -> None:
    frame = build()
    DATA.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    frame.to_csv(DATA / "egypt_imports_monthly.csv", index=False)

    events = episodes(frame)
    results = pass_through(frame)
    paths = episode_paths(frame, events["month"].tolist())

    summary = {
        "months": int(len(frame)),
        "first_month": frame["month"].iloc[0],
        "last_month": frame["month"].iloc[-1],
        "fx_first": round(float(frame["fx"].iloc[0]), 2),
        "fx_last": round(float(frame["fx"].iloc[-1]), 2),
        "pass_through": results,
        "episodes": events.to_dict(orient="records"),
        "episode_paths": paths.to_dict(orient="index") if not paths.empty else {},
        "sources": {
            "fx": "World Bank GEM, DPANUSLCU, source 15, monthly period average",
            "imports": "UN Comtrade, reporter 818, HS, monthly, total value USD",
        },
    }
    (REPORTS / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    DOCS = ROOT / "docs"
    DOCS.mkdir(exist_ok=True)
    series = [
        {"month": row.month, "fx": round(float(row.fx), 3),
         "usd": round(float(row.imports_usd) / 1e9, 3),
         "egp": round(float(row.imports_egp) / 1e9, 3)}
        for row in frame.itertuples()
    ]
    (DOCS / "data.json").write_text(json.dumps({
        "series": series,
        "episodes": events.to_dict(orient="records"),
        "paths": {str(step): {"usd": float(row.usd), "egp": float(row.egp)}
                  for step, row in (paths.iterrows() if not paths.empty else [])},
        "summary": {
            "months": summary["months"], "first": summary["first_month"],
            "last": summary["last_month"], "fx_first": summary["fx_first"],
            "fx_last": summary["fx_last"],
            "usd_same_month": results["usd_bill_same_month"],
            "usd_same_month_se": results["usd_bill_same_month_se"],
            "implied_egp": results["implied_egp_bill_same_month"],
        },
    }, indent=1), encoding="utf-8")

    print(f"{summary['months']} months, {summary['first_month']} to {summary['last_month']}")
    print(f"pound: {summary['fx_first']} to {summary['fx_last']} EGP per USD")
    print("\nresponse of the dollar import bill to a 1% fall in the pound:")
    print(f"  same month {results['usd_bill_same_month']:+.3f} (se {results['usd_bill_same_month_se']}), "
          f"next month {results['usd_bill_next_month']:+.3f} (se {results['usd_bill_next_month_se']}), "
          f"R2 {results['r_squared']}, n={results['months']}")
    print(f"  implied pound bill: {results['implied_egp_bill_same_month']:+.3f} same month")
    print("\nmonths where the pound fell more than 8% in one month:")
    print(events.to_string(index=False))
    if not paths.empty:
        print("\naverage path after those months (log points from the month before):")
        print(paths.loc[[0, 1, 3, 6, 12]].to_string())


if __name__ == "__main__":
    main()
