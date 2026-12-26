import numpy as np
import pandas as pd

from src.build import build, episode_paths, episodes, fx_series, ols, pass_through


def test_the_pound_bill_is_the_dollar_bill_times_the_rate():
    frame = build()
    assert np.allclose(frame["imports_egp"], frame["imports_usd"] * frame["fx"])
    assert (frame["imports_egp"] > frame["imports_usd"]).all()


def test_the_months_are_in_order_and_complete():
    frame = build()
    assert frame["month"].is_monotonic_increasing
    assert frame["month"].duplicated().sum() == 0
    assert len(frame) >= 40


def test_the_rate_series_parses_the_world_bank_labels():
    frame = fx_series()
    assert frame["month"].str.match(r"^\d{4}-\d{2}$").all()
    assert frame["fx"].between(10, 100).all()


def test_ols_recovers_a_known_line():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(200, 2))
    y = 3 + 2 * x[:, 0] - 1.5 * x[:, 1]
    beta, errors, r2 = ols(y, x)
    assert np.allclose(beta, [3, 2, -1.5], atol=1e-8)
    assert r2 > 0.999


def test_the_march_2024_devaluation_is_flagged():
    frame = build()
    found = episodes(frame)["month"].tolist()
    assert "2024-03" in found
    assert len(found) <= 8


def test_a_quiet_month_is_not_an_episode():
    frame = build()
    found = set(episodes(frame)["month"])
    assert "2022-01" not in found


def test_the_path_starts_at_the_change_from_the_month_before():
    frame = pd.DataFrame({
        "month": [f"2020-{m:02d}" for m in range(1, 7)],
        "ln_usd": np.log([100, 100, 110, 121, 133.1, 146.41]),
        "ln_egp": np.log([100, 110, 121, 133.1, 146.41, 161.05]),
    })
    paths = episode_paths(frame, ["2020-02"], horizon=2)
    assert abs(paths.loc[0, "usd"] - 0.0) < 1e-9
    assert abs(paths.loc[1, "usd"] - np.log(1.1)) < 1e-4
    assert paths.loc[1, "egp"] > paths.loc[1, "usd"]


def test_the_pound_bill_response_is_one_plus_the_dollar_response():
    frame = build()
    result = pass_through(frame)
    assert abs(result["implied_egp_bill_same_month"]
               - (1 + result["usd_bill_same_month"])) < 1e-6
