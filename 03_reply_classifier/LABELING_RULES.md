# Reply classifier: labeling rules

## Category

Label by what should happen next, not by tone. When more than one fits, use the first match:

1. `unsubscribe`: any request to stop contact, however polite and in any language
2. `invalid_contact`: hard bounce, or the person has left the company (see "When someone else replies")
3. `out_of_office`: automated absence message, even if it names a colleague
4. `referral`: a person points you to someone else
5. `interested`: asks for a meeting, information, pricing, or sends requirements
6. `not_interested`: any other no, including "not now"

### When someone else replies

If the person has left but someone else writes back from their inbox, the address still reaches a real person. Label the reply by what the writer wants, using the other categories. A meeting offer is `interested`, a pointer to a colleague is `referral`, a no is `not_interested`.

Keep `invalid_contact` when:

- the message bounced
- an automated reply says the person has left, even if it names a replacement
- the person who left says so themselves
- the writer only says the person has left and asks for nothing

## Confidence

The model gives a `confidence` from 0 to 1. Below 0.7, code sets `needs_review: true` and `next_action: human_review`, and a person decides. The category is then only a best guess.

- Suppression still follows the category, so a likely opt-out is blocked while it waits for review.
- Anything else code cannot settle, such as a fiscal quarter or an unclear bounce, goes to review the same way.
- In `test_replies.json`, `expected_category: null` means the reply is too ambiguous to have one right label.

## Suppress

`suppress` means "never email this address again". It applies to the address, not the account. Set it in code, not in the model:

- `unsubscribe`: `true`, reason `opt_out`
- `invalid_contact`: `true`, reason `invalid_address`
- everything else: `false`, reason `null`

Safety net: code also checks the writer's own words for clear opt-out phrases in English and Spanish. If it finds one, `suppress` is `true` with reason `opt_out`, whatever category the model chose. If the model chose anything but `unsubscribe`, the reply also goes to `human_review`.

Keep the reasons separate. An opt-out is the person's choice and follows them to any other address you hold for them. An invalid address only blocks that address. Soft bounces (4.x.x codes, such as a full mailbox) are temporary. Retry them and do not label them `invalid_contact`.

## Follow-up date

Work it out from `received_at`. Set it only when the reply gives a time to come back, or an out-of-office gives a return date.

- Quarter: first day of the next time that calendar quarter starts. Q1 = Jan 1, Q2 = Apr 1, Q3 = Jul 1, Q4 = Oct 1. Assume calendar quarters unless the reply mentions a fiscal year.
- Month: first day of the next time that month starts.
- "Back on" a date: that date.
- "Out through" or "until" a date: the next day.
- No date given: `null`. Never guess. Code applies the default follow-up.
- A proposed meeting time or an RFP deadline is not a follow-up date.

## Referral contact

Save any person named as the one to contact, whatever the category. Use `null` for a missing title or email. Never guess an email address.
