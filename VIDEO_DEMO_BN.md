# ১ মিনিটের demo video — কী দেখাবে

**মুখ দেখানো বাধ্যতামূলক নয়**, যদি আয়োজকদের আলাদা নিয়মে তা না বলা থাকে। Screen recording-এর সঙ্গে নিজের voice দিলেই যথেষ্ট।

## ভিডিও করার আগে

1. [এই health link](https://ruet-nightwatch-2k27.onrender.com/health) খোলো। `{"status":"ok"}` দেখালে service জেগেছে।
2. এই public repo থেকে **Code → Download ZIP** করে ZIP extract করো, অথবা আগে থেকে local copy থাকলে সেটি খোলো।
3. ওই folder-এ Terminal খুলে চালাও:

```bash
python3 demo_remote.py
```

প্রথমে health link খুলো কারণ free server idle থাকলে ঘুমায়; তখন জাগতে কিছুক্ষণ লাগতে পারে। Script প্রতিবার নতুন test session বানায়, sample events পাঠায়, তারপর high-amount transfer-এর live response এবং duplicate replay দেখায়।

## রেকর্ডিংয়ের ক্রম (প্রায় ১ মিনিট)

- **০–১০ সেকেন্ড:** বলো—“Night Watch ব্যাংকের event নিয়ে fraud decision দেওয়ার API।”
- **১০–২০ সেকেন্ড:** browser-এ health link দেখাও।
- **২০–৫০ সেকেন্ড:** Terminal-এ `python3 demo_remote.py` চালাও। শেষের `DECLINE`, `R-ATO-02`, `FREEZE`, এবং `DUPLICATE REPLAY IDENTICAL: True` দেখাও।
- **৫০–৬০ সেকেন্ড:** বলো—“এই demo-তে বড় অঙ্কের suspicious transfer decline হয়েছে এবং account freeze action এসেছে।”

ভিডিওতে মুখ/ক্যামেরা না দেখালেও চলবে, যদি না আয়োজকের form বা rule-এ সেটা চাওয়া থাকে।
