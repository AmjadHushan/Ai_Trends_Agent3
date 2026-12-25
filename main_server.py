import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from database_stage1 import init_db
import sqlite3
from database_stage2_txt import get_db2_connection, init_db2
from database_stage3_topics import get_db3_connection, init_db3
import chat_server, table_server, buttons_server, progress_server
from database_stage4_voices import get_db4_connection
from database_stage5_effects import get_db5_connection
from database_stage6_video import get_db6_connection

app = FastAPI(title="Ai-Trends1111 Server")


   
@app.get("/api/stage4")
def view_stage4():
    conn = get_db4_connection()
    rows = conn.execute("SELECT * FROM voice_segments ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.get("/api/stage5")
def view_stage5():
    conn = get_db5_connection()
    rows = conn.execute("SELECT * FROM media_cues ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.get("/api/stage6")
def view_stage6():
    conn = get_db6_connection()
    rows = conn.execute("SELECT * FROM rendered_videos ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()

import buttons_orchestrabot
buttons_orchestrabot.start_background_monitor()
app.include_router(chat_server.router)
app.include_router(table_server.router)
app.include_router(buttons_server.router)
app.include_router(progress_server.router)


@app.get("/api/stage2")
def get_stage2_data():
    init_db2()
    conn = get_db2_connection()
    result = {}
    for table in ["approved_titles", "عربي", "English", "Deutsch"]:
        rows = conn.execute(f'SELECT * FROM "{table}" ORDER BY id DESC').fetchall()
        result[table] = [dict(r) for r in rows]
    conn.close()
    return result

@app.get("/api/filters")
def get_filters_data():
    from database_filters import DB_FILTERS_PATH
    conn = sqlite3.connect(DB_FILTERS_PATH)
    conn.row_factory = sqlite3.Row
    tables = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    result = {}
    for table in tables:
        rows = conn.execute(f'SELECT * FROM "{table}"').fetchall()
        result[table] = [dict(r) for r in rows]
    conn.close()
    return result

@app.get("/api/stage3")
def get_stage3_data():
    init_db3()
    conn = get_db3_connection()
    result = {}
    for table in ["عربي", "English", "Deutsch"]:
        rows = conn.execute(f'SELECT * FROM "{table}" ORDER BY id DESC').fetchall()
        result[table] = [dict(r) for r in rows]
    conn.close()
    return result

@app.get("/")
def serve_home():
    return FileResponse("frontend_ai/ai_Trends1111.html")

app.mount("/", StaticFiles(directory="frontend_ai", html=True), name="frontend")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)

