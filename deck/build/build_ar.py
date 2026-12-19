"""Arabic PowerPoint of the deck: loads deck/index.html, swaps its text for Arabic (right to left),
photographs each slide in its final state and builds presentation/Calibration_Drift_ISEF_AR.pptx (one picture per slide,
Arabic speaker notes). Numbers are taken from the English page, not retyped. App screenshots stay in English.
Run after build_deck.py:  python deck/build/build_ar.py"""
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "deck" / "build"), str(ROOT / ".pydeps"), str(ROOT / ".pydeps_video")]
import verify as v                      # headless Edge helpers and the layout checks
from pptx import Presentation
from pptx.util import Emu

# English text node -> Arabic. A missing entry stops the build (see KEEP for text left in English on purpose).
AR = {
 "Research prototype": "نموذج بحثي",
 "Calibration Drift in AI": "انحراف المعايرة في فرز",
 "Head-CT Triage": "أشعة الرأس المقطعية بالذكاء الاصطناعي",
 "How much of an AI triage tool’s benefit survives a change of scanner maker?": "كم يبقى من فائدة أداة الفرز بالذكاء الاصطناعي عند تغيّر الشركة المصنّعة لجهاز الأشعة؟",
 "Mohamed Khalifa": "محمد خليفة", "Magdy Mohamed": "مجدي محمد", "Biomedical engineering": "الهندسة الطبية الحيوية",
 "A brain bleed can wait behind normal scans": "نزف الدماغ قد ينتظر خلف فحوصات سليمة",
 "Reading list in arrival order (FIFO)": "قائمة القراءة بترتيب الوصول (FIFO)",
 "illustrative, not results": "توضيحي، وليس نتائج", "Illustrative, not results.": "توضيحي، وليس نتائج.",
 "bleed, waiting": "نزف ينتظر", "normal scan": "فحص سليم", "read left to right": "تُقرأ من اليسار إلى اليمين",
 "Most hospitals read head CT scans in arrival order (first in, first out).": "تقرأ معظم المستشفيات أشعة الرأس المقطعية بترتيب وصولها (الأول وصولًا يُقرأ أولًا).",
 "AI triage scores every scan and moves likely bleeds up the list.": "يعطي الفرز بالذكاء الاصطناعي كل فحص درجة، ويقدّم حالات النزف المحتملة في القائمة.",
 "These tools are usually tested on the scanner maker they were trained on.": "تُختبر هذه الأدوات عادةً على أجهزة الشركة نفسها التي تدرّبت عليها.",
 "Research question": "سؤال البحث",
 "When the scanner maker changes, how much of the AI’s ranking, its calibration and its queue benefit is left?": "عند تغيّر الشركة المصنّعة للجهاز، كم يبقى من ترتيب النموذج ومعايرته وفائدته في طابور القراءة؟",
 "Calibration, in one line": "المعايرة في سطر واحد", "AI says": "يقول النموذج", "about": "حوالي", "are bleeds": "منها نزف",
 "A calibrated model is honest about its confidence: of all scans it gives 70%, about 70% really are bleeds.": "النموذج المُعايَر صادق في ثقته: من بين كل الفحوصات التي يعطيها 70%، يكون نحو 70% منها نزفًا فعلًا.",
 "Calibration Drift in AI Head-CT Triage · ENBM-13": "انحراف المعايرة في فرز أشعة الرأس المقطعية · ENBM-13",
 "Research prototype. Not a medical device.": "نموذج بحثي، وليس جهازًا طبيًا.",
 "From a head CT to a calibrated probability": "من أشعة الرأس المقطعية إلى احتمال مُعايَر",
 "DICOM study": "فحص DICOM", "the series with the most slices": "السلسلة الأكثر شرائح", "Hounsfield units": "وحدات هاونسفيلد",
 "slices averaged into about 5 mm slabs": "تُجمع الشرائح بالمتوسط في طبقات سمكها نحو 5 مم",
 "Brain window": "نافذة الدماغ", "centre 40, width 80 HU, 224 × 224 px": "المركز 40 والعرض 80 HU، ‏224 × 224 بكسل",
 "Frozen ResNet50": "شبكة ResNet50 مجمّدة", "ImageNet weights, never retrained": "أوزان ImageNet دون إعادة تدريب",
 "Linear head": "طبقة خطية", "3 seeds; mean of the top 10 slabs": "3 بذور عشوائية؛ متوسط أعلى 10 طبقات",
 "Platt scaling": "معايرة بلات", "fitted on validation only": "تُضبط على بيانات التحقق فقط",
 "Tier": "الفئة", "Routine, Uncertain or Urgent": "روتيني أو غير مؤكد أو عاجل",
 "Train": "التدريب", "Validation": "التحقق", "Internal test": "داخلي", "Shifted test": "اختبار الأجهزة الأخرى",
 "sealed": "مغلق", "39.7% bleeds": "نسبة النزف 39.7%", "sealed, 59.4% bleeds": "مغلق، نسبة النزف 59.4%",
 "699 head CT studies from the Moscow MosMedData set. Each study is in one set only. Hypotheses were preregistered before the two sealed sets were scored, once.": "699 فحصًا مقطعيًا للرأس من مجموعة MosMedData من موسكو. كل فحص في مجموعة واحدة فقط. سُجّلت الفرضيات مسبقًا قبل تقييم المجموعتين المغلقتين مرة واحدة.",
 "The app turns one head CT into a report card": "التطبيق يحوّل فحص رأس واحدًا إلى بطاقة تقرير",
 "Real screenshot, demo mode, a saved validation study.": "لقطة حقيقية، وضع العرض، فحص تحقق محفوظ.",
 "Where this probability sits": "موضع هذا الاحتمال", "Routine": "روتيني", "Uncertain": "غير مؤكد", "Urgent": "عاجل",
 "Score.": "الدرجة.", "Mean of the top 10 slab scores, averaged over the 3 heads.": "متوسط أعلى 10 درجات للطبقات، ثم المتوسط عبر النماذج الثلاثة.",
 "Probability.": "الاحتمال.", "The score after Platt scaling, fitted on validation data.": "الدرجة بعد معايرة بلات المضبوطة على بيانات التحقق.",
 "Tier.": "الفئة.", "Two cutoffs set on validation data. Each tier has a word, a shape and a colour.": "حدّان فاصلان حُدّدا على بيانات التحقق. لكل فئة كلمة وشكل ولون.",
 "Inside the app: the worklist and the queue lab": "داخل التطبيق: قائمة العمل ومختبر الطابور",
 "Real screenshots of cached validation studies; IDs cut to their last 8 characters.": "لقطات حقيقية لفحوصات تحقق محفوظة؛ المعرّفات مقصورة على آخر 8 خانات.",
 "Worklist in arrival order (FIFO)": "قائمة العمل بترتيب الوصول (FIFO)", "Same studies, sorted by probability": "الفحوصات نفسها مرتبة حسب الاحتمال",
 "Queue lab: the simulator behind hypothesis 2": "مختبر الطابور: المحاكي المستخدم في الفرضية الثانية",
 "Live mode can also score a DICOM folder on the laptop. Those scores are not project results.": "يمكن للوضع المباشر تقييم مجلد DICOM على الحاسوب. تلك الدرجات ليست من نتائج المشروع.",
 "Ranking held within noise; the calibration slope drifted": "الترتيب ثبت ضمن حدود الصدفة، وميل المعايرة انحرف",
 "Toshiba, internal": "توشيبا، داخلي", "n = 78": "العدد = 78", "n = 175": "العدد = 175",
 "AUC, 95% CI 0.707 to 0.919": "AUC، فترة ثقة 95%: من 0.707 إلى 0.919", "AUC, 95% CI 0.693 to 0.830": "AUC، فترة ثقة 95%: من 0.693 إلى 0.830",
 "GE, Siemens, Philips": "GE وSiemens وPhilips",
 "AUC drop, internal minus shifted, with 95% CI": "انخفاض AUC (الداخلي ناقص الأجهزة الأخرى) مع فترة ثقة 95%",
 "no drop": "لا انخفاض", "H1 not supported": "الفرضية 1 لم تُدعم",
 "The interval includes 0, so the drop could be chance.": "الفترة تشمل الصفر، فقد يكون الانخفاض صدفة.",
 "Calibration slope, 95% CI. Each dot starts at the ideal, 1.": "ميل المعايرة مع فترة ثقة 95%. تبدأ كل نقطة من القيمة المثالية 1.",
 "ideal = 1": "المثالي = 1", "Other makers, raw": "أجهزة أخرى، دون تعديل", "Other makers, refitted*": "أخرى، معادة المعايرة*",
 "Below 1: probabilities too extreme. *Platt scaling refitted on the other makers' own labelled scans, cross-fitted so no scan is scored by a fit that saw it. ECE: expected calibration error, 0 is ideal. Seed-to-seed AUC standard deviation: 0.005 internal, 0.006 shifted.": "أقل من 1: الاحتمالات متطرفة أكثر من اللازم. *أُعيد ضبط معايرة بلات على فحوصات الأجهزة الأخرى المصنّفة بطريقة التقاطع، فلا يُقيَّم فحص بضبط رآه. ECE: خطأ المعايرة المتوقع، والمثالي 0. الانحراف المعياري لقيمة AUC بين البذور: 0.005 داخليًا و0.006 للأجهزة الأخرى.",
 "In simulation, AI order beat FIFO above AUC 0.60": "في المحاكاة، تفوّق ترتيب الذكاء الاصطناعي على FIFO فوق AUC 0.60",
 "The same arrivals, two orders": "الوصولات نفسها بترتيبين", "Arrival order (FIFO)": "ترتيب الوصول (FIFO)",
 "AI order, by score": "ترتيب الذكاء الاصطناعي حسب الدرجة",
 "It only has to put bleeds ahead of most normal scans.": "يكفي أن يقدّم حالات النزف على معظم الفحوصات السليمة.",
 "Simulation with assumed values": "محاكاة بقيم مفترضة", "0.85 busy": "الانشغال 0.85", "2 readers": "طبيبان قارئان",
 "10% bleeds": "النزف 10%", "10 min median read": "وسيط القراءة 10 دقائق",
 "With FIFO the slowest 5% of bleeds waited": "مع FIFO انتظرت أبطأ 5% من حالات النزف", "61.6 min": "61.6 دقيقة",
 "or more. Break-even ranged 0.50 to 0.65 across settings.": "أو أكثر. تراوحت نقطة التعادل بين 0.50 و0.65 عبر الإعدادات.",
 "Change in the 95th-percentile wait of bleeds vs FIFO, minutes (below 0: bleeds read sooner)": "تغيّر انتظار النزف (المئين 95) مقارنةً بـ FIFO بالدقائق (تحت الصفر: يُقرأ النزف أسرع)",
 "this model": "نموذجنا", "FIFO 0": "FIFO 0", "AI ranking quality (AUC)": "جودة ترتيب النموذج (AUC)",
 "break-even AUC 0.60": "نقطة التعادل: AUC 0.60", "−41.2 min at AUC 0.80": "−41.2 دقيقة عند AUC 0.80",
 "95% CI −46.6 to −36.2": "ثقة 95%: −46.6 إلى −36.2",
 "What held up, and what did not": "ما الذي ثبت وما الذي لم يثبت", "AUC and calibration on other makers": "AUC والمعايرة على الأجهزة الأخرى",
 "AUC fell from 0.816 to 0.767, but the 95% CI of the drop (−0.082 to 0.171) includes 0. Calibration error did not rise (0.157 to 0.125).": "انخفض AUC من 0.816 إلى 0.767، لكن فترة الثقة 95% للانخفاض (من −0.082 إلى 0.171) تشمل الصفر. ولم يرتفع خطأ المعايرة (من 0.157 إلى 0.125).",
 "H2 supported, in simulation": "الفرضية 2 دُعمت في المحاكاة", "A break-even AUC exists": "توجد قيمة AUC للتعادل",
 "AI order beat FIFO from AUC 0.60 at the main setting. This model, at 0.767 to 0.816, is above that line.": "تفوّق ترتيب الذكاء الاصطناعي على FIFO ابتداءً من AUC 0.60 في الإعداد الرئيسي. ونموذجنا (من 0.767 إلى 0.816) فوق هذا الحد.",
 "H3 could not be tested": "الفرضية 3 تعذّر اختبارها", "No benefit was lost to win back": "لم تُفقد فائدة حتى تُستعاد",
 "Tier benefit over FIFO, slowest 5% of bleeds (simulation). Recalibration made fewer bleeds Urgent.": "فائدة الفئات مقارنةً بـ FIFO لأبطأ 5% من حالات النزف (محاكاة). إعادة المعايرة جعلت حالات نزف أقل تُصنّف عاجلة.",
 "Toshiba": "توشيبا", "21.6 min": "21.6 دقيقة", "Other makers": "أجهزة أخرى", "23.2 min": "23.2 دقيقة", "Recalibrated": "بعد المعايرة", "13.3 min": "13.3 دقيقة",
 "Biggest lesson": "أهم درس", "Check what the model learned": "تحقّق مما تعلّمه النموذج",
 "A model given only scan settings, no images, reached AUC 0.813 [0.708, 0.904]. The image model was not clearly better (difference 0.003).": "نموذج أُعطي إعدادات الفحص فقط دون أي صور بلغ AUC 0.813 [0.708، 0.904]. ولم يكن نموذج الصور أفضل بوضوح (الفرق 0.003).",
 "Reviewed by a biomedical engineer, who signed a letter of support.": "راجع العمل مهندس طبي حيوي ووقّع خطاب دعم.",
 "Limits: small sealed sets, one city’s data, scanner maker mixed with batch, and queue numbers are simulated.": "الحدود: مجموعتا اختبار صغيرتان، وبيانات من مدينة واحدة، وأثر الشركة مختلط بأثر الدفعة، وأرقام الطابور من محاكاة.",
 "Check the AI again whenever the scanner changes": "أعد فحص النموذج كلما تغيّر جهاز الأشعة",
 "Test on each new scanner maker.": "اختبره على كل شركة أجهزة جديدة.",
 "Measure ranking and calibration before an AI reorders a real reading list.": "قِس الترتيب والمعايرة قبل أن يعيد النموذج ترتيب قائمة قراءة حقيقية.",
 "Recheck the cutoffs.": "أعد التحقق من الحدود الفاصلة.",
 "Recalibrating changes the probabilities, and with them which scans reach Urgent.": "إعادة المعايرة تغيّر الاحتمالات، ومعها الفحوصات التي تبلغ فئة العاجل.",
 "Compare with a settings-only model.": "قارنه بنموذج يرى الإعدادات فقط.",
 "On our data it reached AUC 0.813 with no images.": "على بياناتنا بلغ AUC 0.813 دون أي صور.",
 "Code, results and the app": "الشفرة والنتائج والتطبيق",
 "Research prototype. Not a medical device. Not for patient care.": "نموذج بحثي. ليس جهازًا طبيًا، ولا يُستخدم في رعاية المرضى.",
 "Thank you": "شكرًا لكم", "Mohamed Khalifa and Magdy Mohamed": "محمد خليفة ومجدي محمد",
}
KEEP = {"ENBM-13", "ECE", "github.com/", "Mus3ab-3ds/", "Calibration-Drift-in-AI-Head-CT-Triage"}

