from __future__ import annotations

import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "experiments/oipc_cp001b_native_adapter/campaign.py"
SPEC = importlib.util.spec_from_file_location("cp06_campaign", MODULE_PATH)
assert SPEC and SPEC.loader
campaign = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(campaign)


def test_order_is_balanced_and_counterbalanced():
    schedule = campaign.run_order(4)
    assert schedule == [
        ("python", "wolfram"),
        ("wolfram", "python"),
        ("wolfram", "python"),
        ("python", "wolfram"),
    ]
    assert sum(order[0] == "python" for order in schedule) == 2


def test_nearest_rank_p95():
    assert campaign.nearest_rank([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]) == 10


def test_campaign_requires_four_rounds():
    try:
        campaign.run_order(3)
    except ValueError as exc:
        assert ">= 4" in str(exc)
    else:
        raise AssertionError("three rounds must be rejected")
