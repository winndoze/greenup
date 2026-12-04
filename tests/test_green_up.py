from __future__ import annotations

import random

import pytest

from greenup import Bet, Book, Side, green_up
from greenup._solver import Outcome, buy_cost, sell_proceeds, solve


def test_a_walk_through_the_book() -> None:
    levels = [(0.5, 10.0), (0.6, 10.0)]

    assert buy_cost(levels, 15.0) == pytest.approx(8.0)
    # Past the levels shown, a share costs 1 to buy and gets 0 on a sale.
    assert buy_cost(levels, 25.0) == pytest.approx(16.0)
    assert sell_proceeds(levels, 25.0) == pytest.approx(11.0)


def test_solver_regression_with_three_outcomes() -> None:
    value, target = solve(
        [
            Outcome(16.23, -12.59, bids=[(0.36, 75.92)], asks=[(0.37, 23.96)]),
            Outcome(0.0, 0.0, bids=[(0.29, 10.58)], asks=[(0.30, 4.24)]),
            Outcome(0.0, 0.0, bids=[(0.19, 91.17)], asks=[(0.20, 126.51)]),
        ]
    )

    # Buy all 4.24 on offer for the second outcome, and sell the first down to the same level.
    assert target == pytest.approx(4.24)
    assert value == pytest.approx(-12.59 + 4.24 - 4.24 * (0.30 + 0.20) + (16.23 - 4.24) * 0.36)


def test_two_outcomes_after_the_price_shortens() -> None:
    result = green_up(
        [Bet("A", Side.BACK, odds=3.0, stake=10.0)],
        {"A": Book(lay=[(2.0, 100.0)]), "B": Book()},
    )

    # Lay 10 * 3.0 / 2.0 = 15 at odds of 2.0.
    [order] = result.orders
    assert (order.outcome, order.side, order.odds) == ("A", Side.LAY, 2.0)
    assert order.stake == pytest.approx(15.0)
    assert result.guaranteed_pnl == pytest.approx(5.0)
    assert result.pnl == {"A": pytest.approx(5.0), "B": pytest.approx(5.0)}


def test_backs_the_other_outcome_when_that_is_cheaper() -> None:
    result = green_up(
        [Bet("A", Side.BACK, odds=3.0, stake=10.0)],
        {"A": Book(lay=[(2.0, 100.0)]), "B": Book(back=[(2.5, 100.0)])},
    )

    # To back B at 2.5 is better than to lay A at 2.0.
    assert [(order.outcome, order.side) for order in result.orders] == [("B", Side.BACK)]
    assert result.guaranteed_pnl == pytest.approx(8.0)


def test_walks_the_book_best_price_first() -> None:
    result = green_up(
        [Bet("A", Side.BACK, odds=3.0, stake=10.0)],
        {"A": Book(lay=[(2.5, 100.0), (2.0, 5.0)]), "B": Book()},
    )

    assert [order.odds for order in result.orders] == [2.0, 2.5]
    assert result.pnl["A"] == pytest.approx(result.pnl["B"])


def test_a_thin_book_leaves_a_lower_bound() -> None:
    result = green_up(
        [Bet("A", Side.BACK, odds=3.0, stake=10.0)],
        {"A": Book(lay=[(2.0, 5.0)]), "B": Book()},
    )

    assert sum(order.stake for order in result.orders) <= 5.0 + 1e-9
    assert result.guaranteed_pnl <= min(result.pnl.values()) + 1e-9


def test_a_position_that_is_already_green_needs_no_orders() -> None:
    bets = [Bet("A", Side.BACK, 2.0, 10.0), Bet("B", Side.BACK, 2.0, 10.0)]

    result = green_up(bets, {"A": Book(), "B": Book()})

    assert result.orders == ()
    assert result.guaranteed_pnl == pytest.approx(0.0)


def test_side_accepts_a_string() -> None:
    assert Bet("A", "lay", 2.0, 1.0).side is Side.LAY  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("odds", "stake"),
    [(1.0, 1.0), (float("nan"), 1.0), (float("inf"), 1.0), (2.0, 0.0), (2.0, -1.0)],
)
def test_rejects_bad_odds_and_stakes(odds: float, stake: float) -> None:
    with pytest.raises(ValueError):
        Bet("A", Side.BACK, odds, stake)
    with pytest.raises(ValueError):
        Book(back=[(odds, stake)])


def test_rejects_a_bet_with_no_book() -> None:
    with pytest.raises(ValueError, match="no book"):
        green_up([Bet("C", Side.BACK, 2.0, 1.0)], {"A": Book(), "B": Book()})


def test_rejects_an_empty_market() -> None:
    with pytest.raises(ValueError):
        green_up([], {})


def _value(target: float, bets: list[Bet], books: dict[str, Book]) -> float:
    """The locked PnL for a target number of shares, written independently of the solver."""
    value = target
    for outcome, book in books.items():
        shares = 0.0
        for bet in bets:
            if bet.outcome == outcome:
                sign = 1 if bet.side is Side.BACK else -1
                shares += sign * bet.stake * bet.odds
                value -= sign * bet.stake
        left = abs(target - shares)
        buying = target > shares
        for odds, stake in sorted(book.back, reverse=True) if buying else sorted(book.lay):
            filled = min(left, stake * odds)
            value += -filled / odds if buying else filled / odds
            left -= filled
        if buying:
            value -= left
    return value


@pytest.mark.parametrize("seed", range(200))
def test_no_target_on_a_fine_grid_beats_the_solution(seed: int) -> None:
    rng = random.Random(seed)
    names = [f"outcome {i}" for i in range(rng.randint(2, 5))]
    books = {}
    for name in names:
        odds = rng.uniform(1.5, 10.0)
        books[name] = Book(
            back=[(odds - 0.1 * i, rng.uniform(0.5, 20.0)) for i in range(rng.randint(0, 3))],
            lay=[(odds + 0.1 * (i + 1), rng.uniform(0.5, 20.0)) for i in range(rng.randint(0, 3))],
        )
    bets = [
        Bet(
            rng.choice(names),
            rng.choice(list(Side)),
            rng.uniform(1.5, 10.0),
            rng.uniform(1.0, 20.0),
        )
        for _ in range(rng.randint(1, 6))
    ]

    result = green_up(bets, books)

    shares = [
        sum(
            (1 if b.side is Side.BACK else -1) * b.stake * b.odds for b in bets if b.outcome == name
        )
        for name in names
    ]
    low, high = min(shares), max(shares)
    grid_best = max(_value(low + (high - low) * i / 2000, bets, books) for i in range(2001))
    assert result.guaranteed_pnl >= grid_best - 1e-9
    assert result.guaranteed_pnl <= min(result.pnl.values()) + 1e-9
