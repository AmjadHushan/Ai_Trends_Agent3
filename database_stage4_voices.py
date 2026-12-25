# database_stage4_voices.py
import sqlite3
from datetime import datetime

DB4_PATH = "trends_stage4_voices.sqlite"

def get_db4_connection():
    conn = sqlite3.connect(DB4_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn

def init_db4():
    conn = get_db4_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS voice_segments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id INTEGER NOT NULL,
            line_order INTEGER NOT NULL,
            character_name TEXT NOT NULL,
            gender_age TEXT,
            spoken_text TEXT NOT NULL,
            edge_voice_id TEXT NOT NULL,
            audio_file_path TEXT DEFAULT '',
            duration_sec REAL DEFAULT 0.0,
            status TEXT DEFAULT 'pending',
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def insert_voice_segment(story_id: int, line_order: int, character_name: str,
                         gender_age: str, spoken_text: str, edge_voice_id: str):
    conn = get_db4_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("""
        INSERT INTO voice_segments 
        (story_id, line_order, character_name, gender_age, spoken_text, edge_voice_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (story_id, line_order, character_name, gender_age, spoken_text, edge_voice_id, now))
    conn.commit()
    conn.close()

init_db4()

