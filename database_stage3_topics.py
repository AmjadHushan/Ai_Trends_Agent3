# database_stage3_topics.py
import sqlite3
from datetime import datetime

DB3_PATH = "trends_stage3_topics.sqlite"

def get_db3_connection():
    conn = sqlite3.connect(DB3_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db3():
    conn = get_db3_connection()
    for room in ['"عربي"', '"English"', '"Deutsch"']:
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS {room} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                row_number INTEGER NOT NULL,
                topic TEXT NOT NULL,
                title_text TEXT NOT NULL,
                episodes_count INTEGER NOT NULL,
                duration_minutes INTEGER NOT NULL,
                target_words INTEGER NOT NULL,
                story_text TEXT NOT NULL,
                characters_info TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)
        columns = [col["name"] for col in conn.execute(f"PRAGMA table_info({room})").fetchall()]
        if "characters_info" not in columns:
            conn.execute(f"ALTER TABLE {room} ADD COLUMN characters_info TEXT NOT NULL DEFAULT ''")

    conn.commit()
    conn.close()

def save_story_to_room(room_name: str, row_number: int, topic: str, title_text: str,
                       episodes_count: int, duration_minutes: int, target_words: int, story_text: str) -> int:
    init_db3()
    conn = get_db3_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor = conn.execute(
        f"""INSERT INTO "{room_name}"
            (row_number, topic, title_text, episodes_count, duration_minutes, target_words, story_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (row_number, topic, title_text, episodes_count, duration_minutes, target_words, story_text, now)
    )
    story_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return story_id

def update_story_characters(room_name: str, story_id: int, characters_info: str):
    init_db3()
    conn = get_db3_connection()
    conn.execute(
        f'UPDATE "{room_name}" SET characters_info = ? WHERE id = ?',
        (characters_info, story_id)
    )
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db3()
    print("Database Stage 3 Initialized Successfully!")

