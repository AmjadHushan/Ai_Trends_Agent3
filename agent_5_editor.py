# agent_5_editor.py
import os
import subprocess
from datetime import datetime
from database_stage1 import get_connection
from database_stage3_topics import get_db3_connection
from database_stage4_voices import get_db4_connection
from database_stage5_effects import get_db5_connection
from database_stage6_video import save_rendered_video, init_db6

def send_bot_chat(msg: str):
    conn = get_connection()
    conn.execute("INSERT INTO chat_messages (sender, message, timestamp) VALUES (?, ?, ?)",
                 ("bot", msg, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

def run_final_producer():
    init_db6()
    conn3 = get_db3_connection()
    story = conn3.execute('SELECT id, title_text FROM "عربي" ORDER BY id DESC LIMIT 1').fetchone()
    conn3.close()
    if not story:
        return

    sid, title = story["id"], story["title_text"]
    send_bot_chat(f"🎞️ [الوكيل 5 - المنتج النهائي]: جاري دمج المشاهد والأصوات والمؤثرات للحلقة #{sid}...")

    base_dir = os.path.join("media_output", f"story_{sid}")
    merged_dir = os.path.join(base_dir, "merged_parts")
    os.makedirs(merged_dir, exist_ok=True)

    conn4 = get_db4_connection()
    voices = conn4.execute("SELECT line_order, audio_file_path, duration_sec FROM voice_segments WHERE story_id = ? AND status = 'completed' ORDER BY line_order ASC", (sid,)).fetchall()
    conn4.close()

    conn5 = get_db5_connection()
    visuals = {r["line_order"]: r["asset_file_path"] for r in conn5.execute("SELECT line_order, asset_file_path FROM media_cues WHERE story_id = ? AND cue_type = 'VISUAL' AND status = 'downloaded'", (sid,)).fetchall()}
    sfx_map = {r["line_order"]: r["asset_file_path"] for r in conn5.execute("SELECT line_order, asset_file_path FROM media_cues WHERE story_id = ? AND cue_type = 'SFX' AND status = 'downloaded'", (sid,)).fetchall()}
    conn5.close()

    if not voices or not visuals:
        send_bot_chat("❌ [المنتج]: نقص في ملفات الصوت أو المشاهد البصرية.")
        return

    part_files = []
    total_dur = 0.0
    fallback_vid = next(iter(visuals.values()))

    for idx, v in enumerate(voices, start=1):
        l_order = v["line_order"]
        dur = float(v["duration_sec"] or 3.0)
        total_dur += dur
        vid_p = os.path.abspath(visuals.get(l_order, fallback_vid))
        aud_p = os.path.abspath(v["audio_file_path"])
        sfx_p = sfx_map.get(l_order, "")
        part_out = os.path.join(merged_dir, f"part_{idx:03d}.mp4")

        if sfx_p and os.path.exists(sfx_p):
            subprocess.run([
                "ffmpeg", "-y", "-threads", "2", "-i", vid_p, "-i", aud_p, "-i", os.path.abspath(sfx_p),
                "-filter_complex", "[1:a]volume=1.0[a1];[2:a]volume=0.35[a2];[a1][a2]amix=inputs=2:duration=first[aout]",
                "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-t", str(dur), part_out
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-threads", "2", "-i", vid_p, "-i", aud_p,
                "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-t", str(dur), part_out
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        if os.path.exists(part_out):
            part_files.append(part_out)

    parts_txt = os.path.join(base_dir, "final_parts.txt")
    with open(parts_txt, "w", encoding="utf-8") as f:
        for pf in part_files:
            f.write(f"file '{os.path.abspath(pf)}'\n")

    final_mp4 = os.path.join(base_dir, f"episode_{sid}_final.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-threads", "2", "-f", "concat", "-safe", "0", "-i", parts_txt,
        "-c", "copy", final_mp4
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if os.path.exists(final_mp4):
        save_rendered_video(sid, title, round(total_dur, 2), final_mp4, "completed")
        send_bot_chat(f"🎉 [المنتج النهائي]: تم إخراج الحلقة بالكامل وحفظها في قاعدة البيانات السادسة ({round(total_dur, 1)} ثانية): {final_mp4}")
    else:
        save_rendered_video(sid, title, 0, "", "failed")
        send_bot_chat("❌ [المنتج]: فشل تجميع الفيديو النهائي.")

if __name__ == "__main__":
    run_final_producer()

