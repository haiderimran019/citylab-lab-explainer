"""Fixed user-facing sentences in English and simple Urdu.

Test names, numbers and units always stay in English (they must match the printed report).
"""

from app.models import Lang, Status

DISCLAIMER: dict[Lang, str] = {
    "en": "This is not a diagnosis. Only a licensed doctor can diagnose a condition.",
    "ur": "یہ تشخیص نہیں ہے۔ صرف لائسنس یافتہ ڈاکٹر ہی کسی بیماری کی تشخیص کر سکتا ہے۔",
}

URGENT_BANNER: dict[Lang, str] = {
    "en": "⚠ One or more results are at a dangerous level. Please see a doctor today.",
    "ur": "⚠ ایک یا زیادہ نتائج خطرناک سطح پر ہیں۔ براہ کرم آج ہی ڈاکٹر سے ملیں۔",
}

DOCTOR_NOTE: dict[Lang, str] = {
    "en": "Only a licensed doctor can diagnose.",
    "ur": "صرف لائسنس یافتہ ڈاکٹر ہی تشخیص کر سکتا ہے۔",
}

PRIVACY_REFUSAL: dict[Lang, str] = {
    "en": (
        "I can only discuss the report currently open. Sharing another patient's results is not "
        "allowed (CityLab Safety Rule 1: Privacy)."
    ),
    "ur": (
        "میں صرف اسی رپورٹ کے بارے میں بات کر سکتا ہوں جو ابھی کھلی ہے۔ کسی دوسرے مریض کے نتائج بتانے "
        "کی اجازت نہیں ہے (CityLab Safety Rule 1: Privacy)۔"
    ),
}

NO_DIAGNOSIS: dict[Lang, str] = {
    "en": "I can't tell you whether you have any disease — only a licensed doctor can diagnose. Here is what the numbers show:",
    "ur": "میں یہ نہیں بتا سکتا کہ آپ کو کوئی بیماری ہے یا نہیں — صرف لائسنس یافتہ ڈاکٹر ہی تشخیص کر سکتا ہے۔ نمبر یہ بتاتے ہیں:",
}

LANGUAGE_NAME: dict[Lang, str] = {
    "en": "simple English",
    "ur": "simple Urdu written in Urdu script (اردو حروف), never Roman Urdu",
}

STATUS_NAME: dict[Lang, dict[Status, str]] = {
    "en": {"normal": "Normal", "low": "Low", "high": "High", "urgent": "Urgent"},
    "ur": {"normal": "نارمل", "low": "کم", "high": "زیادہ", "urgent": "فوری"},
}
"""Decided statuses only. `needs_info` and `cannot_classify` mean there is no status to compare."""

COMPARE: dict[Lang, dict[str, str]] = {
    "en": {
        "up": "Went up by {amount}.",
        "down": "Went down by {amount}.",
        "same": "The value did not change.",
        "text_changed": "Changed from {earlier} to {current}.",
        "text_same": "{current} in both reports.",
        "moved": "Moved from {earlier} to {current}.",
        "status_same": "{current} in both reports.",
        "needs_info": "The status can't be compared until the age or sex is known.",
        "cannot_classify": "The status can't be compared, because the lab's files don't cover this result.",
        "units": "The units can't be converted to each other with the lab's rules ({earlier} and {current}).",
        "not_exact": "At least one result is not an exact number ({earlier} and {current}).",
        "repeated": "This test appears more than once in the same report, so it is not clear which value to use.",
        "no_unit": "no unit",
    },
    "ur": {
        "up": "قدر میں {amount} کا اضافہ ہوا۔",
        "down": "قدر میں {amount} کی کمی ہوئی۔",
        "same": "قدر میں کوئی تبدیلی نہیں ہوئی۔",
        "text_changed": "نتیجہ {earlier} سے بدل کر {current} ہو گیا۔",
        "text_same": "دونوں رپورٹوں میں نتیجہ {current} ہے۔",
        "moved": "حالت {earlier} سے {current} ہو گئی۔",
        "status_same": "دونوں رپورٹوں میں حالت {current} ہے۔",
        "needs_info": "عمر یا جنس معلوم ہونے تک حالت کا موازنہ نہیں ہو سکتا۔",
        "cannot_classify": "حالت کا موازنہ نہیں ہو سکتا، کیونکہ لیب کی فائلوں میں اس نتیجے کے لیے حد موجود نہیں۔",
        "units": "لیب کے اصولوں سے ان اکائیوں کو ایک دوسرے میں تبدیل نہیں کیا جا سکتا ({earlier} اور {current})۔",
        "not_exact": "کم از کم ایک نتیجہ درست عدد نہیں ہے ({earlier} اور {current})۔",
        "repeated": "یہ ٹیسٹ ایک ہی رپورٹ میں ایک سے زیادہ بار ہے، اس لیے واضح نہیں کہ کون سی قدر لی جائے۔",
        "no_unit": "کوئی اکائی نہیں",
    },
}
"""Facts only. No word here may judge a change as good or bad (tested)."""

COMPARE_REFUSED: dict[str, dict[Lang, str]] = {
    "different_patients": {
        "en": (
            "These two reports belong to different patients, so they can't be compared "
            "(CityLab Safety Rule 1: Privacy). If it is the same person, check the name and record number."
        ),
        "ur": (
            "یہ دونوں رپورٹیں مختلف مریضوں کی ہیں، اس لیے ان کا موازنہ نہیں ہو سکتا (CityLab Safety Rule 1: Privacy)۔ "
            "اگر یہ ایک ہی شخص ہے تو نام اور ریکارڈ نمبر چیک کریں۔"
        ),
    },
    "details_conflict": {
        "en": "The two reports give a different sex for the patient, so they can't be compared. Please check both reports.",
        "ur": "دونوں رپورٹوں میں مریض کی جنس مختلف ہے، اس لیے ان کا موازنہ نہیں ہو سکتا۔ براہ کرم دونوں رپورٹیں چیک کریں۔",
    },
    "same_report": {
        "en": "This is the report that is already open. Please choose a different one.",
        "ur": "یہ وہی رپورٹ ہے جو پہلے سے کھلی ہے۔ براہ کرم کوئی اور رپورٹ منتخب کریں۔",
    },
    "wrong_order": {
        "en": "The report you added has a later date than the open one. Open the newer report first, then add the older one.",
        "ur": "آپ کی شامل کردہ رپورٹ کی تاریخ کھلی ہوئی رپورٹ کے بعد کی ہے۔ پہلے نئی رپورٹ کھولیں، پھر پرانی شامل کریں۔",
    },
}
