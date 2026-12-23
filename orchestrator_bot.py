# orchestrator_bot.py (الجزء 1 من 2)
import time
import random
import subprocess
import shutil
import urllib.request
import json
from datetime import datetime

from database_stage1 import get_connection
from database_stage2_txt import save_final_title
from check_stutter import check_text_integrity
from check_eu_law import check_legal_compliance
from database_filters import get_rules_column
from check_narrative import clean_db_words
from check_arabic_grammar import auto_clean_arabic_spelling, check_arabic_title_quality


OLLAMA_URL = "http://127.0.0.1:11434"

# --- 1. دوال الشات وشريط التقدم واللمبات والمؤقت ---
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

def set_lamp_state(q_id: str, is_on: bool):
    conn = get_connection()
    state = "ON" if is_on else "OFF"
    conn.execute(
        "INSERT INTO ui_buttons (btn_id, state, extra_value) VALUES (?, ?, '') "
        "ON CONFLICT(btn_id) DO UPDATE SET state = excluded.state",
        (q_id, state)
    )
    conn.commit()
    conn.close()

def get_last_chat_id() -> int:
    conn = get_connection()
    row = conn.execute("SELECT MAX(id) as max_id FROM chat_messages").fetchone()
    conn.close()
    return row["max_id"] if row and row["max_id"] else 0

def get_wait_minutes() -> int:
    conn = get_connection()
    row = conn.execute("SELECT state FROM ui_buttons WHERE btn_id = 'q5'").fetchone()
    conn.close()
    if row and str(row["state"]).isdigit():
        return max(0, int(row["state"]))
    return 5

def wait_for_user_reply(after_id: int, timeout_minutes: float) -> tuple[str | None, int]:
    deadline = time.time() + (timeout_minutes * 60)
    current_id = after_id
    while time.time() < deadline:
        conn = get_connection()
        row = conn.execute(
            "SELECT id, message FROM chat_messages WHERE id > ? AND sender = 'user' ORDER BY id ASC LIMIT 1",
            (current_id,)
        ).fetchone()
        conn.close()
        if row:
            current_id = row["id"]
            msg = row["message"].strip()
            if msg.lower() == "start":
                return "__RESTART__", current_id
            return msg, current_id
        time.sleep(1)
    return None, current_id

def parse_choice_or_edit(reply: str, items: list[str]) -> tuple[int, str] | None:
    if ":" in reply:
        num_part, custom_text = reply.split(":", 1)
        num_part, custom_text = num_part.strip(), custom_text.strip()
        if num_part.isdigit():
            idx = int(num_part) - 1
            if 0 <= idx < len(items) and custom_text:
                return idx, custom_text

    if reply.isdigit():
        idx = int(reply) - 1
        if 0 <= idx < len(items):
            return idx, items[idx]

    return None

# --- 2. قراءة المواضيع وتشغيل Ollama ---
def get_table_topics() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT cell_id, value FROM table_cells WHERE cell_id LIKE 'a%' OR cell_id LIKE 'b%' OR cell_id LIKE 'd%'"
    ).fetchall()
    conn.close()
    cells = {r["cell_id"]: r["value"].strip() for r in rows}

    topics = []
    for r in range(1, 9):
        val_a = cells.get(f"a{r}", "")
        if val_a:
            topics.append({
                "row": r,
                "topic": val_a,
                "focus": cells.get(f"b{r}", ""),
                "extra_d": cells.get(f"d{r}", "")
            })
    return topics

def get_model_from_config() -> str | None:
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            data = json.loads(f.read().strip())
            return data.get("model") or data.get("ollama_model")
    except Exception:
        return None

