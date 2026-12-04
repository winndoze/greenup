"""The public API. It converts decimal odds to shares, and :mod:`greenup._solver` optimizes.

A share pays 1 if its outcome wins. A back bet of ``stake`` at ``odds`` buys ``stake * odds``
shares at a price of ``1 / odds``. A lay bet sells the same number of shares.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum

from greenup._solver import Outcome, solve

_MIN_SHARES = 1e-9


class Side(str, Enum):
    BACK = "back"
    LAY = "lay"


@dataclass(frozen=True)
class Bet:
    """A bet at decimal odds: one that is already matched, or one to place."""

    outcome: str
    side: Side
    odds: float
    stake: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "side", Side(self.side))
        _check_odds_and_stake(self.odds, self.stake)


@dataclass(frozen=True)
class Book:
    """The prices on offer for one outcome, as ``(odds, stake)`` pairs in any order.

    ``back`` holds the prices that you can back at now, and ``lay`` the prices that you can lay at.
    """

    back: Sequence[tuple[float, float]] = ()
    lay: Sequence[tuple[float, float]] = ()

    def __post_init__(self) -> None:
        for odds, stake in (*self.back, *self.lay):
            _check_odds_and_stake(odds, stake)


@dataclass(frozen=True)
class GreenUp:
    """The result of :func:`green_up`."""

    guaranteed_pnl: float
    """The PnL that is locked in, whichever outcome wins."""
    orders: tuple[Bet, ...]
    """The bets to place, one for each price level that is used."""
    pnl: Mapping[str, float]
    """The PnL for each winning outcome, after all of the orders are matched."""


def green_up(bets: Sequence[Bet], books: Mapping[str, Book]) -> GreenUp:
    """Find the orders that lock in the most PnL across every outcome of a market.

    Args:
        bets: The matched bets.
        books: The order book of every outcome in the market. Exactly one outcome must win.

    Raises:
        ValueError: If ``books`` is empty, or a bet names an outcome that has no book.

    If a book is too small to close a position, the orders use all of it. ``guaranteed_pnl``
    stays a lower bound, and ``pnl`` shows the larger PnL for some of the outcomes.
    """
    if not books:
        raise ValueError("books must contain every outcome of the market")
    unknown = {bet.outcome for bet in bets} - books.keys()
    if unknown:
        raise ValueError(f"no book for outcome(s): {', '.join(sorted(unknown))}")

    shares = dict.fromkeys(books, 0.0)
    cash = dict.fromkeys(books, 0.0)
    for bet in bets:
        sign = 1.0 if bet.side is Side.BACK else -1.0
        shares[bet.outcome] += sign * bet.stake * bet.odds
        cash[bet.outcome] -= sign * bet.stake

    # An offer to back is an ask in shares, and an offer to lay is a bid. Best prices go first.
    asks = [_to_levels(sorted(book.back, reverse=True)) for book in books.values()]
    bids = [_to_levels(sorted(book.lay)) for book in books.values()]
    value, target = solve(
        [Outcome(shares[name], cash[name], bid, ask) for name, bid, ask in zip(books, bids, asks)]
    )

    orders: list[Bet] = []
    for outcome, book in books.items():
        trade = target - shares[outcome]
        if trade > 0:
            orders += _fill(outcome, Side.BACK, trade, sorted(book.back, reverse=True))
        else:
            orders += _fill(outcome, Side.LAY, -trade, sorted(book.lay))

    return GreenUp(guaranteed_pnl=value, orders=tuple(orders), pnl=_pnl([*bets, *orders], books))


def _check_odds_and_stake(odds: float, stake: float) -> None:
    if not (math.isfinite(odds) and odds > 1):
        raise ValueError(f"odds must be a finite number above 1, not {odds}")
    if not (math.isfinite(stake) and stake > 0):
        raise ValueError(f"stake must be a finite positive number, not {stake}")


def _to_levels(prices: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    return [(1.0 / odds, stake * odds) for odds, stake in prices]


def _fill(
    outcome: str, side: Side, shares: float, prices: Sequence[tuple[float, float]]
) -> list[Bet]:
    orders = []
    for odds, stake in prices:
        if shares <= _MIN_SHARES:
            break
        filled = min(shares, stake * odds)
        orders.append(Bet(outcome, side, odds, filled / odds))
        shares -= filled
    return orders


def _pnl(bets: Sequence[Bet], books: Mapping[str, Book]) -> dict[str, float]:
    result = dict.fromkeys(books, 0.0)
    for bet in bets:
        sign = 1.0 if bet.side is Side.BACK else -1.0
        for winner in result:
            payout = bet.odds if winner == bet.outcome else 0.0
            result[winner] += sign * bet.stake * (payout - 1.0)
    return result
