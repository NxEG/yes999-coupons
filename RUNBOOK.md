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

## Requesting indexing in Search Console: the route that works

29 December 2026. The log said the control was inoperable. It is operable; the entry point and the
kind of click were the problem. Follow this exactly, because the click spends quota the moment it
lands and there is no confirm step.

1. **Do not use a deep link.** `…/search-console/inspect?resource_id=…&id=…` returns Google's own
   404 page, and without `id` it drops you on the overview. Do not spend time on it.
2. Open the property overview, then use the property's own search box at the top: the element is
   `INPUT.Ax4B8` with `role=combobox` and an aria-label starting "Inspect any URL in …". Type the
   full URL, press Enter, and wait for the URL Inspection page.
3. **Read the URL back from the page before clicking.** The inspection header states the URL it is
   inspecting. If it is not the URL you meant, stop.
4. If the page says **"URL is on Google"**, stop: nothing to submit, no quota spent.
5. Otherwise click the REQUEST INDEXING control with a **real mouse click at its coordinates**:
   `click-at --css-pixels` at the centre of its `getBoundingClientRect()`. The control is
   `DIV.CerIhf` with `jsaction="JIbuQc:vHMijb"` inside a `c-wiz` app: no `role`, no
   `aria-disabled`. An accessibility-ref click lands on the right box and does nothing, and a
   synthetic pointerdown/mousedown/pointerup/mouseup/click dispatch does nothing.
6. **There are three `div.CerIhf` elements on the page and the first is not the visible one.** Pick
   the visible element whose text is REQUEST INDEXING; a click at the first one's centre reports
   `clicked:true` and submits nothing.
7. **There is no confirm step.** The click submits and spends one unit of the account's quota
   immediately.
8. After every click, verify the page says **"Indexing requested — URL was added to a priority crawl
   queue"**. Anything else means nothing was submitted: stop and report.
9. **Write the row in `review/index_attempts.log` (NxEG/SeoCraft) after each click**, not at the end
   of the day: URL, time, result, route. `tools/acct24h.py` counts from that log, so a click that is
   not logged is a click the guard cannot see.

## A counter counts days, not calls

30 December 2026. Two defects in the price writer, both found by reading the day's own record:

  * the cleanup after a round looked at the batch in hand, not at the day. Three records in one day
    turned eleven rows read in the first batch back into deferrals in the third - the same URLs sat
    in the read list and the deferral list at once.
  * `times` counted record calls, not days. A row untouched by three records in one day looked like
    three days of deferral, and the guard failed it for a repetition that never happened.

A counter that says "three days" about a row nobody touched three times is a counter that lies. When
a number is meant to measure days, it is computed from dates, and the same day seen twice is one
day. Before trusting a count, ask what it counts and what one increment means.

## The "Indexing requested" dialog takes about thirty seconds

Wait 32 seconds, then read the state. A check at 16 seconds says `ok=false` about a press that
succeeded; on 30 December 2026 a press read false at 16s and true at 30s. Walking away at 16
seconds and pressing again spends a second unit of the quota for nothing.

## The indexing quota is the account's, measured by its own refusal

The refusal reads: «تم تجاوز الحصة — عفوًا، تعذّر علينا معالجة هذا الطلب لأنك تجاوزت حصتك اليومية
بخصوص عدد الطلبات.» The measured edge is about **11 requests in a rolling 24-hour window on the
account**, not 12 and not a per-property daily count: on 29 December 2026 seven presses from one
agent and four from another inside the same window made eleven, and the twelfth was refused.

So the quota is shared. One agent presses per day, the ledger carries every press with its time,
and the refusal is the authority - not a counter's opinion of how many fit. Before pressing, read
the ledger and the account window; if another agent is pressing today, do not press.
