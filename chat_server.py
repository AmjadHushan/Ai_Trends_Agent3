from fastapi import APIRouter
from pydantic import BaseModel
from datetime import datetime
from database_stage1 import get_connection

router = APIRouter(prefix="/api/chat", tags=["Chat"])

class ChatMessage(BaseModel):
    sender: str = "user"
    message: str

@router.get("")
def get_messages():
    conn = get_connection()
    rows = conn.execute("SELECT id, sender, message, timestamp FROM chat_messages ORDER BY id ASC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.post("")
def add_message(msg: ChatMessage):
    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor = conn.execute(
        "INSERT INTO chat_messages (sender, message, timestamp) VALUES (?, ?, ?)",
        (msg.sender, msg.message, now)
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return {"status": "saved", "id": new_id}

