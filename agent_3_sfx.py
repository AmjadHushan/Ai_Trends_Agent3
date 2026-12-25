# agent_3_sfx.py
import os
import re
import json
import urllib.request
import urllib.parse
import subprocess
from datetime import datetime
from database_stage1 import get_connection
from database_stage3_topics import get_db3_connection
from database_stage5_effects import get_db5_connection, add_media_cue, update_cue_asset, init_db5

def send_bot_chat(msg: str):
    conn = get_connection()
    conn.execute(
        "INSERT INTO chat_messages (sender, message, timestamp) VALUES (?, ?, ?)",
        ("bot", msg, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()

def download_sfx(keyword_en: str, out_mp3: str) -> bool:
    with open("config.json", "r", encoding="utf-8") as f:
        pix_key = json.load(f).get("pixabay_api_key", "").strip()
    pix_host = "https://" + "pixabay.com"
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}

    query = urllib.parse.quote(keyword_en or "rain thunder")
    url = f"{pix_host}/api/videos/?key={pix_key}&q={query}&per_page=3"
    try:
        req = urllib.request.Request(url, headers=headers)
        data = json.loads(urllib.request.urlopen(req, timeout=30).read())
        hits = data.get("hits", [])
        if hits:
            mp4_url = (hits[0].get("videos", {}).get("small") or {}).get("url")
            if mp4_url:
                tmp_mp4 = out_mp3 + ".mp4"
                vid_req = urllib.request.Request(mp4_url, headers=headers)
                with urllib.request.urlopen(vid_req, timeout=40) as r, open(tmp_mp4, "wb") as f:
                    f.write(r.read())
                subprocess.run(
                    ["ffmpeg", "-y", "-threads", "2", "-i", tmp_mp4, "-t", "4", "-vn", "-acodec", "libmp3lame", out_mp3],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
                if os.path.exists(tmp_mp4):
                    os.remove(tmp_mp4)
                if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 2000:
                    return True
    except Exception:
        pass
    return False

def run_sfx_agent():
    conn3 = get_db3_connection()
    row = conn3.execute('SELECT id, story_text FROM "عربي" ORDER BY id DESC LIMIT 1').fetchone()
    conn3.close()
    if not row:
        return

    sid, text = row["id"], row["story_text"]
    send_bot_chat(f"🔊 [الوكيل 3 - المؤثرات الصوتية]: جاري جلب المؤثرات الصوتية للحلقة #{sid}...")

    sfx_dir = os.path.join("media_output", f"story_{sid}", "sfx")
    os.makedirs(sfx_dir, exist_ok=True)

    init_db5()
    conn5 = get_db5_connection()
    conn5.execute("DELETE FROM media_cues WHERE story_id = ? AND cue_type = 'SFX'", (sid,))
    conn5.commit()
    conn5.close()

    timeline_order = 0
    sfx_count = 0
    for line in text.splitlines():
        line = line.strip()
        if re.match(r"^\[([^\]:]+)\]:\s*(.+)$", line) and not line.startswith(("[شخصية:", "[بيئة:", "[مؤثر_صوتي:")):
            timeline_order += 1
        m_sfx = re.match(r"^\[مؤثر_صوتي:\s*([^\]]+)\]", line)
        if m_sfx:
            sfx_count += 1
            kw_en = m_sfx.group(1).strip()
            out_sfx = os.path.join(sfx_dir, f"sfx_{sfx_count:03d}.mp3")
            ok = download_sfx(kw_en, out_sfx)
            add_media_cue(sid, max(1, timeline_order), "SFX", kw_en, kw_en)
            conn5 = get_db5_connection()
            last_id = conn5.execute("SELECT id FROM media_cues ORDER BY id DESC LIMIT 1").fetchone()["id"]
            conn5.close()
            update_cue_asset(last_id, out_sfx if ok else "", "downloaded" if ok else "failed")

    send_bot_chat(f"✅ [الوكيل 3]: اكتمل تجهيز {sfx_count} مؤثر صوتي. جاري إيقاظ وكيل الخلفية والمشاهد المستمرة...")
    subprocess.run(["python3", "agent_4_scenes.py"], check=False)

if __name__ == "__main__":
    run_sfx_agent()

