"""Unit tests for the KPI extraction/verification logic (no network)."""

from src.data import kpi_edgar as k


def test_num_parses_money_commas_parens_percent():
    assert k._num("$23,076") == 23076.0
    assert k._num("(5.0)") == -5.0
    assert k._num("20%") == 20.0
    assert k._num("nan") is None
    assert k._num("Total") is None


def test_ordered_distinct_collapses_consecutive_repeats():
    assert k._ordered_distinct([1, 1, 2, 2, 2, 3, 1]) == [1, 2, 3, 1]
    assert k._ordered_distinct_str(["a", "a", "b"]) == ["a", "b"]


def test_trailing_periods_counts_back_with_year_wrap():
    assert k._trailing_periods("2026Q1", 5) == [
        "2025Q1", "2025Q2", "2025Q3", "2025Q4", "2026Q1",
    ]
    assert k._trailing_periods("2021Q2", 3) == ["2020Q4", "2021Q1", "2021Q2"]


def test_period_helpers():
    assert k._prior_period("2025Q3") == "2024Q3"
    assert k._seq_prior("2025Q1") == "2024Q4"
    assert k._seq_prior("2025Q3") == "2025Q2"


def test_period_from_filing_month():
    assert k._period_from_date("2026-05-06") == "2026Q1"   # May -> Q1
    assert k._period_from_date("2026-02-04") == "2025Q4"   # Feb -> prior Q4
    assert k._period_from_date("2025-08-06") == "2025Q2"
    assert k._period_from_date("2025-11-04") == "2025Q3"


def test_triangulate_anchors_majority_and_outvotes_garbage():
    obs = {
        ("2025Q1", "m"): [(100.0, "rA"), (100.0, "rB")],      # 2 agree -> anchor
        ("2025Q2", "m"): [(200.0, "rB")],                     # rB trusted -> verified
        ("2023Q3", "m"): [(506.0, "rX"), (187.0, "rB"), (187.0, "rC")],  # garbage out-voted
        ("2030Q1", "m"): [(999.0, "rZ")],                     # untrusted single obs
    }
    rows = {r["period"]: r for r in k._triangulate(obs, "X")}

    assert rows["2025Q1"]["value"] == 100.0 and rows["2025Q1"]["verified"]
    assert rows["2025Q2"]["value"] == 200.0 and rows["2025Q2"]["verified"]
    assert rows["2023Q3"]["value"] == 187.0 and rows["2023Q3"]["verified"]  # not 506
    assert rows["2030Q1"]["value"] == 999.0 and not rows["2030Q1"]["verified"]
    assert all(r["ticker"] == "X" for r in rows.values())
