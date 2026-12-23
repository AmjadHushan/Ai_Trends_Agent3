import sqlite3
from datetime import datetime

DB_PATH = "trends_stage_db.sqlite"

def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. جدول رسائل الشات
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT NOT NULL,
            message TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
    """)

    # 2. جدول خلايا الجدول (a1 إلى i8)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS table_cells (
            cell_id TEXT PRIMARY KEY,
            value TEXT NOT NULL DEFAULT ''
        )
    """)

    # 3. جدول الأزرار (q1 إلى q5)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ui_buttons (
            btn_id TEXT PRIMARY KEY,
            state TEXT NOT NULL DEFAULT 'OFF',
            extra_value TEXT NOT NULL DEFAULT ''
        )
    """)

    # 4. جدول شريط التقدم (Progress)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS system_progress (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            percentage INTEGER NOT NULL DEFAULT 0,
            status_text TEXT NOT NULL DEFAULT 'النظام جاهز في وضع الاستعداد...'
        )
    """)

    # تهيئة خلايا الجدول من a1 إلى i8 إذا لم تكن موجودة
    cols = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i']
    for r in range(1, 9):
        for c in cols:
            cell_id = f"{c}{r}"
            cursor.execute("INSERT OR IGNORE INTO table_cells (cell_id, value) VALUES (?, '')", (cell_id,))

    # تهيئة الأزرار من q1 إلى q5
    default_buttons = [
        ('q1', 'OFF', ''),       # مفتاح التبديل الأول
        ('q2', 'OFF', '30'),     # مفتاح التبديل الثاني + قيمة القائمة
        ('q3', '0', ''),         # زر Clean Data (يحفظ القيمة/الضغطات فقط)
        ('q4', 'OFF', ''),       # زر Start
        ('q5', '5', ''),         # حقل الانتظار بالدقائق

        ('q6', 'OFF', 'lampe1'), # اللمبة 1
        ('q7', 'OFF', 'lampe2'), # اللمبة 2
        ('q8', 'OFF', 'lampe3'), # اللمبة 3 (الأوركسترا)
        ('q9', 'OFF', 'lampe4'), # اللمبة 4 (Ollama)
        ('q10','OFF', 'lampe5'), # اللمبة 5 (المترجم)
        ('q11', 'OFF', 'lampe5'), # اللمبة 6 (الكاتب)
    ]
    for btn_id, state, extra in default_buttons:
        cursor.execute(
            "INSERT OR IGNORE INTO ui_buttons (btn_id, state, extra_value) VALUES (?, ?, ?)",
            (btn_id, state, extra)
        )

    # تهيئة شريط التقدم
    cursor.execute(
        "INSERT OR IGNORE INTO system_progress (id, percentage, status_text) VALUES (1, 0, 'النظام جاهز في وضع الاستعداد...')"
    )

    # رسالة ترحيبية أولية في الشات إذا كان فارغاً
    cursor.execute("SELECT COUNT(*) FROM chat_messages")
    if cursor.fetchone()[0] == 0:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            "INSERT INTO chat_messages (sender, message, timestamp) VALUES (?, ?, ?)",
            ("bot", "النظام جاهز بانتظار التشغيل...", now)
        )

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database Stage 1 Initialized Successfully!")

