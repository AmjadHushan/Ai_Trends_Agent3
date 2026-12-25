# agent_2_voices.py
import os, re, asyncio, subprocess, edge_tts
from datetime import datetime
from mutagen.mp3 import MP3
from database_stage1 import get_connection
from database_stage3_topics import get_db3_connection
from database_stage4_voices import get_db4_connection
from database_stage4_avatars import get_avatars_connection

def send_bot_chat(msg: str):
    conn = get_connection()
    conn.execute("INSERT INTO chat_messages (sender, message, timestamp) VALUES (?, ?, ?)", ("bot", msg, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

async def run_voices_agent():
    conn3 = get_db3_connection()
    row = conn3.execute('SELECT id, story_text FROM "عربي" ORDER BY id DESC LIMIT 1').fetchone()
    conn3.close()
    if not row:
        return

    sid, text = row["id"], row["story_text"]
    send_bot_chat(f"🎙️ [الوكيل 2 - الصوتيات]: جاري استلام الشخصيات وتوليد الحوارات للحلقة #{sid}...")

    conn_av = get_avatars_connection()
    av_rows = conn_av.execute("SELECT character_name, gender_age, edge_voice_id FROM character_avatars WHERE story_id = ?", (sid,)).fetchall()
    conn_av.close()
    char_voices = {r["character_name"]: (r["gender_age"], r["edge_voice_id"]) for r in av_rows}

    au_dir = os.path.join("media_output", f"story_{sid}", "audio")
    os.makedirs(au_dir, exist_ok=True)

    conn4 = get_db4_connection()
    conn4.execute("DELETE FROM voice_segments WHERE story_id = ?", (sid,))
    line_idx = 0

    for line in text.splitlines():
        m = re.match(r"^\[([^\]:]+)\]:\s*(.+)$", line.strip())
        if not m:
            continue
        spk, spoken = m.group(1).strip(), m.group(2).strip()
        if spk.startswith(("شخصية", "بيئة", "مؤثر")):
            continue

        line_idx += 1
        is_nar = ("راوي" in spk or "الراوي" in spk)
        gage, vid = ("راوي", "ar-EG-ShakirNeural") if is_nar else char_voices.get(spk, ("رجل", "ar-JO-TaimNeural"))
        fpath = os.path.join(au_dir, f"line_{line_idx:03d}.mp3")

        rate, pitch = ("-4%", "-3Hz") if is_nar else ("+2%", "+1Hz")
        await edge_tts.Communicate(spoken, vid, rate=rate, pitch=pitch).save(fpath)
        dur = round(MP3(fpath).info.length, 2)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn4.execute("""
            INSERT INTO voice_segments (story_id, line_order, character_name, gender_age, spoken_text, edge_voice_id, audio_file_path, duration_sec, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'completed', ?)
        """, (sid, line_idx, spk, gage, spoken, vid, fpath, dur, now))

    conn4.commit()
    conn4.close()
    send_bot_chat(f"✅ [الوكيل 2]: تم توليد {line_idx} مقطع صوتي في القاعدة 4. جاري إيقاظ وكيل المؤثرات الصوتية...")
    subprocess.Popen(["python3", "agent_3_sfx.py"])

if __name__ == "__main__":
    asyncio.run(run_voices_agent())

