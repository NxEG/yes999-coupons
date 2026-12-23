# Product prices: review before publish, and where the rest of the numbers come from

YES999 publishes coupon codes and store policies, and a store changes its own prices all
the time. Gating every price change here would stop the daily work waiting for a reviewer,
which is the wrong trade: less publishing to feel safer about something that moves daily.
So the review gate covers one thing only.

## In scope: a claim about the price of a named product at a named store

An article that says what something costs - "سعر iPhone 17 في نون" - carries a number that
is checked once and then left alone. That number goes through
`scripts/check_review_gate.py` like a SeoCraft price page: the article stays local until an
independent reviewer passes it, and `review/approved.json` records that pass against a hash
of the article's visible text. Any later edit needs a new review.

The gate fires when the visible text carries a price word, a store name and a currency
amount together. Coupon pages do not carry that shape, and the self-test proves both
directions in `tests/review_gate_cases.py`.

## Out of scope, and the rule that covers it

Everything else - a discount percentage, a shipping threshold, a refund window, a policy
change - publishes without waiting for the reviewer. The rule there is the source in the
same paragraph: every price number, shipping threshold or refund period states where it was
read and when, in the sentence that carries it. A number without its source and its reading
date is not published at all.

## Recording a verdict

```
python3 scripts/check_review_gate.py --hash docs/blog/noon-phone-prices/index.html
```

Then, after the verdict has arrived, add it to `review/approved.json`:

```json
{
  "pages": {
    "docs/blog/noon-phone-prices/index.html": [
      {
        "reviewer": "independent-reviewer",
        "verdict": "pass",
        "reviewed_at": "2026-12-23",
        "evidence_message_id": "agentmsg-...",
        "content_sha256": "..."
      }
    ]
  }
}
```

The entry is written by the person publishing, and only after the verdict has come back
through the person who asked for the review. An entry written on your own judgement about
your own work is not a review, and the gate cannot tell the difference - which is exactly
why the rule is about who writes it.
