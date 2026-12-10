# RUET Night Watch — অংশগ্রহণকারীর নিজের checklist

এই ফাইল, deployment guide, আর video guide—নিজের কাজ গুছানোর notes। এগুলো API-এর বাধ্যতামূলক অংশ নয়; organizer যা চেয়েছেন সেটাই submission-এ দিতে হবে।

## বর্তমান অবস্থা

- [x] `GET /health` এবং `POST /decide` endpoint প্রস্তুত
- [x] Night 0 sample এবং out-of-order delivery test
- [x] clarification অনুযায়ী rule decision precedence: `DECLINE > HOLD > APPROVE`
- [x] `reason_codes` শুধু winning decision-এর matched rules থেকে
- [x] duplicate delivery-তে `received_at` পার্থক্য উপেক্ষা
- [x] GitHub Actions checks সফল
- [x] Render-এ সর্বশেষ code deploy; live `/health` HTTP 200
- [ ] Rule Language-এর সব grammar, nested grouping ও paraphrase-এ পূর্ণ coverage এখনো নিশ্চিত নয়
- [ ] Demo/tie-breaker video record করে organizer-কে link দেওয়া
- [ ] Organizer-এর submission form পূরণ করে repository, service URL, video ও tie-breaker details দেওয়া

## দরকার হলে local run

```bash
python3 main.py
```

অন্য terminal-এ:

```bash
curl -i http://localhost:8000/health
python3 -m unittest -v test_main.py
```

Docker:

```bash
docker build -t night-watch .
docker run --rm -e PORT=8000 -p 8000:8000 night-watch
```

Render free service idle হলে sleep করে এবং restart/sleep-এ in-memory session হারাতে পারে। Demo/evaluation-এর আগে health endpoint জাগিয়ে নাও; continuous state retention নিশ্চিত করতে persistent single-instance storage বা shared transactional database প্রয়োজন।
