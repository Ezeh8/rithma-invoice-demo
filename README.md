# Invoice Exception Handler, by Rithma Labs

Checks supplier bills against purchase orders and a supplier list, and explains
in plain English which bills need a person.

This is a demo. The engine and the sample-data page are built. Private links and
your-own-bills uploads come next.

## How it works

`engine/run_checks.py` is the place to start reading. It takes rows of text and
returns one result per bill:

| Result | Meaning |
|---|---|
| Clean | Everything checked matches. |
| Flagged | Something is wrong or unclear, and a person should look. |
| Needs your rules | It could be fine. It depends on your policy, so the engine does not guess. |

- A bill with both kinds of reason counts as flagged. Every reason is shown.
- A row that cannot be read is refused with a message, and the rest still run.
- Prices are compared before VAT.
- Nothing is stored between runs.

Plain code does every check. AI answers one question only, "are these two
supplier names the same company?", and only when tidying the names does not
settle it. No answer means a person is asked.

## Orders billed in parts

The engine adds up every bill on a PO and compares the total with the order.

| Bills on a £5,000 PO | Result |
|---|---|
| £3,000 | Needs your rules. £2,000 is left. |
| £3,000 and £2,000 | Clean. Marked as part 1 and part 2. |
| £3,000 and £2,500 | Flagged. £500 more than the order. |
| £2,500 and £2,500 | The second is a possible duplicate, so a person checks. |

- A PO for a quantity of 1 is a fixed-price job, so its parts are added by amount.
- Any other PO is added by quantity.
- The optional `already_billed` column on the PO file holds the amount before
  VAT from earlier bills, because nothing is remembered between runs.

## Running it

```bash
uv sync
uv run pytest
uv run uvicorn web.app:app --reload   # then open http://localhost:8000
```

Set `TALK_TO_US_URL` to choose where the "Talk to us" button goes.

## Fonts

Aujournuit, Libre Franklin and Absans are stored in `web/static/fonts` with
their SIL Open Font Licences, so the page never calls another site.

To record the AI answers (paid API calls), copy `.env.example` to `.env`, add a
key, then run:

```bash
uv run --env-file .env python -m scripts.record_name_answers
```
