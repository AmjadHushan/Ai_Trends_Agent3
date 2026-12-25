# persona_agent.py
import json
import time
import urllib.request
import urllib.error
from database_stage3_topics import get_db3_connection, update_story_characters

def query_gemini_cloud(prompt_text: str) -> str:
    with open("config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)
    api_host = "https://" + "generativelanguage." + "googleapis.com" + "/v1beta/models"
    endpoint = f"{api_host}/{cfg['model']}:generateContent?key={cfg['gemini_api_key']}"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt_text}]}]
    }).encode("utf-8")

    for attempt in range(3):
        try:
            req = urllib.request.Request(endpoint, data=payload, headers={"Content-Type": "application/json"})
            resp_data = json.loads(urllib.request.urlopen(req, timeout=180).read())
            candidates = resp_data.get("candidates", [])
            if not candidates or "content" not in candidates[0]:
                raise ValueError(f"تم حجب الرد أو فرغ: {resp_data}")
            return candidates[0]["content"]["parts"][0]["text"].strip()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < 2:
                time.sleep(8)
                continue
            err = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"HTTP {e.code}: {err[:200]}")
    return ""

class CinematicPersonaAgent:
    def __init__(self):
        self.tone_mapping = {
            "وثائقي غامض": "Dramatically Deep & Whispering (عميق، غامض وجهير)",
            "إثارة علمية": "Energetic, Fast-Paced & Intense (سريع، حماسي وقوي الإيقاع)",
            "تحقيق درامي واقعي": "Serious, Authoritative & Grounded (جاد، سلطوي وواقعي الثبات)",
            "تشويقي محايد": "Suspenseful, Moderate & Captivating (تشويقي، معتدل وجاذب للانتباه)",
        }

    def analyze_and_lock_persona(self, engineered_title: str, psychological_style: str = "") -> dict:
        """تحديد صوت الراوي ونبرته بالعربية"""
        clean_title = engineered_title.lower()
        clean_style = psychological_style.strip()

        selected_tone = self.tone_mapping.get(
            clean_style, "Suspenseful, Moderate & Captivating (تشويقي، معتدل)"
        )

        if any(word in clean_title for word in ["محرك", "سيارات", "بطاريات", "ليثيوم", "تكنولوجيا", "صناعة", "المستقبل"]):
            locked_gender = "ذكر (Male)"
        elif any(word in clean_title for word in ["مناعة", "خلايا", "علاج", "بذور", "صحة", "أطفال", "الكركم", "الكبد"]):
            locked_gender = "أنثى (Female)"
        else:
            locked_gender = "ذكر (Male)"

        return {
            "voice_gender": locked_gender,
            "voice_tone": selected_tone,
        }

    def review_and_fix_coherence(self, model_name: str, story_text: str) -> tuple[bool, str, str]:
        """فحص تناسق القصة وتوافق الأسماء مع الجنس (ذكر/أنثى) وطلب التعديل"""
        eval_prompt = (
            "أنت ناقد درامي ومدقق شخصيات عربي. افحص القصة التالية بدقة:\n"
            "1. هل هناك تناقض بين جنس الشخصية واسمها؟ (مثلاً: رجل يحمل اسم أنثى مثل فاطمة أو ليلى، أو امرأة تحمل اسم رجل مثل أحمد).\n"
            "2. هل هناك عبارات ركيكة في وصف الشخصيات (مثل 'رجل عمري' بدلاً من 'رجل مسن') أو تفكك في الأحداث؟\n"
            "إذا كانت الأسماء والأجناس والأحداث متوافقة تماماً، اكتب في السطر الأول: VALID\n"
            "أما إذا وجدت أي تناقض في الأسماء أو الجنس أو الحبكة، اكتب: FIX: [اذكر الخطأ باختصار]\n\n"
            f"القصة:\n{story_text}"
        )

        verdict = query_gemini_cloud(eval_prompt)
        if not verdict or verdict.upper().startswith("VALID"):
            return False, story_text, "الشخصيات والأسماء والحبكة متناسقة تماماً."

        reason = verdict.replace("FIX:", "").strip() if "FIX:" in verdict else "تناقض في أسماء أو جنس الشخصيات"

        fix_prompt = (
            f"أعد كتابة القصة التالية لإصلاح هذا الخطأ: ({reason}).\n"
            "تأكد تماماً من أن كل رجل يحمل اسم ذكر مناسب، وكل امرأة تحمل اسم أنثى مناسب، واستخدم وصفاً عربياً صحيحاً (مثل: رجل مسن، امرأة مسنة).\n"
            "اكتب القصة المصححة كاملة مباشرة دون أي مقدمات:\n\n"
            f"{story_text}"
        )
        improved_story = query_gemini_cloud(fix_prompt)
        if improved_story and len(improved_story.split()) >= 50:
            return True, improved_story, reason

        return False, story_text, "تم الإبقاء على النسخة الأصلية."

    def extract_characters_from_story(self, model_name: str, story_text: str) -> str:
        """استخراج الشخصيات الفعلية من القصة العربية فقط دون اختراع شخصيات"""
        prompt = (
            "اقرأ القصة التالية واستخرج فقط الشخصيات الحقيقية التي ظهرت فيها. لا تخترع شخصيات غير موجودة.\n"
            "لكل شخصية ظهرت في القصة، اكتب سطراً واحداً فقط بهذا الشكل:\n"
            "- [وصف الشخصية من القصة] : [رجل / امرأة / شاب / فتاة / طفل / طفلة / مسن / مسنة]\n\n"
            f"القصة:\n{story_text}\n\n"
            "الشخصيات الموجودة في القصة فقط:"
        )
        raw_output = query_gemini_cloud(prompt)
        raw_lines = raw_output.splitlines()
        clean_lines = []
        for line in raw_lines:
            line = line.strip()
            if line and line not in clean_lines and len(clean_lines) < 6:
                clean_lines.append(line)
        return "\n".join(clean_lines) if clean_lines else "- الراوي فقط"

    def process_latest_arabic_story(self, model_name: str, focus_style: str = "") -> tuple[str, str, bool]:
        """مراجعة الحبكة وتعديل القصة عند الحاجة، ثم استخراج الشخصيات وحفظها"""
        conn3 = get_db3_connection()
        row = conn3.execute(
            'SELECT id, title_text, story_text FROM "عربي" ORDER BY id DESC LIMIT 1'
        ).fetchone()

        if not row:
            conn3.close()
            return "", "", False

        story_id = row["id"]
        current_story = row["story_text"]

        # 1. فحص التناسق والحبكة وطلب التعديل إذا لزم الأمر
        was_modified, final_story, review_msg = self.review_and_fix_coherence(model_name, current_story)
        if was_modified:
            conn3.execute(
                'UPDATE "عربي" SET story_text = ? WHERE id = ?',
                (final_story, story_id)
            )
            conn3.commit()

        conn3.close()

        # 2. تحديد الراوي واستخراج الشخصيات من النسخة المعتمدة النهائية
        persona = self.analyze_and_lock_persona(row["title_text"], focus_style)
        characters_list = self.extract_characters_from_story(model_name, final_story)

        full_report = (
            f"الراوي: {persona['voice_gender']} | النبرة: {persona['voice_tone']}\n"
            f"--- الشخصيات ---\n{characters_list}"
        )

        update_story_characters("عربي", story_id, full_report)
        return full_report, review_msg, was_modified


if __name__ == "__main__":
    agent = CinematicPersonaAgent()
    report, msg, modified = agent.process_latest_arabic_story("gemini-4-hydrogen")
    print(f"Modified: {modified} | Note: {msg}\n{report}")
