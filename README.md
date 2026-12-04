greenup
=======

[![CI](https://github.com/winndoze/greenup/actions/workflows/ci.yml/badge.svg)](https://github.com/winndoze/greenup/actions/workflows/ci.yml)

Optimal green-up for betting exchange positions, in pure Python with no dependencies.

To "green up" is to place more bets so that your profit or loss (PnL) is the same whichever
outcome wins. The usual formula uses one price for one selection. `greenup` considers every outcome
of the market and the money available at each price. It can lay the outcome that you hold, back the
other outcomes, or mix the two, and it picks the mix that locks in the most PnL.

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

Method
------

A _share_ pays 1 if its outcome wins. A back bet of stake `S` at odds `O` buys `S * O` shares at a
price of `1 / O`, and a lay bet sells them.

A position is green when you hold the same number of shares `c` of every outcome. If `s_i` is what
you hold of outcome `i` now, the locked PnL is:

```text
value(c) = cash + c - sum_i buy_cost_i(c - s_i) + sum_i sell_proceeds_i(s_i - c)
```

`buy_cost_i` and `sell_proceeds_i` walk the order book of outcome `i`, and are zero for a trade of
zero or less. `value` is piecewise linear in `c`, so its maximum is at a break point: a trade of
zero in some outcome, or a trade that uses up a whole number of price levels. The solver evaluates
every break point. The answer is exact, with no tolerance or iteration limit to tune.

Limits
------

- `c` stays between the smallest and the largest `s_i`. The orders close your positions. They do
  not add an arbitrage that the book also offers.
- If a book is too small to close a position, the orders use all of it. `guaranteed_pnl` is then a
  lower bound, and `result.pnl` shows the PnL for each outcome.
- The calculation ignores commission, minimum stakes and price increments. Round the orders to the
  rules of your exchange before you place them.
- The prices can move before your orders are matched.

Development
-----------

```shell
pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
mypy
```

License
-------

MIT