NOTES = [
 "صباح الخير. نحن محمد خليفة ومجدي محمد. تستخدم المستشفيات اليوم الذكاء الاصطناعي لتقديم حالات نزف الدماغ المحتملة في قائمة القراءة. سألنا سؤالًا بسيطًا: إذا واجه هذا النموذج فحوصات من جهاز شركة أخرى، فكم يبقى من فائدته؟ هذا نموذج بحثي اختُبر في محاكاة، وليس جهازًا طبيًا.",
 "تقرأ معظم المستشفيات أشعة الرأس بترتيب وصولها، فقد يبقى النزف خلف صف من الفحوصات السليمة والوقت يمر. أدوات الفرز تعطي كل فحص درجة وتدفع حالات النزف المحتملة إلى الأعلى، وهي تُفحص عادةً على أجهزة الشركة التي تدرّبت عليها. سؤالنا: ماذا يحدث على شركة جديدة؟ هل يصمد الترتيب؟ هل تبقى الثقة صادقة؟ وهذا الصدق هو معنى المعايرة. وهل يبقى الطابور أسرع؟",
 "هذا مسار العمل. نأخذ سلسلة الأشعة الأكثر شرائح، ونحوّلها إلى وحدات هاونسفيلد، ونجمع الشرائح الرقيقة في طبقات من نحو خمسة مليمترات، ونعرض كل طبقة بنافذة الدماغ. تحوّل شبكة ResNet50 المدرّبة على صور عادية كل طبقة إلى خصائص، ولم نُعد تدريبها. تتعلم طبقة خطية صغيرة فقط، بثلاث بذور عشوائية. درجة الفحص هي متوسط أعلى عشر درجات، ومعايرة بلات تحوّلها إلى احتمال. درّبنا على فحوصات توشيبا فقط، ثم قيّمنا مجموعتين مغلقتين مرة واحدة: فحوصات توشيبا جديدة و175 فحصًا من GE وSiemens وPhilips.",
 "هذا تطبيقنا، يعمل على حاسوب واحد دون إرسال أي شيء عبر الإنترنت. يعرض هنا فحص تحقق محفوظًا. تعطي البطاقة ثلاثة أشياء: الدرجة وهي متوسط أقوى عشر طبقات، والاحتمال وهو الدرجة بعد المعايرة على بيانات التحقق، والفئة من حدّين فاصلين حُدّدا على بيانات التحقق أيضًا: أقل من 0.149 روتيني، ومن 0.612 فأعلى عاجل. لكل فئة كلمة وشكل ولون، فلا تعتمد على اللون وحده. ولا تقول البطاقة أبدًا إن نزفًا قد وُجد.",
 "جزءان آخران من التطبيق. على أحد الجانبين قائمة العمل: تبدأ بترتيب الوصول، ثم تُرتَّب الفحوصات نفسها حسب الاحتمال فترتفع الحالات العاجلة. وعلى الجانب الآخر مختبر الطابور، وهو المحاكي نفسه الذي استخدمناه في الفرضية الثانية، ويمكنك تغيير انشغال الأطباء ومشاهدة أثر ذلك على انتظار حالات النزف. وللتطبيق وضع مباشر لمجلد DICOM، لكن درجاته ليست من نتائجنا.",
 "الآن النتائج المغلقة. على فحوصات توشيبا الجديدة كان AUC ‏0.816، وعلى الأجهزة الأخرى 0.767. الانخفاض 0.049 وفترة ثقته من −0.082 إلى 0.171 وتشمل الصفر، لذا لم تُدعم فرضيتنا الأولى: بهذا العدد من الفحوصات لا نستطيع تمييز الانخفاض عن الصدفة. أما المعايرة فكانت مختلفة. تبدأ كل نقطة من الميل المثالي واحد، وعلى الأجهزة الأخرى انحرف الميل إلى 0.709 وفترة ثقته كلها تحت الواحد، أي أن الاحتمالات كانت متطرفة. وعندما أعدنا ضبط معايرة بلات على فحوصات الأجهزة الجديدة المصنّفة عاد الميل إلى 0.956 وانخفض خطأ المعايرة إلى 0.065. واتفقت البذور الثلاث بانحراف معياري 0.005 و0.006.",
 "الترتيب الأفضل لا يهم إلا إذا غيّر أوقات الانتظار، فبنينا محاكاة طابور بأرقام مستشفى مفترضة لا مقاسة. الوصولات نفسها بترتيبين: الذكاء الاصطناعي يقدّم حالات النزف. وفي الرسم كل نقطة نموذج محاكى بقيمة AUC معينة، وتحت الصفر يعني أن أبطأ حالات النزف تُقرأ أسرع من FIFO. مع FIFO انتظرت أبطأ خمسة بالمئة 61.6 دقيقة أو أكثر. عند AUC ‏0.8 قلّل ترتيب النموذج ذلك بمقدار 41.2 دقيقة، أما النموذج العشوائي فزاده سوءًا بمقدار 22.3 دقيقة. تفوّق ترتيب النموذج على FIFO ابتداءً من 0.60، ونموذجنا بين 0.767 و0.816 فوق هذا الحد بوضوح. لذا دُعمت الفرضية الثانية في المحاكاة.",
 "هذه خلاصة النتائج. الفرضية الأولى، وهي انخفاض حقيقي على الأجهزة الأخرى، لم تُدعم. والفرضية الثانية دُعمت في المحاكاة: توجد قيمة تعادل نحو 0.60 ونموذجنا فوقها. والفرضية الثالثة تعذّر اختبارها لأنه لم تُفقد فائدة حتى تُستعاد. إعادة المعايرة جعلت الاحتمالات أدق، لكن حالات نزف أقل تجاوزت حد العاجل، فانخفضت فائدة الفئات من 23.2 إلى 13.3 دقيقة. وأهم درس: نموذج رأى إعدادات الجهاز فقط دون أي صور حقق 0.813، فالقيمة العالية لا تثبت أن النموذج ينظر إلى النزف. وقد راجع العمل مهندس طبي حيوي ووقّع خطاب دعم.",
 "ختامًا، ثلاثة أشياء نقولها لمن يريد استخدام أداة فرز بالذكاء الاصطناعي. أولًا اختبرها على كل شركة أجهزة جديدة، ترتيبًا ومعايرةً. ثانيًا إذا أعدت المعايرة فأعد التحقق من الحدود الفاصلة لأن الفئات تتغير أيضًا. ثالثًا قارنها بنموذج يرى إعدادات الفحص فقط، لأن القيمة العالية قد تأتي من الإعدادات وحدها. الشفرة والنتائج على GitHub عبر هذا الرمز. شكرًا لكم.",
]

