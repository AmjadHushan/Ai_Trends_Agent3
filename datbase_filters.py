import sqlite3

DB_FILTERS_PATH = "filter_rules_db.sqlite"

def get_filters_connection():
    conn = sqlite3.connect(DB_FILTERS_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_filters_db():
    conn = get_filters_connection()
    cursor = conn.cursor()

    # إنشاء 3 جداول (لكل لغة جدول) وكل جدول يحتوي على 3 أعمدة: محظور، مسموح، مفضل
    for table in ["rules_ar", "rules_en", "rules_de"]:
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS {table} (
                row_num INTEGER PRIMARY KEY AUTOINCREMENT,
                banned TEXT NOT NULL DEFAULT '',
                allowed TEXT NOT NULL DEFAULT '',
                preferred TEXT NOT NULL DEFAULT ''
            )
        """)

    # تعبئة الجدول العربي (rules_ar)
    cursor.execute("SELECT COUNT(*) FROM rules_ar")
    if cursor.fetchone()[0] == 0:
        data_ar = [
            ("اقتل", "كيف", "سر"),
            ("قتل", "لماذا", "أسرار"),
            ("عنف", "اكتشف", "حقيقة"),
            ("عنصري", "تعرف على", "لن تصدق"),
            ("كراهية", "أفضل", "مفاجأة"),
            ("إرهاب", "دليل", "احذر"),
            ("انتحار", "نصائح", "خفي"),
            ("تدمير", "طرق", "صادم")
        ]
        cursor.executemany("INSERT INTO rules_ar (banned, allowed, preferred) VALUES (?, ?, ?)", data_ar)

    # تعبئة الجدول الإنجليزي (rules_en)
    cursor.execute("SELECT COUNT(*) FROM rules_en")
    if cursor.fetchone()[0] == 0:
        data_en = [
            ("kill", "how", "secret"),
            ("murder", "why", "truth"),
            ("violence", "discover", "shocking"),
            ("racist", "learn", "hidden"),
            ("hate", "best", "never"),
            ("terror", "guide", "beware"),
            ("suicide", "tips", "unbelievable"),
            ("destroy", "ways", "mistake")
        ]
        cursor.executemany("INSERT INTO rules_en (banned, allowed, preferred) VALUES (?, ?, ?)", data_en)

    # تعبئة الجدول الألماني (rules_de)
    cursor.execute("SELECT COUNT(*) FROM rules_de")
    if cursor.fetchone()[0] == 0:
        data_de = [
            ("töten", "wie", "geheimnis"),
            ("mord", "warum", "wahrheit"),
            ("gewalt", "entdecke", "schockierend"),
            ("rassistisch", "erfahre", "versteckt"),
            ("hass", "beste", "niemals"),
            ("terror", "anleitung", "vorsicht"),
            ("selbstmord", "tipps", "unglaublich"),
            ("zerstören", "wege", "fehler")
        ]
        cursor.executemany("INSERT INTO rules_de (banned, allowed, preferred) VALUES (?, ?, ?)", data_de)

    conn.commit()
    conn.close()

def get_rules_column(lang: str, col_name: str) -> list[str]:
    """جلب قائمة الكلمات من عمود محدد (banned, allowed, preferred) حسب اللغة (ar, en, de)"""
    table_map = {"ar": "rules_ar", "en": "rules_en", "de": "rules_de"}
    table = table_map.get(lang, "rules_en")
    if col_name not in {"banned", "allowed", "preferred"}:
        return []

    init_filters_db()
    conn = get_filters_connection()
    rows = conn.execute(f"SELECT {col_name} FROM {table} WHERE {col_name} != ''").fetchall()
    conn.close()
    return [row[col_name].strip().lower() for row in rows if row[col_name].strip()]

if __name__ == "__main__":
    init_filters_db()
    print("Filter Rules Database (ar, en, de) Initialized Successfully!")

