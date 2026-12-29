# Rules that guards enforce

Short, because each one exists because it was broken.

## How old a price row may be

Every price row prints its own read time in the «آخر قراءة» / "Last read" column. Because the
row says when it was read, it is not claiming to be current, and the limits are:

| the row | limit |
| --- | --- |
| up to 48 hours old | nothing to say; the row prints its read time |
| past 48 hours | the row must carry «آخر تحديث للسعر: <its date> — السعر ممكن يكون اتغيّر» |
| past 7 days | the table must not publish; the page becomes a store link |
| no read time at all | the old 24 hour rule, which now governs only this case |

`scripts/check_price_age.py` applies it per row, not per page: a table is not one reading, it is
sixteen, and a single stamp for the whole table is what hid eight stale rows behind eight fresh
ones on 28 December 2026.

The daily allowance is 15 reads, so full coverage of 48 products takes four days. That is
accepted, because the reader is told each row's date rather than a page-level promise.

## A page may not claim a change newer than the commit that made it

`scripts/check_date_provenance.py`. A page older than its source is fine; a page newer is a
claim nobody made.

## A price is found where it lives, not by reading the prose

The review gate takes the prices from the two places they exist - the first cell of a row that
links a product page, and `offers.price` in the JSON-LD - and compares those values. Matching
on the article text meant a price could move in a way the text extraction flattened and the
gate would report "no claim changed".

Coverage is a value comparison too: a row is covered when it *equals* its newest record, not
when the product merely has a record. On 29 December 2026 a row edited to 979 while the record
said 929 was counted as covered and passed.

## One question, one gate

The review gate asks a person only for a page that was never reviewed, or for a price with no
record. Everything else is `scripts/check_prices_match_records.py`, which compares all 94 rows
and fails on one disagreement. Two gates on one question gave a red and a green on the same
page and stopped the site for a day.
