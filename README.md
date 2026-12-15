# بوت سومتك على X

كل 10 دقائق يقرأ المزادات **الحالية** و**القادمة** من soum.tech. لكل مزاد جديد يفتح Issue، فيوصلك إيميل من GitHub فيه نص التغريدة وصورة المزاد.

- رد على الإيميل بكلمة **نشر** ← تنزل التغريدة على X مع الصورة.
- رد بكلمة **لا** ← تنلغى.

## الإعداد (مرة وحدة)

1. **Settings ← Secrets and variables ← Actions ← New repository secret**، وأضف اثنين:
   - `X_CLIENT_SECRET`: الـ Client Secret من X Developer Console
   - `X_REFRESH_TOKEN`: الـ Refresh Token اللي يطلع لما تضغط Generate عند Access Token

   البوت يجدد التوكن من نفسه ويحفظ الجديد مشفّر في `token.enc`.
2. تبويب **Actions**: فعّل الـ workflows، وبعدها **Run workflow** مرة. أول تشغيل يسجل المزادات الموجودة بدون ما يطلب موافقة.
3. **Watch ← All Activity** عشان توصلك إيميلات الـ Issues.

## تجربة بدون نشر

```
python3 soumtech_bot.py preview
```