# Right-to-left layout. Number lines, charts and the queue drawings stay left to right; only their words are Arabic.
CSS = """
.slide { direction:rtl; font-family:"Segoe UI",Tahoma,sans-serif; }
.slide * { letter-spacing:0 !important; }
.slide svg, .lane, .meter, .url, .team .dot, .foot .pg { direction:ltr; }
.hd h2 { font-size:50px; line-height:1.3; }
.title h1 { font-size:80px; line-height:1.3; }
.title .t-main { left:440px; right:96px; }
.title .sealwrap { right:auto; left:110px; }
.nw { white-space:normal; }
.code { margin-right:0; margin-left:14px; }
.ill { margin-left:0; margin-right:12px; }
.mk { margin-right:0; margin-left:8px; }
.pts li, .steps li, .take li { text-align:right; }
.steps { padding-left:0; padding-right:36px; }
.note { border-left:0; border-right:6px solid var(--nbar); }
.ps:nth-child(-n+6)::after { right:auto; left:-19px; transform:rotate(-135deg); }
.seg, .hb-bar { transform-origin:100% 50%; }
.prog { left:auto; right:0; transform-origin:100% 50%; }
.meter .mk { margin-left:0; margin-right:8px; }
.slide .q p, .slide .steps b { font-family:"Segoe UI",Tahoma,sans-serif; }
.slide svg { overflow:visible; }
.split-k span:last-child { padding-left:0; padding-right:12px; }
"""

