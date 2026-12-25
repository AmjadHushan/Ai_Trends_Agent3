# database_stage4_avatars.py
import sqlite3
from datetime import datetime

DB_AVATARS_PATH = "trends_stage4_avatars.sqlite"

def get_avatars_connection():
    conn = sqlite3.connect(DB_AVATARS_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_avatars_db():
    conn = get_avatars_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS character_avatars (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id INTEGER NOT NULL,
            character_name TEXT NOT NULL,      -- اسم الشخصية (خالد، ليلى، الراوي)
            gender_age TEXT NOT NULL,          -- رجل، امرأة، شاب، فتاة...
            visual_prompt_en TEXT NOT NULL,    -- الوصف البصري بالإنجليزية لتوليد الصورة
            avatar_image_path TEXT,            -- مسار حفظ صورة الأفاتار (.jpg)
            edge_voice_id TEXT,                -- معرف الصوت المرتبط بهذه الشخصية
            status TEXT DEFAULT 'pending',     -- pending, generated, failed
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def save_character_avatar(story_id: int, char_name: str, gender_age: str, prompt_en: str, img_path: str, voice_id: str, status: str = "generated"):
    conn = get_avatars_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("""
        INSERT INTO character_avatars (story_id, character_name, gender_age, visual_prompt_en, avatar_image_path, edge_voice_id, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (story_id, char_name, gender_age, prompt_en, img_path, voice_id, status, now))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_avatars_db()
    print("✅ تم إنشاء قاعدة بيانات الأفاتارات (trends_stage4_avatars.sqlite) بنجاح.")

