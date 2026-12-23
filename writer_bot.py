# writer_bot.py
import time
import json
import subprocess
import urllib.request
from datetime import datetime

from database_stage1 import get_connection
from database_stage2_txt import get_db2_connection
from check_eu_law import check_legal_compliance
from check_stutter import check_text_integrity
from check_arabic_grammar import proofread_story_with_ollama
from database_stage3_topics import get_db3_connection, save_story_to_room
from persona_agent import CinematicPersonaAgent


OLLAMA_URL = "http://127.0.0.1:11434"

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
            return data.get("model") or data.get("ollama_model") or "qwen2.5:0.5b"
    except Exception:
        return "qwen2.5:0.5b"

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

def flush_ollama_memory(model_name: str):
    payload = json.dumps({
        "model": model_name,
        "messages": [],
        "keep_alive": 0
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except Exception:
        pass

def generate_arabic_story(model_name: str, topic: str, title: str,
                          focus_b: str, count_c: int | None, duration_d: int | None) -> str:
    focus_note = f"\n- التركيز الأساسي للقصة: {focus_b}" if focus_b else ""

    pacing_note = ""
    if count_c and duration_d:
        total_mins = count_c * duration_d
        pacing_note = f"\n- الإيقاع الدرامي: اجعل الأحداث متصاعدة لتناسب {count_c} حلقات (بإجمالي {total_mins} دقائق)."
    elif count_c:
        pacing_note = f"\n- الإيقاع الدرامي: ابنِ الأحداث بتصاعد درامي يناسب {count_c} حلقات."

    system_msg = (
        "أنت قاص وروائي عربي محترف. اكتب قصة عربية مشوقة، واضحة المعنى، وسلسة الأسلوب.\n"
        "شروط السرد الصارمة:\n"
        "1. اكتب القصة كفقرات سردية متصلة فقط من البداية حتى النهاية.\n"
        "2. يُمنع منعاً باتاً كتابة عناوين فرعية أو نقاط أو رموز نجمية (**) داخل القصة.\n"
        "3. اجعل الأحداث منطقية ومرتبطة ببعضها: بداية تجذب القارئ، مشكلة أو صراع واضح، ذروة مشوقة، ونهاية سعيدة أو مقنعة.\n"
        "4. اذكر بوضوح جنس وعمر كل شخصية تظهر في القصة (رجل، امرأة، فتاة، شاب، طفل، مسن)."
    )
    user_msg = (
        f"اكتب قصة عربية متكاملة وممتعة:\n"
        f"- العنوان: {title}\n"
        f"- الموضوع: {topic}"
        f"{focus_note}"
        f"{pacing_note}\n\n"
        "ابدأ القصة مباشرة:"
    )

    payload = json.dumps({
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg}
        ],
        "stream": False,
        "options": {
            "temperature": 0.65,
            "repeat_penalty": 1.28,
            "top_p": 0.9,
            "num_predict": 650
        }
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            raw_story = result.get("message", {}).get("content", "").strip()
            # تنظيف تلقائي لأي رموز نجمية أو تنسيق ماركداون قد يضيفه النموذج
            clean_story = raw_story.replace("**", "").replace("##", "").replace("###", "").strip()
            return clean_story
    except Exception as e:
        send_bot_chat(f"❌ خطأ في كتابة القصة العربية: {e}")
        return ""

def fix_arabic_story(model_name: str, story_text: str, issue_reason: str) -> str:
    prompt = (
        f"أصلح الخطأ التالي في القصة مع الحفاظ على جمال الحبكة وباقي النص كما هو:\n"
        f"الخطأ المطلوب إصلاحه: ({issue_reason})\n"
        f"أعد كتابة القصة كاملة بعد الإصلاح، بدون أي مقدمات أو تعليقات:\n\n"
        f"{story_text}"
    )

    payload = json.dumps({
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.4, "num_predict": 1500},
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result.get("message", {}).get("content", "").strip()
    except Exception:
        return ""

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

    story_text = generate_arabic_story(
        model_name, topic, title, focus_b, count_c, duration_d
    )

    if not story_text:
        return
        update_progress(40, "📖 المدقق اللغوي: جاري تصحيح الإملاء والنحو العربي...")
    story_text = proofread_story_with_ollama(model_name, story_text)

    actual_words = len(story_text.split())
    save_story_to_room(
        "عربي", row_num, topic, title, count_c or 0, duration_d or 0, actual_words, story_text
    )
    send_bot_chat(f"✅ تم حفظ القصة العربية الأولية ({actual_words} كلمة).")
    flush_ollama_memory(model_name)
    time.sleep(3)

    update_progress(55, "🔍 فحص التلعثم والقانون الأوروبي...")
    conn3 = get_db3_connection()
    saved_row = conn3.execute('SELECT id, story_text FROM "عربي" ORDER BY id DESC LIMIT 1').fetchone()
    story_id = saved_row["id"]
    current_story = saved_row["story_text"]
    updated = False

    stutter_ok, stutter_msg = check_text_integrity(current_story, "ar")
    if not stutter_ok:
        send_bot_chat(f"🛠️ تعديل تلعثم في القصة: {stutter_msg}...")
        fixed = fix_arabic_story(model_name, current_story, stutter_msg)
        flush_ollama_memory(model_name)
        if fixed:
            current_story = fixed
            updated = True

    law_ok, law_msg = check_legal_compliance(current_story, "ar", topic)
    if not law_ok:
        send_bot_chat(f"⚖️ تعديل مخالفة قانونية في القصة: {law_msg}...")
        fixed = fix_arabic_story(model_name, current_story, law_msg)
        flush_ollama_memory(model_name)
        if fixed:
            current_story = fixed
            updated = True

    if updated:
        conn3.execute('UPDATE "عربي" SET story_text = ? WHERE id = ?', (current_story, story_id))
        conn3.commit()
        send_bot_chat("✅ تم حفظ النسخة المعدلة لغوياً وقانونياً.")
    conn3.close()

    update_progress(80, "🎭 وكيل الشخصيات: فحص الحبكة واستخراج الشخصيات...")
    send_bot_chat("🎭 استيقظ وكيل الشخصيات لمراجعة تناسق الحبكة واستخراج الشخصيات...")
    persona_agent = CinematicPersonaAgent()
    characters_report, review_msg, was_modified = persona_agent.process_latest_arabic_story(model_name, focus_b)
    flush_ollama_memory(model_name)

    if was_modified:
        send_bot_chat(f"🎬 طلب وكيل الشخصيات تعديل القصة لعدم التناسق ({review_msg}) وتم تحسين الحبكة بنجاح!")
    else:
        send_bot_chat(f"👌 أكد وكيل الشخصيات أن الحبكة متماسكة: {review_msg}")

    send_bot_chat(f"🎭 بطاقة الشخصيات المعتمدة:\n{characters_report}")

    try:
        subprocess.run(["pkill", "-f", "ollama"], check=False)
    except Exception:
        pass

    update_progress(100, "✅ اكتملت القصة العربية والشخصيات في قاعدة البيانات الثالثة وأُطفئ Ollama")
    send_bot_chat("💤 أنهى النظام الدورة العربية بالكامل وأطفأ Ollama.")

if __name__ == "__main__":
    run_writer()

