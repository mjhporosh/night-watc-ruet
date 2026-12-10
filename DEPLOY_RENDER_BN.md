# Render-এ বিনা খরচে demo deploy

Render-এর free web service দিয়ে HTTPS demo চালানোর configuration repo-তে আছে। এই service idle থাকলে ঘুমায়, আর restart/sleep হলে session memory মুছে যায়। তাই এটি hackathon demo-এর জন্য; production-grade persistent hosting নয়।

## ইতোমধ্যে live demo

- Base URL: https://ruet-nightwatch-2k27.onrender.com
- Health endpoint: https://ruet-nightwatch-2k27.onrender.com/health (`{"status":"ok"}` যাচাই করা হয়েছে)
- Free instance; idle sleep/restart হলে session state হারাতে পারে.

নিচের setup ধাপগুলো service-টি আবার তৈরি করতে হলে ব্যবহার করো.

## একবারের setup (তোমার Render account-এ)

1. [Render-এ সাইন ইন/সাইন আপ](https://dashboard.render.com/register) করো। GitHub দিয়ে সাইন ইন করা যায়।
2. Dashboard-এ **New → Blueprint** বেছে নাও।
3. GitHub repository `mjhporosh/night-watc-ruet` connect করো; Blueprint file হিসেবে `render.yaml` চিনে নেওয়ার কথা।
4. Plan `Free` এবং region `Singapore` রাখো; estimate/charge $0/month দেখাচ্ছে কি না দেখে **Apply** চাপো.
5. Deploy complete হলে Render service URL copy করো. `https://<service>.onrender.com/health` খুলে `{"status":"ok"}` / HTTP 200 response verify করো.
6. Submission form-এ base URL হিসেবে `https://<service>.onrender.com` জমা দাও.

## Demo-r age wake/check

Free instance 15 মিনিট inbound traffic না পেলে sleep করে; wake হতে প্রায় এক মিনিট লাগে. Local state sleep/restart হলে হারায়. Video বা judging চালুর আগে `/health` খুলে 200 নিশ্চিত করো; evaluation-এর event sequence-এর মাঝে 15 মিনিটের বিরতি দিও না.

যদি Render Blueprint Apply-এ billing/paid compute দেখায়, Apply কোরো না—plan `Free` নিশ্চিত করো. Render-এর current free-plan limits: https://render.com/docs/free
