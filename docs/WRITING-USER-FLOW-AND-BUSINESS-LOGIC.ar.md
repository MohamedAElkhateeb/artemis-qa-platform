# كتابة مستندَي User Flow و Business Logic (لـ Flutter QA)

النسخة الإنجليزية (المرجع): [WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md](WRITING-USER-FLOW-AND-BUSINESS-LOGIC.md).

بلاجن `artemis-flutter-qa` يختبر تطبيقك **مقابل مستندات المتطلبات الخاصة بك**. وأهم مستندين هما
**User Flow** و **Business Logic**. يشرح هذا الدليل ما هما، ولماذا تحتاجهما الأداة، وكيف تكتبهما بحيث
تستطيع الأداة استخدامهما، وماذا تفعل إن لم يكن عندك أيٌّ منهما بعد.
التفاصيل وكل الأوامر في الأقسام C.4–C.7 من
[`artemis-flutter-qa/COLLEAGUE-QUICKSTART.md`](artemis-flutter-qa/COLLEAGUE-QUICKSTART.md) (بالإنجليزية).

## 1. ما هما

| المستند (`kind` في الـ profile) | يحدد | لا يحدد أبدًا |
|---|---|---|
| **Business Logic** (`business_logic`) | القواعد، والتحققات (validations)، والحسابات، والصلاحيات، والحالات، والنتائج، والرسائل | تسلسل الشاشات (إلا إذا كان الـ User Flow لا يذكره) |
| **User Flow** (`user_flow`) | تسلسل الشاشات، والتنقل، والتفاعلات، ونقطة الدخول والخروج، وزر Back | القواعد والحسابات |
| قرارات المنتج (`decisions`، اختياري) | يحدّث أو يلغي متطلبات سابقة، في حدود ما ينص عليه القرار فقط | أي شيء لا يذكره |
| توثيق الـ API (`api`، اختياري) | عقد الـ backend: الـ endpoints، والحقول، وأكواد الحالة، وشكل الخطأ | سلوك الواجهة المتوقع |
| الكود وما يفعله التطبيق حاليًا | التنفيذ الحالي فقط | **ليس نتيجة متوقعة أبدًا** |

باختصار: الـ **User Flow** يقول *إلى أين يذهب المستخدم وكيف*؛ والـ **Business Logic** يقول *ما الذي
يجب أن يكون صحيحًا* عندما يصل.

## 2. لماذا تحتاجهما الأداة

- يأخذ Claude كل **نتيجة متوقعة** في الاختبار فقط من statement في هذه المستندات **اعتمده** شخص.
  ما يفعله الكود أو التطبيق حاليًا لا يُستخدم أبدًا كنتيجة "متوقعة" — وإلا لاختُبر الـ bug على أنه صحيح.
- يرتبط الـ test case بقواعده عن طريق **أرقام الـ statement IDs** التي يذكرها (مثل `ORD-01`). أي test
  case لا يذكر أي ID يكون **BLOCKED**: لا يوجد شيء تُقارَن به الشاشة.
- قبل كل run، تقرر بوابة الجاهزية (readiness gate) لكل statement: هل هو READY (معتمد، لم يتغير، بلا
  placeholder، بلا تعارض مفتوح) أم لا. لا يُنفَّذ إلا الـ test cases التي كل statements الخاصة بها —
  والقرارات التي تذكرها (القسم 5) — READY.

## 3. قواعد الصياغة (الأداة تتحقق منها)

1. **ملفات Markdown** (`.md`)، في أي مكان داخل مشروعك، مثل `docs/business-logic.md` و
   `docs/user-flow.md`. النص يمكن أن يكون بالعربية أو الإنجليزية؛ والملفات تُقرأ بترميز UTF-8.
   Markdown هو الصيغة الوحيدة المدعومة: الـ discovery يسرد ملفات `.md` فقط، والـ statement blocks
   تُستخرج من عناوين Markdown وجداوله وقوائمه. ملفات Word (`.docx`) و PDF وصفحات الـ wiki لا تُقرأ؛
   يجب أن يكون محتواها أولًا في ملفات Markdown داخل المشروع.
2. **كل statement له ID ثابت** ببادئة، مكتوب بحروف لاتينية وأرقام، مثل `ORD-01` لـ Business Logic
   الطلبات و `UF-01` للـ User Flow. لا يُعاد ترقيم الـ IDs ولا يُعاد استخدامها.
