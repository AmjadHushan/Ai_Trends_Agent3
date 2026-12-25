# writer_bot.py
import time
import json
from datetime import datetime

from database_stage1 import get_connection
from database_stage2_txt import get_db2_connection
from database_stage3_topics import save_story_to_room
from persona_agent import CinematicPersonaAgent, query_gemini_cloud


def send_bot_chat(message: str):
    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO chat_messages (sender, message, timestamp) VALUES (?, ?, ?)",
        ("bot", message, now)
    )
    conn.commit()
    conn.close()


def update_progress(percentage: int, status_text: str):
    conn = get_connection()
    conn.execute(
        "UPDATE system_progress SET percentage = ?, status_text = ? WHERE id = 1",
        (percentage, status_text)
    )
    conn.commit()
    conn.close()


def get_model_from_config() -> str:
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            data = json.loads(f.read().strip())
            return data.get("model") or "gemini-4-hydrogen"
    except Exception:
        return "gemini-4-hydrogen"


def get_row_metadata(row_num: int) -> tuple[str, int | None, int | None]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT cell_id, value FROM table_cells WHERE cell_id IN (?, ?, ?)",
        (f"b{row_num}", f"c{row_num}", f"d{row_num}")
    ).fetchall()
    conn.close()

    cells = {r["cell_id"]: r["value"].strip() for r in rows}
    focus_b = cells.get(f"b{row_num}", "")
    raw_c = cells.get(f"c{row_num}", "")
    raw_d = cells.get(f"d{row_num}", "")

    count_c = int(raw_c) if raw_c.isdigit() and int(raw_c) > 0 else None
    duration_d = int(raw_d) if raw_d.isdigit() and int(raw_d) > 0 else None
    return focus_b, count_c, duration_d


def generate_arabic_story(topic: str, title: str, focus_b: str, count_c: int | None, duration_d: int | None) -> str:
    words_goal = (duration_d or 5) * 130
    prompt = (
        f"أنت مخرج وكاتب سيناريو مسلسل درامي واقعي (Realistic Cinema). اكتب سيناريو حلقة كاملة ({words_goal} كلمة تقريباً) حول '{title}' ({topic} - {focus_b}).\n"
        "قواعد صارمة لا تقبل الاستثناء:\n"
        "1. في بداية النص، عرّف أبطال الحلقة بملامح الوجه الواقعية الثابتة وعمرهم:\n"
        "   [شخصية: الاسم | الجنس والعمر | وصف واقعي للوجه والشعر والعينين بالإنجليزية]\n"
        "2. حدد المكان والحالة الجوية المستمرة بوسم [بيئة] كلما تغير المكان (ويبقى مستمراً في الخلفية حتى يظهر وسم بيئة جديد):\n"
        "   [بيئة: وصف المكان والطقس وملابس الشخصيات بالإنجليزية مثل: heavy rain on a dark city street at night, wearing wet coats]\n"
        "3. اكتب المؤثرات الصوتية في أماكنها الدقيقة:\n"
        "   [مؤثر_صوتي: اسم المؤثر بالإنجليزية مثل: thunder rain أو heavy wooden door closing]\n"
        "4. اكتب الحوار والتعليق الصوتي (ممنوع وصف الأفعال البصرية في الكلام):\n"
        "   [راوي]: تعليق صوتي قصير ومؤثر.\n"
        "   [اسم_الشخصية]: الحوار المنطوق فقط.\n"
        "ابدأ السيناريو مباشرة بالتنسيق المحدد:"
    )
    return query_gemini_cloud(prompt).replace("**", "").replace("##", "").strip()



def run_writer():
    conn2 = get_db2_connection()
    row = conn2.execute('SELECT * FROM "عربي" ORDER BY id DESC LIMIT 1').fetchone()
    conn2.close()

    if not row:
        send_bot_chat("⚠️ لا يوجد عنوان عربي في قاعدة البيانات الثانية.")
        return

    row_num = row["row_number"]
    topic = row["topic"]
    title = row["title_text"]

    focus_b, count_c, duration_d = get_row_metadata(row_num)
    model_name = get_model_from_config()

    if count_c and duration_d:
        mode_info = f"{count_c} حلقات × {duration_d} دقائق"
    else:
        mode_info = "قصة سردية حرة"

    send_bot_chat(f"✍️ استيقظ وكيل الكاتب العربي (الصف #{row_num} | {mode_info})...")
    update_progress(20, f"📝 جاري كتابة القصة العربية: {title}...")

    story_text = generate_arabic_story(topic, title, focus_b, count_c, duration_d)
    if not story_text:
        return

    actual_words = len(story_text.split())
    save_story_to_room(
        "عربي", row_num, topic, title, count_c or 0, duration_d or 0, actual_words, story_text
    )
    send_bot_chat(f"✅ تم حفظ القصة العربية ({actual_words} كلمة) في قاعدة البيانات الثالثة.")

    update_progress(75, "🎭 وكيل الشخصيات: فحص الحبكة واستخراج الشخصيات...")
    send_bot_chat("🎭 استيقظ وكيل الشخصيات لمراجعة تناسق الحبكة واستخراج الشخصيات...")

    persona_agent = CinematicPersonaAgent()
    characters_report, review_msg, was_modified = persona_agent.process_latest_arabic_story(model_name, focus_b)

    if was_modified:
        send_bot_chat(f"🎬 طلب وكيل الشخصيات تعديل القصة لعدم التناسق ({review_msg}) وتم تحسين الحبكة بنجاح!")
    else:
        send_bot_chat(f"👌 أكد وكيل الشخصيات أن الحبكة متماسكة: {review_msg}")

    send_bot_chat(f"🎭 بطاقة الشخصيات المعتمدة:\n{characters_report}")

    import subprocess
    update_progress(85, "🎭 جاري إيقاظ وكيل الأفاتارات وسلسلة الإنتاج...")
    subprocess.Popen(["python3", "agent_1_avatars.py"])

    update_progress(100, "✅ اكتملت القصة العربية والشخصيات في قاعدة البيانات الثالثة")
    send_bot_chat("💤 أنهى النظام الدورة العربية بالكامل بنجاح.")


if __name__ == "__main__":
    run_writer()

