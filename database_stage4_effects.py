# database_stage5_effects.py
import sqlite3
from datetime import datetime

DB5_PATH = "trends_stage5_effects.sqlite"

def get_db5_connection():
    conn = sqlite3.connect(DB5_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db5():
    conn = get_db5_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS media_cues (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id INTEGER NOT NULL,
            line_order INTEGER NOT NULL,
            cue_type TEXT NOT NULL,          -- VISUAL, SFX, MUSIC
            cue_description TEXT NOT NULL,   -- الوصف العربي الأصلي
            search_keyword_en TEXT,          -- كلمة البحث الإنجليزية لـ Pixabay
            asset_file_path TEXT,            -- مسار الفيديو/الصورة/الصوت المحمل
            status TEXT DEFAULT 'pending',   -- pending, downloaded, failed
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def add_media_cue(story_id: int, line_order: int, cue_type: str, cue_desc: str, keyword_en: str = ""):
    conn = get_db5_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("""
        INSERT INTO media_cues (story_id, line_order, cue_type, cue_description, search_keyword_en, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (story_id, line_order, cue_type, cue_desc, keyword_en, now))
    conn.commit()
    conn.close()

def update_cue_asset(cue_id: int, file_path: str, status: str = "downloaded"):
    conn = get_db5_connection()
    conn.execute(
        "UPDATE media_cues SET asset_file_path = ?, status = ? WHERE id = ?",
        (file_path, status, cue_id)
    )
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db5()
    print("✅ تم إنشاء قاعدة البيانات الخامسة (trends_stage5_effects.sqlite) بنجاح.")

