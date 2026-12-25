# orchestrator_bot.py (الجزء 1 من 2)
import time
import random
import subprocess
import urllib.request
import json
from datetime import datetime

from database_stage1 import get_connection
from database_stage2_txt import save_final_title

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

def load_cloud_settings() -> dict:
    with open("config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return {
        "url": cfg.get("gemini_url", "https://generativelanguage.googleapis.com").rstrip("/"),
        "key": cfg.get("gemini_api_key", ""),
        "model": cfg.get("model", "gemini-2.5-flash")
    }

def check_cloud_ready() -> bool:
    ready = bool(load_cloud_settings().get("key"))
    set_lamp_state("q9", ready)
    return ready
def generate_cloud_titles(topic: str, focus: str) -> list[str]:
    cfg = load_cloud_settings()
    prompt = f'اكتب 3 عناوين عربية جذابة ومشوقة حول الموضوع: "{topic}" ({focus}). أجب بصيغة JSON فقط بهذا الشكل: {{"titles": ["العنوان 1", "العنوان 2", "العنوان 3"]}}'
    
    base_url = "https://" + "generativelanguage." + "googleapis.com" + "/v1beta/models"
    endpoint = f"{base_url}/{cfg['model']}:generateContent?key={cfg['key']}"
    req = urllib.request.Request(
        endpoint,
        data=json.dumps({
            "contents": [{"parts": [{"text": prompt}]}]
        }).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    try:
        resp_data = json.loads(urllib.request.urlopen(req, timeout=60).read())
        raw = resp_data["candidates"][0]["content"]["parts"][0]["text"]
        items = json.loads(raw[raw.find("{"):raw.rfind("}")+1]).get("titles", [])
        cleaned = [str(x).strip() for x in items if len(str(x).strip()) > 4][:3]
        return cleaned if cleaned else [f"سر {topic}", f"حقيقة {topic}"]
    except Exception as e:
        send_bot_chat(f"❌ خطأ في الاتصال بـ Gemini: {e}")
        return [f"سر {topic}", f"حقيقة {topic}"]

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

    if not check_cloud_ready():
        send_bot_chat("⚠ مفتاح Ollama Cloud مفقود في config.json")
        return
    update_progress(55, "جاري توليد العناوين من السحابة...")
    checked_titles = generate_cloud_titles(chosen_topic, chosen_focus)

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

