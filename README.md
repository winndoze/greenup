greenup
=======

[![CI](https://github.com/winndoze/greenup/actions/workflows/ci.yml/badge.svg)](https://github.com/winndoze/greenup/actions/workflows/ci.yml)

Optimal green-up on a betting exchange, in pure Python with no dependencies.

Given a set of matched bets and the order book of every outcome, `greenup` finds the orders that
maximise the profit that is the same whichever outcome wins. It uses the depth of each book, and
can trade any combination of outcomes.

Installation
------------

You need Python 3.9 or later.

```shell
pip install git+https://github.com/winndoze/greenup
```

Usage
-----

You backed the home team with 10 at odds of 3.0, and its price then shortened:

```python
from greenup import Bet, Book, green_up

result = green_up(
    bets=[Bet("Home", "back", odds=3.0, stake=10.0)],
    books={
        "Home": Book(back=[(1.99, 100.0)], lay=[(2.0, 5.0), (2.1, 100.0)]),
        "Draw": Book(back=[(3.5, 50.0)], lay=[(3.55, 50.0)]),
        "Away": Book(back=[(4.6, 40.0)], lay=[(4.7, 40.0)]),
    },
)

print(f"{result.guaranteed_pnl:.2f}")
for order in result.orders:
    print(order.side.value, order.outcome, order.odds, f"{order.stake:.2f}")
```

```text
4.94
lay Home 2.0 5.00
back Draw 3.5 5.71
back Away 4.6 4.35
```

Only 5 is available to lay the home team at 2.0. The best green-up takes that money, and then backs
the draw and the away team. That is better than a lay of the rest at 2.1.

`Book.back` holds the `(odds, stake)` pairs that you can back at now, and `Book.lay` holds the pairs
that you can lay at. Give a book for every outcome of the market, because exactly one of them must
win.

The problem
-----------

A market has $`n`$ outcomes, and exactly one of them wins. A _share_ of outcome $`i`$ pays 1 if $`i`$ wins.
A back bet of stake $`S`$ at decimal odds $`O`$ buys $`SO`$ shares for $`S`$, and a lay bet sells them. The
matched bets therefore reduce to a holding $`q_i`$ of each outcome and a cash balance $`C`$. If outcome
$`i`$ wins, the profit is $`C + q_i`$.

Let $`a_i(u)`$ be the price of the $`u`$-th share bought from the book of outcome $`i`$, and $`b_i(u)`$ the
price of the $`u`$-th share sold into it. Both are step functions with prices equal to $`1/O`$: $`a_i`$ is
non-decreasing and $`b_i`$ is non-increasing. Past the end of the book, $`a_i = 1`$ and $`b_i = 0`$. The
cost to buy, and the proceeds of a sale, of $`x`$ shares are

```math
A_i(x) = \int_0^x a_i(u)\,du, \qquad B_i(x) = \int_0^x b_i(u)\,du.
```

To green up is to trade until every holding equals a common value $`c`$. With $`x^+ = \max(x, 0)`$, the
locked profit is

```math
V(c) = C + c - \sum_{i=1}^{n} A_i\big((c - q_i)^+\big) + \sum_{i=1}^{n} B_i\big((q_i - c)^+\big),
```

and we want

```math
c^\star = \underset{c \,\in\, [\min_i q_i,\ \max_i q_i]}{\arg\max} \; V(c).
```

Solution
--------

Away from the steps, the derivative is

```math
V'(c) = 1 - \sum_{i \,:\, q_i < c} a_i(c - q_i) - \sum_{i \,:\, q_i > c} b_i(q_i - c).
```

In words, one more unit of $`c`$ pays 1 and costs the sum of the marginal prices. If no book is
crossed, $`V'`$ is non-increasing, so $`V`$ is concave. It is also piecewise linear, with break points
only at

```math
c = q_i, \qquad c = q_i + \sum_{k \le m} u^{a}_{ik}, \qquad c = q_i - \sum_{k \le m} u^{b}_{ik},
```

where $`u^{a}_{ik}`$ and $`u^{b}_{ik}`$ are the sizes, in shares, of the $`k`$-th best ask and bid of
outcome $`i`$. A maximum of a piecewise linear function on an interval is at a break point or at an
end, and both ends are some $`q_i`$. So `greenup` evaluates $`V`$ at every break point in the interval
and takes the largest. The result is exact: there is no step size, tolerance or iteration limit.
With $`L`$ price levels on each side, this is $`O(n^2 L^2)`$ time, which is small for real markets.

Assumptions
-----------

- **No arbitrage is added.** The interval keeps $`c`$ within the current holdings. If the best prices
  satisfy $`\sum_i b_i(0) \le 1 \le \sum_i a_i(0)`$, the books offer no arbitrage and the interval
  loses nothing.
- **Thin books.** The orders never exceed the size on offer. If that is not enough to reach
  $`c^\star`$, `guaranteed_pnl` $`= V(c^\star)`$ is a lower bound, and `result.pnl` gives the profit for
  each outcome.
- **Exchange rules.** Commission, minimum stakes and price increments are ignored.

Development
-----------

```shell
pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
mypy
```

AI assistance
-------------

This package was written with AI assistance.

License
-------

MIT
