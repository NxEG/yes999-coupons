# RUNBOOK

Operational rules that came out of a real failure. Each one names the day it was learned.

## A guard that compares times takes the clock from the source, never from the machine

29 December 2026. The price-row date guard judged a row's age with `datetime.now()`. CI runs in
UTC, the record is written in Cairo (+02:00), and two hours is exactly the width of the 48-hour
boundary: a row the build had correctly warned about looked 46 hours old to the guard, which then
failed the deploy for a warning that was right. Two pushes went red before it was found.

The record's `read_at` stamps carry the offset. `site_offset()` in `scripts/check_page_dates.py`
takes it from the newest stamp and `now_for()` judges in that clock.

## A new guard runs on the real record under TZ=UTC before it is pushed

Same day, same two red pushes. The guard had been tested on made-up pages, in Cairo time, and it
was the CI clock that broke it. Before pushing a new guard or a changed one:

    TZ=UTC python3 scripts/<the guard>.py

and the guard's own self-test under the same clock. A guard proved only on fixtures is a guard
proved only on fixtures.

## A price row is read today or named with the day it will be read

29 December 2026. A seven-read round left one row of noon-small-appliance a day older and nothing
said so. The rule is not that an article is read whole; it is that no row goes unaccounted:
`data/price-deferrals.json` names every row a round did not reach, with the reason and the day it
will be read, and a row deferred twice in a row fails the gate.

## The deferral file talks to one guard, and to one guard only

29 December 2026. `data/price-deferrals.json` says which price rows a round did not reach and the
day they will be read. It is read by `scripts/check_price_reads.py`, the daily read-cap guard,
and by nothing else.

`check_price_age.py` must not know the file exists. The moment a deferral can silence the age
guard, a page goes back to lying quietly: the warning in the row's own cell would be excused by a
list that says "we will get to it", and the reader would be told nothing. The deferral file exists
so that we are honest about a row we did not reach, not so that the row can hide.

If the age guard is ever deleted or weakened, the warning in the cell is the last line of defence
and it must not go with it: the cell states when that row's price was last read, and that stays.