3. **اكتب الـ ID أول شيء في سطره — هناك يكون تعريفه.** لا يُسمح قبله إلا بعلامات Markdown: مسافات،
   أو علامة قائمة (`-` أو `*` أو `+` أو `1.`)، أو `#` العنوان، أو `|` الجدول، أو `>` الاقتباس، أو علامات
   الخط العريض / الكود (`**` أو `` ` ``). تعريفات: `- **ORD-01** …` و `## UF-01 Open orders` و
   `| ORD-01 | … |`. ليس تعريفًا: `- Rule ORD-01: …` (وبالمثل `- القاعدة ORD-01 …`) — الـ ID في أي
   مكان آخر من السطر مجرد *إشارة* (citation). الـ ID المُشار إليه الذي لا يعرّفه أي مستند مسجَّل يكون
   MISSING، رغم أن الفهرس يظل يحسبه ضمن IDs المستند.
4. **statement واحد = block واحد**: عنوان (heading) بالقسم الذي تحته، أو صف في جدول، أو عنصر في
   قائمة. ضع قاعدة واحدة في كل block؛ الـ block كله هو ما يُعتمد.
5. **عرِّف كل ID مرة واحدة فقط.** نفس الـ ID معرَّف في ملفين مختلفين يصبح CONFLICTING. أما إذا عُرِّف
   مرتين في **نفس** الملف فلا يُبلَّغ عن ذلك: يُستخدم التعريف الأول فقط ويُتجاهل الثاني.
6. **لا placeholders في statement تريد اختباره.** وجود `TBD` أو `TBC` أو `TODO` أو `to be decided` أو
   `to be confirmed` أو `to be defined` (بأي حالة أحرف) يجعله PARTIAL — حتى لو كان معتمدًا. لا يُكتشف
   إلا هذه الكلمات والـ `partial_markers` الخاصة بالمشروع (في `readiness.toml`، بجوار `project.toml`)؛
   أي placeholder بالعربية أو بصياغة أخرى لا يُكتشف إلا بعد إضافته إلى `partial_markers`.
7. **تعديل الـ statement يحتاج اعتمادًا جديدًا.** لكل block قيمة hash؛ وعندما يتغير النص يصبح
   الاعتماد قديمًا (outdated). بعد أي تعديل في مستند يجب إعادة بناء الفهرس (`index_sources.py`، القسم
   9)؛ وحتى يحدث ذلك يتوقف فحص الجاهزية برسالة "changed after the index was built".

## 4. أمثلة

من مشروع المثال الوهمي داخل البلاجن (`plugins/artemis-flutter-qa/tests/fixtures/app_b/docs/`، تطبيق
متجر مُختلَق). كلاهما **مقتطف** (excerpt): الملفات الكاملة فيها أيضًا سطر الحالة (status)، و `ORD-05`
تحت `## Payment`، و `UF-03`.

**Business Logic** (`docs/business-logic.md`، مقتطف):

```markdown
# ShopLite - Business Logic

## Orders list

- **ORD-01** The Orders screen lists the customer's orders, newest first, 20 per page.
- **ORD-02** Each order shows its number, date, total including VAT, and status.

## Cancellation

- **ORD-03** An order in status New can be cancelled from the order details screen. The app asks for confirmation first.
- **ORD-04** A cancellation fee applies after 24 hours. The fee amount is TBD.
```

الـ statement `ORD-04` فيه `TBD`، لذلك يبقى PARTIAL ولا يمكن أن يعطي نتيجة متوقعة حتى يُكتب المبلغ
(واختبارات البلاجن نفسها تتحقق من هذا بالضبط).

**User Flow** (`docs/user-flow.md`، مقتطف):

```markdown
# ShopLite - User Flow

## UF-01 Open orders

Home -> tap "Orders" in the bottom bar -> Orders list.

## UF-02 Order details

Orders list -> tap an order -> Order details. Back returns to the list at the same position.
```

هنا كل عنوان مع النص الذي تحته هو statement واحد.

## 5. ماذا تكتب

اكتب لكل feature (الطلبات، المدفوعات، الملف الشخصي، …)، باختصار وبصيغة قابلة للاختبار.

**User Flow** — لكل رحلة مستخدم:
- من أين تبدأ (شاشة، تبويب، زر)؛
- الخطوات شاشةً بشاشة (`Screen A -> tap "X" -> Screen B`)؛
- ماذا يفعل زر Back، وأين تنتهي الرحلة؛
- أين يكون الإجراء متاحًا وأين لا يكون.

**Business Logic** — لكل feature:
- القواعد والشروط (من يستطيع فعل ماذا، وفي أي حالة)؛
- التحققات والرسائل الظاهرة بنصها؛
- الحسابات والمبالغ (الإجماليات، الضريبة VAT، الرسوم، الحدود)؛
- الحالات والانتقال بينها (New → Cancelled …)؛
- ما الذي يأتي من الـ backend بدلًا من أن يكون ثابتًا في التطبيق.

**قرارات المنتج** (اختياري، `docs/decisions.md`، بأرقام مثل `DEC-01`): قرار لاحق يغيّر statement في
الـ Business Logic أو الـ User Flow، مع ذكر الـ ID الذي يغيّره. القرار الذي يذكر ID يصبح مرتبطًا به: كل
test case يذكر هذا الـ ID يحتاج أيضًا أن يكون القرار READY، وإلا يبقى BLOCKED. في مشروع المثال
`DEC-01` يذكر `ORD-02`، لذلك اختبار `ORD-02` يحتاج أيضًا اعتماد `DEC-01`.

## 6. سجّلهما في الـ project profile

الـ project profile هو `.qa/project.toml` (أو `.qa/<app>/project.toml` إذا كان الـ repo فيه أكثر من
تطبيق)، ويُنشأ أثناء الـ onboarding من القالب الموجود في البلاجن (QUICKSTART C.3). المستندات توضع
تحت `[sources]`:

```toml
[sources]
docs = [
  { id = "bl", kind = "business_logic", path = "docs/business-logic.md", id_patterns = ['\bORD-\d{2}\b'], status_hint = "unknown" },
  { id = "uf", kind = "user_flow", path = "docs/user-flow.md", id_patterns = ['\bUF-\d{2}\b'], status_hint = "unknown" },
  { id = "decisions", kind = "decisions", path = "docs/decisions.md", id_patterns = ['\bDEC-\d{2}\b'], status_hint = "unknown" },
]
```

- `id_patterns`: تعبير نمطي (regular expression) لأرقام الـ IDs عندك، مع `\b` على الجانبين، بين
  **علامتي تنصيص مفردتين** (`'...'`) حتى تبقى الشرطات المائلة العكسية كما هي. أكثر من بادئة ← أكثر
  من pattern.
- `status_hint`: إما `unknown`، أو `observed` إذا كان المستند مكتوبًا من الكود أو من استخدام التطبيق
  (عندها يمكن أن يوجّه خطوات الاختبار لكنه لا يعطي نتيجة متوقعة أبدًا). لا يوجد hint اسمه `approved`.
- يمكن أن يكون `path` نمط glob، مثل `docs/features/*.md`.
- المستند الذي ليس له `id_patterns` يُفهرَس بـ 0 IDs، فلا يُفهرَس أي statement فيه ولا يمكن اعتماده.
  مثال الـ User Flow المُعلَّق (commented) في `templates/project.toml` الخاص بالبلاجن ليس فيه
  `id_patterns`؛ خذ الـ patterns من المقطع أعلاه.

## 7. الاعتماد (Approval)

- شخص مخوَّل باعتماد المتطلبات (مثل الـ product owner) يعتمد **كل statement برقمه**، مثل
  "ORD-01 approved".
- يسجّل Claude صفًا واحدًا لكل ID في `.qa/approvals.md` (بجوار `project.toml`)، مع الـ hash الخاص
  بالـ statement. عبارة عامة مثل "كله معتمد"، أو نطاق، أو قائمة في صف واحد لا تُقبل.
- سطر مثل "Status: approved" داخل مستندك **ليس** اعتمادًا بالنسبة للأداة.
- إذا عُدِّل statement لاحقًا، يصبح اعتماده قديمًا ويجب اعتماده من جديد.

## 8. ليس عندك مستندات بعد

يستطيع Claude أن يكتب مسودة الـ statements لـ **feature واحدة في كل مرة** من الكود والتطبيق وطلبات
الـ API، ليعتمدها شخص. كل صف في المسودة مُعلَّم بمصدره (مثلًا OBSERVED من الكود، أو سؤال لفريق
المنتج)، ولا شيء يصبح متطلبًا قبل أن يُعتمد برقمه. Claude لا يعدّل مستنداتك الأصلية أبدًا. اطلب ذلك
أثناء الـ onboarding مع ذكر اسم الـ feature.

## 9. تحقق قبل أول run

يشغّل Claude هذه الأوامر ويعرض لك النتيجة:

```
index_sources.py --out <package>/index/sources.json
readiness_check.py check
```

على مشروع المثال، قبل أي اعتماد، تكون المخرجات كما يلي. الأعداد تخص ملفات المثال الكاملة، لا المقتطفات
في القسم 4 (مثلًا `5 IDs` = من `ORD-01` إلى `ORD-05`؛ وسطر الـ catalog هو test cases المثال).

```
doc bl: 1 file(s), 4 sections, 5 IDs
doc uf: 1 file(s), 4 sections, 3 IDs
doc decisions: 1 file(s), 1 sections, 2 IDs
catalog existing: 1 file(s), 1 sections, 3 IDs
```

```
test cases 3: READY 0, BLOCKED 3; requirements READY 0, PARTIAL 0, MISSING 0, CONFLICTING 0, OUTDATED/UNKNOWN APPROVAL 4; NOT APPLICABLE 0
Q (needed by 1, alone unblocks 1): Approve ORD-01 (bl, docs/business-logic.md:7, hash bc36c7d26245) as a requirement? (no approval record)
```

- **0 IDs** لمستند ← ليس له `id_patterns`، أو الـ `id_patterns` الخاصة به لا تطابق أرقام الـ IDs عندك،
  أو لا توجد فيه IDs.
- **MISSING** مع "cited but defined in no registered source" ← الـ ID ليس أول شيء في سطره في أي مكان
  (القسم 3، القاعدة 3)، أو الملف الذي يعرّفه لا يطابقه `path` الخاص بالمصدر.
- **BLOCKED** مع "Approve … as a requirement?" ← هذا الـ statement ما زال يحتاج اعتمادًا برقمه.
- بعد الاعتماد، أعد التشغيل؛ والـ test cases التي أصبحت READY يمكن تنفيذها. وبعد تعديل أي مستند، أعد
  بناء الفهرس أولًا.
