# RUET Night Watch — জমার আগে চেকলিস্ট

- [x] `GET /health` এবং `POST /decide` handler প্রস্তুত
- [x] Night 0 sample event flow-র regression check
- [x] duplicate, payload mismatch, out-of-order event, balance, hold, freeze, verdict এবং SQLite recovery checks
- [x] Python 3.11+ এবং Docker run configuration
- [ ] Rule Language PDF-এর সব grammar/operator ও paraphrase-এ পূর্ণ coverage; এখনকার compiler সীমিত
- [ ] Service public HTTPS URL-এ deploy; local SQLite হলে persistent disk-সহ single instance
- [ ] GitHub repository-க்கு code push
- [ ] Deployed URL-এ `/health` এবং বাস্তব `/decide` request যাচাই
- [ ] Demo/tie-breaker video রেকর্ড করে submission-এ video URL দেওয়া
- [ ] Organizer submission form-এ base URL, repository URL, video URL ও tie-breaker details জমা

## লোকাল রান

```bash
cd night-watch
python3 main.py
```

অন্য terminal-এ:

```bash
curl -i http://localhost:8000/health
python3 -m unittest -v test_main.py
```

Docker image:

```bash
docker build -t night-watch .
docker run --rm -e PORT=8000 -p 8000:8000 night-watch
```

Persistent single-instance host-এ `STATE_DB=/data/nightwatch.sqlite3` সেট করে `/data`-কে persistent disk হিসেবে mount করতে হবে। একাধিক instance চালালে shared transactional state/locking দরকার।
