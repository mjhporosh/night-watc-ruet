# Night Watch — RUET CSE Fest 2K27

A stateful fraud-decision API for the RUET CSE Fest AI Hackathon. The service consumes bank event JSON and returns a decision.

## API

- `GET /health` — service health check.
- `POST /decide` — process a session event and return a decision or acknowledgement.

Live service: [API base URL](https://ruet-nightwatch-2k27.onrender.com) · [Health check](https://ruet-nightwatch-2k27.onrender.com/health)

## Run locally

Requires Python 3.11+.

```bash
python3 main.py
```

The default port is `8000`; set `PORT` to override it.

## Tests

```bash
python3 -m unittest -v test_main.py
```

Tests cover the provided Night 0 sample, sequence ordering, duplicates, rule decisions, balances, holds, freezes, and state persistence.

## Demo

`python3 demo_remote.py` sends a fresh sample session to the live API and prints the decisions and duplicate replay result.

## Known limitation

The English rule compiler uses phrase matching and does not yet guarantee complete coverage of every Rule Language grammar form, nested boolean expression, or paraphrase. Hidden-test coverage is not guaranteed.

The free Render instance can sleep when idle. Waking it may take time, and a restart clears in-memory session state.
