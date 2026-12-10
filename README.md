# Night Watch — RUET CSE Fest 2K27

RUET CSE Fest AI Hackathon problem-এর জন্য Python 3.11+ backend prototype। এটি frontend নয়; bank-এর event JSON নিয়ে decision service দেয়।

## কী আছে

- `GET /health` ও `POST /decide`
- প্রতিটি `session_id`-এর আলাদা sequence, duplicate replay ও out-of-order gap wait
- balance debit/credit, insufficient-funds/frozen checks, holds, analyst verdict, INTERNAL transfer ও hourly hold limit
- features/facts, English rule text-এর phrase-based compiler, priority, stop, list/operator support
- চাইলে SQLite snapshot persistence: `STATE_DB=/data/nightwatch.sqlite3`

## চালানো

```bash
python3 main.py
```

ডিফল্ট port `8000`; service `PORT` environment variable মানে। Docker:

```bash
docker build -t night-watch .
docker run -e PORT=8000 -e STATE_DB=/data/nightwatch.sqlite3 -v nightwatch-data:/data -p 8000:8000 night-watch
```

SQLite persistence single-instance host-এ persistent disk থাকলে restart-এর পর state ফেরত আনে। একাধিক instance/replica চালাতে shared database ও cross-instance locking দরকার; local SQLite-কে replica-গুলোর মধ্যে share করা যাবে না.

## Test

```bash
python3 -m unittest -v test_main.py
```

Test suite Night 0, out-of-order delivery, duplicate/mismatch, strict facts, card grouping, second-level window boundary, simultaneous withdrawal, freeze, hold capacity, internal transfer resolution, fraud verdict এবং SQLite reload যাচাই করে।

## সীমা

Rule compiler deterministic phrase matching ব্যবহার করে। Night 0 এবং কিছু alternate phrasing, operators, lists, missing checks ও single `either/or` group pass করে; সব সম্ভাব্য desk paraphrase ও nested mixed boolean grouping-এর পূর্ণ parser এখনও নয়। তাই hidden tests-এর সঠিকতা নিশ্চিত নয়। Competition submission-এর আগে rule language §1.7 অনুযায়ী generated wording-এর পূর্ণ coverage দরকার।

Vercel Container Functions stateless এবং instance বদলালে local memory/disk durable বা shared নয়; এই service-এর stateful flow-এর জন্য Vercel-এ external backing database লাগবে। Persistent disk-সহ single-instance host বা shared transactional database যুক্ত hosting দরকার.


## Free demo deployment (Render)

The repository includes a Render Blueprint (`render.yaml`). From Render, create a new Blueprint and connect this public GitHub repository. Select the `free` plan and Singapore region. Render provides HTTPS and checks `/health`.

Free Render services sleep after 15 minutes without inbound traffic, need about a minute to wake, and have ephemeral filesystems. This prototype keeps the active session in process memory, so wait for `/health` to return `200` before submitting and avoid idle gaps during a live evaluation. A restart or sleep loses session state. Use a persistent database/host for reliable production or long idle evaluation.

See [DEPLOY_RENDER_BN.md](DEPLOY_RENDER_BN.md) for Bengali setup steps.


## Live demo

- Base URL: https://ruet-nightwatch-2k27.onrender.com
- Health: https://ruet-nightwatch-2k27.onrender.com/health

The currently deployed Render service is on the free plan. It can sleep after 15 minutes without traffic; a restart/sleep resets its in-memory sessions.

### Live smoke check

A public `POST /decide` smoke check returned `200`: a unique session was initialized, the Night 0 sequence was submitted, and a synthetic high-amount transfer matched `R-ATO-02`, returned `DECLINE` with a `FREEZE` action. Replaying the same sequence returned the same response. This verifies the deployed route for that sample flow; it does not establish full natural-language rule coverage.
