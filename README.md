# SMM Panel Telegram Bot — সম্পূর্ণ (Full Build)

Python (aiogram 3) + PostgreSQL (SQLAlchemy async) দিয়ে বানানো সম্পূর্ণ
Telegram SMM প্যানেল বট। বটের সব মেসেজ/বাটন বাংলায়; কোড (ভ্যারিয়েবল,
ফাংশন, কমেন্ট) ইংরেজিতে।

## ✅ যা যা আছে

**কাস্টমার সাইড**
- `/start`, প্রোফাইল, ড্যাশবোর্ড, Help
- Category → Service ব্রাউজিং (empty-state মেসেজ সহ)
- সম্পূর্ণ অর্ডার ফ্লো: target → quantity → summary → confirm → external
  API কল → balance deduction → success/failure handling
- ওয়ালেট: ব্যালেন্স সামারি, bKash/Nagad ম্যানুয়াল ডিপোজিট (amount →
  sender number → transaction ID → confirm), duplicate Transaction ID
  protection
- আমার অর্ডার (All/Pending/Processing/Completed/Cancelled ফিল্টার)
- লেনদেনের ইতিহাস
- রেফার করে আয় করুন (deep-link, stats)
- দৈনিক বোনাস (cooldown সহ)
- সাপোর্ট টিকেট তৈরি + আমার টিকেট দেখা

**এডমিন সাইড**
- ড্যাশবোর্ড (ইউজার/অর্ডার/ডিপোজিট/সেলস/প্রফিট স্ট্যাটাস, আজ/সপ্তাহ/মাস)
- ক্যাটাগরি CRUD (Add/List/Edit/Enable/Disable/Delete)
- সার্ভিস CRUD (ক্যাটাগরি + API provider mapping সহ, Enable/Disable/Delete)
- API Provider ম্যানেজমেন্ট (Add/List/Enable/Disable/Delete/Test
  Connection) — key/secret সবসময় মাস্ক করে দেখানো হয়
- অর্ডার ম্যানেজমেন্ট (ফিল্টার + valid state-transition অনুযায়ী
  status change + Refund, double-refund protection)
- ডিপোজিট রিভিউ (Pending/Approved/Rejected/History + Approve/Reject,
  reject reason সহ)
- ইউজার ম্যানেজমেন্ট (সার্চ, Block/Unblock, Balance Adjustment with
  mandatory reason + audit log)
- ফাইন্যান্স রিপোর্ট (Gross Sales, API Cost, Refunds, Net Revenue,
  Estimated Profit)
- রেফারেল ও বোনাস ওভারভিউ (চালু/বন্ধ ও পরিমাণ সেটিংস মেনু থেকে)
- সাপোর্ট টিকেট রিপ্লাই/ক্লোজ
- ব্রডকাস্ট (কনফার্মেশন সহ, rate-limit-safe ব্যাচ sending)
- সেটিংস (বট নাম, কারেন্সি, মিন/ম্যাক্স ডিপোজিট, bKash/Nagad
  নাম্বার+নির্দেশনা, রেফারেল রিওয়ার্ড, বোনাস এমাউন্ট/কুলডাউন,
  Maintenance Mode — সব টগল/এডিটেবল)
- Audit Log ভিউয়ার

**সিস্টেম / নিরাপত্তা**
- ডাটাবেজ সম্পূর্ণ খালি অবস্থায় শুরু হয় — কিছুই হার্ডকোড করা নেই
- Admin অথোরাইজেশন সম্পূর্ণ server-side (`.env`-এর `ADMIN_IDS`) —
  কখনো ক্লায়েন্ট থেকে বিশ্বাস করা হয় না
- সব দাম/ব্যালেন্স হিসাব সার্ভার-সাইডে — client থেকে আসা amount কখনো
  ব্যবহৃত হয় না
- Order flow: API ব্যর্থ হলে balance কাটা হয় না (atomic success path)
- Deposit: Transaction ID uniqueness DB-level constraint দিয়ে
- Refund: double-refund guard
- Order status transitions: valid state-machine অনুযায়ী নিয়ন্ত্রিত
- Maintenance Mode: non-admin সবার জন্য পুরো বট বন্ধ করে দেয়
- Blocked user middleware
- Periodic order-status sync (APScheduler, প্রতি ২ মিনিটে) — বাইরের
  API থেকে progress/status টেনে আনে ও কাস্টমারকে নোটিফাই করে
- Audit log প্রতিটি admin action-এ

## চালানোর নিয়ম

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# .env ফাইলে BOT_TOKEN, ADMIN_IDS, DATABASE_URL বসান

createdb smm_bot_db             # PostgreSQL ডাটাবেজ তৈরি

