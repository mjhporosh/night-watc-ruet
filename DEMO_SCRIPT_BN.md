# ১ মিনিটের ডেমো স্ক্রিপ্ট (বাংলা)

**সমস্যা:** Night Watch-কে একই ব্যাংক সেশনের event ক্রমানুসারে নিতে হয়, অথচ event দেরিতে বা duplicate হয়ে আসতে পারে। ভুল সিদ্ধান্তে টাকা বা গ্রাহক—দুটোই ঝুঁকিতে পড়ে।

**সমাধান:** আমাদের Python service-এ `/decide` endpoint আছে। এটি session-এর sequence সামলায়, একই event আবার এলে আগের response ফেরায়, balance পরীক্ষা করে, এবং rule অনুযায়ী APPROVE, HOLD বা DECLINE দেয়। প্রয়োজন হলে account freeze করে; analyst verdict এলে held transfer নিষ্পত্তি করে।

**ডেমো:** প্রথমে `/health`-এ `status: ok` দেখাই। তারপর Night 0-এর event পাঠাই—একটি out-of-order sequence দিয়ে দেখাই যে gap পূরণ না হওয়া পর্যন্ত পরের decision অপেক্ষা করে। একই event আবার পাঠালে response অপরিবর্তিত থাকে। শেষে high-amount transfer-এ DECLINE ও FREEZE action এবং SQLite restart recovery দেখাই।

**সীমা ও পরের কাজ:** phrase-based rule compiler-এর coverage সব সম্ভাব্য natural-language paraphrase-এ সম্পূর্ণ নয়। তাই rule-language-এর পূর্ণ grammar coverage এবং public hosted endpoint এখনো পরের engineering কাজ।
