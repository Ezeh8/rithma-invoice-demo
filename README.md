# Invoice Exception Handler, by Rithma Labs

Checks supplier bills against purchase orders and a supplier list, and explains
in plain English which bills need a person.

This is a demo. The engine is finished. The web page comes next.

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

## Running it

```bash
uv sync
uv run pytest
```

To record the AI answers (paid API calls), copy `.env.example` to `.env`, add a
key, then run:

```bash
uv run --env-file .env python -m scripts.record_name_answers
```
