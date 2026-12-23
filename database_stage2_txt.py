# database_stage2_txt.py
import sqlite3
from datetime import datetime

DB2_PATH = "trends_stage2_txt.sqlite"

def get_db2_connection():
    conn = sqlite3.connect(DB2_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db2():
    conn = get_db2_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS approved_titles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            row_number INTEGER NOT NULL,
            topic TEXT NOT NULL,
            key_focus TEXT NOT NULL DEFAULT '',
            final_title TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS "عربي" (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            row_number INTEGER NOT NULL,
            topic TEXT NOT NULL,
            title_text TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def save_final_title(row_number: int, topic: str, key_focus: str, final_title: str):
    init_db2()
    conn = get_db2_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # 1. الحفظ في الجدول الأصلي
    conn.execute(
        "INSERT INTO approved_titles (row_number, topic, key_focus, final_title, created_at) VALUES (?, ?, ?, ?, ?)",
        (row_number, topic, key_focus, final_title, now)
    )
    # 2. الحفظ المباشر في غرفة "عربي" ليقرأها الكاتب فوراً دون الحاجة لمترجم
    conn.execute(
        'INSERT INTO "عربي" (row_number, topic, title_text, created_at) VALUES (?, ?, ?, ?)',
        (row_number, topic, final_title, now)
    )
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db2()

