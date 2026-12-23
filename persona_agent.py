# persona_agent.py
import json
import urllib.request
from database_stage3_topics import get_db3_connection, update_story_characters

OLLAMA_URL = "http://127.0.0.1:11434"

class CinematicPersonaAgent:
    def __init__(self):
        self.tone_mapping = {
            "وثائقي غامض": "Dramatically Deep & Whispering (عميق، غامض وجهير)",
            "إثارة علمية": "Energetic, Fast-Paced & Intense (سريع، حماسي وقوي الإيقاع)",
            "تحقيق درامي واقعي": "Serious, Authoritative & Grounded (جاد، سلطوي وواقعي الثبات)",
            "تشويقي محايد": "Suspenseful, Moderate & Captivating (تشويقي، معتدل وجاذب للانتباه)"
        }

    def _call_ollama(self, model_name: str, prompt: str, temp: float = 0.2, max_tokens: int = 1100) -> str:
        payload = json.dumps({
            "model": model_name,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {
                "temperature": temp,
                "repeat_penalty": 1.15,
                "num_predict": max_tokens
            }
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=150) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                return result.get("message", {}).get("content", "").strip()
        except Exception:
            return ""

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
            "voice_tone": selected_tone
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

        verdict = self._call_ollama(model_name, eval_prompt, temp=0.1, max_tokens=150)
        if not verdict or verdict.upper().startswith("VALID"):
            return False, story_text, "الشخصيات والأسماء والحبكة متناسقة تماماً."

        reason = verdict.replace("FIX:", "").strip() if "FIX:" in verdict else "تناقض في أسماء أو جنس الشخصيات"

        fix_prompt = (
            f"أعد كتابة القصة التالية لإصلاح هذا الخطأ: ({reason}).\n"
            "تأكد تماماً من أن كل رجل يحمل اسم ذكر مناسب، وكل امرأة تحمل اسم أنثى مناسب، واستخدم وصفاً عربياً صحيحاً (مثل: رجل مسن، امرأة مسنة).\n"
            "اكتب القصة المصححة كاملة مباشرة دون أي مقدمات:\n\n"
            f"{story_text}"
        )
        improved_story = self._call_ollama(model_name, fix_prompt, temp=0.4, max_tokens=650)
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
        raw_output = self._call_ollama(model_name, prompt, temp=0.1, max_tokens=250)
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
    report, msg, modified = agent.process_latest_arabic_story("qwen2.5:0.5b")
    print(f"Modified: {modified} | Note: {msg}\n{report}")
