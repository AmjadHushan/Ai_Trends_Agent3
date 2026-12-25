# agent_1_avatars.py
import os
import re
import json
import random
import urllib.request
import urllib.parse
import subprocess
from datetime import datetime
from database_stage1 import get_connection
from database_stage3_topics import get_db3_connection
from database_stage4_avatars import get_avatars_connection, save_character_avatar, init_avatars_db

VOICE_MAP = {
    "راوي": "ar-EG-ShakirNeural",
    "رجل": "ar-JO-TaimNeural",
    "شاب": "ar-SA-HamedNeural",
    "مسن": "ar-EG-ShakirNeural",
    "امرأة": "ar-EG-SalmaNeural",
    "فتاة": "ar-SA-ZariyahNeural",
    "مسنة": "ar-SY-AmanyNeural",
    "طفل": "ar-AE-HamdanNeural",
    "طفلة": "ar-AE-FatimaNeural",
}

def send_bot_chat(msg: str):
    conn = get_connection()
    conn.execute(
        "INSERT INTO chat_messages (sender, message, timestamp) VALUES (?, ?, ?)",
        ("bot", msg, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()

def download_avatar_portrait(face_en: str, gage: str, out_jpg: str) -> bool:
    is_female = any(w in gage for w in ["امرأة", "فتاة", "مسنة", "طفلة"])
    gender_en = "young woman" if is_female else "young man"
    style_prompt = (
        f"3D animated character portrait of {face_en or gender_en}, "
        "Pixar and Disney 3D animation style, expressive eyes, soft cinematic studio lighting, "
        "warm background, ultra detailed, 8k render"
    )
    encoded_prompt = urllib.parse.quote(style_prompt)
    img_host = "https://" + "image.pollinations.ai"
    url = f"{img_host}/prompt/{encoded_prompt}?width=1280&height=720&model=flux&nologo=true"

    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as r, open(out_jpg, "wb") as f:
            f.write(r.read())
        return os.path.exists(out_jpg) and os.path.getsize(out_jpg) > 10000
    except Exception as e:
        print(f"Avatar generation error: {e}")
        return False


def run_avatar_agent():
    conn3 = get_db3_connection()
    row = conn3.execute('SELECT id, story_text FROM "عربي" ORDER BY id DESC LIMIT 1').fetchone()
    conn3.close()
    if not row:
        return

    sid, text = row["id"], row["story_text"]
    send_bot_chat(f"🎭 [الوكيل 1 - الأفاتارات]: جاري توليد وتثبيت صور وملامح الشخصيات للحلقة #{sid}...")

    av_dir = os.path.join("media_output", f"story_{sid}", "avatars")
    os.makedirs(av_dir, exist_ok=True)

    init_avatars_db()
    conn_av = get_avatars_connection()
    conn_av.execute("DELETE FROM character_avatars WHERE story_id = ?", (sid,))
    conn_av.commit()
    conn_av.close()

    count = 0
    for m in re.finditer(r"\[شخصية:\s*([^|\]]+)\|\s*([^|\]]+)\|\s*([^\]]+)\]", text):
        count += 1
        name, gage, face_en = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        seed = random.randint(1000, 9999)
        vid = next((v for k, v in VOICE_MAP.items() if k in gage), "ar-JO-TaimNeural")
        locked_identity = f"{face_en}, {gage}, photorealistic cinematic film still, consistent face, seed:{seed}"

        img_path = os.path.join(av_dir, f"avatar_{count:02d}_{name}.jpg")
        ok = download_avatar_portrait(face_en, gage, img_path)
        save_character_avatar(sid, name, gage, locked_identity, img_path if ok else "", vid, "generated" if ok else "failed")

    send_bot_chat(f"✅ [الوكيل 1]: تم توليد وتثبيت {count} أفاتار بنجاح. جاري تشغيل وكيل الصوتيات...")
    subprocess.run(["python3", "agent_2_voices.py"], check=False)

if __name__ == "__main__":
    run_avatar_agent()

