# database_stage6_video.py
import sqlite3
from datetime import datetime

DB6_PATH = "trends_stage6_video.sqlite"

def get_db6_connection():
    conn = sqlite3.connect(DB6_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db6():
    conn = get_db6_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS rendered_videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id INTEGER NOT NULL,
            video_title TEXT NOT NULL,
            total_duration_sec REAL DEFAULT 0,
            final_video_path TEXT,
            render_status TEXT DEFAULT 'pending', -- pending, rendering, completed, failed
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def save_rendered_video(story_id: int, title: str, duration_sec: float, video_path: str, status: str = "completed"):
    conn = get_db6_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("""
        INSERT INTO rendered_videos (story_id, video_title, total_duration_sec, final_video_path, render_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (story_id, title, duration_sec, video_path, status, now))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db6()
    print("✅ تم إنشاء قاعدة البيانات السادسة (trends_stage6_video.sqlite) بنجاح.")

