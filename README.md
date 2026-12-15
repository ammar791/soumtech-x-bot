# بوت سومتك على X

كل 10 دقائق يقرأ المزادات **الحالية** و**القادمة** من soum.tech. لكل مزاد جديد يفتح Issue، فيوصلك إيميل من GitHub فيه نص التغريدة وصورة المزاد.

- رد على الإيميل بكلمة **نشر** ← تنزل التغريدة على X مع الصورة.
- رد بكلمة **لا** ← تنلغى.

## الإعداد (مرة وحدة)

1. **Settings ← Secrets and variables ← Actions ← New repository secret**، وأضف الأربعة من X Developer Console (Keys and tokens):
   - `X_API_KEY`: API Key (Consumer Key)
   - `X_API_SECRET`: API Key Secret
   - `X_ACCESS_TOKEN`: Access Token
   - `X_ACCESS_SECRET`: Access Token Secret

   لازم يكون الـ Access Token بصلاحية **Read and Write**.
2. تبويب **Actions**: فعّل الـ workflows، وبعدها **Run workflow** مرة. أول تشغيل يسجل المزادات الموجودة بدون ما يطلب موافقة.
3. **Watch ← All Activity** عشان توصلك إيميلات الـ Issues.

## تجربة بدون نشر

```
python3 soumtech_bot.py preview
```
