"""The optimization, in shares and probability prices. A share pays 1 if its outcome wins.

For a market where exactly one outcome wins, the solver finds the common number of shares ``c``
that locks in the most PnL::

    value(c) = cash + c - sum_i buy_cost_i(c - s_i) + sum_i sell_proceeds_i(s_i - c)

``c`` is limited to ``[min s_i, max s_i]``, so the trades only close the current positions.
``value`` is piecewise linear, so the maximum is at one of its break points. All of them are
evaluated.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import accumulate

_EPSILON = 1e-9

Level = tuple[float, float]
"""One price level of an order book: ``(probability price, shares)``."""


@dataclass(frozen=True)
class Outcome:
    """The position and the order book of one outcome."""

    shares: float
    """Paid out if this outcome wins. Negative for a short position."""
    cash: float
    """Cash received (positive) or paid (negative) to make the position."""
    bids: Sequence[Level]
    """Best (highest price) first."""
    asks: Sequence[Level]
    """Best (lowest price) first."""


def buy_cost(asks: Sequence[Level], shares: float) -> float:
    """The cost to buy ``shares``. Shares beyond the book cost 1 each, the worst price."""
    total, unfilled = _walk(asks, shares)
    return total + unfilled


def sell_proceeds(bids: Sequence[Level], shares: float) -> float:
    """The cash from a sale of ``shares``. Shares beyond the book get 0, the worst price."""
    total, _ = _walk(bids, shares)
    return total


def solve(outcomes: Sequence[Outcome]) -> tuple[float, float]:
    """Return the locked PnL, and the shares that every outcome holds after the trades."""
    cash = sum(outcome.cash for outcome in outcomes)
    lowest = min(outcome.shares for outcome in outcomes)
    highest = max(outcome.shares for outcome in outcomes)
    if highest - lowest < _EPSILON:
        return cash + lowest, lowest

    def value(target: float) -> float:
        total = cash + target
        for outcome in outcomes:
            trade = target - outcome.shares
            if trade > 0:
                total -= buy_cost(outcome.asks, trade)
            elif trade < 0:
                total += sell_proceeds(outcome.bids, -trade)
        return total

    candidates = (
        target
        for target in _break_points(outcomes)
        if lowest - _EPSILON <= target <= highest + _EPSILON
    )
    target = max(candidates, key=value)
    return value(target), target


def _walk(levels: Sequence[Level], shares: float) -> tuple[float, float]:
    """The total price of ``shares`` taken from the levels, and the shares left unfilled."""
    total = 0.0
    for price, available in levels:
        if shares <= 0:
            break
        filled = min(shares, available)
        total += filled * price
        shares -= filled
    return total, max(shares, 0.0)


def _break_points(outcomes: Sequence[Outcome]) -> Iterator[float]:
    """No trade in an outcome, or a trade that uses up a whole number of price levels."""
    for outcome in outcomes:
        yield outcome.shares
        for bought in accumulate(shares for _, shares in outcome.asks):
            yield outcome.shares + bought
        for sold in accumulate(shares for _, shares in outcome.bids):
            yield outcome.shares - sold
