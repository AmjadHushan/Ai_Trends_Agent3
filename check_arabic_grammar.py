# check_arabic_grammar.py
import re
import json
import urllib.request

OLLAMA_URL = "http://127.0.0.1:11434"

def auto_clean_arabic_spelling(text: str) -> str:
    """تصحيح فوري للأخطاء الإملائية الشائعة دون أي ضغط على المعالج"""
    if not text:
        return ""

    # 1. تصحيح كلمات شائعة يخطئ فيها النموذج الصغير
    common_fixes = {
        r"\bقصه\b": "قصة",
        r"\bلذئب\b": "الذئب",
        r"\bلـ\s+": "لـ",
        r"\bالى\b": "إلى",
        r"\bاذا\b": "إذا",
        r"\bان\b": "أن",
        r"\bاللة\b": "الله",
        r"\bهاذا\b": "هذا",
        r"\bهاذه\b": "هذه",
        r"\bلاكن\b": "لكن",
    }
    cleaned = text
    for pattern, replacement in common_fixes.items():
        cleaned = re.sub(pattern, replacement, cleaned)

    # 2. إزالة أي حروف أجنبية أو رموز غريبة تسللت وسط النص العربي
    cleaned = re.sub(r"[a-zA-Z*#_~`|<>{}\[\]]+", "", cleaned)

    # 3. توحيد المسافات وعلامات الترقيم
    cleaned = re.sub(r"\s+([،.؟!:])", r"\1", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned

def check_arabic_title_quality(title: str) -> tuple[bool, str]:
    """فحص سريع لسلامة العنوان العربي من الكلمات المشوهة أو المبتورة"""
    if not title or len(title.strip()) < 6:
        return False, "العنوان قصير جداً"

    words = title.split()
    if len(words) < 2 or len(words) > 12:
        return False, "عدد كلمات العنوان غير متوازن"

    # رفض العناوين التي تحتوي على حروف مفردة غريبة مثل (و لـ ذى)
    for w in words:
        if len(w) == 1 and w not in ["و", "ف", "ب", "ل", "ك"]:
            return False, f"وجود حرف مبتور ({w}) في العنوان"

    return True, "سليم"

def proofread_story_with_ollama(model_name: str, story_text: str) -> str:
    """تدقيق نحوي وإملائي للقصة الكاملة عبر Ollama لإصلاح الجمل المكسورة"""
    pre_cleaned = auto_clean_arabic_spelling(story_text)
    prompt = (
        "أنت مدقق لغوي عربي محترف. صحح الأخطاء الإملائية والنحوية فقط في القصة التالية، "
        "واستبدل أي كلمة غير مفهومة بكلمة عربية فصيحة تناسب السياق، مع الحفاظ على نفس الأحداث والطول.\n"
        "اكتب القصة المصححة مباشرة دون أي مقدمات أو تعليقات:\n\n"
        f"{pre_cleaned}"
    )

    payload = json.dumps({
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.2, "num_predict": 700}
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            fixed = result.get("message", {}).get("content", "").strip()
            return auto_clean_arabic_spelling(fixed) if fixed and len(fixed.split()) >= 50 else pre_cleaned
    except Exception:
        return pre_cleaned
