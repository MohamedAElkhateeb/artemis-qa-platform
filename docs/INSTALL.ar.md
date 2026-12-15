# دليل تثبيت واستخدام ARTEMIS و Flutter QA في Claude Code (للزملاء)

هذا الدليل ترجمة مختصرة لـ [INSTALL.md](INSTALL.md)، والمرجع عند أي اختلاف هو النسخة الإنجليزية.
الأوامر مكتوبة كما هي بدون ترجمة.

ستستخدم Marketplace واحد فيه Plugin اثنين، وأمر Setup واحد. يستغرق الأمر حوالي 10 دقائق، معظمها تحميل.
**لا تحتاج** أي مفتاح LLM أو Gemini، ولا تنشئ مفتاحًا.

المستودع الوحيد هو **artemis-platform**. المستودعات القديمة (`artemis` و `artemis-setup` و
`artemis-flutter-qa`) دُمجت فيه ثم حُذفت.

**أين تكتب كل أمر:**
- الأوامر التي تبدأ بـ `claude` أو `git` أو `uv` أو `python` أو `adb` تُكتب في **Terminal** (PowerShell أو Command Prompt).
- الأوامر التي تبدأ بـ `/` (مثل `/artemis-setup:setup`) تُكتب **داخل جلسة Claude Code**.

## 0. قبل البدء

| المتطلب | أمر التحقق | إذا لم يكن موجودًا |
|---|---|---|
| Windows 10 أو 11 | — | macOS و Linux **غير مدعومين حاليًا** (لم يُختبرا) |
| **Claude Code CLI** — مطلوب حتى لو كنت تستخدم Claude Desktop | `claude --version` | القسم 0.1 |
| Git for Windows، مع تسجيل الدخول إلى Azure DevOps | `git --version` | <https://git-scm.com/download/win> |
| uv | `uv --version` | <https://docs.astral.sh/uv/getting-started/installation/> |
| Python **مثبّت على النظام**، الإصدار 3.13 أو 3.12 | `python --version` | "Python 3.13" من Microsoft Store، أو <https://www.python.org/downloads/windows/> |
| Android platform-tools (`adb`) على `PATH`، لاختبار الأجهزة | `adb version` | القسم 0.2 |

**لماذا Python مثبّت على النظام؟** على الأجهزة التي يعمل فيها **Smart App Control**، يمنع Windows الـ
virtual environments المبنية من Python الذي يحمّله uv بنفسه (error 4551)، لذلك يستخدم Setup دائمًا Python
مثبّتًا على النظام. ملاحظة: Python من Microsoft Store ليس معه الأمر `py`، فاستخدم `python --version` للتحقق.

**صلاحية Azure DevOps:** تحتاج صلاحية قراءة على
`https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform`.
سجّل الدخول مرة واحدة من Terminal، لأن Claude Code لا يستطيع الرد على نافذة تسجيل دخول تفاعلية:

```
git ls-remote https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
```

يجب أن يطبع سطرًا فيه `refs/heads/main`. في أول مرة سيطلب منك Git Credential Manager تسجيل الدخول.

### 0.1 Claude Code CLI (مطلوب)

يجب أن يعمل الأمر `claude` في Terminal، **حتى لو كنت تستخدم Claude Desktop عادةً**، للسببين التاليين:

- كل أوامر التثبيت والتحديث وإلغاء التثبيت في هذا الدليل أوامر Terminal تبدأ بـ `claude`.
- الأمر `/artemis-setup:setup` نفسه ينفّذ `claude mcp add-json … --scope user` لتسجيل سيرفرَي MCP. إذا لم
  يكن الـ CLI موجودًا، يعرض `/artemis-setup:check` الرسالة ``Claude Code CLI (`claude`) is not on PATH.``
  ويتوقف Setup.

للتحقق، افتح Terminal جديدًا ونفّذ:

```
claude --version
```

إذا لم يُعرف الأمر:
1. ثبّت Claude Code من الدليل الرسمي <https://code.claude.com/docs/en/setup>، وعلى Windows يمكنك مثلًا
   تنفيذ `winget install Anthropic.ClaudeCode`.
