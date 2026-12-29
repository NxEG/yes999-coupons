# Card-date migration: the hub pages' typed date

Status: **approved by the user on 29 December 2026, not started.** Two attempts were made on
29 December and both were reverted; the site is at commit `0a8003b` with every guard green.

## What is wrong

The twelve hub pages (`/noon/`, `/namshi/`, `/coupon/`, `/best-discount-code/`,
`/working-discount-code/`, `/saudi-arabia-coupons/`, `/uae-coupons/`, `/noon-first-order/`,
`/namshi-first-order/`, `/namshi-sizes/`, `/namshi-size-chart/`, plus the home page) print a
date inside the coupon card:

    <span class="cc-d">آخر تحديث: <bdi>1 ديسمبر 2026</bdi></span>

That date is typed into `data/static.json` and `data/home.html`. It stayed at 1 or 11 December
while the code was checked every day, so the page told the reader the prices were verified
three weeks before they were. The real date is the newest price read, which the build already
has as `VERIFIED` (from `data/price-reads.json`).

Twenty occurrences across nine distinct markup shapes. Three shapes have no colon after
«آخر تحديث», for example `أول طلب · آخر تحديث <bdi>11 ديسمبر 2026</bdi>` on `namshi-sizes`,
`noon-first-order`, `namshi-first-order` and `namshi-size-chart`.

## What the label must say

The user's condition: the date must say what it measures, in the same line. So the label
becomes **«آخر تحقق من الأسعار: <date>»**, not «آخر تحديث». "The page was updated" is not what
happened; the prices were checked.

## Order of work (the user's order, and it matters)

1. **Teach `scripts/check_page_dates.py` to read the card first.** Today it answers
   `not allowed: no cc-d` for a card date that differs from `dateModified` - its `cc-d` rule
   does not recognise this markup at all, and it never showed because the two dates happened to
   be equal. Migrating before fixing this means the page changes and a blind guard reports
   success. This is the same defect as the `/how-to-use/` «آخر مراجعة» line: the guard does not
   read the line.
2. **`page()` must decide the page's date before the page is written, not after.** It reads
   `DATES` for `dateModified`; stamping only at the end left the sitemap carrying 29 December
   while the page still printed 1 December (`lastmod 2026-12-29 but the page says dateModified
   2026-12-01`). Same ordering defect as the article loop, same fix.
3. **Change the hash key for the pages that carry the token only, and re-seed
   `data/page_dates.json` in the same commit.** Passing a different `stampkey` for every static
   page moved the date of fifteen pages that have nothing to do with the card (`/faq/`,
   `/methodology/`, `/privacy/`, `/how-to-use/`), which the sitemap guard reported as
   `dateModified moved 2026-12-03 -> 2026-12-29 but the body did not change`.
4. **Verify:** page, card and sitemap agree on the twenty pages; the other fifteen static pages
   keep their old date; all seven guards green (`check_sitemaps`, `check_visible_dates`,
   `check_page_dates`, `check_mod`, `check_build_reproduces`, `check_date_provenance`,
   `qa_links`).

## What was already tried, so it is not repeated

- Token `«verified»` in `data/static.json` replaced by `ard(VERIFIED)` in `static()`: the
  rendered card date became correct (29 December 2026). The page's own date and the sitemap
  then disagreed, because of (2).
- `stamp(path, title, desc, inner_tok)` before rendering plus `stampkey=inner_tok`: fixed the
  ordering for token pages, but the hash basis changed for all static pages, so the fifteen
  unrelated pages moved to 29 December, because of (3).
- Restricting `stampkey` to pages that contain the token: the unrelated pages stayed put, and
  `/best-discount-code/` still showed `lastmod 2026-12-29` against `dateModified 2026-12-01`.

## Not part of this

`dateModified` is not to be raised on a page whose visible content did not change. The card
date moving is a real change to what the reader sees; the fifteen unrelated pages moving is
not, and that is the line this migration must not cross.
