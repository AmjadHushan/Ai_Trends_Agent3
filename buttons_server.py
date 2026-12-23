from fastapi import APIRouter
from pydantic import BaseModel
from database_stage1 import get_connection

router = APIRouter(prefix="/api/buttons", tags=["Buttons"])

class ButtonUpdate(BaseModel):
    btn_id: str
    state: str
    extra_value: str = ""

@router.get("")
def get_all_buttons():
    conn = get_connection()
    rows = conn.execute("SELECT btn_id, state, extra_value FROM ui_buttons").fetchall()
    conn.close()
    return {r["btn_id"]: {"state": r["state"], "extra_value": r["extra_value"]} for r in rows}

@router.post("")
def update_button(data: ButtonUpdate):
    conn = get_connection()
    conn.execute(
        "INSERT INTO ui_buttons (btn_id, state, extra_value) VALUES (?, ?, ?) "
        "ON CONFLICT(btn_id) DO UPDATE SET state=excluded.state, extra_value=excluded.extra_value",
        (data.btn_id.lower(), data.state, data.extra_value)
    )
    conn.commit()
    conn.close()
    return {"status": "saved", "btn_id": data.btn_id}