python main.py
```

প্রথমবার চালু হলে `init_db()` সব টেবিল তৈরি করবে (খালি অবস্থায়)।
এরপর নিজের Telegram ID `ADMIN_IDS`-এ দিয়ে বটে `/admin` পাঠান —
সেখান থেকে Category → API Provider → Service সেটআপ করুন।

## সেটআপ চেকলিস্ট (নতুন ডিপ্লয়মেন্টে)

1. `/admin` → 📂 ক্যাটাগরি → অন্তত একটি ক্যাটাগরি তৈরি করুন
2. `/admin` → 🔌 API প্রোভাইডার → আপনার SMM API প্রোভাইডার যোগ করুন
   (base URL, API key) এবং 🧪 Test Connection দিয়ে যাচাই করুন
3. `/admin` → 🛍️ সার্ভিস → ক্যাটাগরি ও প্রোভাইডার সিলেক্ট করে সার্ভিস
   তৈরি করুন (API Service ID, cost/selling price, min/max quantity)
4. `/admin` → ⚙️ সেটিংস → bKash/Nagad নাম্বার, মিন/ম্যাক্স ডিপোজিট,
   কারেন্সি ইত্যাদি কনফিগার করুন
5. প্রয়োজনে রেফারেল/বোনাস চালু করে পরিমাণ সেট করুন

## প্রজেক্ট স্ট্রাকচার

```
smm_bot/
├── config.py                    # env থেকে কনফিগ + admin_ids/is_admin
├── main.py                      # এন্ট্রি পয়েন্ট: router + middleware + scheduler ওয়্যারিং
├── database/
│   ├── models.py                 # সব SQLAlchemy টেবিল (spec section 39-43)
│   ├── engine.py                  # async engine/session, init_db()
│   └── settings_repo.py          # key-value settings helper (defaults সহ)
├── keyboards/
│   ├── customer.py                # কাস্টমার Reply Keyboard
│   ├── admin.py                   # Admin Reply Keyboard
│   └── inline.py                   # সব Inline Keyboard (Confirm/Approve/Pagination ইত্যাদি)
├── handlers/                      # কাস্টমার হ্যান্ডলার
│   ├── start.py, services.py, order.py, my_orders.py
│   ├── wallet.py, history.py, referral.py, bonus.py, support.py
│   └── admin/                     # এডমিন হ্যান্ডলার
│       ├── menu.py, categories.py, services.py, api_providers.py
│       ├── orders.py, deposits.py, users.py, finance.py
│       ├── bonuses_admin.py, referrals_admin.py, support.py
│       ├── broadcast.py, settings.py, dashboard.py, logs.py
├── services/                      # বিজনেস লজিক (framework-agnostic)
│   ├── api_client.py               # বাইরের SMM API-এর জেনেরিক ক্লায়েন্ট
│   ├── order_service.py            # অর্ডার ভ্যালিডেশন + atomic creation
│   ├── order_sync.py               # periodic status sync job
│   ├── refund_service.py           # রিফান্ড লজিক (double-refund guard)
│   └── referral_service.py         # রেফারেল রিওয়ার্ড লজিক
├── middlewares/
│   ├── db_session.py              # প্রতি update-এ DB session inject
│   ├── block_check.py             # ব্লক করা ইউজার আটকায়
│   └── maintenance.py             # non-admin দের জন্য maintenance mode
└── utils/
    ├── states.py                  # FSM states (order/deposit/category/service)
    ├── filters.py                 # IsAdmin filter (server-side)
    └── audit.py                   # audit log লেখার helper
```

## জানা সীমাবদ্ধতা (production এ যাওয়ার আগে বিবেচনা করুন)

- `init_db()` সরাসরি `CREATE TABLE` করে — প্রোডাকশনে Alembic migration
  ব্যবহার করা উচিত (স্কিমা পরিবর্তনের জন্য)।
- `services/api_client.py` একটি **সাধারণ/কমন SMM API প্যাটার্ন**
  (`action=add/status/balance`) অনুসরণ করে। আপনার প্রোভাইডারের API যদি
  আলাদা ফরম্যাটের হয়, এই ক্লাস থেকে inherit করে override করুন।
- API key/secret DB-তে plaintext সংরক্ষিত হয় (শুধু UI-তে মাস্ক করা
  হয়)। প্রোডাকশনে at-rest encryption (যেমন `cryptography` দিয়ে
  Fernet) যোগ করার পরামর্শ থাকলো।
- Order creation-এর মধ্যে external API কল synchronous ভাবে হয়। ব্যর্থ
  হলে balance কাটা হয় না এটা নিশ্চিত করা হয়েছে, কিন্তু খুবই
  high-traffic প্রোডাকশনে queue-based (Celery/RQ) worker দিয়ে করাটা
  বেশি robust হবে।
- Broadcast বড় ইউজারবেসের জন্য (>১০,০০০) আরও efficient rate-limiting
  দরকার হতে পারে (এখন ব্যাচ + delay দিয়ে বেসিক প্রোটেকশন আছে)।
- এই কোড অফলাইন সাইনট্যাক্স/ইম্পোর্ট-কনসিস্টেন্সি চেক করে যাচাই করা
  হয়েছে (network access ছাড়া বাস্তব aiogram/PostgreSQL-এর বিপরীতে রান
  করে টেস্ট করা যায়নি) — প্রথমবার চালানোর সময় ছোটখাটো bug থাকলে ঠিক
  করে দিতে বলুন।

## নিরাপত্তা নোট

- `.env` কখনো গিট-এ পুশ করবেন না।
- সব API credential শুধুমাত্র env/DB-তে থাকে, কখনো কাস্টমারকে বা
  লগে (verbose) দেখানো হয় না।
- সব price/amount হিসাব সার্ভার-সাইডে — Telegram client থেকে আসা কোনো
  amount সরাসরি বিশ্বাস করা হয় না।