2. أغلق الـ Terminal وافتحه من جديد.
3. نفّذ `claude --version` مرة أخرى.

### 0.2 Android platform-tools (`adb`)

`adb` مطلوب لاختبار الأجهزة، لأن الـ device gate وجمع الـ API في Plugin الـ QA يستدعيان `adb`، ولا يجدانه
إلا من خلال `PATH`. أما `/artemis-setup:check` فيكتفي بالتحذير إذا لم يجده، ويمكن تثبيت ARTEMIS نفسه بدونه.

1. **الحصول عليه:**
   - إذا كان Android Studio أو أدوات Flutter للأندرويد مثبتة عندك، فهو موجود غالبًا في
     `%LOCALAPPDATA%\Android\Sdk\platform-tools`.
   - إذا لم يكن موجودًا، حمّل **SDK Platform-Tools for Windows** الرسمي من
     <https://developer.android.com/tools/releases/platform-tools>
     (رابط الملف مباشرةً: <https://dl.google.com/android/repository/platform-tools-latest-windows.zip>).
     فك الضغط في مجلد دائم، مثل `%LOCALAPPDATA%\Android\`، وستجد بداخله مجلد `platform-tools` فيه
     `adb.exe`.
2. **أضف مجلد `platform-tools` إلى `PATH` الخاص بحسابك** بإحدى طريقتين:
   - من Start ← "Edit environment variables for your account" ← `Path` ← New ← مسار المجلد.
   - أو من PowerShell (لا يحتاج صلاحية Admin). ضع مسار مجلدك في `$dir`:

     ```
     $dir = "$env:LOCALAPPDATA\Android\Sdk\platform-tools"
     $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
     [Environment]::SetEnvironmentVariable("Path", "$userPath;$dir", "User")
     ```

3. أغلق الـ Terminal وافتحه من جديد، **وأعد تشغيل Claude Code**، لأن البرامج تقرأ `PATH` عند بدء تشغيلها فقط.
4. تحقّق:

   ```
   adb version
   adb devices
   ```

   الأمر `adb version` يطبع الإصدار، والأمر `adb devices` يطبع `List of devices attached`. ستوصّل الموبايل في
   القسم 6.

## 1. إضافة الـ Marketplace وتثبيت الـ Plugin الاثنين

```
claude plugin marketplace add https://dev.azure.com/ExProtectionProduects/Common%20Project/_git/artemis-platform
claude plugin install artemis-setup@artemis-platform
claude plugin install artemis-flutter-qa@artemis-platform
```

ثبّت الاثنين صراحةً، لأن Plugin الـ QA لا يثبّت artemis-setup تلقائيًا. بعد التثبيت أعد تشغيل Claude Code.

إذا كنت ثبّت أحدهما سابقًا من الـ Marketplaces القديمة المنفصلة (`artemis-setup` أو `artemis-flutter-qa`)،
فاحذفها حتى لا يكون عندك نسختان. مستودعاتها لم تعد موجودة، لذلك سيفشل تحديثها:

```
claude plugin marketplace list
claude plugin uninstall artemis-flutter-qa@artemis-flutter-qa
claude plugin marketplace remove artemis-flutter-qa
claude plugin uninstall artemis-setup@artemis-setup
claude plugin marketplace remove artemis-setup
```

نفّذ فقط الأسطر الخاصة بالـ Marketplaces التي يظهرها `marketplace list`.

## 2. الفحص (لا يغيّر أي شيء)

```
/artemis-setup:check
```

يعرض ما هو مثبّت، وما هو ناقص، وأي تسجيلات MCP موجودة باسم `artemis` أو `artemis-adb`.

## 3. تثبيت ARTEMIS

```
/artemis-setup:setup
```

يعرض Claude الخطة أولًا، ثم ينفّذ الخطوات التالية:

1. يحمّل إصدار ARTEMIS المثبّت في الـ Plugin (tag `artemis-excp-1.0.0` من artemis-platform) إلى
   `%LOCALAPPDATA%\artemis-setup\releases\…`، ويرفض المتابعة إذا لم يتطابق أيٌّ من الـ commit أو مصدر
   `components/artemis` أو الـ hash الخاص بـ `uv.lock` مع ما هو مثبّت في الـ Plugin.
2. ينشئ Python environment خاصًا في نفس المكان، ولا يثبّت أي شيء على مستوى النظام.
3. يشغّل اختبارًا ذاتيًا لسيرفرَي MCP بدون جهاز وبدون مفتاح LLM.
4. يسجّل سيرفرَي MCP لحسابك: `artemis` و `artemis-adb`، مع `ARTEMIS_KEEP_DEVICE_AWAKE=false`.

إذا كان عندك تسجيل `artemis` أو `artemis-adb` لم ينشئه الـ Plugin (مثل تثبيت يدوي قديم)، **سيسألك Claude**
قبل استبداله. يُحفظ التسجيل القديم كنسخة احتياطية، ويمكن استعادته بـ `/artemis-setup:uninstall`.

## 4. إعادة التشغيل والتحقق من سيرفرَي MCP

أعد تشغيل Claude Code، أو استخدم `/mcp` ← reconnect لـ `artemis` و `artemis-adb`. ثم نفّذ:

```
/artemis-setup:verify
```

يجب أن تكون كل الأسطر PASS. بعدها تأكّد أن Claude Code نفسه يتصل بالسيرفرين:

```
claude mcp list
```

يجب أن يظهر `artemis` و `artemis-adb` بحالة connected (داخل الجلسة استخدم `/mcp`).

اختياري: اطلب من Claude "call `mobile_diagnose`"، ويجب أن تكون النتيجة `ready` أو `degraded`. تجاهل أي
ملاحظة عن عدم وجود مفتاح Gemini أو LLM، لأنه غير مستخدم.

## 5. Plugin الـ QA لا يحتاج أي إعداد

يستخدم Plugin الـ QA نفس أسماء السيرفرات التي سجّلها Setup (`artemis` و `artemis-adb`). إذا وجدت في مرجع
تثبيته (`plugins/artemis-flutter-qa/references/01-install.md`، قسم "ARTEMIS and MCP") تسجيلًا يدويًا بـ
`claude mcp add`، **تجاهله**، لأن Setup قام بذلك بالفعل.

## 6. أول فحص للجهاز (خطوة منفصلة، على جهازك أنت)

1. على **موبايلك الشخصي**، فعّل USB debugging (مرة واحدة فقط، والدليل الرسمي:
   <https://developer.android.com/studio/debug/dev-options>):
   - Settings ← About phone ← اضغط على **Build number** سبع مرات حتى تُفعَّل Developer options.
   - Settings ← (System ←) Developer options ← فعّل **USB debugging**. مكان القائمة يختلف حسب الشركة المصنّعة.
2. وصّل الموبايل بكابل USB (أو شغّل Emulator). على الموبايل، وافق على رسالة **"Allow USB debugging?"**
   لهذا الكمبيوتر (الـ RSA fingerprint الخاص به). لن يفعل أحد ذلك نيابة عنك، ولا تُغيَّر إعدادات الجهاز
   تلقائيًا أبدًا.
3. في Terminal نفّذ `adb devices`. يجب أن يظهر جهازك بحالة `device`:
   - إذا ظهر `unauthorized`: افتح قفل الموبايل ووافق على رسالة "Allow USB debugging?" (أعد توصيل الكابل إذا لم
     تظهر الرسالة).
   - إذا ظهر `offline` أو لم يظهر الجهاز أصلًا: أعد توصيل الكابل، جرّب كابل بيانات آخر أو منفذ USB آخر، وتأكّد
     أن USB debugging ما زال مفعّلًا.
4. **افتح قفل الموبايل بنفسك**، لأن ARTEMIS لا يوقظ الجهاز ولا يفتح قفله أبدًا.
5. داخل Claude Code اطلب: "call artemis-adb list_devices". يجب أن يظهر جهازك بحالة `device`. إذا كان أكثر من
   جهاز متصلًا، سيسألك Claude أيّها تستخدم، ثم يستدعي `select_device`.

## 7. أول تشغيل لـ QA على مشروع Flutter

### قبل أول تشغيل: يجب أن يسجّل الـ build طلبات HTTP في الـ log

ثبّت على الموبايل نسخة debug أو test من التطبيق تسجّل كل طلب HTTP عن طريق **PrettyDioLogger** (الـ package
`pretty_dio_logger`) في logcat، مع تفعيل تسجيل الـ headers والـ body للطلبات.

**لماذا؟**
- يجمع Plugin الـ QA **دليل الـ API** بقراءة log الجهاز (logcat) وتحليل مخرجات PrettyDioLogger.
- ومن نفس الطلبات **يكتشف بيئة الـ backend** التي يتصل بها الـ build، وهكذا يوقف الاختبار إذا كان الـ build
  متصلًا بـ production.
- بدون ذلك (`capture.adapter = "none"`) لا يوجد دليل API ولا اكتشاف للبيئة، ولا يمكن إنشاء test run.

**كيف تتحقق؟**

1. في المشروع: تأكّد أن `pretty_dio_logger` موجود في `pubspec.yaml`، وأن interceptor من نوع
   `PrettyDioLogger` مضاف إلى الـ `Dio` client في الـ build الذي تثبّته.
2. على الموبايل: افتح التطبيق واستخدم شاشة تتصل بالـ backend، ثم نفّذ في Terminal:

   ```
   adb logcat -d -s flutter | findstr /C:"Request" /C:"Response"
   ```

   يجب أن تظهر أسطر من PrettyDioLogger مثل `╔╣ Request ║ GET` و `╔╣ Response ║ … Status: 200`، وقد تظهر
   رموز الإطار بشكل مختلف في نافذة Windows. إذا لم يظهر أي سطر، فالـ logger غير مفعّل في هذا الـ build.
   **تنبيه:** قد يحتوي الـ log على tokens، فلا تلصقه أبدًا في chat أو ticket.
3. أثناء الـ onboarding: الـ discovery الذي يشغّله Claude يُظهر الـ capture adapter بقيمة `pretty_dio`
   لتطبيقك، ويجب أن يُظهر فحص البيئة في بداية كل run (ENV-CHECK) وجود طلبات.

### التشغيل

افتح Claude Code في المجلد الرئيسي لمشروع Flutter (يجب أن يكون git repository)، ثم نفّذ:

```
/artemis-flutter-qa:flutter-qa
```

لا يشغّل Claude هذا الـ skill من تلقاء نفسه أبدًا. في المرة الأولى يجهّز المشروع (onboarding) مرة واحدة:

1. discovery للمشروع للقراءة فقط: التطبيقات، والـ hosts، والمستندات، وملفات `.env` بأسماء المفاتيح فقط.
2. ملف إعداد للمشروع `.qa/project.toml` **تؤكده أنت**، وأهم ما فيه تحديد أي backend hosts هي بيئات اختبار
   وأيّها production. الـ production لا يُختبر أبدًا.
3. يجب أن يكون مجلد الـ runs (مثل `qa/`) مضافًا إلى git-ignore قبل أول run، وسيسألك Claude قبل تعديل
   `.gitignore`.
4. مستندات Business Logic و User Flow و test-case catalog الخاصة بك (بأرقام IDs ثابتة)، بعد فهرستها، مع
   اعتمادك للمتطلبات. ما هي هذه المستندات وكيف تكتبها:
   [`WRITING-USER-FLOW-AND-BUSINESS-LOGIC.ar.md`](WRITING-USER-FLOW-AND-BUSINESS-LOGIC.ar.md).

بعد ذلك، في كل run:
- توافق على النطاق (scope) وعلى أي تعديل للبيانات (mutations)، والدفع (payment) خارج النطاق دائمًا.
- يمر Claude بالـ device gate.
- ينفّذ الاختبارات مع أدلة من الشاشة والـ API.
- يصدر تقرير QA.

لا تُكتب بيانات الدخول (credentials) أبدًا في الـ chat أو في الملفات.

الدليل التفصيلي، مع الأوامر التي ينفّذها Claude ومخرجاتها المتوقعة، موجود في الأقسام C (onboarding) و D
(التنفيذ) و E (التقارير) و F (حل المشاكل) من
[`docs/artemis-flutter-qa/COLLEAGUE-QUICKSTART.md`](artemis-flutter-qa/COLLEAGUE-QUICKSTART.md)
(بالإنجليزية). أقسام التثبيت فيه (A و B) استُبدلت بهذا الدليل.

## أوامر أخرى

| الأمر | ماذا يفعل |
|---|---|
| `/artemis-setup:update` | يثبّت الإصدار الذي يحدده إصدار أحدث من الـ Plugin (يسأل أولًا، ويرجع للإصدار السابق تلقائيًا إذا فشل) |
| `/artemis-setup:rollback` | يرجع للإصدار السابق (يسأل أولًا) |
| `/artemis-setup:uninstall` | يحذف التسجيلات والإصدارات المثبتة (يسأل أولًا، ويستطيع استعادة ما استبدله) |

## التحديث

```
claude plugin marketplace update artemis-platform
claude plugin update artemis-setup@artemis-platform
claude plugin update artemis-flutter-qa@artemis-platform
```

بعدها أعد تشغيل Claude Code، ونفّذ `/artemis-setup:update`. لمعرفة الإصدارات المثبتة استخدم `claude plugin list`.

## إلغاء التثبيت بالكامل

1. نفّذ `/artemis-setup:uninstall`، فيحذف تسجيلات `artemis` و `artemis-adb` والإصدارات المثبتة. يسأل أولًا،
   ويستطيع استعادة التسجيلات التي استبدلها، ويحتفظ بمجلد بيانات ARTEMIS إلا إذا طلبت حذفه.
2. ثم احذف الـ Plugins والـ Marketplace:

   ```
   claude plugin uninstall artemis-flutter-qa@artemis-platform
   claude plugin uninstall artemis-setup@artemis-platform
   claude plugin marketplace remove artemis-platform
   ```

ملفات `.qa/` والـ runs والتقارير موجودة داخل مشاريعك، ولا تُمس.

## حل المشاكل الشائعة

| المشكلة | الحل |
|---|---|
| الأمر `claude` غير معروف | الـ Claude Code CLI غير مثبّت أو ليس على `PATH`: القسم 0.1 |
| `marketplace add` يفشل بخطأ authentication أو يتوقف بلا استجابة | نفّذ فحص `git ls-remote` في القسم 0 وأكمل تسجيل الدخول |
| `Invalid marketplace source format` | استخدم رابط `https://dev.azure.com/…/_git/artemis-platform` كما هو تمامًا (بدون `file://` وبدون `.git`) |
| الـ Plugin أو أوامر `/artemis-setup:…` لا تظهر | أعد تشغيل Claude Code، ويجب أن يُظهر `claude plugin list` الاثنين بحالة enabled |
| `marketplace update` يفشل لـ `artemis-setup` أو `artemis-flutter-qa` | هذا Marketplace قديم محذوف، فاحذفه (القسم 1) |
| أخطاء عن مسار غير موجود في عمق الـ plugin cache | حد طول المسارات في Windows: اترك مجلد إعدادات Claude Code الافتراضي، أو فعّل Windows long paths |
| الأمر `adb` غير معروف | ثبّت platform-tools وأضف مجلده إلى `PATH`، ثم أعد فتح الـ Terminal وأعد تشغيل Claude Code: القسم 0.2 |
| `adb devices` يُظهر `unauthorized` أو `offline` أو لا يُظهر شيئًا | القسم 6، الخطوة 3 |
| الـ QA لا يجد طلبات API أو تظهر الرسالة `capture adapter "none"` | الـ build المثبّت لا يسجّل عن طريق PrettyDioLogger: القسم 7 |
| مشاكل Setup أو verify أو سيرفرات MCP أو الأجهزة | `plugins/artemis-setup/docs/TROUBLESHOOTING.md` |

لا تلصق أبدًا مفاتيح أو tokens أو محتوى `.env` أو `~/.claude.json` في أي chat أو ticket.
