# agent_4_scenes.py
import os
import re
import json
import urllib.request
import urllib.parse
import subprocess
from datetime import datetime
from database_stage1 import get_connection
from database_stage3_topics import get_db3_connection
from database_stage4_avatars import get_avatars_connection
from database_stage4_voices import get_db4_connection
from database_stage5_effects import get_db5_connection, add_media_cue, update_cue_asset, init_db5

def send_bot_chat(msg: str):
    conn = get_connection()
    conn.execute("INSERT INTO chat_messages (sender, message, timestamp) VALUES (?, ?, ?)",
                 ("bot", msg, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

def fetch_realistic_scene(scene_query_en: str, out_mp4: str, duration_sec: float) -> bool:
    with open("config.json", "r", encoding="utf-8") as f:
        pix_key = json.load(f).get("pixabay_api_key", "").strip()
    pix_host = "https://" + "pixabay.com"
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}

    short_q = " ".join(scene_query_en.split()[:4]) or "dramatic cinematic scene"
    for term in [short_q, "rain city night", "cozy home interior", "cinematic drama"]:
        url = f"{pix_host}/api/videos/?key={pix_key}&q={urllib.parse.quote(term)}&per_page=3"
        try:
            req = urllib.request.Request(url, headers=headers)
            data = json.loads(urllib.request.urlopen(req, timeout=30).read())
            hits = data.get("hits", [])
            if hits:
                vids = hits[0].get("videos", {})
                mp4_url = (vids.get("medium") or vids.get("small") or {}).get("url")
                if mp4_url:
                    raw_mp4 = out_mp4 + ".raw.mp4"
                    vid_req = urllib.request.Request(mp4_url, headers=headers)
                    with urllib.request.urlopen(vid_req, timeout=60) as r, open(raw_mp4, "wb") as f:
                        f.write(r.read())
                    subprocess.run([
                        "ffmpeg", "-y", "-threads", "2", "-stream_loop", "-1", "-i", raw_mp4,
                        "-t", str(duration_sec),
                        "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=24",
                        "-an", "-c:v", "libx264", "-preset", "ultrafast", out_mp4
                    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    if os.path.exists(raw_mp4):
                        os.remove(raw_mp4)
                    if os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 5000:
                        return True
        except Exception:
            continue
    return False

def run_scenes_agent():
    conn3 = get_db3_connection()
    row = conn3.execute('SELECT id, story_text FROM "عربي" ORDER BY id DESC LIMIT 1').fetchone()
    conn3.close()
    if not row:
        return

    sid, text = row["id"], row["story_text"]

    conn4 = get_db4_connection()
    voices = conn4.execute("SELECT line_order, character_name, duration_sec FROM voice_segments WHERE story_id = ? ORDER BY line_order ASC", (sid,)).fetchall()
    conn4.close()
    if not voices:
        return

    total_sec = sum(float(v["duration_sec"] or 3.0) for v in voices)
    send_bot_chat(f"🎬 [الوكيل 4 - الخلفية والمشاهد]: إجمالي مدة الصوتيات {round(total_sec, 1)} ثانية. جاري بناء المشاهد المستمرة للحلقة #{sid}...")

    conn_av = get_avatars_connection()
    av_rows = conn_av.execute("SELECT character_name, visual_prompt_en FROM character_avatars WHERE story_id = ?", (sid,)).fetchall()
    conn_av.close()
    char_identities = {r["character_name"].strip(): r["visual_prompt_en"] for r in av_rows}

    env_timeline = {}
    current_env = "dramatic cinematic atmosphere"
    line_counter = 0

    for line in text.splitlines():
        line = line.strip()
        m_env = re.match(r"^\[بيئة:\s*([^\]]+)\]", line)
        if m_env:
            current_env = m_env.group(1).strip()
            continue
        if re.match(r"^\[([^\]:]+)\]:\s*(.+)$", line) and not line.startswith(("[شخصية:", "[بيئة:", "[مؤثر_صوتي:")):
            line_counter += 1
            env_timeline[line_counter] = current_env

    scenes_dir = os.path.join("media_output", f"story_{sid}", "scenes")
    os.makedirs(scenes_dir, exist_ok=True)

    init_db5()
    conn5 = get_db5_connection()
    conn5.execute("DELETE FROM media_cues WHERE story_id = ? AND cue_type = 'VISUAL'", (sid,))
    conn5.commit()
    conn5.close()

    for v in voices:
        l_order = v["line_order"]
        dur = float(v["duration_sec"] or 3.0)
        spk = v["character_name"].strip()
        active_env = env_timeline.get(l_order, current_env)

        identity = char_identities.get(spk, "")
        full_scene_desc = f"{identity} in {active_env}" if identity else active_env

        out_clip = os.path.join(scenes_dir, f"scene_{l_order:03d}.mp4")
        ok = fetch_realistic_scene(full_scene_desc, out_clip, dur)

        add_media_cue(sid, l_order, "VISUAL", active_env, full_scene_desc)
        conn5 = get_db5_connection()
        last_id = conn5.execute("SELECT id FROM media_cues ORDER BY id DESC LIMIT 1").fetchone()["id"]
        conn5.close()
        update_cue_asset(last_id, out_clip if ok else "", "downloaded" if ok else "failed")

    send_bot_chat("✅ [الوكيل 4]: اكتملت جميع المشاهد البصرية المتصلة. جاري تشغيل وكيل المونتاج النهائي (المنتج)...")
    subprocess.run(["python3", "agent_5_editor.py"], check=False)

if __name__ == "__main__":
    run_scenes_agent()

