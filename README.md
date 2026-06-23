# MSK Study Bot 🦴

بوت تليجرام لمساعدة طلبة الفرقة الأولى طب في مراجعة موديول MSK، باستخدام Gemini API.

## الملفات

| الملف | الوظيفة |
|---|---|
| `bot.py` | الكود الكامل للبوت (المنطق + الـ system prompt + التعامل مع النصوص والصور) |
| `requirements.txt` | المكتبات المطلوبة |
| `Procfile` | يخلي Render/Railway يعرف يشغل البوت كـ worker process |

## خطوات التشغيل

### 1. جهّز التوكنز

- **TELEGRAM_BOT_TOKEN**: من [@BotFather](https://t.me/BotFather) على تليجرام، اعمل `/newbot` وهيديك التوكن.
- **GEMINI_API_KEY**: من [Google AI Studio](https://aistudio.google.com/apikey).

### 2. جرّبه محلياً (اختياري قبل الرفع)

```bash
pip install -r requirements.txt
export TELEGRAM_BOT_TOKEN="هنا التوكن"
export GEMINI_API_KEY="هنا المفتاح"
python bot.py
```

البوت هيشتغل بنظام Polling — يعني هيفضل شغال طول ما السكريبت شغال.

### 3. الرفع على Render (الأسهل لمشروع صغير زي ده)

1. اعمل حساب على [render.com](https://render.com) واربطه بـ GitHub repo فيه الملفات دي.
2. اختار **New + → Background Worker** (مش Web Service، لأن البوت ده بيعمل Polling مش بيستقبل HTTP requests).
3. في **Build Command**: `pip install -r requirements.txt`
4. في **Start Command**: `python bot.py`
5. من تبويب **Environment**، ضيف الـ Environment Variables:
   - `TELEGRAM_BOT_TOKEN`
   - `GEMINI_API_KEY`
6. Deploy، وراقب اللوجز لحد ما تشوف "Bot is starting (polling mode)...".

### 4. الرفع على Railway (بديل سريع كمان)

1. اعمل حساب على [railway.app](https://railway.app)، اربطه بالـ repo.
2. Railway بيكتشف الـ Procfile أوتوماتيك ويشغل الـ worker.
3. ضيف الـ Environment Variables من تبويب **Variables**.
4. Deploy.

## ملاحظات مهمة

- **الذاكرة (Sessions)**: كل طالب له جلسة محادثة منفصلة جوه الذاكرة (RAM) بتاعة البوت، فهو بيفتكر السياق بين الرسايل. لو السيرفر اعاد التشغيل (restart) أو نام (sleep)، الذاكرة دي بتمسح. ده مقبول لمجموعة صغيرة (10 أشخاص)، لكن لو حبيت تخزين دائم لازم تستخدم قاعدة بيانات (مش مطلوب حالياً).
- **أمر `/reset`**: لو حد عايز يبدأ محادثة جديدة من الصفر (مثلاً غيّر الموضوع تماماً)، يكتب `/reset`.
- **حدود الخطة المجانية لـ Gemini**: لو الـ 10 طلبة بيستخدموا البوت في نفس الوقت بكثافة، ممكن تواجهوا حد الـ Rate Limit للخطة المجانية. الكود بيتعامل مع ده بإعادة المحاولة تلقائياً، لكن لو الضغط مستمر فكّر في ترقية الخطة من Google AI Studio.
- **الصور**: البوت بيقرأ أعلى دقة متاحة من الصورة المرسلة على تليجرام ويبعتها مباشرة لـ Gemini كـ bytes، مفيش تخزين دائم للصور على السيرفر.
