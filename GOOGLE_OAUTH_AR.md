# ربط Google بحساب OFMenu

افتح [Google Auth Platform](https://console.cloud.google.com/auth/clients) بالحساب المالك لمشروع Google القديم، واختار المشروع اللي فيه بيانات الدخول المستخدمة قبل النقل.

## التعديلات المطلوبة في Google Cloud

1. من **Clients** افتح نفس العميل من نوع **Web application** المستخدم في OFMenu القديم. سيب الـ Client ID والـ Client Secret زي ما هما.
2. تحت **Authorized JavaScript origins** اضغط **Add URI** وأضف عنوان الموقع بدون شرطة في الآخر.

   `https://ofmenu.mtfooda.workers.dev`

3. تحت **Authorized redirect URIs** اضغط **Add URI** وأضف العنوان التالي بالكامل.

   `https://rdnamocolwecyaomkcvt.supabase.co/auth/v1/callback`

4. اضغط **Save**. احتفظ بأي عناوين مستخدمة في تطبيقات أخرى. رابط لوحة Cloudflare ورابط GitHub ما بيدخلوش في الخانتين دول.
5. لو إعداد **Audience** على **Testing**، أضف حسابات Google اللي هتختبر بيها تحت **Test users**. قبل الإطلاق العام راجع بيانات التطبيق في **Branding** وحالة النشر في **Audience**.
6. لو ظهر `redirect_uri_mismatch` راجع إنك عدّلت نفس العميل، وإن الرابط مطابق حرفيًا، من غير مسافة أو شرطة إضافية في الآخر.

## أول دخول وربط الحساب

- افتح [OFMenu](https://ofmenu.mtfooda.workers.dev) واختار إنشاء حساب. استخدم اسم الدخول والبريد المخصصين لك واختار كلمة مرور خاصة بيك.
- أكّد البريد من الرسالة اللي هتوصلك، وبعدها سجّل الدخول باسم المستخدم وكلمة المرور. في أول دخول لازم تختار كلمة مرور جديدة مختلفة وتكتبها مرتين.
- في الخطوة التانية اختار **تخطّي ومتابعة** لو مش حابب تربط Google حاليًا. الصلاحية المحجوزة بتتفعّل بعد تأكيد البريد وإكمال الخطوات.
- من شاشة أول دخول أو من **حسابي** اضغط **ربط حساب Google** واختار الحساب المطلوب. لو ظاهر **تم ربط Google**، جرّب تسجيل الخروج والدخول من زر Google.
- استخدم حساب Google مش مرتبط بحساب OFMenu تاني. لو دخلت بزر Google من البداية ببريد مختلف ممكن يتعمل حساب عميل مستقل.
- على أندرويد وiOS وويندوز وافق على فتح التطبيق لما المتصفح يطلب ده. على ويندوز شغّل التطبيق من مكانه النهائي قبل الربط.

## مراجعة إعدادات Supabase

- [موفرو الدخول](https://supabase.com/dashboard/project/rdnamocolwecyaomkcvt/auth/providers) لعرض إعداد Google. سر العميل مكانه إعدادات المزوّد فقط.
- [إعدادات روابط الرجوع](https://supabase.com/dashboard/project/rdnamocolwecyaomkcvt/auth/url-configuration) تشمل عنوان الموقع و `com.mtfooda.ofmenu://login-callback` للنسخ المثبّتة.
- تم تفعيل **Allow manual linking** للمشروع. ما تضيفش رابط التطبيق المثبّت في Google Cloud، لأن Google بيرجع النتيجة لـ Supabase الأول.

[دليل Google من Supabase](https://supabase.com/docs/guides/auth/social-sign-in/auth-google) · [دليل ربط الهويات](https://supabase.com/docs/guides/auth/auth-identity-linking)
