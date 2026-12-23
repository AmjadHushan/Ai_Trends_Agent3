from fastapi import APIRouter
from pydantic import BaseModel
from database_stage1 import get_connection

router = APIRouter(prefix="/api/progress", tags=["Progress"])

class ProgressUpdate(BaseModel):
    percentage: int
    status_text: str = "جاري المعالجة..."

@router.get("")
def get_progress():
    conn = get_connection()
    row = conn.execute("SELECT percentage, status_text FROM system_progress WHERE id = 1").fetchone()
    conn.close()
    return dict(row) if row else {"percentage": 0, "status_text": "النظام جاهز..."}

@router.post("")
def update_progress(data: ProgressUpdate):
    conn = get_connection()
    conn.execute(
        "UPDATE system_progress SET percentage = ?, status_text = ? WHERE id = 1",
        (data.percentage, data.status_text)
    )
    conn.commit()
    conn.close()
    return {"status": "saved"}