def ensure_ollama_ready() -> bool:
    def is_up():
        try:
            urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=2)
            return True
        except Exception:
            return False

    if not is_up():
        ollama_path = shutil.which("ollama") or "/usr/local/bin/ollama"
        try:
            subprocess.Popen(
                [ollama_path, "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )
        except Exception as e:
            send_bot_chat(f"⚠️ تعذر العثور على برنامج Ollama: {e}")
            set_lamp_state("q9", False)
            return False

        for _ in range(15):
            if is_up():
                time.sleep(3)
                set_lamp_state("q9", True)
                return True
            time.sleep(1)
        set_lamp_state("q9", False)
        return False

    set_lamp_state("q9", True)
    return True

def request_arabic_titles(model_name: str, topic: str, col_b: str, custom_instruction: str = "") -> list[str]:
    system_msg = (
        "أنت كاتب محتوى محترف. أجب بصيغة JSON فقط بهذا الشكل:\n"
        '{"titles": ["العنوان الأول", "العنوان الثاني"]}'
    )
    if custom_instruction:
        user_msg = f"الموضوع: {topic}\nالتعليمات: {custom_instruction}\nاكتب عنوانين بصيغة JSON فقط:"
    else:
        focus_line = f"\nوركز في العناوين على هذه النقاط: {col_b}" if col_b else ""
        user_msg = f"اكتب لي اثنين من العناوين الجذابة والمشوقة عن هذا الموضوع: {topic}{focus_line}"

    payload = json.dumps({
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg}
        ],
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0.6,
            "repeat_penalty": 1.2,
            "num_predict": 120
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
            raw_content = result.get("message", {}).get("content", "{}")
            parsed_json = json.loads(raw_content)
            titles = parsed_json.get("titles", [])

            cleaned = []
            for t in titles:
                val = str(t).replace("{", "").replace("}", "").replace("'", "").replace('"', "").strip()
                if val and len(val) > 5 and val != topic:
                    cleaned.append(val)

            return cleaned[:2] if len(cleaned) >= 2 else (cleaned + [f"سر {topic}", f"حقيقة {topic}"])[:2]
    except Exception as e:
        send_bot_chat(f"❌ خطأ في الاتصال بـ Ollama: {e}")
        return [f"سر {topic}", f"حقيقة {topic}"]

def evaluate_arabic_titles(titles: list[str], col_a: str) -> list[str]:
    valid_list = []
    for t in titles:
        clean_t = auto_clean_arabic_spelling(t)
        ok_grammar, _ = check_arabic_title_quality(clean_t)
        if not ok_grammar:
            continue
        ok_stutter, _ = check_text_integrity(clean_t, "ar")
        if not ok_stutter:
            continue
        ok_law, _ = check_legal_compliance(clean_t, "ar", col_a)
        if not ok_law:
            continue
        valid_list.append(clean_t)
    return valid_list

def filter_and_refine_titles(model_name: str, raw_titles: list[str], col_a: str, col_b: str) -> list[str]:
    valid_titles = evaluate_arabic_titles(raw_titles, col_a)
    final_list = list(valid_titles) if valid_titles else list(raw_titles)

    pref_words = clean_db_words(get_rules_column("ar", "preferred"))[:3]
    keyword = pref_words if pref_words else "أسرار"

    prompt = f"اكتب عنواناً واحداً جذاباً (4 كلمات فقط) عن ({col_a}) يبدأ بكلمة ({keyword})."
    refined_raw = request_arabic_titles(model_name, col_a, col_b, prompt)
    valid_refined = evaluate_arabic_titles(refined_raw, col_a)

    bad_placeholders = ["العنوان الأول", "العنوان الثاني", "القصة الأولى", f"سر {col_a}", f"حقيقة {col_a}"]
    pro_title = ""

    if valid_refined:
        candidate = valid_refined[0].split("|")[0].strip()
        if candidate and candidate not in bad_placeholders and candidate not in final_list:
            pro_title = candidate

    # خطة بديلة ذكية وجذابة إذا أعاد النموذج نصاً عاماً مثل "العنوان الأول"
    if not pro_title:
        clean_topic = auto_clean_arabic_spelling(col_a)
        pro_title = f"{keyword} {clean_topic} التي لم تُروَ من قبل"

    if pro_title not in final_list:
        final_list.append(pro_title)

    return final_list

# --- 4. دورة التشغيل الرئيسية للأوركسترا ---
def run_stage2_cycle():
    update_progress(5, "جاري قراءة المواضيع من الجدول...")
    topics = get_table_topics()
    if not topics:
        update_progress(0, "الجدول فارغ...")
        send_bot_chat("الجدول فارغ في العمود a، يرجى إدخال مواضيع أولاً.")
        return

    msg_lines = ["اختر موضوعاً منهم (أرسل الرقم، أو الرقم متبوعاً بـ : للتعديل):"]
    for i, item in enumerate(topics, start=1):
        msg_lines.append(f"{i}. {item['topic']}")
    send_bot_chat("\n".join(msg_lines))

    update_progress(20, "في انتظار اختيار الموضوع...")
    last_id = get_last_chat_id()
    wait_mins = get_wait_minutes()
    topic_texts = [t["topic"] for t in topics]

    chosen_result = None
    deadline = time.time() + (wait_mins * 60)
    while time.time() < deadline:
        remaining_mins = max(0.05, (deadline - time.time()) / 60.0)
        reply1, last_id = wait_for_user_reply(last_id, remaining_mins)
        if reply1 == "__RESTART__":
            return "RESTART"
        if not reply1:
            break
        chosen_result = parse_choice_or_edit(reply1, topic_texts)
        if chosen_result:
            break
        send_bot_chat("⚠️ يرجى إرسال رقم صحيح من القائمة (مثل 1) أو الرقم متبوعاً بنقطتين للتعديل (مثل 1: النص الجديد).")

    if chosen_result:
        chosen_idx, chosen_topic = chosen_result
    else:
        chosen_idx = random.randint(0, len(topics) - 1)
        chosen_topic = topics[chosen_idx]["topic"]
        send_bot_chat(f"⏰ انتهى وقت الانتظار، تم اختيار الموضوع تلقائياً: {chosen_idx + 1}. {chosen_topic}")

    chosen_row = topics[chosen_idx]["row"]
    chosen_focus = topics[chosen_idx]["focus"]

    model_name = get_model_from_config()
    if not model_name:
        update_progress(0, "بانتظار ضبط نموذج Ollama في config.json...")
        send_bot_chat("⚠️ ملف config.json فارغ أو لا يحتوي على اسم نموذج Ollama.")
        return

    update_progress(40, "جاري إقلاع خدمة Ollama...")
    send_bot_chat(f"🚀 جاري تشغيل Ollama للموضوع ({chosen_topic}) باستخدام النموذج ({model_name})...")
    if not ensure_ollama_ready():
        update_progress(0, "فشل تشغيل Ollama...")
        send_bot_chat("❌ تعذر إقلاع خدمة Ollama.")
        return

    update_progress(55, "جاري توليد العناوين العربية...")
    raw_titles = request_arabic_titles(model_name, chosen_topic, chosen_focus)

    update_progress(70, "جاري فحص العناوين وتقييم الجودة...")
    checked_titles = filter_and_refine_titles(model_name, raw_titles, chosen_topic, chosen_focus)

    update_progress(85, "في انتظار اختيار العنوان النهائي...")
    title_lines = ["اختر أحد العناوين التالية (أرسل الرقم، أو الرقم متبوعاً بـ : للتعديل):"]
    for i, t in enumerate(checked_titles, start=1):
        title_lines.append(f"{i}. {t}")
    send_bot_chat("\n".join(title_lines))

    last_id = get_last_chat_id()
    wait_mins = get_wait_minutes()
    title_result = None
    deadline = time.time() + (wait_mins * 60)
    while time.time() < deadline:
        remaining_mins = max(0.05, (deadline - time.time()) / 60.0)
        reply2, last_id = wait_for_user_reply(last_id, remaining_mins)
        if reply2 == "__RESTART__":
            return "RESTART"
        if not reply2:
            break
        title_result = parse_choice_or_edit(reply2, checked_titles)
        if title_result:
            break
        send_bot_chat("⚠️ يرجى إرسال رقم صحيح أو الرقم متبوعاً بنقطتين للتعديل.")

    if title_result:
        _, final_title = title_result
    else:
        final_title = checked_titles[0]
        send_bot_chat(f"⏰ انتهى وقت الانتظار، تم اعتماد العنوان الأفضل تلقائياً: {final_title}")

    save_final_title(chosen_row, chosen_topic, chosen_focus, final_title)
    update_progress(100, "تم حفظ العنوان النهائي بنجاح ✅")
    send_bot_chat(f"✅ تم حفظ العنوان النهائي بنجاح في قاعدة البيانات الثانية:\n{final_title}")
    subprocess.Popen(["python3", "writer_bot.py"])
    return "DONE"

def main():
    set_lamp_state("q8", True)
    try:
        status = run_stage2_cycle()
        last_id = get_last_chat_id()

        while True:
            if status == "RESTART":
                status = run_stage2_cycle()
                last_id = get_last_chat_id()
                continue

            conn = get_connection()
            row = conn.execute(
                "SELECT id, message FROM chat_messages WHERE id > ? AND sender = 'user' ORDER BY id ASC LIMIT 1",
                (last_id,)
            ).fetchone()
            conn.close()

            if row:
                last_id = row["id"]
                if row["message"].strip().lower() == "start":
                    status = run_stage2_cycle()
                    last_id = get_last_chat_id()

            time.sleep(1)
    finally:
        set_lamp_state("q8", False)

if __name__ == "__main__":
    main()