SWAP = """((AR, KEEP, css)=>{
  const st=document.createElement('style'); st.textContent=css; document.head.appendChild(st);
  const missing=[];
  for(const s of document.querySelectorAll('.slide')){
    const w=document.createTreeWalker(s,NodeFilter.SHOW_TEXT); let n;
    while(n=w.nextNode()){
      const t=n.nodeValue.replace(/\\s+/g,' ').trim();
      if(!t || !/[A-Za-z]/.test(t) || KEEP.includes(t)) continue;
      if(!(t in AR)){missing.push(t); continue;}
      let a=AR[t];
      // keep signs, percent marks and [low, high] in their left-to-right order
      a=a.replace(/\\[[\\d.]+، [\\d.]+\\]|[+\u2212]\\d+(?:\\.\\d+)?/g, m=>'\\u2066'+m.replace('،',',')+'\\u2069');
      if(n.parentElement.closest('svg')) a='\\u2067'+a+'\\u2069';   // right-to-left isolate inside a left-to-right chart
      n.nodeValue=n.nodeValue.replace(n.nodeValue.trim(), ()=>a);
    }
  }
  return missing;
})"""


def main():
    shots, checks = [], {}
    edge, pg = v.start()
    try:
        v.size(pg, 1920, 1080)
        pg.goto(v.HTML + "?static#1", wait=3)
        missing = pg.js(f"{SWAP}({json.dumps(AR)}, {json.dumps(sorted(KEEP))}, {json.dumps(CSS)})")
        assert missing == [], f"no Arabic for: {json.dumps(missing)}"
        total = pg.js("deck.count")
        assert total == len(NOTES)
        for i in range(total):
            pg.js(f"deck.show({i})")
            time.sleep(1.0)
            path = v.SHOTS / f"ar_{i + 1}.png"
            pg.shot(path)
            shots.append(path)
            checks[i + 1] = pg.js(v.LAYOUT_JS)
    finally:
        edge.terminate()
    for i, c in checks.items():
        print(f"slide {i}: smallest text {c['minFont']} px; issues: {c['issues']}")

    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    for i, (img, note) in enumerate(zip(shots, NOTES)):
        s = prs.slides.add_slide(prs.slide_layouts[6])
        pic = s.shapes.add_picture(str(img), 0, 0, prs.slide_width, prs.slide_height)
        pic._element.nvPicPr.cNvPr.set("descr", f"الشريحة {i + 1}")
        s.notes_slide.notes_text_frame.text = note
    prs.core_properties.title = "انحراف المعايرة في فرز أشعة الرأس المقطعية (ENBM-13)"
    out = ROOT / "presentation" / "Calibration_Drift_ISEF_AR.pptx"
    prs.save(out)
    print("wrote", out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
