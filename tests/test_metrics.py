import pytest
from metrics import recall_at_k, precision_at_k, ndcg_at_k, average_precision_at_k, map_at_k


def test_recall_finds_half():
    # 4 relevant items, 2 of them recommended → 2 / 4
    assert recall_at_k(["a", "b", "c", "d"], {"a", "c", "x", "y"}, k=10) == pytest.approx(0.5)


def test_recall_empty_relevant():
    # nothing is relevant → 0.0 instead of dividing by zero
    assert recall_at_k(["a"], set(), k=10) == 0.0


def test_recall_only_counts_top_k():
    # the relevant item is at position 3, but we only look at the top 2
    assert recall_at_k(["x", "y", "a"], {"a"}, k=2) == 0.0


def test_ndcg_hits_at_1_and_3():
    # day one: (1.000 + 0.500) / (1.000 + 0.631) = 0.92
    assert ndcg_at_k(["a", "x", "b"], {"a", "b"}, k=10) == pytest.approx(0.92, abs=0.01)


def test_ndcg_perfect_order_is_1():
    assert ndcg_at_k(["a", "b", "x"], {"a", "b"}, k=10) == pytest.approx(1.0)


def test_ndcg_rewards_higher_positions():
    # same items found, but higher up → higher score
    assert ndcg_at_k(["a", "x", "x"], {"a"}, k=10) > ndcg_at_k(["x", "x", "a"], {"a"}, k=10)


def test_ap_priya():
    # day one: hits at #1 and #4 → (1/1 + 2/4) / 2 = 0.75
    assert average_precision_at_k(["a", "x", "y", "b"], {"a", "b"}, k=12) == pytest.approx(0.75)


def test_ap_ignores_duplicates():
    # the same product recommended twice must only count once (score can't exceed 1.0)
    assert average_precision_at_k(["a", "a"], {"a"}, k=12) == pytest.approx(1.0)


def test_map_three_customers():
    # day one: Priya 0.75, Sam 0.333, Lee 0 → mean 0.361
    recs = [["a", "x", "y", "b"], ["x", "y", "a"], ["q"]]
    relevant = [{"a", "b"}, {"a"}, {"w"}]
    assert map_at_k(recs, relevant, k=12) == pytest.approx(0.361, abs=0.001)


def test_map_mismatched_lengths_raises():
    with pytest.raises(ValueError):
        map_at_k([["a"]], [{"a"}, {"b"}], k=12)


def test_precision_seven_of_ten():
    recs = ["a", "b", "c", "d", "e", "f", "g", "x", "y", "z"]
    assert precision_at_k(recs, {"a", "b", "c", "d", "e", "f", "g", "q"}, k=10) == pytest.approx(0.7)


def test_precision_fewer_results_than_k():
    # only 2 results returned, both relevant → 2 / 10, missing slots count as misses
    assert precision_at_k(["a", "b"], {"a", "b"}, k=10) == pytest.approx(0.2)